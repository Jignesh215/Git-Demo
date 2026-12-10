"""Engine for the RSI & ADX study (PREREGISTRATION.md sections 3-6).

Signal at the close of candle t, entry at the open of t + 1, stop at candle t's high (short) or low (long).
Reuses the checked candle loaders of research/crt_tbs and the vectorised fixed-bracket exit of research/vp_fvg."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH / "crt_tbs"))
import engine_crt as CR  # noqa: E402

VP, EM = CR.VP, CR.EM
WIN_START, WIN_END, WIN_END_X = CR.WIN_START, CR.WIN_END, CR.WIN_END_X
T2_LAST_SIGNAL, T2_FIRST_NULL, T2_LAST_NULL = 1315, 1015, 1415
T1_HOLD = 20
month_boot, diff_boot, year_of = VP.month_boot, VP.diff_boot, VP.year_of


# ---- indicators ---------------------------------------------------------------------------------------------------------
def wilder(x, n=14):
    return pd.Series(x).ewm(alpha=1 / n, adjust=False).mean().to_numpy()


def rsi(close, n=14):
    c = pd.Series(close)
    d = c.diff()
    up, dn = wilder(d.clip(lower=0).fillna(0).to_numpy(), n), wilder((-d).clip(lower=0).fillna(0).to_numpy(), n)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = 100 - 100 / (1 + up / dn)
    r = np.where(dn == 0, 100.0, r)
    r[0] = np.nan
    return r


def adx(high, low, close, n=14):
    H, L, C = (np.asarray(x, float) for x in (high, low, close))
    Hp, Lp, Cp = np.r_[np.nan, H[:-1]], np.r_[np.nan, L[:-1]], np.r_[np.nan, C[:-1]]
    tr = np.nanmax(np.vstack([H - L, np.abs(H - Cp), np.abs(L - Cp)]), axis=0)
    upm, dnm = H - Hp, Lp - L
    pdm = np.where((upm > dnm) & (upm > 0), upm, 0.0)
    ndm = np.where((dnm > upm) & (dnm > 0), dnm, 0.0)
    pdm[0] = ndm[0] = 0.0
    atr, ps, ns = wilder(tr, n), wilder(pdm, n), wilder(ndm, n)
    with np.errstate(divide="ignore", invalid="ignore"):
        pdi, ndi = 100 * ps / atr, 100 * ns / atr
        dx = np.where(pdi + ndi > 0, 100 * np.abs(pdi - ndi) / (pdi + ndi), 0.0)
    return wilder(dx, n)


def add_indicators(d):
    d = d.copy()
    d["rsi"] = rsi(d.close.to_numpy())
    d["adx"] = adx(d.high, d.low, d.close)
    d.loc[d.index[:60], ["rsi", "adx"]] = np.nan  # warm-up
    return d


def frame(tf, sym, cal=None, uni=None, end=None):
    d = CR.daily_frame(sym, cal, uni, end) if tf == "T1" else CR.hourly_frame(sym, end)
    if d is None:
        return None
    attrs = dict(d.attrs)
    d = add_indicators(d)
    d.attrs.update(attrs)
    return d


# ---- signals --------------------------------------------------------------------------------------------------------------
def signals(d, tf, side, arm):
    R, A = d.rsi.to_numpy(), d.adx.to_numpy()
    n = len(d)
    t = np.arange(10, n - 1)
    with np.errstate(invalid="ignore"):
        cross = (A[t] < 25) & (A[t - 1] >= 25)
        if arm == "R0":
            ok = cross
        else:
            ok = cross & ((R[t] < 70) if side == -1 else (R[t] > 30))
            if arm == "R2":  # RSI past 70 (short) or 30 (long) on at least one of the previous 10 candles
                prev = pd.Series(R).shift(1).rolling(10, min_periods=1)
                ok &= (prev.max().to_numpy()[t] > 70) if side == -1 else (prev.min().to_numpy()[t] < 30)
    ts = d.ts.to_numpy()
    ok &= (ts[t] >= np.datetime64(WIN_START)) & (ts[t] < WIN_END_X)
    if tf == "T1":
        ok &= (t >= d.attrs["i0"]) & (t < d.attrs["iend"])
    else:
        day, hm, valid = d.day.to_numpy(), d.hm.to_numpy(), d.valid.to_numpy()
        ok &= (day[t + 1] == day[t]) & valid[t] & valid[t + 1] & (hm[t] <= T2_LAST_SIGNAL)
    return t[ok]


def last_index(d, tf, j0):
    if tf == "T1":
        return np.minimum(j0 + T1_HOLD - 1, d.attrs["iend"])
    return pd.Series(np.arange(len(d))).groupby(d.day.to_numpy()).transform("max").to_numpy()[j0]


def rsi_exit_batch(d, j0, last, stop, side):
    """Exit X2: stop (gap-aware, intrabar) or the next open after the first close with RSI past 30 (short) / 70
    (long); otherwise the close of `last`."""
    O, H, L, C, R = (d[c].to_numpy(float) for c in ("open", "high", "low", "close", "rsi"))
    K = int((last - j0).max()) + 1 if len(j0) else 1
    k = np.arange(K)[None, :]
    pos = np.minimum(j0[:, None] + k, len(O) - 1)
    valid = k <= (last - j0)[:, None]
    st = stop[:, None]
    gap = (k > 0) & ((O[pos] >= st) if side == -1 else (O[pos] <= st))
    hit = (H[pos] >= st) if side == -1 else (L[pos] <= st)
    ev_stop = valid & (gap | hit)
    with np.errstate(invalid="ignore"):
        ev_rsi = valid & ((R[pos] < 30) if side == -1 else (R[pos] > 70))
    big = 10 ** 9
    ks = np.where(ev_stop.any(1), ev_stop.argmax(1), big)
    kr = np.where(ev_rsi.any(1), ev_rsi.argmax(1), big)
    r = np.arange(len(j0))
    lastoff = last - j0
    stop_first = ks <= kr
    px = np.where(stop_first & (ks < big),
                  np.where(gap[r, np.minimum(ks, K - 1)], O[pos[r, np.minimum(ks, K - 1)]], stop),
                  np.where(kr < lastoff, O[np.minimum(j0 + kr + 1, len(O) - 1)], C[last]))
    why = np.where(stop_first & (ks < big), "stop", np.where(kr < lastoff, "rsi", "time"))
    xi = np.where(stop_first & (ks < big), j0 + ks, np.where(kr < lastoff, j0 + kr + 1, last))
    return px, xi, why


def trades(d, tf, side, arm, mode, cost, sym=""):
    O, H, L, C = (d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    t = signals(d, tf, side, arm)
    if not len(t):
        return pd.DataFrame(), 0
    j0 = t + 1
    entry = O[j0]
    stop = H[t] if side == -1 else L[t]
    ok = side * (entry - stop) > 0
    skipped = int((~ok).sum())
    t, j0, entry, stop = t[ok], j0[ok], entry[ok], stop[ok]
    if not len(t):
        return pd.DataFrame(), skipped
    last = last_index(d, tf, j0)
    target = entry + side * 2 * np.abs(entry - stop)
    if mode == "X1":
        K = int((last - j0).max()) + 1
        (wo, wh, wl, wc), m = VP.windows((O, H, L, C), j0, last, K)
        px, jj, why = VP.exit_batch(wo, wh, wl, wc, m, entry, stop, target, np.full(len(t), side),
                                    np.array(["open"] * len(t)))
        xi = j0 + jj
    else:
        px, xi, why = rsi_exit_batch(d, j0, last, stop, side)
    keep, busy = np.zeros(len(t), bool), -1
    for k in range(len(t)):
        if t[k] >= busy:
            keep[k] = True
            busy = xi[k]
    gross = side * (px - entry) / entry
    ts = d.ts.to_numpy()
    out = pd.DataFrame(dict(sym=sym, tf=tf, side=side, arm=arm, mode=mode, signal_ts=ts[t], entry_ts=ts[j0],
                            entry=entry, stop=stop, target=target, exit_ts=ts[xi], exit=px, reason=why, gross=gross,
                            net=gross - cost, risk_pct=np.abs(entry - stop) / entry,
                            reward_pct=np.abs(target - entry) / entry, bars=xi - j0, entry_i=j0, exit_i=xi))[keep]
    out["month"] = pd.to_datetime(out.entry_ts).dt.to_period("M").astype(str)
    out["year"] = year_of(out.entry_ts)
    return out.reset_index(drop=True), skipped


# ---- null --------------------------------------------------------------------------------------------------------------------
def null_means(frames, tr, tf, cost, runs=1000, seed=20261210):
    """Random entries with each X1 trade's stop and target distances and the same time limit."""
    rng = np.random.default_rng(seed)
    pre = {}
    for sym, d in frames.items():
        ts = d.ts.to_numpy()
        if tf == "T1":
            cand = np.arange(d.attrs["i0"] + 1, d.attrs["iend"] + 1)
        else:
            hm, valid = d.hm.to_numpy(), d.valid.to_numpy()
            cand = np.flatnonzero((ts >= np.datetime64(WIN_START)) & (ts < WIN_END_X) & valid &
                                  (hm >= T2_FIRST_NULL) & (hm <= T2_LAST_NULL))
        arrs = tuple(d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
        pre[sym] = (cand, arrs, last_index(d, tf, np.arange(len(d))))
    groups = [(s, g.side.to_numpy(), g.risk_pct.to_numpy(), g.reward_pct.to_numpy()) for s, g in tr.groupby("sym")]
    out = np.empty(runs)
    for r in range(runs):
        tot = 0.0
        for sym, sd, rk, rw in groups:
            cand, arrs, lastv = pre[sym]
            idx = cand[rng.integers(0, len(cand), size=len(sd))]
            tot += (bracket_from_open(arrs, idx, lastv[idx], tf, sd, rk, rw) - cost).sum()
        out[r] = tot / len(tr)
    return out


def bracket_from_open(arrs, idx, last, tf, sd, rk, rw):
    """Gross return of entering at the open of candle idx with the stop rk and the target rw away (in % of the open),
    held to candle `last` at most."""
    (wo, wh, wl, wc), m = VP.windows(arrs, idx, last, T1_HOLD if tf == "T1" else 6)
    o = wo[:, 0]
    px, _, _ = VP.exit_batch(wo, wh, wl, wc, m, o, o * (1 - sd * rk), o * (1 + sd * rw), sd, np.array(["open"] * len(sd)))
    return sd * (px - o) / o
