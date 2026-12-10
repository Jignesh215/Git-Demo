"""Engine for the MACD + Bollinger + VWAP study (PREREGISTRATION.md sections 3-7). 5-minute bars, intraday.
Long side described; the short side is the mirror (side = -1)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH / "vp_fvg"))
import engine_vpfvg as VP  # noqa: E402  (stock 5-minute loader, month_boot, diff_boot, year_of; read-only)

DM = RESEARCH / "data_cache" / "macd_bb"
WIN_START, WIN_END = pd.Timestamp("2024-12-10"), pd.Timestamp("2026-12-09")
WIN_END_X = np.datetime64(WIN_END + pd.Timedelta(days=1))
SIG_FIRST, SIG_LAST, NULL_FIRST, NULL_LAST, LAST_BAR = 930, 1430, 935, 1435, 1510
NO_DATA = {("NIFTY", "2024-12-26"), ("BANKNIFTY", "2025-03-27")}
month_boot, diff_boot, year_of = VP.month_boot, VP.diff_boot, VP.year_of


# ---- indicators ---------------------------------------------------------------------------------------------------------
def add_indicators(d):
    c = d.close
    d["mid"] = c.rolling(20, min_periods=20).mean()
    d["mid_ema"] = c.ewm(span=20, adjust=False).mean()
    d["macd"] = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    d["sig"] = d.macd.ewm(span=9, adjust=False).mean()
    tp = (d.high + d.low + d.close) / 3
    g = d.day.to_numpy()
    cv = d.volume.groupby(g).cumsum()
    cpv = (tp * d.volume).groupby(g).cumsum()
    d["vwap"] = np.where(cv > 0, cpv / cv.where(cv > 0), np.nan)
    return d


def _prep(d, end):
    d["ts"] = pd.to_datetime(d.ts).dt.tz_localize(None)
    if end is not None:
        d = d[d.ts <= pd.Timestamp(end)]
    d = d.copy()
    d["day"] = d.ts.dt.normalize()
    d["hm"] = d.ts.dt.hour * 100 + d.ts.dt.minute
    # Correction (10 Dec 2026): for the April 2025 futures, Upstox's expired-instruments API also returns a second
    # 5-minute series shifted by one minute (09:16, 09:21, ...) and a bar stamped 03:30. Only the 09:15-aligned bars
    # match 1-minute data aggregated to 5 minutes, so keep just those.
    d = d[(d.ts.dt.minute % 5 == 0) & (d.hm >= 915)]
    d = d[d.groupby("day").ts.transform("size") >= 60]
    return d[d.hm <= LAST_BAR].reset_index(drop=True)


def stock_frame(sym, end=None):
    d = VP.load5(sym, end)[["ts", "open", "high", "low", "close", "volume"]]
    d = _prep(d.assign(ts=d.ts), None)
    return add_indicators(d)


def futures_plan(name):
    exps = sorted(f.stem.split("_", 1)[1] for f in DM.glob(f"{name}_*.parquet"))
    exps = [e for e in exps if (name, e) not in NO_DATA]
    days = pd.read_parquet(RESEARCH / "data_cache" / "ema_system" / "NIFTY.parquet").date
    days = days[(days >= WIN_START) & (days <= WIN_END)]
    return {d: min(e for e in exps if e > d.strftime("%Y-%m-%d")) for d in days}


def futures_frame(name, end=None):
    """Front-month bars per session; indicators computed on each contract's own bars (with its warm-up days)."""
    plan = futures_plan(name)
    parts = []
    for e in sorted(set(plan.values())):
        x = pd.read_parquet(DM / f"{name}_{e}.parquet")[["ts", "open", "high", "low", "close", "volume"]]
        x = add_indicators(_prep(x, end))
        use = [d for d, ee in plan.items() if ee == e]
        parts.append(x[x.day.isin(use)].assign(contract=e))
    return pd.concat(parts).sort_values("ts").reset_index(drop=True)


# ---- signals and exits ---------------------------------------------------------------------------------------------------
def conditions(d, side, mid_col="mid"):
    C, O = d.close.to_numpy(), d.open.to_numpy()
    m, s, vw, mid = d.macd.to_numpy(), d.sig.to_numpy(), d.vwap.to_numpy(), d[mid_col].to_numpy()
    mp, sp = np.r_[np.nan, m[:-1]], np.r_[np.nan, s[:-1]]
    with np.errstate(invalid="ignore"):
        if side == 1:
            c1 = (m > s) & (mp <= sp) & ((m > 0) | (m > mp))
            c2 = (C > O) & (C > mid)
            c3 = C > vw
        else:
            c1 = (m < s) & (mp >= sp) & ((m < 0) | (m < mp))
            c2 = (C < O) & (C < mid)
            c3 = C < vw
    return c1, c2, c3


def signals(d, side, arm):
    c1, c2, c3 = conditions(d, side, "mid_ema" if arm == "A3e" else "mid")
    ok = {"A0": c1, "A1": c1 & c3, "A2": c1 & c2, "A3": c1 & c2 & c3, "A3e": c1 & c2 & c3}[arm]
    ts, hm = d.ts.to_numpy(), d.hm.to_numpy()
    ok = ok & (hm >= SIG_FIRST) & (hm <= SIG_LAST) & (ts >= np.datetime64(WIN_START)) & (ts < WIN_END_X)
    return np.flatnonzero(ok)


