"""Historical replay of Oversold-40F: runs core.Book over the stored daily panel (research/ema_pullback/panel, the same
files the oversold research used, cut at 2026-12-04). Used by checks.py (equivalence with the research engine) and
backtest.py. Reads local files only."""
from pathlib import Path

import numpy as np
import pandas as pd

import core

HERE = Path(__file__).resolve().parent
PANEL = HERE.parent / "ema_pullback" / "panel"
END = pd.Timestamp("2026-12-04")          # last date of every backtest; the paper test uses only later sessions
STOCK_START = pd.Timestamp("2005-01-01")


def panel_raw(sym, end=END):
    d = pd.read_parquet(PANEL / f"{sym}_1D.parquet")
    d["date"] = d.ts.dt.tz_localize(None).dt.normalize()
    d = d.drop_duplicates("date", keep="last").sort_values("date")
    return d[d.date <= end].reset_index(drop=True)


def load_series(cfg, uni, sets=("large40", "fno178"), end=END, start=STOCK_START):
    """Indicator frames for every series segment, named SYM or SYM#k as in the research engine, plus the Nifty
    calendar and market state."""
    nifty = panel_raw("NIFTY", end)
    nifty = nifty[~(nifty[["open", "high", "low", "close"]] <= 0).any(axis=1)].reset_index(drop=True)
    cal = pd.DatetimeIndex(nifty.date)
    up = core.market_up(nifty, cfg)
    out = {}
    for s in uni["stocks"]:
        if s["set"] not in sets:
            continue
        raw = core.clean(panel_raw(s["sym"], end), cal, cfg["restart_gap"], uni["drop_before"].get(s["sym"]))
        brk = uni["breaks"].get(s["sym"], [])
        segs = core.split(raw, brk)
        for k, seg in enumerate(segs):
            name = s["sym"] if not brk else f"{s['sym']}#{k}"
            if len(seg) or end >= END:          # data cut before a break: the later segment does not exist yet
                out[name] = core.indicators(seg, cal, up, cfg, start=start)
    return out, cal, up


def _matrix(series, cal, col):
    out = np.full((len(cal), len(series)), np.nan)
    for j, d in enumerate(series.values()):
        idx = cal.get_indexer(d.date)
        keep = idx >= 0
        out[idx[keep], j] = d[col].to_numpy(float)[keep]
    return out


def run(series, cal, period, cfg, market_filter=True, cost=0.001, capital=1.0, integer=False):
    """Replay over `period` (inclusive dates) on the Nifty calendar. Positions open at the end are sold at the last
    close, as in engine_os.portfolio. Returns (equity Series, trades DataFrame, info dict)."""
    c = cal[(cal >= period[0]) & (cal <= period[1])]
    syms = list(series)
    O = _matrix(series, c, "open")
    C = _matrix(series, c, "close")
    R = _matrix(series, c, "rsi5")
    S = _matrix(series, c, "signal" if market_filter else "setup") == 1
    Cf = pd.DataFrame(C).ffill().to_numpy()
    VC = np.cumsum(~np.isnan(C), axis=0)
    valid = ~np.isnan(C)
    last_valid = np.array([np.flatnonzero(valid[:, j]).max() if valid[:, j].any() else -1 for j in range(len(syms))])
    row = {d: i for i, d in enumerate(c)}
    book = core.Book(syms, cfg, cost, capital, integer)
    recs = []
    for i, day in enumerate(c):
        ends = (last_valid == i) & (i < len(c) - 1)
        rec = book.session(day, O[i], C[i], R[i], S[i], Cf[i], ends,
                           lambda j, sd, i=i: VC[i, j] - VC[row[sd], j])
        recs.append(rec)
    book.liquidate(c[-1], Cf[-1])
    eq = pd.DataFrame(recs).set_index("date")
    eq.loc[eq.index[-1], "equity"] = book.cash
    tr = core.trades_frame(book.trades, cost, cfg["cash_rate"])
    info = dict(skipped=book.skipped, unaffordable=book.unaffordable, events=pd.DataFrame(book.events),
                fills=pd.DataFrame(book.fills), daily=eq)
    return eq.equity / capital, tr, info
