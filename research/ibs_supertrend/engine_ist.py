"""Engine for the IBS and Supertrend study (PREREGISTRATION.md sections 4-6). Daily and weekly candles, long only.

Reuses the checked daily loader of research/crt_tbs (official daily candles of research/ema_system)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH / "crt_tbs"))
import engine_crt as CR  # noqa: E402

EM, VP = CR.EM, CR.VP
WIN_START, WIN_END, WIN_END_X = CR.WIN_START, CR.WIN_END, CR.WIN_END_X
month_boot, diff_boot, year_of = VP.month_boot, VP.diff_boot, VP.year_of
ATR_N, MULT, IBS_LO, IBS_HI = 10, 3.0, 0.1, 0.9


# ---- data -------------------------------------------------------------------------------------------------------------------
def daily(sym, cal, uni, end=None):
    d = CR.daily_frame(sym, cal, uni, end)
    if d is None:
        return None
    attrs = dict(d.attrs)
    d = d[["ts", "open", "high", "low", "close"]].copy()
    d["first_ts"] = d.ts  # the day an open-price fill happens on (for weekly bars, the week's first day)
    d.attrs.update(attrs)
    return d


def weekly(d):
    """Monday-Friday weeks from daily candles; a weekly bar is stamped with its last trading day."""
    wk = d.ts.dt.to_period("W-FRI")
    g = d.groupby(wk.to_numpy())
    w = pd.DataFrame(dict(ts=g.ts.last(), open=g.open.first(), high=g.high.max(), low=g.low.min(),
                          close=g.close.last(), first_ts=g.ts.first())).sort_values("ts").reset_index(drop=True)
    last_day = d.ts.iloc[d.attrs["iend"]]
    ts = w.ts.to_numpy()
    w.attrs.update(i0=int(np.searchsorted(ts, np.datetime64(WIN_START))),
                   iend=int(np.searchsorted(ts, np.datetime64(last_day), side="right")) - 1)
    return w


# ---- indicators -------------------------------------------------------------------------------------------------------------
def ibs(d):
    H, L, C = (d[c].to_numpy(float) for c in ("high", "low", "close"))
    with np.errstate(divide="ignore", invalid="ignore"):
        r = (C - L) / (H - L)
    return np.where(H > L, r, np.nan)


def atr(H, L, C, n=ATR_N):
    """TradingView's ta.atr: true range (high - low on the first bar), Wilder average seeded with the first n values'
    simple mean."""
    Cp = np.r_[np.nan, C[:-1]]
    with np.errstate(invalid="ignore"):
        tr = np.where(np.isnan(Cp), H - L, np.maximum.reduce([H - L, np.abs(H - Cp), np.abs(L - Cp)]))
    out = np.full(len(tr), np.nan)
    if len(tr) < n:
        return out
    tail = tr[n - 1:].copy()
    tail[0] = tr[:n].mean()
    out[n - 1:] = pd.Series(tail).ewm(alpha=1 / n, adjust=False).mean().to_numpy()
    return out


def supertrend(d, n=ATR_N, m=MULT):
    """Supertrend with the bands carried forward; the trend turns up when a close is above the previous upper band and
    down when a close is below the previous lower band. Returns trend (+1 up, -1 down) and the Supertrend line."""
    H, L, C = (d[c].to_numpy(float) for c in ("high", "low", "close"))
    a = atr(H, L, C, n)
    hl2 = (H + L) / 2
    N = len(C)
    up, dn, st = np.full(N, np.nan), np.full(N, np.nan), np.full(N, np.nan)
    trend = np.ones(N, int)
    t = 1
    for i in range(N):
        if np.isnan(a[i]):
            trend[i] = t
            continue
        u, w = hl2[i] - m * a[i], hl2[i] + m * a[i]
        if i > 0 and not np.isnan(up[i - 1]):
            u1, w1 = up[i - 1], dn[i - 1]
            if C[i - 1] > u1:
                u = max(u, u1)
            if C[i - 1] < w1:
                w = min(w, w1)
            if t == -1 and C[i] > w1:
                t = 1
            elif t == 1 and C[i] < u1:
                t = -1
        up[i], dn[i] = u, w
        trend[i] = t
        st[i] = u if t == 1 else w
    return trend, st


# ---- signals and trades -----------------------------------------------------------------------------------------------------
def entries_exits(d, strat):
    """Boolean entry and exit signals at each bar's close."""
    if strat == "IBS":
        r = ibs(d)
        with np.errstate(invalid="ignore"):
            return r < IBS_LO, r > IBS_HI
    trend, _ = supertrend(d)
    prev = np.r_[trend[0], trend[:-1]]
    return (trend == 1) & (prev == -1), (trend == -1) & (prev == 1)


