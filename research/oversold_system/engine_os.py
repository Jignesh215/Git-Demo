"""Oversold reversal system built from the Triple RSI findings. Rules, universes and criteria in PREREGISTRATION.md.

Signal at the close of day t: RSI5 < 20 and close > SMA200 (E1), plus the Triple RSI conditions for E2; optional
market filter (M1: Nifty above its 200-day average). Entry at the next open; exit at the open after the first close with
RSI5 > 50 (X1), or also after 10 sessions (X2). Portfolio: 10 slots of 10 % of equity, at most 3 new entries per day.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "triple_rsi"))
import engine_trsi as T  # noqa: E402

RF = 0.06                                     # cash / financing rate per year
COST_BASE, COST_STRESS, COST_CASH = 0.0010, 0.0020, 0.0030
THR = 20.0
LIQ_WIN = 126
LIQ_FLOOR = 20e7                              # Rs 20 crore median daily traded value
SLOTS, MAX_NEW, WEIGHT = 10, 3, 0.10
TIME_STOP = 10
DEV = (pd.Timestamp("2005-01-01"), pd.Timestamp("2018-12-31"))
VAL = (pd.Timestamp("2019-01-01"), T.END)
CONFIGS = [(e, m, x) for e in ("E1", "E2") for m in ("M0", "M1") for x in ("X1", "X2")]

_raw_orig = T._raw

# ---- data hygiene (PREREGISTRATION.md, section 3) ------------------------------------------------------------------
RESTART_GAP = 250                             # a hole of >= 250 missing sessions: rows before it are pre-listing junk
DROP_BEFORE = {"VEDL": "2005-02-01"}          # chaotic bars (80-190 % daily ranges on ordinary volume) in Jan 2005
# Unadjusted corporate actions and adjustment artefacts: the series is split at these dates (first session of the new
# segment). No position or random-timing draw spans a split, and indicators restart after it (200-session warm-up).
BREAKS = {
    "ABB": ["2019-12-20"], "ADANIENT": ["2015-06-03", "2018-09-06"], "CGPOWER": ["2015-01-01", "2016-03-15"],
    "CONCOR": ["2015-01-01"], "FORCEMOT": ["2024-02-14"], "MFSL": ["2015-01-01", "2016-01-27"],
    "NMDC": ["2022-10-27"], "SIEMENS": ["2025-04-07"], "TMPV": ["2025-10-14"], "VEDL": ["2026-04-30"],
}
QUANT_WIN = 250                               # causal version of the Triple RSI quantisation rule (trailing sessions)
USE_BREAKS = True                             # False only for the pre-registered hygiene sensitivity run


def _clean_rows(sym):
    """Drop rows with a zero or negative price (placeholder rows before listing, e.g. VEDL 2003-05, MAZDOCK 2017-18,
    ASHOKLEY 2003; one bad PETRONET low in 2004), the listed early rows, and everything before a >= 250-session hole."""
    d = _raw_orig(sym)
    d = d[~(d[["open", "high", "low", "close"]] <= 0).any(axis=1)]
    if sym in DROP_BEFORE:
        d = d[d.date >= pd.Timestamp(DROP_BEFORE[sym])]
    d = d.reset_index(drop=True)
    if sym not in T.INDICES:
        cal = pd.DatetimeIndex(_raw_orig("NIFTY").date)
        pos = cal.searchsorted(d.date.values)
        missing = np.diff(pos, prepend=pos[0]) - 1
        big = np.flatnonzero(missing >= RESTART_GAP)
        if len(big):
            d = d.iloc[big[-1]:].reset_index(drop=True)
    return d


def segments(sym):
    d = _clean_rows(sym)
    cuts = [pd.Timestamp(x) for x in BREAKS.get(sym, [])] if USE_BREAKS else []
    bounds = [pd.Timestamp.min] + cuts + [pd.Timestamp.max]
    return [d[(d.date >= lo) & (d.date < hi)].reset_index(drop=True) for lo, hi in zip(bounds[:-1], bounds[1:])]


def _raw_clean(name):
    sym, _, k = name.partition("#")
    segs = segments(sym)
    if k == "":
        assert len(segs) == 1, f"{sym} has {len(segs)} segments: use {sym}#k"
        return segs[0]
    return segs[int(k)]


T._raw = _raw_clean


def expand(syms):
    out = []
    for s in syms:
        n = len(BREAKS.get(s, [])) if USE_BREAKS else 0
        out += [s] if n == 0 else [f"{s}#{k}" for k in range(n + 1)]
    return out


def dev_syms():
    return expand(T.stock_list())


def val_syms():
    return expand(list(json.load(open(HERE / "fno_keys.json"))))


_NIFTY = None


def nifty():
    global _NIFTY
    if _NIFTY is None:
        _NIFTY = T.load_daily("NIFTY")
    return _NIFTY


def load(sym):
    d = T.load_daily(sym)
    # Entry eligibility, rebuilt causally. engine_trsi excludes whole calendar years with > 5 % unchanged closes or flat
    # bars, which looks ahead within the year (a crash that later leaves coarse ticks would remove its own trades).
    # Here the same 5 % test runs on the trailing 250 sessions.
    unch = (d.close == d.close.shift(1)).astype(float)
    flat = (d.high == d.low).astype(float)
    quant = ((unch.rolling(QUANT_WIN, min_periods=200).mean() > T.QUANT_LIMIT)
             | (flat.rolling(QUANT_WIN, min_periods=200).mean() > T.QUANT_LIMIT)).to_numpy()
    pos = T.calendar().searchsorted(d.date.values)
    missing = np.diff(pos, prepend=pos[0]) - 1
    block = np.zeros(len(d), bool)
    for i in np.flatnonzero(missing >= T.GAP_MIN):
        block[i:i + T.GAP_BLOCK] = True
    base = ((d.date >= T.STOCK_START) & d.sma200.notna() & d.rsi5.notna()).to_numpy()
    d["ok"] = base & ~block & ~quant
    d.attrs["quant_days"] = int((base & quant).sum())
    tv = d.close * d.volume
    d["liq"] = tv.rolling(LIQ_WIN, min_periods=LIQ_WIN).median()
    d["liquid"] = (d.liq >= LIQ_FLOOR).to_numpy()
    n = nifty()
    up = pd.Series((n.close > n.sma200).to_numpy(), index=n.date)
    d["mkt_up"] = up.reindex(d.date, method="ffill").fillna(False).to_numpy(bool)
    return d


def signal(d, e="E1", m="M0", thr=THR):
    s = T.signal(d, "A2_trend" if e == "E1" else "A4_full", thr=thr) & d.liquid.to_numpy()
    if m == "M1":
        s &= d.mkt_up.to_numpy()
    return s


def stock_trades(d, cfg, period, cost=COST_BASE, thr=THR):
    """Unconstrained per-stock trades (every signal taken), next-open fills, entries inside `period`."""
    e, m, x = cfg
    tr = T.simulate(d, signal(d, e, m, thr), fill="open", exit_thr=50.0, cost=cost, entry_from=period[0],
                    time_stop=TIME_STOP if x == "X2" else 0)
    tr = tr[pd.to_datetime(tr.sig_date) <= period[1]].copy()
    ent = d.date.to_numpy()[tr.a.to_numpy(int)]
    days = (pd.to_datetime(tr.exit_date).to_numpy() - ent) / np.timedelta64(1, "D")
    tr["entry_date"] = ent
    tr["cal_days"] = days
    tr["fin"] = RF * days / 365
    tr["net_x"] = tr.net - tr.fin
    return tr


def null_sums(d, tr, cfg, period, rng, n_null=1000):
    """Random timing: entries on eligible uptrend days (same filters except the RSI conditions), next-open fill,
    holding periods permuted from the strategy's own. Gross open-to-open returns; per-run sums."""
    e, m, x = cfg
    pool = (d.close > d.sma200).to_numpy() & d.ok.to_numpy() & d.liquid.to_numpy()
    if m == "M1":
        pool &= d.mkt_up.to_numpy()
    dt = d.date.to_numpy()
    pool &= (dt >= np.datetime64(period[0])) & (dt <= np.datetime64(period[1]))
    h = tr.hold.to_numpy(int)
    if len(h) == 0:
        return np.zeros(n_null), 0
    o = d.open.to_numpy(float)
    idx_pool = np.flatnonzero(pool)
    idx_pool = idx_pool[idx_pool + 1 + h.max() < len(o)]
    if len(idx_pool) == 0:
        return np.zeros(n_null), 0
    idx = rng.choice(idx_pool, size=(n_null, len(h)))
    hs = rng.permuted(np.tile(h, (n_null, 1)), axis=1)
    return (o[idx + 1 + hs] / o[idx + 1] - 1).sum(axis=1), len(h)


