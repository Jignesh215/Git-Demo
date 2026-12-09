"""VWAP + RVOL retest: 5-minute intraday engine (spec: PREREGISTRATION.md in this folder).

Reuses the validated loaders of the earlier studies (session VWAP, bar RVOL, ATR, entry window, 15:15 square-off).
The short side runs the long logic on negated prices (see vwap_keltner/engine_vwap.py), so returns are (X-E)/|E|.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ema_pullback")); sys.path.insert(0, str(HERE.parent / "vwap_keltner"))
from engine_intraday import load5          # noqa: E402
from engine_vwap import load_vwap, mirror  # noqa: E402

DATA = HERE.parent / "ema_pullback"         # panel/ (not committed) and stock_keys.json
OOS_START = pd.Timestamp("2025-01-01")
EXITS = {"X1": (True, False, 0.0), "X2": (False, True, 0.0), "X3": (False, True, 2.0)}   # line, stop, target R
FILTERS = ["E1_inplay", "E2_market", "E3_relstr", "E4_morning", "E5_vwapslope"]


def load_nifty() -> pd.Series:
    n = load5(str(DATA / "panel" / "NIFTY_5m.parquet"))
    op = n.groupby("date").open.transform("first")
    return pd.Series((n.close / op - 1).values, index=n.ts.values)


def load_rvol(sym: str, nifty: pd.Series) -> pd.DataFrame:
    d = load_vwap(str(DATA / "panel" / f"{sym}_5m.parquet"))
    d["cumvol"] = d.volume.groupby(d.date).cumsum()
    pv = d.pivot_table(index="date", columns="hhmm", values="cumvol", aggfunc="first")
    base = pv.rolling(20, min_periods=15).median().shift(1).stack()
    cb = base.reindex(pd.MultiIndex.from_arrays([d.date, d.hhmm])).values
    d["cum_rvol"] = d.cumvol.values / np.where(cb > 0, cb, np.nan)
    d["sret"] = d.close / d.groupby("date").open.transform("first") - 1
    d["nret"] = nifty.reindex(d.ts.values).values
    return d


def _lag(x, k, sess, fill=False):
    y = np.r_[np.full(k, fill), x[:-k]]
    same = np.r_[np.full(k, -1), sess[:-k]] == sess
    return y, same


def signals_rvol(d: pd.DataFrame, direction: int = 1) -> dict[str, np.ndarray]:
    m = mirror(d, direction)
    l, c, vw = m["l"], m["c"], m["vwap"]
    sess, warm, atr = d.sess.values, d.warm.values, d.atr.values
    above = c > vw
    prev3 = np.ones(len(c), dtype=bool)
    for k in (1, 2, 3):
        y, same = _lag(above, k, sess)
        prev3 &= y.astype(bool) & same
    state = prev3 & above & warm                                   # conditions 1 and 3
    retest = l <= vw + 0.25 * atr                                  # condition 2
    rv = d.rvol.values
    out = dict(m, xline=vw, stop=l.copy(), state=state)
    out["R0"] = state & retest
    out["R1"] = out["R0"] & (rv > 1.5)
    out["R1low"] = out["R0"] & (rv < 1)
    vw6, same6 = _lag(vw, 6, sess, fill=np.nan)
    out["E1_inplay"] = d.cum_rvol.values > 1.5
    out["E2_market"] = direction * d.nret.values > 0
    out["E3_relstr"] = direction * (d.sret.values - d.nret.values) > 0
    out["E4_morning"] = d.hhmm.values <= 1125
    out["E5_vwapslope"] = same6 & (vw > vw6)
    return out


@njit(cache=True)
def _run_r(o, h, l, c, xline, sig, stopa, elig, entry_ok, eod, rnd, p, use_line, use_stop, tgt_r, cost):
    n = len(c)
    trades = np.empty((n, 7))       # a, b, entry, exit, net, why (1 stop, 2 target, 3 VWAP line, 4 15:15), gross
    nt = 0
    pos = False; pending = False
    a = 0; E = 0.0; stop = -1e18; tgt = 1e18
    for i in range(n):
        if pos:
            X = np.nan; why = 0
            if eod[i]:
                X = o[i]; why = 4
            elif pending:
                X = o[i]; why = 3
            else:
                if use_stop:
                    if o[i] <= stop:
                        X = o[i]; why = 1
                    elif l[i] <= stop:
                        X = stop; why = 1
                if np.isnan(X) and tgt_r > 0:
                    if i > a and o[i] >= tgt:
                        X = o[i]; why = 2
                    elif h[i] >= tgt:
                        X = tgt; why = 2
            if not np.isnan(X):
                g = (X - E) / abs(E)
                trades[nt, 0] = a; trades[nt, 1] = i; trades[nt, 2] = E; trades[nt, 3] = X
                trades[nt, 4] = g - cost; trades[nt, 5] = why; trades[nt, 6] = g
                nt += 1
                pos = False; pending = False
            else:
                if use_line and c[i] < xline[i]:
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
                stop = stopa[i] if use_stop else -1e18
                tgt = E + tgt_r * (E - stop) if (use_stop and tgt_r > 0) else 1e18
    return trades[:nt]


def arrays(d, sg, sig, ex, elig=None):
    use_line, use_stop, tgt_r = EXITS[ex]
    if elig is None:
        elig = sg["state"]
    return (sg["o"], sg["h"], sg["l"], sg["c"], sg["xline"], sig, sg["stop"], elig, d.entry_ok.values, d.eod.values), \
           (use_line, use_stop, tgt_r)


def run_r(d, sg, sig, ex, cost):
    A, (ul, us, tr) = arrays(d, sg, sig, ex)
    t = _run_r(*A, np.zeros(len(d)), -1.0, ul, us, tr, cost)
    t = pd.DataFrame(t, columns=["a", "b", "entry", "exit", "ret", "why", "gross"])
    t[["a", "b", "why"]] = t[["a", "b", "why"]].astype(int)
    t["entry_date"] = d.date.values[t.a.values]
    t["entry_hhmm"] = d.hhmm.values[t.a.values]
    t["bars"] = t.b - t.a + 1
    return t
