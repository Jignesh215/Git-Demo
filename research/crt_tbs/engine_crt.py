"""Engine for the CRT + TBS study (PREREGISTRATION.md sections 4-7).

Candle 1 = range, candle 2 = sweep (signal at its close), candle 3 = entry at its open. Long side described; the short
side is the mirror (side = -1). Reuses the checked loaders and the vectorised fixed-bracket exit of research/ema_system
and research/vp_fvg (read-only).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH / "vp_fvg"))
sys.path.insert(0, str(RESEARCH / "ema_system"))
import engine_ema as EM  # noqa: E402
import engine_vpfvg as VP  # noqa: E402

WIN_START, WIN_END = pd.Timestamp("2024-12-10"), pd.Timestamp("2026-12-09")
WIN_END_X = np.datetime64(WIN_END + pd.Timedelta(days=1))
INDEX_5M = {"NIFTY": RESEARCH / "data_cache" / "oi_cpr" / "NIFTY_5m.parquet",
            "BANKNIFTY": RESEARCH / "data_cache" / "crt" / "BANKNIFTY_5m.parquet"}
T2_FIRST_ENTRY, T2_LAST_ENTRY = 1015, 1415
T1_HOLD_X2 = 5
month_boot, diff_boot, year_of = VP.month_boot, VP.diff_boot, VP.year_of


# ---- data ---------------------------------------------------------------------------------------------------------------
def daily_frame(sym, cal, uni, end=None):
    ins = EM.instrument(sym, cal, None if sym in INDEX_5M else uni, end=end)
    if ins is None:
        return None
    d = pd.DataFrame(dict(ts=ins["dates"], open=ins["O"], high=ins["H"], low=ins["L"], close=ins["C"]))
    d["day"], d["hm"], d["valid"] = d.ts, 0, True
    d.attrs.update(i0=ins["i0"], iend=ins["iend"])
    return d


def load_5m(sym, end=None):
    if sym in INDEX_5M:
        d = pd.read_parquet(INDEX_5M[sym])
        d["ts"] = d.ts.dt.tz_localize(None)
        if end is not None:
            d = d[d.ts <= pd.Timestamp(end)]
        d["day"] = d.ts.dt.normalize()
        d["hm"] = d.ts.dt.hour * 100 + d.ts.dt.minute
        d = d[d.groupby("day").ts.transform("size") >= 60]
        return d[d.hm <= 1535].reset_index(drop=True)
    return VP.load5(sym, end)


def hourly_frame(sym, end=None):
    """Hourly candles 09:15-15:15 from 5-minute bars; a candle is valid only with all twelve 5-minute bars."""
    x = load_5m(sym, end)
    x = x[(x.hm >= 915) & (x.hm <= 1510)].copy()
    mins = (x.ts - x.day - pd.Timedelta(hours=9, minutes=15)).dt.total_seconds() // 60
    x["k"] = (mins // 60).astype(int)
    g = x.groupby(["day", "k"])
    d = pd.DataFrame(dict(open=g.open.first(), high=g.high.max(), low=g.low.min(), close=g.close.last(),
                          n=g.ts.size())).reset_index()
    d["ts"] = d.day + pd.Timedelta(hours=9, minutes=15) + pd.to_timedelta(d.k * 60, unit="m")
    d["hm"] = d.ts.dt.hour * 100 + d.ts.dt.minute
    d["valid"] = d.n == 12
    return d.drop(columns=["k"]).sort_values("ts").reset_index(drop=True)


# ---- signals --------------------------------------------------------------------------------------------------------------
def signals(d, tf, side, arm):
    """Indices t of candle 2 (signal at its close; entry at the open of t + 1)."""
    O, H, L, C = (d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    n = len(d)
    t = np.arange(1, n - 1)
    p = t - 1
    inside_close = (C[t] > L[p]) & (C[t] < H[p])
    if side == 1:
        ok = (L[t] < L[p]) & inside_close & (H[t] <= H[p])
    else:
        ok = (H[t] > H[p]) & inside_close & (L[t] >= L[p])
    if arm == "TBS":
        ok &= (O[t] >= L[p]) & (O[t] <= H[p])
    ts = d.ts.to_numpy()
    ok &= (ts[t] >= np.datetime64(WIN_START)) & (ts[t] < WIN_END_X)
    if tf == "T1":
        ok &= (t >= d.attrs["i0"]) & (t < d.attrs["iend"])
    else:
        day, hm, valid = d.day.to_numpy(), d.hm.to_numpy(), d.valid.to_numpy()
        ok &= (day[p] == day[t]) & (day[t + 1] == day[t]) & valid[p] & valid[t] & valid[t + 1]
        ok &= (hm[t + 1] >= T2_FIRST_ENTRY) & (hm[t + 1] <= T2_LAST_ENTRY)
    return t[ok]


def last_index(d, tf, mode, j0):
    """Last candle a position entered at j0 may be held to (inclusive)."""
    if mode == "X1":
        return j0
    if tf == "T1":
        return np.minimum(j0 + T1_HOLD_X2 - 1, d.attrs["iend"])
    last_of_day = pd.Series(np.arange(len(d))).groupby(d.day.to_numpy()).transform("max").to_numpy()
    return last_of_day[j0]


def trades(d, tf, side, arm, mode, cost, sym=""):
    O, H, L, C = (d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    t = signals(d, tf, side, arm)
    if not len(t):
        return pd.DataFrame(), 0
    j0 = t + 1
    entry = O[j0]
    stop = L[t] if side == 1 else H[t]
    target = H[t - 1] if side == 1 else L[t - 1]
    ok = (side * (entry - stop) > 0) & (side * (target - entry) > 0)
    skipped = int((~ok).sum())
    t, j0, entry, stop, target = t[ok], j0[ok], entry[ok], stop[ok], target[ok]
    if not len(t):
        return pd.DataFrame(), skipped
    ends = last_index(d, tf, mode, j0)
    K = 1 if mode == "X1" else (T1_HOLD_X2 if tf == "T1" else 6)
    (wo, wh, wl, wc), m = VP.windows((O, H, L, C), j0, ends, K)
    px, jj, why = VP.exit_batch(wo, wh, wl, wc, m, entry, stop, target, np.full(len(t), side),
                                np.array(["open"] * len(t)))
    xi = j0 + jj
    keep, last_exit = np.zeros(len(t), bool), -1
    for k in range(len(t)):  # one position at a time: a signal at or after the previous exit candle
        if t[k] >= last_exit:
            keep[k] = True
            last_exit = xi[k]
    gross = side * (px - entry) / entry
    ts = d.ts.to_numpy()
    out = pd.DataFrame(dict(sym=sym, tf=tf, side=side, arm=arm, mode=mode, signal_ts=ts[t], entry_ts=ts[j0],
                            entry=entry, stop=stop, target=target, exit_ts=ts[xi], exit=px, reason=why, gross=gross,
                            net=gross - cost, risk_pct=np.abs(entry - stop) / entry,
                            reward_pct=np.abs(target - entry) / entry, entry_i=j0, exit_i=xi))[keep]
    out["month"] = pd.to_datetime(out.entry_ts).dt.to_period("M").astype(str)
    out["year"] = year_of(out.entry_ts)
    return out.reset_index(drop=True), skipped


# ---- null -------------------------------------------------------------------------------------------------------------------
def null_means(frames, tr, tf, mode, cost, runs=1000, seed=20261210):
    """Random entries at a candle's open with the trade's stop and target distances and the same time exit."""
    rng = np.random.default_rng(seed)
    K = 1 if mode == "X1" else (T1_HOLD_X2 if tf == "T1" else 6)
    pre = {}
    for sym, d in frames.items():
        ts = d.ts.to_numpy()
        if tf == "T1":
            cand = np.arange(d.attrs["i0"] + 1, d.attrs["iend"] + 1)
        else:
            hm, valid = d.hm.to_numpy(), d.valid.to_numpy()
            cand = np.flatnonzero((ts >= np.datetime64(WIN_START)) & (ts < WIN_END_X) & valid &
                                  (hm >= T2_FIRST_ENTRY) & (hm <= T2_LAST_ENTRY))
        arrs = tuple(d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
        pre[sym] = (cand, arrs, d)
    groups = [(sym, g.side.to_numpy(), g.risk_pct.to_numpy(), g.reward_pct.to_numpy()) for sym, g in tr.groupby("sym")]
    ends_cache = {}
    out = np.empty(runs)
    for r in range(runs):
        tot = 0.0
        for sym, sd, rk, rw in groups:
            cand, arrs, d = pre[sym]
            idx = cand[rng.integers(0, len(cand), size=len(sd))]
            if mode == "X1":
                ends = idx
            else:
                if sym not in ends_cache:
                    ends_cache[sym] = last_index(d, tf, mode, np.arange(len(d)))
                ends = ends_cache[sym][idx]
            (wo, wh, wl, wc), m = VP.windows(arrs, idx, ends, K)
            o = wo[:, 0]
            px, _, _ = VP.exit_batch(wo, wh, wl, wc, m, o, o * (1 - sd * rk), o * (1 + sd * rw), sd,
                                     np.array(["open"] * len(sd)))
            tot += (sd * (px - o) / o - cost).sum()
        out[r] = tot / len(tr)
    return out