def _matrix(data, cal, fn):
    out = np.full((len(cal), len(data)), np.nan)
    for j, d in enumerate(data.values()):
        idx = cal.get_indexer(d.date)
        keep = idx >= 0
        out[idx[keep], j] = np.asarray(fn(d), float)[keep]
    return out


def portfolio(data, cfg, period, cost=COST_BASE, slots=SLOTS, max_new=MAX_NEW, weight=WEIGHT, thr=THR, rf=RF,
              time_stop=None, order="low_rsi", seed=0):
    """Event-driven slot portfolio on the Nifty calendar. Exits, then entries, at the open; signals and exit
    conditions at the close. Cash earns rf. Positions still open at the period end are sold at the last close."""
    e, m, x = cfg
    if time_stop is None:
        time_stop = TIME_STOP if x == "X2" else 0
    nd = nifty().date
    cal = pd.DatetimeIndex(nd[(nd >= period[0]) & (nd <= period[1])])
    syms = list(data)
    O = _matrix(data, cal, lambda d: d.open)
    C = _matrix(data, cal, lambda d: d.close)
    R = _matrix(data, cal, lambda d: d.rsi5)
    S = _matrix(data, cal, lambda d: signal(d, e, m, thr) & d.ok.to_numpy()) == 1
    Cf = pd.DataFrame(C).ffill().to_numpy()
    VC = np.cumsum(~np.isnan(C), axis=0)                          # the stock's own sessions, for the time stop
    last_valid = np.array([np.flatnonzero(~np.isnan(C[:, j])).max() if (~np.isnan(C[:, j])).any() else -1
                           for j in range(len(syms))])
    ns = len(syms)
    held = np.zeros(ns, bool)
    pend_exit = np.zeros(ns, bool)
    units = np.zeros(ns)
    ent_px = np.zeros(ns)
    ent_i = np.zeros(ns, int)
    sig_i = np.zeros(ns, int)
    alloc_j = np.zeros(ns)
    cash, prev_eq = 1.0, 1.0
    eq = np.zeros(len(cal))
    expo = np.zeros(len(cal))
    npos = np.zeros(len(cal), int)
    rows, cand, skipped = [], [], 0
    rng_o = np.random.default_rng(seed)

    def close_out(j, i, px, why):
        nonlocal cash
        cash += units[j] * px * (1 - cost / 2)
        rows.append((syms[j], cal[sig_i[j]], cal[ent_i[j]], cal[i], ent_px[j], px, alloc_j[j], i - ent_i[j], why))
        held[j] = pend_exit[j] = False
        units[j] = 0.0

    for i, day in enumerate(cal):
        if i > 0:
            cash *= (1 + rf) ** ((day - cal[i - 1]).days / 365)
        for j in np.flatnonzero(held & pend_exit):                 # exits at the open
            if not np.isnan(O[i, j]):
                close_out(j, i, O[i, j], "exit")
        n_new = 0
        if order == "low_rsi":                                     # pre-registered: lowest RSI first
            cand = sorted(cand)
        elif order == "random":                                    # post-hoc variant
            cand = [cand[k] for k in rng_o.permutation(len(cand))]
        for r, j, t_sig in cand:                                   # entries at the open
            if held[j] or np.isnan(O[i, j]):
                continue
            if n_new >= max_new or held.sum() >= slots:
                skipped += 1
                continue
            alloc = min(weight * prev_eq, cash)
            if alloc <= 1e-12:
                skipped += 1
                continue
            units[j] = alloc * (1 - cost / 2) / O[i, j]
            cash -= alloc
            held[j], ent_px[j], ent_i[j], sig_i[j], alloc_j[j] = True, O[i, j], i, t_sig, alloc
            n_new += 1
        for j in np.flatnonzero(held & ~pend_exit):                # exit conditions at the close
            if last_valid[j] == i and i < len(cal) - 1:
                close_out(j, i, C[i, j], "data_end")
                continue
            if not np.isnan(C[i, j]) and (R[i, j] > 50 or (time_stop and VC[i, j] - VC[sig_i[j], j] >= time_stop)):
                pend_exit[j] = True
        mv = float(np.nansum(units * Cf[i]))
        equity = cash + mv
        cand = [(R[i, j], j, i) for j in np.flatnonzero(S[i] & ~held)]
        eq[i], expo[i], npos[i] = equity, mv / equity, held.sum()
        prev_eq = equity
    for j in np.flatnonzero(held):                                # liquidate at the last close
        close_out(j, len(cal) - 1, Cf[-1, j], "period_end")
    eq[-1] = cash
    tr = pd.DataFrame(rows, columns=["sym", "sig_date", "entry_date", "exit_date", "entry", "exit", "alloc", "hold",
                                     "why"])
    tr["gross"] = tr.exit / tr.entry - 1
    tr["net"] = tr.gross - cost
    tr["fin"] = rf * (tr.exit_date - tr.entry_date).dt.days / 365
    tr["net_x"] = tr.net - tr.fin
    equity = pd.Series(eq, index=cal)
    return equity, tr, dict(expo=pd.Series(expo, index=cal), npos=pd.Series(npos, index=cal), skipped=skipped)


