"""Search runner for tuning Oversold-40F (PLAN.md).

Reuses the production rules unchanged: indicators, eligibility and the portfolio `Book` come from
research/oversold40/core.py, imported read-only. The only addition is `StopBook`, a subclass that can also flag an
exit when a close is a set fraction below the entry price (the price-stop input of the search). With stop=None it is
the production Book (check C2).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OS40 = HERE.parent / "oversold40"
sys.path.insert(0, str(OS40))
import core  # noqa: E402
import replay  # noqa: E402

FRESH = HERE.parent / "data_cache" / "os40_2y"
CACHE = HERE.parent / "data_cache" / "os40_tune"
START = pd.Timestamp("2005-01-01")
END = pd.Timestamp("2026-12-11")
PX = ["open", "high", "low", "close"]
COLS = ["date"] + PX + ["volume"]
LS, MS = (2, 3, 5), (100, 200)
FROZEN = dict(L=5, E=20, X=50, T=10, M=200, F=True, P=40, K=0.0)
SIZES = {40: 0.025, 20: 0.05, 10: 0.10}


def load_fresh():
    st = pd.read_parquet(FRESH / "stocks.parquet")
    raw = {s: g.drop(columns="sym").reset_index(drop=True) for s, g in st.groupby("sym", sort=False)}
    raw["NIFTY"] = pd.read_parquet(FRESH / "nifty.parquet")
    return raw


def raw_series(sym, fresh):
    """Stored research panel to 4 Dec 2026, plus the fresh Upstox rows after it."""
    d = replay.panel_raw(sym)[COLS]
    f = fresh.get(sym)
    if f is not None:
        d = pd.concat([d, f.loc[f.date > replay.END, COLS]], ignore_index=True)
    return d


def build(L, M, fresh=None, cfg=None, uni=None, end=END):
    """Matrices on the trading calendar for one (RSI length, trend SMA) pair. Series segments are named and ordered
    exactly as replay.load_series names them, so ties are broken the same way."""
    cfg = cfg or core.load_config()
    uni = uni or core.load_universe()
    fresh = load_fresh() if fresh is None else fresh
    cfgv = dict(cfg, rsi_len=L, sma_len=M)
    nifty = raw_series("NIFTY", fresh)
    nifty = nifty[~(nifty[PX] <= 0).any(axis=1) & (nifty.date <= end)].reset_index(drop=True)
    cal = pd.DatetimeIndex(nifty.date)
    up = core.market_up(nifty, cfg)                       # market filter stays Nifty > its 200-day SMA
    series = {}
    for s in uni["stocks"]:
        sym = s["sym"]
        d = raw_series(sym, fresh)
        d = d[d.date <= end].reset_index(drop=True)
        d = core.clean(d, cal, cfg["restart_gap"], uni["drop_before"].get(sym))
        brk = uni["breaks"].get(sym, [])
        for k, seg in enumerate(core.split(d, brk)):
            series[sym if not brk else f"{sym}#{k}"] = core.indicators(seg, cal, up, cfgv, start=START)
    c = cal[(cal >= START) & (cal <= end)]
    syms = list(series)
    shape = (len(c), len(syms))
    O, C, R = (np.full(shape, np.nan) for _ in range(3))
    TL, MK = np.zeros(shape, bool), np.zeros(shape, bool)
    for j, d in enumerate(series.values()):
        idx = c.get_indexer(d.date)
        keep = idx >= 0
        ii = idx[keep]
        O[ii, j] = d.open.to_numpy(float)[keep]
        C[ii, j] = d.close.to_numpy(float)[keep]
        R[ii, j] = d.rsi5.to_numpy(float)[keep]
        with np.errstate(invalid="ignore"):
            tr = (d.close.to_numpy(float) > d.sma200.to_numpy(float))
        TL[ii, j] = (tr & d.liquid.to_numpy(bool) & d.ok.to_numpy(bool))[keep]
        MK[ii, j] = d.mkt_up.to_numpy(bool)[keep]
    return dict(cal=c, syms=syms, O=O, C=C, R=R, TL=TL, MK=MK, L=L, M=M)


def save(B, path):
    np.savez(path, cal=B["cal"].values.astype("datetime64[ns]"), syms=np.array(B["syms"]), O=B["O"], C=B["C"],
             R=B["R"], TL=B["TL"], MK=B["MK"], LM=np.array([B["L"], B["M"]]))


def load(path):
    z = np.load(path, allow_pickle=False)
    return dict(cal=pd.DatetimeIndex(z["cal"]), syms=list(z["syms"]), O=z["O"], C=z["C"], R=z["R"], TL=z["TL"],
                MK=z["MK"], L=int(z["LM"][0]), M=int(z["LM"][1]))


class StopBook(core.Book):
    """The production Book plus an optional price stop: after the production close-of-day logic, any held position
    without a pending exit whose close is at least `stop` below its entry price is flagged to sell at the next open."""

    def __init__(self, syms, cfg, cost, capital=1.0, integer=False, stop=0.0):
        super().__init__(syms, cfg, cost, capital, integer)
        self.stop = float(stop or 0.0)

    def session(self, day, O, C, R, S, Cf, ends, n_since):
        rec = super().session(day, O, C, R, S, Cf, ends, n_since)
        if self.stop > 0:
            for j in np.flatnonzero(self.held & ~self.pend):
                if not np.isnan(C[j]) and C[j] <= self.ent_px[j] * (1 - self.stop):
                    self.pend[j], self.pend_why[j] = True, "stop"
        return rec


def signals(B, rows, E, F):
    with np.errstate(invalid="ignore"):
        S = (B["R"][rows] < E) & B["TL"][rows]
    return S & B["MK"][rows] if F else S


def run(B, p, period, cfg, cost=0.003, capital=1.0, integer=False, book_cls=StopBook):
    """Replay one combination over `period`, with exactly the session loop of research/oversold40/replay.run.
    p: dict with E, X, T, F, P (positions) and K (price stop, 0 for none)."""
    rows = (B["cal"] >= period[0]) & (B["cal"] <= period[1])
    c = B["cal"][rows]
    O, C, R = B["O"][rows], B["C"][rows], B["R"][rows]
    S = signals(B, rows, p["E"], p["F"])
    Cf = pd.DataFrame(C).ffill().to_numpy()
    VC = np.cumsum(~np.isnan(C), axis=0)
    valid = ~np.isnan(C)
    last_valid = np.array([np.flatnonzero(valid[:, j]).max() if valid[:, j].any() else -1 for j in range(C.shape[1])])
    row = {d: i for i, d in enumerate(c)}
    cfgv = dict(cfg, rsi_exit_above=float(p["X"]), time_stop=int(p["T"]), slots=int(p["P"]),
                weight=SIZES[int(p["P"])], max_new=int(p["P"]))
    if book_cls is StopBook:
        book = StopBook(B["syms"], cfgv, cost, capital, integer, p.get("K", 0.0))
    else:
        book = book_cls(B["syms"], cfgv, cost, capital, integer)
    recs = []
    for i, day in enumerate(c):
        ends = (last_valid == i) & (i < len(c) - 1)
        recs.append(book.session(day, O[i], C[i], R[i], S[i], Cf[i], ends,
                                 lambda j, sd, i=i: VC[i, j] - VC[row[sd], j]))
    book.liquidate(c[-1], Cf[-1])
    eq = pd.DataFrame(recs).set_index("date")
    eq.loc[eq.index[-1], "equity"] = book.cash
    tr = core.trades_frame(book.trades, cost, cfgv["cash_rate"])
    info = dict(skipped=book.skipped, unaffordable=book.unaffordable, events=pd.DataFrame(book.events), daily=eq)
    return eq.equity / capital, tr, info
