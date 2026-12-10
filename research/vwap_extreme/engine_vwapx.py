"""Engine for the Extreme Distance from VWAP study (PREREGISTRATION.md sections 3-7).

T1 intraday: 5-minute bars of 40 large caps, session VWAP with volume-weighted sigma bands, flat at 15:15.
T2 positional: official daily candles of 210 F&O stocks, rolling 20-session VWAP with sigma bands, up to 20 sessions.
Long side described; the short side is the mirror (side = -1). Reuses the checked loaders and the vectorised
fixed-bracket exit of research/vp_fvg and research/ema_system (read-only).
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
T1_FIRST_SIG, T1_LAST_SIG, T1_LAST_ENTRY, T1_LAST_BAR = 1000, 1440, 1445, 1510
T2_HOLD, T2_WIN, RVOL_MIN, RVOL_DAYS = 20, 20, 1.5, 20


# ---- indicators --------------------------------------------------------------------------------------------------------
def vwap_sigma(tp, v, groups=None, window=None):
    """Session (cumulative within `groups`) or rolling-`window` VWAP and volume-weighted sigma of tp around it."""
    tp, v = np.asarray(tp, float), np.asarray(v, float)
    pv, pv2 = tp * v, tp * tp * v
    if groups is not None:
        g = pd.Series(groups)
        cv, cpv, cpv2 = (pd.Series(x).groupby(g).cumsum().to_numpy() for x in (v, pv, pv2))
    else:
        cv, cpv, cpv2 = (pd.Series(x).rolling(window, min_periods=window).sum().to_numpy() for x in (v, pv, pv2))
    with np.errstate(invalid="ignore", divide="ignore"):
        vw = np.where(cv > 0, cpv / cv, np.nan)
        var = np.where(cv > 0, cpv2 / cv - vw * vw, np.nan)
    return vw, np.sqrt(np.clip(var, 0, None))


def t1_frame(sym, end=None):
    d = VP.load5(sym, end)
    d = d[d.hm <= T1_LAST_BAR].reset_index(drop=True)
    tp = (d.high + d.low + d.close) / 3
    d["vwap"], d["sig"] = vwap_sigma(tp, d.volume, groups=d.day.to_numpy())
    pv = d.pivot_table(index="day", columns="hm", values="volume", aggfunc="sum")
    med = pv.rolling(RVOL_DAYS, min_periods=RVOL_DAYS).median().shift(1)
    m = med.stack().rename("med").reset_index()
    d = d.merge(m, on=["day", "hm"], how="left")
    d["rvol"] = d.volume / d.med
    return d


def t2_frame(sym, cal, uni, end=None):
    ins = EM.instrument(sym, cal, uni, end=end)
    if ins is None:
        return None
    vol = pd.read_parquet(EM.DATA / f"{sym}.parquet").set_index("date").volume
    d = pd.DataFrame(dict(ts=ins["dates"], open=ins["O"], high=ins["H"], low=ins["L"], close=ins["C"]))
    d["volume"] = vol.reindex(ins["dates"]).to_numpy(float)
    tp = (d.high + d.low + d.close) / 3
    d["vwap"], d["sig"] = vwap_sigma(tp, d.volume, window=T2_WIN)
    d["med"] = d.volume.rolling(RVOL_DAYS, min_periods=RVOL_DAYS).median().shift(1)
    d["rvol"] = d.volume / d.med
    d["day"] = d.ts
    d["hm"] = 0
    d.attrs.update(i0=ins["i0"], iend=ins["iend"])
    return d


# ---- signals -----------------------------------------------------------------------------------------------------------
def signals(d, tf, side, arm, band=2.0):
    O, H, L, C = (d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    vw, sg, rv = d.vwap.to_numpy(), d.sig.to_numpy(), d.rvol.to_numpy()
    day, hm, ts = d.day.to_numpy(), d.hm.to_numpy(), d.ts.to_numpy()
    n = len(d)
    t = np.arange(1, n)
    p = t - 1
    with np.errstate(invalid="ignore"):
        if side == 1:
            stretch = (L[p] <= vw[p] - band * sg[p]) | (L[t] <= vw[t] - band * sg[t])
            rev = (C[t] > O[t]) & (C[t] > H[p])
            room = C[t] < vw[t]
        else:
            stretch = (H[p] >= vw[p] + band * sg[p]) | (H[t] >= vw[t] + band * sg[t])
            rev = (C[t] < O[t]) & (C[t] < L[p])
            room = C[t] > vw[t]
        hiv = rv[t] > RVOL_MIN
    ok = stretch & room & np.isfinite(vw[t]) & np.isfinite(vw[p])
    if arm in ("B1", "B2"):
        ok &= rev
    if arm == "B2":
        ok &= hiv
    inwin = (ts[t] >= np.datetime64(WIN_START)) & (ts[t] < WIN_END_X)
    if tf == "T1":
        ok &= inwin & (day[p] == day[t]) & (hm[t] >= T1_FIRST_SIG) & (hm[t] <= T1_LAST_SIG)
    else:
        i0, iend = d.attrs["i0"], d.attrs["iend"]
        ok &= (t >= i0) & (t < iend)
    return t[ok]


def last_bar_index(d, tf):
    """For every bar, the last bar a position entered there may be held to (inclusive)."""
    n = len(d)
    if tf == "T1":
        return pd.Series(np.arange(n)).groupby(d.day.to_numpy()).transform("max").to_numpy()
    iend = d.attrs["iend"]
    return np.minimum(np.arange(n) + T2_HOLD, iend)


# ---- exits ---------------------------------------------------------------------------------------------------------------
def trade_exit(O, H, L, C, vw, j0, end_j, stop, side):
    """Entry at O[j0]; fixed stop; target = VWAP at the previous bar's close (moves bar by bar)."""
    for j in range(j0, end_j + 1):
        tg = vw[j - 1]
        if j > j0:
            if (O[j] <= stop) if side == 1 else (O[j] >= stop):
                return O[j], j, "stop"
            if (O[j] >= tg) if side == 1 else (O[j] <= tg):
                return O[j], j, "target"
        if (L[j] <= stop) if side == 1 else (H[j] >= stop):
            return stop, j, "stop"
        if (H[j] >= tg) if side == 1 else (L[j] <= tg):
            return tg, j, "target"
    return C[end_j], end_j, "time"