def trades(d, strat, mode, cost, sym="", tf="D"):
    """Long-only trades. E1: fill at the signal bar's close; E2: at the next bar's open. Entries from signals in the
    window (not on its last bar); exit on the first exit signal after entry, or at the last window close."""
    O, C = d.open.to_numpy(float), d.close.to_numpy(float)
    ent, ext = entries_exits(d, strat)
    i0, iend = d.attrs["i0"], d.attrs["iend"]
    rows, t = [], i0
    while t < iend:
        if not ent[t]:
            t += 1
            continue
        k = t + 1
        while k <= iend and not ext[k]:
            k += 1
        if k > iend:  # still open at the end of the window
            x, xpx, why, xat = iend, C[iend], "end", "close"
        elif mode == "E1" or k == iend:
            x, xpx, why, xat = k, C[k], "signal", "close"
        else:
            x, xpx, why, xat = k + 1, O[k + 1], "signal", "open"
        if mode == "E1":
            j, epx, eat = t, C[t], "close"
        else:
            j, epx, eat = t + 1, O[t + 1], "open"
        if x > j or (x == j and eat == "open" and xat == "close"):
            g = xpx / epx - 1
            ets = d.first_ts.iloc[j] if eat == "open" else d.ts.iloc[j]
            xts = d.first_ts.iloc[x] if xat == "open" else d.ts.iloc[x]
            rows.append((sym, strat, tf, mode, d.ts.iloc[t], ets, epx, eat, xts, xpx, xat, why, g,
                         g - cost, k - t if why != "end" else iend - t, t, j, x))
        t = k + 1 if k <= iend else iend
    out = pd.DataFrame(rows, columns=["sym", "strat", "tf", "mode", "signal_ts", "entry_ts", "entry", "entry_at",
                                      "exit_ts", "exit", "exit_at", "reason", "gross", "net", "bars", "signal_i",
                                      "entry_i", "exit_i"])
    if len(out):
        out["month"] = pd.to_datetime(out.entry_ts).dt.to_period("M").astype(str)
        out["year"] = year_of(out.entry_ts)
    return out


# ---- random-timing null -----------------------------------------------------------------------------------------------------
def null_means(frames, tr, cost, runs=1000, seed=20261210):
    """Each trade replaced by an entry at the close of a random bar of the same instrument in the window, held for the
    same number of bars (the hold ends inside the window), with the same cost."""
    rng = np.random.default_rng(seed)
    groups = []
    for sym, g in tr.groupby("sym"):
        d = frames[sym]
        C = d.close.to_numpy(float)
        i0, iend = d.attrs["i0"], d.attrs["iend"]
        h = np.maximum(g.bars.to_numpy(), 1)
        groups.append((C, i0, np.maximum(iend - h - i0 + 1, 1), h))
    out = np.empty(runs)
    for r in range(runs):
        tot = 0.0
        for C, i0, span, h in groups:
            e = i0 + (rng.random(len(h)) * span).astype(int)
            tot += (C[np.minimum(e + h, len(C) - 1)] / C[e] - 1 - cost).sum()
        out[r] = tot / len(tr)
    return out


# ---- money --------------------------------------------------------------------------------------------------------------------
def slice_value(dd, tr, dates):
    """Daily value of one instrument's slice (starting at 1), marked at each daily close; idle money earns nothing.
    `dd` is the instrument's daily frame; trades carry entry/exit dates, prices and whether each fill was at an open or
    a close."""
    C = dd.close.to_numpy(float)
    pos = pd.Series(np.arange(len(dd)), index=pd.DatetimeIndex(dd.ts))
    v = np.full(len(dd), np.nan)
    level, nxt = 1.0, 0
    for r in tr.sort_values("entry_ts").itertuples():
        j, x = int(pos[pd.Timestamp(r.entry_ts)]), int(pos[pd.Timestamp(r.exit_ts)])
        v[nxt:j] = level
        first = j + 1 if r.entry_at == "close" else j
        v[j] = level if r.entry_at == "close" else np.nan
        v[first:x] = level * C[first:x] / r.entry
        level *= 1 + r.net
        v[x] = level
        nxt = x + 1
    v[nxt:] = level
    s = pd.Series(v, index=pd.DatetimeIndex(dd.ts)).ffill()
    return s.reindex(dates).ffill().fillna(1.0)


def exposure(dd, tr, dates):
    """Share of days (at the close) on which the slice holds a position."""
    pos = pd.Series(np.arange(len(dd)), index=pd.DatetimeIndex(dd.ts))
    held = np.zeros(len(dd), bool)
    for r in tr.itertuples():
        j, x = int(pos[pd.Timestamp(r.entry_ts)]), int(pos[pd.Timestamp(r.exit_ts)])
        held[j:x] = True
    return pd.Series(held, index=pd.DatetimeIndex(dd.ts)).reindex(dates).fillna(False).astype(float)
