"""VWAP breakout + estimated CVD: 5-minute intraday engine (spec: PREREGISTRATION.md in this folder).

True CVD needs aggressor-signed trades, which the candle history does not contain. Delta is estimated from candles:
  P1 bulk volume classification: delta = V * (2*Phi(r / sigma) - 1)
  P2 close location:             delta = V * (2C - H - L) / (H - L)
Both are known at the bar's close. The simulator is the validated one from ../vwap_rvol (_run_r).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "vwap_rvol"))
import engine_rvol                                    # noqa: E402  (sets paths to ema_pullback, vwap_keltner)
from engine_rvol import _run_r, DATA, OOS_START       # noqa: E402
from engine_vwap import load_vwap, mirror             # noqa: E402

EXITS = {"X1": (True, False, 0.0), "X2": (False, True, 0.0), "X4": (False, False, 0.0)}   # line, stop, target


def load_cvd(sym: str) -> pd.DataFrame:
    d = load_vwap(str(DATA / "panel" / f"{sym}_5m.parquet"))
    first = d.date.ne(d.date.shift(1)).values
    r = np.log(d.close / d.close.shift(1)).to_numpy(copy=True)
    r[first] = np.log(d.close.values[first] / d.open.values[first])           # no overnight gap
    d["r"] = r
    # sigma of 5-minute returns over the previous 20 sessions (current session excluded)
    g = d.groupby("date").r.agg(s1="sum", s2=lambda x: (x ** 2).sum(), n="size")
    roll = g.rolling(20, min_periods=15).sum().shift(1)
    sig = np.sqrt(roll.s2 / roll.n - (roll.s1 / roll.n) ** 2)
    d["sigma"] = sig.reindex(d.date).values
    d["d_bvc"] = d.volume * (2 * norm.cdf(d.r / d.sigma) - 1)
    rng = (d.high - d.low).values
    d["d_clv"] = np.where(rng > 0, d.volume * (2 * d.close - d.high - d.low) / np.where(rng > 0, rng, 1), 0.0)
    d["cvd_bvc"] = d.d_bvc.groupby(d.date).cumsum()
    d["cvd_clv"] = d.d_clv.groupby(d.date).cumsum()
    return d


def _lag(x, k, sess):
    y = np.r_[np.full(k, np.nan), x[:-k].astype(float)]
    same = np.r_[np.full(k, -1), sess[:-k]] == sess
    return y, same


@njit(cache=True)
def _x1_exit_ret(o, c, xline, eod, idx):
    """Gross return of entering at o[t+1] after signal bar t and exiting under X1 (close below line -> next open; 15:15)."""
    out = np.full(len(idx), np.nan)
    n = len(c)
    for k in range(len(idx)):
        a = idx[k] + 1
        E = o[a]
        pend = False
        for i in range(a, n):
            if eod[i] or pend:
                out[k] = (o[i] - E) / abs(E)
                break
            if c[i] < xline[i]:
                pend = True
    return out


def signals_cvd(d: pd.DataFrame, direction: int = 1) -> dict[str, np.ndarray]:
    m = mirror(d, direction)
    c, vw = m["c"], m["vwap"]
    sess, warm = d.sess.values, d.warm.values
    above = c > vw
    prev_above, same1 = _lag(above, 1, sess)
    breakout = above & same1 & (prev_above == 0) & warm
    out = dict(m, xline=vw, stop=m["l"].copy(), state=above & warm, breakout=breakout)
    for p in ("bvc", "clv"):
        cv = direction * d[f"cvd_{p}"].values
        cv3, same3 = _lag(cv, 3, sess)
        out[f"dcvd_{p}"] = np.where(same3, cv - cv3, np.nan)
    v = d.volume.values.astype(float)
    vol3 = v + np.r_[np.nan, v[:-1]] + np.r_[np.nan, np.nan, v[:-2]]
    c3, same3 = _lag(c, 3, sess)
    out["ret3"] = np.where(same3, (c - c3) / np.abs(c3), np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        for p in ("bvc", "clv"):
            out[f"imb_{p}"] = out[f"dcvd_{p}"] / vol3
    out["C0"] = breakout
    out["C1"] = breakout & (out["dcvd_bvc"] > 0)
    out["C1clv"] = breakout & (out["dcvd_clv"] > 0)
    out["C1opp"] = breakout & (out["dcvd_bvc"] < 0)
    return out


def run_c(d, sg, sig, ex, cost, elig=None, rnd=None, p=-1.0):
    ul, us, tr = EXITS[ex]
    n = len(d)
    A = (sg["o"], sg["h"], sg["l"], sg["c"], sg["xline"], sig, sg["stop"], sg["state"] if elig is None else elig,
         d.entry_ok.values, d.eod.values)
    t = _run_r(*A, np.zeros(n) if rnd is None else rnd, p, ul, us, tr, cost)
    t = pd.DataFrame(t, columns=["a", "b", "entry", "exit", "ret", "why", "gross"])
    t[["a", "b", "why"]] = t[["a", "b", "why"]].astype(int)
    t["entry_date"] = d.date.values[t.a.values]
    t["entry_hhmm"] = d.hhmm.values[t.a.values]
    t["bars"] = t.b - t.a + 1
    return t, A, (ul, us, tr)


def breakout_events(d, sg, direction):
    """Every tradable breakout bar with features and forward gross returns (for the information test)."""
    idx = np.where(sg["breakout"] & d.entry_ok.values)[0]
    o, c = sg["o"], sg["c"]
    eod_idx = pd.Series(np.where(d.eod.values, np.arange(len(d)), np.nan)).bfill().values.astype(np.int64)
    E = o[idx + 1]
    to_close = (o[eod_idx[idx + 1]] - E) / np.abs(E)
    to_x1 = _x1_exit_ret(o, c, sg["xline"], d.eod.values, idx)
    return pd.DataFrame({"date": d.date.values[idx], "hhmm": d.hhmm.values[idx], "side": direction,
                         "ret3": sg["ret3"][idx], "imb_bvc": sg["imb_bvc"][idx], "imb_clv": sg["imb_clv"][idx],
                         "fwd_close": to_close, "fwd_x1": to_x1})