def trades(d, tf, side, arm, cost, sym="", band=2.0):
    O, H, L, C = (d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    vw, rv, ts, hm = d.vwap.to_numpy(), d.rvol.to_numpy(), d.ts.to_numpy(), d.hm.to_numpy()
    day = d.day.to_numpy()
    ends = last_bar_index(d, tf)
    out, skipped, last_exit = [], dict(gap_stop=0, at_target=0, no_bar=0), -1
    for t in signals(d, tf, side, arm, band):
        if t < last_exit:
            continue
        j0 = t + 1
        if j0 >= len(d) or ts[j0] >= WIN_END_X or (tf == "T1" and (day[j0] != day[t] or hm[j0] > T1_LAST_ENTRY)) \
                or (tf == "T2" and j0 > d.attrs["iend"]):
            skipped["no_bar"] += 1
            continue
        stop = min(L[t - 1], L[t]) if side == 1 else max(H[t - 1], H[t])
        entry = O[j0]
        if (entry <= stop) if side == 1 else (entry >= stop):
            skipped["gap_stop"] += 1
            continue
        if (entry >= vw[t]) if side == 1 else (entry <= vw[t]):
            skipped["at_target"] += 1
            continue
        px, xj, why = trade_exit(O, H, L, C, vw, j0, int(ends[j0]), stop, side)
        gross = side * (px - entry) / entry
        out.append(dict(sym=sym, tf=tf, side=side, arm=arm, signal_ts=ts[t], entry_ts=ts[j0], entry=entry, stop=stop,
                        vwap0=vw[t], exit_ts=ts[xj], exit=px, reason=why, gross=gross, net=gross - cost,
                        R=side * (px - entry) / abs(entry - stop), risk_pct=abs(entry - stop) / entry,
                        reward_pct=abs(vw[t] - entry) / entry, rvol=rv[t], entry_i=j0, exit_i=xj))
        last_exit = xj
    return out, skipped


# ---- null ----------------------------------------------------------------------------------------------------------------
def null_means(frames, tr, tf, cost, runs=1000, seed=20261210):
    """Random entries with the trade's initial risk and VWAP distance as a fixed bracket (see PREREGISTRATION.md)."""
    rng = np.random.default_rng(seed)
    K = 64 if tf == "T1" else T2_HOLD + 1
    pre = {}
    for sym, d in frames.items():
        ts, n = d.ts.to_numpy(), len(d)
        inwin = (ts >= np.datetime64(WIN_START)) & (ts < WIN_END_X)
        if tf == "T1":
            hm = d.hm.to_numpy()
            cand = np.flatnonzero(inwin & (hm >= T1_FIRST_SIG + 5) & (hm <= T1_LAST_ENTRY))
        else:
            cand = np.arange(d.attrs["i0"] + 1, d.attrs["iend"])
        arrs = tuple(d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
        pre[sym] = (cand, arrs, last_bar_index(d, tf))
    groups = [(sym, g.side.to_numpy(), g.risk_pct.to_numpy(), g.reward_pct.to_numpy()) for sym, g in tr.groupby("sym")]
    out = np.empty(runs)
    for r in range(runs):
        tot = 0.0
        for sym, sd, rk, rw in groups:
            cand, arrs, ends = pre[sym]
            idx = cand[rng.integers(0, len(cand), size=len(sd))]
            (wo, wh, wl, wc), m = VP.windows(arrs, idx, ends[idx], K)
            o = wo[:, 0]
            px, _, _ = VP.exit_batch(wo, wh, wl, wc, m, o, o * (1 - sd * rk), o * (1 + sd * rw), sd,
                                     np.array(["open"] * len(sd)))
            tot += (sd * (px - o) / o - cost).sum()
        out[r] = tot / len(tr)
    return out


month_boot, diff_boot, year_of = VP.month_boot, VP.diff_boot, VP.year_of
