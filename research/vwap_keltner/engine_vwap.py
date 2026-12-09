"""VWAP + Keltner Channel low-volume pullback: 5-minute intraday engine (spec: vwap_keltner/PREREGISTRATION.md).

Conventions
- Every indicator is known at the close of the bar it is stamped on; signals use bar-close data, fills at next open.
- Entry only if the fill bar is in the same session and starts 09:30-14:45 (entry_ok from engine_intraday.load5).
- Forced square-off at the open of the 15:15 bar; no overnight positions.
- The mirrored short is run through the *same* long logic on negated prices (o,h,l,c -> -o,-l,-h,-c), which maps
  VWAP -> -VWAP, EMA -> -EMA, lower band -> -upper band, green -> red, prior high -> prior low. Returns are
  computed as (X - E) / |E|, which equals the short return (E_real - X_real) / E_real.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from numba import njit
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent / "ema_pullback"))  # shared engine + data panel

from engine_intraday import load5, load15

WARM_SESSIONS = 21
A0, A1, A2, A3 = "A0_touch", "A1_lowvol", "A2_reversal", "A3_full"


def load_vwap(path: str, tf: str = "5m") -> pd.DataFrame:
    d = (load5 if tf == "5m" else load15)(path)              # drops post-close bars and short sessions; e20, eod, entry_ok
    tp = (d.high + d.low + d.close) / 3
    pv = (tp * d.volume).groupby(d.date).cumsum()
    cv = d.volume.groupby(d.date).cumsum()
    d["vwap"] = (pv / cv.replace(0, np.nan)).values
    pc = d.close.shift(1)
    tr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1)
    d["atr10"] = tr.ewm(alpha=1 / 10, adjust=False).mean()
    d["ukc"] = d.e20 + 2 * d.atr10
    d["lkc"] = d.e20 - 2 * d.atr10
    # relative volume vs the median of the same time slot over the previous 20 sessions (no current-session data)
    v = d.pivot_table(index="date", columns="hhmm", values="volume", aggfunc="first")
    base = v.rolling(20, min_periods=15).median().shift(1)
    st = base.stack()
    key = pd.MultiIndex.from_arrays([d.date, d.hhmm])
    d["vbase"] = st.reindex(key).values
    d["rvol"] = d.volume / d.vbase.where(d.vbase > 0)
    d["sess"] = pd.factorize(d.date)[0]
    d["warm"] = d.sess >= WARM_SESSIONS
    return d


def mirror(d: pd.DataFrame, direction: int) -> dict[str, np.ndarray]:
    if direction == 1:
        return dict(o=d.open.values, h=d.high.values, l=d.low.values, c=d.close.values,
                    vwap=d.vwap.values, ema=d.e20.values, band=d.lkc.values)
    return dict(o=-d.open.values, h=-d.low.values, l=-d.high.values, c=-d.close.values,
                vwap=-d.vwap.values, ema=-d.e20.values, band=-d.ukc.values)


@njit(cache=True)
def _reversal(o, h, l, c, T, xline, rvol, sess, need_vol):
    n = len(c)
    sig = np.zeros(n, dtype=np.bool_)
    pl = np.full(n, np.nan)
    for r in range(1, n):
        if not (c[r] > o[r] and c[r] > h[r - 1]):
            continue
        t = -1
        for k in range(4):                                       # touch at t, r-3 <= t <= r, same session
            j = r - k
            if j < 0 or sess[j] != sess[r]:
                break
            if T[j]:
                t = j
                break
        if t < 0:
            continue
        if need_vol and not (rvol[r] > rvol[t]):                 # NaN comparisons are False -> no signal
            continue
        ok = True
        lo = l[t]
        for j in range(t, r + 1):                                # cancelled if support broke on a close
            if not (c[j] >= xline[j]):
                ok = False
                break
            if l[j] < lo:
                lo = l[j]
        if ok:
            sig[r] = True
            pl[r] = lo
    return sig, pl


def signals_vwap(d: pd.DataFrame, direction: int = 1, exit_on: str = "lower") -> dict[str, np.ndarray]:
    m = mirror(d, direction)
    o, h, l, c, vwap, ema, band = m["o"], m["h"], m["l"], m["c"], m["vwap"], m["ema"], m["band"]
    ema5 = np.r_[np.full(5, np.nan), ema[:-5]]
    warm = d.warm.values
    uptrend = (ema > vwap) & (ema > ema5) & warm
    xline = np.fmin(vwap, band)                                  # exit line: lower of VWAP and lower band
    touch = l <= np.fmax(vwap, band)                             # low reaches VWAP or the lower band
    above = c >= xline
    lowvol = d.rvol.values < 1
    rvol = d.rvol.values
    sess = d.sess.values
    out = dict(m, xline=xline, uptrend=uptrend, elig=uptrend & above)
    if exit_on == "higher":                                     # exploratory reading; setups still defined as above
        out["xline"] = np.fmax(vwap, band)
        out["elig"] = uptrend & (c >= out["xline"])
    out[A0] = uptrend & touch & above
    out[A1] = out[A0] & lowvol
    out["pl_" + A0] = l.copy()
    out["pl_" + A1] = l.copy()
    T = uptrend & touch & lowvol
    out[A2], out["pl_" + A2] = _reversal(o, h, l, c, T, xline, rvol, sess, False)
    out[A3], out["pl_" + A3] = _reversal(o, h, l, c, T, xline, rvol, sess, True)
    return out


@njit(cache=True)
def _run_v(o, l, c, xline, sig, pl, elig, entry_ok, eod, rnd, p, use_stop, cost):
    n = len(c)
    trades = np.empty((n, 7))       # a, b, entry, exit, net ret, why (1 stop, 3 line, 4 eod), gross ret
    nt = 0
    pos = False; pending = False
    a = 0; E = 0.0; stop = -1e18
    for i in range(n):
        if pos:
            X = np.nan; why = 0
            if eod[i]:
                X = o[i]; why = 4
            elif pending:
                X = o[i]; why = 3
            elif use_stop:
                if o[i] <= stop:
                    X = o[i]; why = 1
                elif l[i] <= stop:
                    X = stop; why = 1
            if not np.isnan(X):
                g = (X - E) / abs(E)
                trades[nt, 0] = a; trades[nt, 1] = i; trades[nt, 2] = E; trades[nt, 3] = X
                trades[nt, 4] = g - cost; trades[nt, 5] = why; trades[nt, 6] = g
                nt += 1
                pos = False; pending = False
            else:
                if c[i] < xline[i]:
                    pending = True
                if i == n - 1:
                    g = (c[i] - E) / abs(E)
                    trades[nt, 0] = a; trades[nt, 1] = i; trades[nt, 2] = E; trades[nt, 3] = c[i]
                    trades[nt, 4] = g - cost; trades[nt, 5] = 4; trades[nt, 6] = g
                    nt += 1
                continue
        if i + 1 < n and entry_ok[i]:
            go = (elig[i] and rnd[i] < p) if p >= 0 else sig[i]
            if go:
                a = i + 1; E = o[a]; pos = True; pending = False
                stop = pl[i] if use_stop else -1e18
    return trades[:nt]


def run_v(d, sg, entry, cost, use_stop=False, rnd=None, p=-1.0):
    n = len(d)
    if rnd is None:
        rnd = np.zeros(n)
    sig = sg[entry] if entry in sg else np.zeros(n, dtype=bool)
    pl = sg.get("pl_" + entry, np.full(n, -1e18))
    if not use_stop:
        pl = np.full(n, -1e18)
    tr = _run_v(sg["o"], sg["l"], sg["c"], sg["xline"], sig, pl, sg["elig"], d.entry_ok.values, d.eod.values,
                rnd, p, use_stop, cost)
    t = pd.DataFrame(tr, columns=["a", "b", "entry", "exit", "ret", "why", "gross"])
    t[["a", "b", "why"]] = t[["a", "b", "why"]].astype(int)
    t["entry_date"] = d.date.values[t.a.values]
    t["entry_hhmm"] = d.hhmm.values[t.a.values]
    t["bars"] = t.b - t.a + 1
    return t


def always_long(d: pd.DataFrame, cost: float) -> pd.DataFrame:
    """Buy the 09:30 open, sell the 15:15 open, every warm session."""
    w = d[d.warm]
    op = w[w.hhmm == 930].set_index("date").open
    cl = w[w.hhmm == 1515].set_index("date").open
    j = pd.concat([op.rename("entry"), cl.rename("exit")], axis=1).dropna()
    t = pd.DataFrame({"entry_date": j.index, "entry": j.entry.values, "exit": j.exit.values})
    t["gross"] = t.exit / t.entry - 1
    t["ret"] = t.gross - cost
    t["why"] = 4; t["bars"] = 57; t["entry_hhmm"] = 930
    return t