def day_last(d):
    return pd.Series(np.arange(len(d))).groupby(d.day.to_numpy()).transform("max").to_numpy()


def next_exit(d, side, mode, mid_col="mid"):
    """For each bar i: the first bar k >= i in the same session whose close triggers the exit (-1 if none)."""
    C = d.close.to_numpy()
    m, s, vw, mid = d.macd.to_numpy(), d.sig.to_numpy(), d.vwap.to_numpy(), d[mid_col].to_numpy()
    mp, sp = np.r_[np.nan, m[:-1]], np.r_[np.nan, s[:-1]]
    with np.errstate(invalid="ignore"):
        if side == 1:
            cond = (C < vw) | ((m < s) & (mp >= sp))
            if mode == "X1":
                cond |= C < mid
        else:
            cond = (C > vw) | ((m > s) & (mp <= sp))
            if mode == "X1":
                cond |= C > mid
    day = d.day.to_numpy()
    nxt = np.full(len(C), -1)
    last = -1
    for i in range(len(C) - 1, -1, -1):
        if i == len(C) - 1 or day[i + 1] != day[i]:
            last = -1
        if cond[i]:
            last = i
        nxt[i] = last
    return nxt


def exit_fill(d, j0, nxt, dl):
    """Exit price, fill index and reason for entries at the open of bars j0."""
    O, C = d.open.to_numpy(), d.close.to_numpy()
    k = nxt[j0]
    last = dl[j0]
    sig = (k >= 0) & (k < last)
    xi = np.where(sig, k + 1, last)
    px = np.where(sig, O[np.minimum(k + 1, len(O) - 1)], C[last])
    why = np.where(sig, "signal", "time")
    return px, xi, why


def trades(d, side, arm, mode, cost, sym="", cache=None):
    cache = {} if cache is None else cache
    mid_col = "mid_ema" if arm == "A3e" else "mid"
    key = (side, mode, mid_col)
    if key not in cache:
        cache[key] = next_exit(d, side, mode, mid_col)
    if "dl" not in cache:
        cache["dl"] = day_last(d)
    nxt, dl = cache[key], cache["dl"]
    t = signals(d, side, arm)
    day, hm = d.day.to_numpy(), d.hm.to_numpy()
    t = t[(t + 1 < len(d))]
    t = t[(day[t + 1] == day[t]) & (hm[t + 1] <= NULL_LAST)]
    if not len(t):
        return pd.DataFrame()
    j0 = t + 1
    px, xi, why = exit_fill(d, j0, nxt, dl)
    keep, busy_until = np.zeros(len(t), bool), -1
    for k in range(len(t)):  # one position at a time
        if t[k] >= busy_until:
            keep[k] = True
            busy_until = xi[k]
    entry = d.open.to_numpy()[j0]
    gross = side * (px - entry) / entry
    ts = d.ts.to_numpy()
    out = pd.DataFrame(dict(sym=sym, side=side, arm=arm, mode=mode, signal_ts=ts[t], entry_ts=ts[j0], entry=entry,
                            exit_ts=ts[xi], exit=px, reason=why, gross=gross, net=gross - cost, bars=xi - j0,
                            entry_i=j0, exit_i=xi))[keep]
    out["month"] = pd.to_datetime(out.entry_ts).dt.to_period("M").astype(str)
    out["year"] = year_of(out.entry_ts)
    return out.reset_index(drop=True)


# ---- null ------------------------------------------------------------------------------------------------------------------
def null_means(frames, caches, tr, side, mode, cost, runs=1000, seed=20261210):
    """Random entries (09:35-14:35) where the previous bar closed beyond both VWAP and the middle band on the trade's
    side; same exit rule."""
    rng = np.random.default_rng(seed)
    pre = {}
    for sym, d in frames.items():
        C, vw, mid = d.close.to_numpy(), d.vwap.to_numpy(), d.mid.to_numpy()
        ts, hm, day = d.ts.to_numpy(), d.hm.to_numpy(), d.day.to_numpy()
        with np.errstate(invalid="ignore"):
            st = (C > vw) & (C > mid) if side == 1 else (C < vw) & (C < mid)
        prev_ok = np.r_[False, st[:-1] & (day[1:] == day[:-1])]
        cand = np.flatnonzero(prev_ok & (hm >= NULL_FIRST) & (hm <= NULL_LAST) & (ts >= np.datetime64(WIN_START)) &
                              (ts < WIN_END_X))
        c = caches[sym]
        key = (side, mode, "mid")
        if key not in c:
            c[key] = next_exit(d, side, mode, "mid")
        if "dl" not in c:
            c["dl"] = day_last(d)
        pre[sym] = (cand, c[key], c["dl"], d)
    counts = tr.groupby("sym").size()
    out = np.empty(runs)
    for r in range(runs):
        tot = 0.0
        for sym, n in counts.items():
            cand, nxt, dl, d = pre[sym]
            j0 = cand[rng.integers(0, len(cand), size=n)]
            px, _, _ = exit_fill(d, j0, nxt, dl)
            o = d.open.to_numpy()[j0]
            tot += (side * (px - o) / o - cost).sum()
        out[r] = tot / counts.sum()
    return out