def port_stats(equity, rf=RF, expo=None):
    ret = equity.pct_change().fillna(equity.iloc[0] - 1.0)
    gaps = np.r_[1, np.diff(equity.index.values) / np.timedelta64(1, "D")]
    rf_d = (1 + rf) ** (gaps / 365) - 1
    ex = ret.to_numpy() - rf_d
    days = (equity.index[-1] - equity.index[0]).days
    cagr = equity.iloc[-1] ** (365.25 / days) - 1
    ex_cagr = (equity.iloc[-1] / np.prod(1 + rf_d)) ** (365.25 / days) - 1
    sd = ex.std()
    dd = (equity / equity.cummax() - 1).min()
    mo = (1 + ret).resample("ME").prod() - 1
    return dict(CAGR=cagr, ExcessCAGR=ex_cagr, ExSharpe=ex.mean() / sd * np.sqrt(252) if sd > 0 else np.nan,
                MaxDD=dd, WorstMonth=mo.min(), Exposure=expo.mean() if expo is not None else np.nan)


def bh_stats(close, period, rf=RF):
    c = close[(close.index >= period[0]) & (close.index <= period[1])]
    eq = c / c.iloc[0]
    return port_stats(eq, rf)


def boot_ci_month(tr, col, seed, n_boot=10000):
    rng = np.random.default_rng(seed)
    g = tr.groupby(pd.to_datetime(tr.sig_date).dt.to_period("M"))[col]
    s, n = g.sum().to_numpy(), g.size().to_numpy()
    draws = rng.integers(0, len(s), size=(n_boot, len(s)))
    return np.percentile(s[draws].sum(axis=1) / n[draws].sum(axis=1), [2.5, 97.5])
