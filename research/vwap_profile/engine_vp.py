"""Volume Profile + VWAP rejection: 5-minute intraday engine (spec: PREREGISTRATION.md in this folder).

Reuses the validated pieces of the earlier VWAP studies: the 5-minute loader with session VWAP, ATR, entry window and
15:15 square-off flags (vwap_keltner/engine_vwap.load_vwap), the price mirror for shorts (engine_vwap.mirror) and the trade
simulator with a VWAP-line exit, an intrabar stop and the random-entry mode (vwap_rvol/engine_rvol._run_r).

Volume profile
- Fixed log-price grid: bin(p) = floor(ln p / ln(1 + w)), w = 0.10 % by default, so profiles of different days add up.
- Each bar's volume is spread evenly in log price over [low, high] (all of it in one bin if high == low). This is an
  approximation of volume-at-price: the data has candles only, no trades.
- S: developing profile of the current session from 09:15 to bar t-1 (the signal bar is excluded).
  P: the previous session's complete profile.  C: the previous 5 complete sessions added together.
- For each bar the engine records, per profile, the volume of VWAP[t]'s bin divided by the POC's volume (r*) and the
  distance in bins from VWAP[t]'s bin to the POC (d*). The HVN-only flags (B1) are computed on S.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "vwap_rvol"))
from engine_rvol import DATA, OOS_START, load_nifty, _lag, _run_r   # noqa: E402  (also puts ema_pullback, vwap_keltner on the path)
from engine_vwap import load_vwap, mirror                            # noqa: E402

W_BIN = 0.001          # 0.10 % log-price bins
THR = 0.7              # high-volume bin: volume >= 0.7 x POC volume
TOUCH_ATR = 0.25       # touch tolerance, as in vwap_rvol
T_START = 1015         # signal bar at or after 10:15 (profile holds the first hour)
EXITS = {"X1": (True, False, 0.0), "X2": (False, True, 0.0)}   # (VWAP line, stop at signal-bar low, target R)
NO_POC = 10 ** 6


@njit(cache=True)
def _add_bar(prof, lo, hi, v, lnw, kmin):
    """Spread volume v evenly in log price over [lo, hi]; return (max bin volume touched, its index)."""
    x0 = np.log(lo) / lnw
    x1 = np.log(hi) / lnw
    k0 = int(np.floor(x0))
    k1 = int(np.floor(x1))
    best = -1.0
    bk = -1
    if x1 - x0 <= 1e-12 or k0 == k1:
        j = k0 - kmin
        prof[j] += v
        return prof[j], j
    span = x1 - x0
    for k in range(k0, k1 + 1):
        a = max(x0, float(k))
        b = min(x1, float(k + 1))
        if b > a:
            j = k - kmin
            prof[j] += v * (b - a) / span
            if prof[j] > best:
                best = prof[j]
                bk = j
    return best, bk


@njit(cache=True)
def _scan_max(prof):
    m = 0.0
    p = -1
    for j in range(len(prof)):
        if prof[j] > m:
            m = prof[j]
            p = j
    return m, p


@njit(cache=True)
def _profile(lo, hi, cl, vol, vw, atr, sess, lnw, thr, touch, kmin, K, n_sess):
    n = len(cl)
    rS = np.full(n, np.nan); rP = np.full(n, np.nan); rC = np.full(n, np.nan)
    dS = np.full(n, 10 ** 6, dtype=np.int64); dP = np.full(n, 10 ** 6, dtype=np.int64)
    dC = np.full(n, 10 ** 6, dtype=np.int64)
    hvnL = np.zeros(n, dtype=np.bool_); hvnS = np.zeros(n, dtype=np.bool_)
    tot = np.zeros(n_sess)
    cur = np.zeros(K); prev = np.zeros(K); comp = np.zeros(K)
    ring = np.zeros((5, K))
    n_done = 0
    maxS = 0.0; pocS = -1; maxP = 0.0; pocP = -1; maxC = 0.0; pocC = -1
    for i in range(n):
        if i > 0 and sess[i] != sess[i - 1]:
            s_prev = sess[i - 1]
            tot[s_prev] = cur.sum()
            prev[:] = cur
            ring[n_done % 5, :] = cur
            n_done += 1
            maxP, pocP = _scan_max(prev)
            if n_done >= 5:
                comp[:] = 0.0
                for r in range(5):
                    comp += ring[r]
                maxC, pocC = _scan_max(comp)
            cur[:] = 0.0
            maxS = 0.0; pocS = -1
        # ---- query: profiles known before bar i's own volume
        kv = int(np.floor(np.log(vw[i]) / lnw)) - kmin
        if maxS > 0:
            rS[i] = cur[kv] / maxS; dS[i] = kv - pocS
            lim = touch * atr[i]
            kl = int(np.floor(np.log(lo[i]) / lnw)) - kmin
            kh = int(np.floor(np.log(hi[i]) / lnw)) - kmin
            kc = int(np.floor(np.log(cl[i]) / lnw)) - kmin
            if lo[i] > vw[i] + lim:                       # long: traded into a node above VWAP, closed above it
                for k in range(kl, kc):
                    if cur[k] >= thr * maxS and np.exp((k + kmin) * lnw) > vw[i] + lim:
                        hvnL[i] = True
                        break
            if hi[i] < vw[i] - lim:                       # short: traded up into a node below VWAP, closed below it
                for k in range(kc + 1, kh + 1):
                    if cur[k] >= thr * maxS and np.exp((k + 1 + kmin) * lnw) < vw[i] - lim:
                        hvnS[i] = True
                        break
        if maxP > 0:
            rP[i] = prev[kv] / maxP; dP[i] = kv - pocP
        if maxC > 0:
            rC[i] = comp[kv] / maxC; dC[i] = kv - pocC
        # ---- add bar i to the developing profile
        if vol[i] > 0:
            b, bk = _add_bar(cur, lo[i], hi[i], vol[i], lnw, kmin)
            if b > maxS:
                maxS = b; pocS = bk
    tot[sess[n - 1]] = cur.sum()
    return rS, dS, rP, dP, rC, dC, hvnL, hvnS, tot


def grid_bounds(lo: np.ndarray, hi: np.ndarray, w: float) -> tuple[int, int, float]:
    lnw = np.log1p(w)
    kmin = int(np.floor(np.log(lo.min()) / lnw)) - 2
    kmax = int(np.floor(np.log(hi.max()) / lnw)) + 2
    return kmin, kmax - kmin + 1, lnw


def features(d: pd.DataFrame, w: float = W_BIN, thr: float = THR) -> dict[str, np.ndarray]:
    lo, hi = d.low.values.astype(float), d.high.values.astype(float)
    kmin, K, lnw = grid_bounds(lo, hi, w)
    out = _profile(lo, hi, d.close.values.astype(float), d.volume.values.astype(float), d.vwap.values.astype(float),
                   d.atr.values.astype(float), d.sess.values.astype(np.int64), lnw, thr, TOUCH_ATR, kmin, K,
                   int(d.sess.max()) + 1)
    keys = ["rS", "dS", "rP", "dP", "rC", "dC", "hvnL", "hvnS", "tot"]
    return dict(zip(keys, out))


def load_vp(sym: str, nifty: pd.Series | None = None, data_dir: Path | None = None, tf: str = "5m") -> pd.DataFrame:
    d = load_vwap(str((data_dir or DATA) / "panel" / f"{sym}_{tf}.parquet"), tf)
    if nifty is not None:
        d["nret"] = nifty.reindex(d.ts.values).values
        d["sret"] = d.close / d.groupby("date").open.transform("first") - 1
    F = features(d)
    for k in ["rS", "dS", "rP", "dP", "rC", "dC", "hvnL", "hvnS"]:
        d[k] = F[k]
    d.attrs["tot"] = F["tot"]
    return d


def hvn_mask(d: pd.DataFrame, prof: str = "S", rule: str = "H70", thr: float = THR, F: dict | None = None):
    src = F if F is not None else d
    if rule == "H70":
        return np.asarray(src[f"r{prof}"] >= thr)                 # NaN -> False
    return np.abs(np.asarray(src[f"d{prof}"])) <= 1


def signals_vp(d: pd.DataFrame, direction: int = 1, prof: str = "S", rule: str = "H70", thr: float = THR,
               F: dict | None = None, slope_bars: int = 6) -> dict[str, np.ndarray]:
    m = mirror(d, direction)
    l, h, c, vw = m["l"], m["h"], m["c"], m["vwap"]
    sess, atr = d.sess.values, d.atr.values
    t_ok = (d.hhmm.values >= T_START) & d.warm.values
    above = c > vw
    prev3 = np.ones(len(c), dtype=bool)
    for k in (1, 2, 3):
        y, same = _lag(above, k, sess)
        prev3 &= y.astype(bool) & same
    vw6, same6 = _lag(vw, slope_bars, sess, fill=np.nan)          # 6 five-minute bars = 30 minutes
    trend = t_ok & prev3 & same6 & (vw > vw6)                     # conditions 1-2
    touch = l <= vw + TOUCH_ATR * atr                             # 3
    hold = c > vw                                                 # 4
    rej = (h > l) & (c >= l + 0.5 * (h - l))                      # 5
    hvn = hvn_mask(d, prof, rule, thr, F)                         # 6
    src = F if F is not None else d
    b1 = np.asarray(src["hvnL"] if direction == 1 else src["hvnS"]).astype(bool)
    out = dict(m, xline=vw, stop=l.copy(), state=trend & hold, hvn=hvn)
    out["A0"] = trend & hold & touch
    out["A1"] = out["A0"] & rej
    out["A2"] = out["A1"] & hvn
    out["A2c"] = out["A1"] & ~hvn
    out["B1"] = trend & rej & b1
    return out


def arrays(d, sg, sig, ex, elig=None):
    use_line, use_stop, tgt_r = EXITS[ex]
    if elig is None:
        elig = sg["state"]
    return (sg["o"], sg["h"], sg["l"], sg["c"], sg["xline"], sig, sg["stop"], elig, d.entry_ok.values, d.eod.values), \
           (use_line, use_stop, tgt_r)


def run_vp(d, sg, sig, ex, cost):
    A, (ul, us, tr) = arrays(d, sg, sig, ex)
    t = _run_r(*A, np.zeros(len(d)), -1.0, ul, us, tr, cost)
    t = pd.DataFrame(t, columns=["a", "b", "entry", "exit", "ret", "why", "gross"])
    t[["a", "b", "why"]] = t[["a", "b", "why"]].astype(int)
    t["entry_date"] = d.date.values[t.a.values]
    t["entry_hhmm"] = d.hhmm.values[t.a.values]
    t["bars"] = t.b - t.a + 1
    return t


@njit(cache=True)
def _events(o, c, xline, eod, idx):
    """Gross outcome of each event bar t (entry at o[t+1]): (i) to the X1 exit, (ii) to the 15:15 open. No blocking."""
    n = len(c)
    out = np.full((len(idx), 3), np.nan)        # (i), (ii), exit bar of (i)
    for q in range(len(idx)):
        a = idx[q] + 1
        if a >= n:
            continue
        E = o[a]
        pending = False
        X = np.nan
        xb = -1
        for i in range(a, n):
            if eod[i] or pending:
                X = o[i]; xb = i
                break
            if c[i] < xline[i]:
                pending = True
            if i == n - 1:
                X = c[i]; xb = i
        Y = np.nan
        for i in range(a, n):
            if eod[i]:
                Y = o[i]
                break
            if i == n - 1:
                Y = c[i]
        out[q, 0] = (X - E) / abs(E)
        out[q, 1] = (Y - E) / abs(E)
        out[q, 2] = xb
    return out


def events(d, sg, key="A1"):
    """Event table for every bar of `key` whose fill bar is inside the entry window."""
    idx = np.flatnonzero(sg[key] & d.entry_ok.values)
    ev = _events(sg["o"], sg["c"], sg["xline"], d.eod.values, idx.astype(np.int64))
    e = pd.DataFrame({"t": idx, "out_i": ev[:, 0], "out_ii": ev[:, 1], "xb": ev[:, 2].astype(np.int64),
                      "hvn": sg["hvn"][idx], "ratio": np.asarray(d.rS.values)[idx],
                      "entry_date": d.date.values[np.minimum(idx + 1, len(d) - 1)]})
    return e
