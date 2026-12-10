"""Engine for the EMA 9/20 + LinReg candles + ADX scalping study (PREREGISTRATION.md sections 3-6). Nifty 50 index,
3-minute candles, intraday. Long side described; the short side is the mirror (side = -1)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH / "rsi_adx"))
sys.path.insert(0, str(RESEARCH / "vwap_ema_breakout"))
import engine_ra as RA  # noqa: E402  (Wilder ADX, checked in research/rsi_adx; read-only)
import engine_veb as VB  # noqa: E402  (stop-or-condition exit, checked in research/vwap_ema_breakout; read-only)

VP = RA.VP
month_boot, diff_boot, year_of = VP.month_boot, VP.diff_boot, VP.year_of
WIN_START, WIN_END, WIN_END_X = RA.WIN_START, RA.WIN_END, RA.WIN_END_X
DATA = RESEARCH / "data_cache" / "linreg" / "NIFTY_3m.parquet"
SIG_FIRST, SIG_LAST, NULL_FIRST, NULL_LAST, LAST_BAR = 930, 1445, 933, 1448, 1512
LR_N, SWING_N, ARMS = 11, 5, ("A0", "A1", "A2", "A2b")


# ---- data and indicators ------------------------------------------------------------------------------------------------
def linreg(y, n=LR_N):
    """TradingView linreg(y, n, 0): the least-squares line through the last n values, evaluated at the latest one."""
    y = np.asarray(y, float)
    out = np.full(len(y), np.nan)
    if len(y) < n:
        return out
    k = np.arange(n)
    xm = (n - 1) / 2
    w = 1 / n + (k - xm) * xm / ((k - xm) ** 2).sum()
    out[n - 1:] = np.lib.stride_tricks.sliding_window_view(y, n) @ w
    return out


def add_indicators(d):
    d = d.copy()
    c = d.close
    d["ema9"] = c.ewm(span=9, adjust=False).mean()
    d["ema20"] = c.ewm(span=20, adjust=False).mean()
    for col in ("open", "high", "low", "close"):
        d[f"lr_{col}"] = linreg(d[col].to_numpy())
    d["lr_valid"] = d.lr_open.notna() & d.lr_close.notna()
    d["green"] = d.lr_valid & (d.lr_close > d.lr_open)
    d["adx"] = RA.adx(d.high, d.low, d.close)
    return d


def load(end=None):
    d = pd.read_parquet(DATA)[["ts", "open", "high", "low", "close"]]
    if end is not None:
        d = d[d.ts <= pd.Timestamp(end)]
    d = d.copy()
    d["day"] = d.ts.dt.normalize()
    d["hm"] = d.ts.dt.hour * 100 + d.ts.dt.minute
    mins = (d.ts - d.day).dt.total_seconds() / 60 - 555
    d = d[(mins >= 0) & (mins % 3 == 0) & (d.hm <= 1527)]
    d = d[d.groupby("day").ts.transform("size") >= 100]  # drops the short Muhurat sessions
    d = d[d.hm <= LAST_BAR].reset_index(drop=True)
    return add_indicators(d)


def day_last(d):
    return pd.Series(np.arange(len(d))).groupby(d.day.to_numpy()).transform("max").to_numpy()


# ---- signals ------------------------------------------------------------------------------------------------------------
def signals(d, side, arm):
    e9, e20, adx = (d[c].to_numpy(float) for c in ("ema9", "ema20", "adx"))
    g, v = d.green.to_numpy(), d.lr_valid.to_numpy()
    n = len(d)
    t = np.arange(1, n - 1)
    with np.errstate(invalid="ignore"):
        if arm == "A0":
            ok = (e9[t] > e20[t]) & (e9[t - 1] <= e20[t - 1]) if side == 1 else (e9[t] < e20[t]) & (e9[t - 1] >= e20[t - 1])
        else:
            trend = (e9[t] > e20[t]) if side == 1 else (e9[t] < e20[t])
            turn = v[t] & v[t - 1] & ((g[t] & ~g[t - 1]) if side == 1 else (~g[t] & g[t - 1]))
            ok = trend & turn
            if arm in ("A2", "A2b"):
                ok &= adx[t] > (20 if arm == "A2" else 25)
    ts, hm, day = d.ts.to_numpy(), d.hm.to_numpy(), d.day.to_numpy()
    ok &= (hm[t] >= SIG_FIRST) & (hm[t] <= SIG_LAST) & (ts[t] >= np.datetime64(WIN_START)) & (ts[t] < WIN_END_X)
    ok &= day[t + 1] == day[t]
    return t[ok]


# ---- trades -------------------------------------------------------------------------------------------------------------
def trades(d, side, arm, mode, cost, dl=None):
    O, H, L, C = (d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    dl = day_last(d) if dl is None else dl
    t = signals(d, side, arm)
    if not len(t):
        return pd.DataFrame(), 0
    j0 = t + 1
    entry = O[j0]
    lows = np.lib.stride_tricks.sliding_window_view(np.r_[np.full(SWING_N - 1, np.nan), L], SWING_N)
    highs = np.lib.stride_tricks.sliding_window_view(np.r_[np.full(SWING_N - 1, np.nan), H], SWING_N)
    stop = lows[t].min(axis=1) if side == 1 else highs[t].max(axis=1)
    ok = side * (entry - stop) > 0
    skipped = int((~ok).sum())
    t, j0, entry, stop = t[ok], j0[ok], entry[ok], stop[ok]
    if not len(t):
        return pd.DataFrame(), skipped
    last = dl[j0]
    target = entry + side * 2 * np.abs(entry - stop)
    if mode == "X1":
        K = int((last - j0).max()) + 1
        (wo, wh, wl, wc), m = VP.windows((O, H, L, C), j0, last, K)
        px, jj, why = VP.exit_batch(wo, wh, wl, wc, m, entry, stop, target, np.full(len(t), side),
                                    np.array(["open"] * len(t)))
        xi = j0 + jj
    else:
        cond = ~d.green.to_numpy() & d.lr_valid.to_numpy() if side == 1 else d.green.to_numpy()
        px, xi, why, _ = VB.cond_exit_batch(d, j0, last, stop, side, cond)
    keep, busy = np.zeros(len(t), bool), -1
    for k in range(len(t)):  # one position at a time per side
        if t[k] >= busy:
            keep[k] = True
            busy = xi[k]
    gross = side * (px - entry) / entry
    ts = d.ts.to_numpy()
    out = pd.DataFrame(dict(side=side, arm=arm, mode=mode, signal_ts=ts[t], entry_ts=ts[j0], entry=entry, stop=stop,
                            target=target, exit_ts=ts[xi], exit=px, reason=why, gross=gross, net=gross - cost,
                            risk_pct=np.abs(entry - stop) / entry, reward_pct=np.abs(target - entry) / entry,
                            bars=xi - j0, entry_i=j0, exit_i=xi))[keep]
    out["month"] = pd.to_datetime(out.entry_ts).dt.to_period("M").astype(str)
    out["year"] = year_of(out.entry_ts)
    return out.reset_index(drop=True), skipped


# ---- random-entry null ----------------------------------------------------------------------------------------------------
def null_means(d, tr, cost, runs=1000, seed=20261210, dl=None):
    """Random entries (candles starting 09:33-14:48) with each trade's side, stop and target distances in % and the
    15:15 time exit."""
    rng = np.random.default_rng(seed)
    dl = day_last(d) if dl is None else dl
    ts, hm = d.ts.to_numpy(), d.hm.to_numpy()
    cand = np.flatnonzero((ts >= np.datetime64(WIN_START)) & (ts < WIN_END_X) & (hm >= NULL_FIRST) & (hm <= NULL_LAST))
    arrs = tuple(d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    sd, rk, rw = tr.side.to_numpy(), tr.risk_pct.to_numpy(), tr.reward_pct.to_numpy()
    K = int((dl[cand] - cand).max()) + 1
    out = np.empty(runs)
    for r in range(runs):
        idx = cand[rng.integers(0, len(cand), size=len(tr))]
        (wo, wh, wl, wc), m = VP.windows(arrs, idx, dl[idx], K)
        o = wo[:, 0]
        px, _, _ = VP.exit_batch(wo, wh, wl, wc, m, o, o * (1 - sd * rk), o * (1 + sd * rw), sd,
                                 np.array(["open"] * len(tr)))
        out[r] = (sd * (px - o) / o - cost).mean()
    return out
