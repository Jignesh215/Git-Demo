"""Engine for the Volume Profile + Fair Value Gap study (PREREGISTRATION.md sections 3-7).

T1 intraday: 15-minute bars built from 5-minute bars (09:15-15:00 starts), flat at 15:15.
T2 swing: official daily candles, held up to 20 sessions.
The volume profile is always built from 5-minute bars (24 rows over the window's range, 70 % value area).
Long side described; the short side is the mirror (side = -1).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
D5 = RESEARCH / "data_cache" / "vp_fvg"
DD = RESEARCH / "data_cache" / "ema_system"
KEYS = json.load(open(RESEARCH / "ema_pullback" / "stock_keys.json"))
WIN_START, WIN_END = pd.Timestamp("2024-12-10"), pd.Timestamp("2026-12-09")
WIN_END_X = np.datetime64(WIN_END + pd.Timedelta(days=1))  # exclusive upper bound for bar timestamps
ROWS, VA_SHARE, HVN_SHARE = 24, 0.70, 0.70
T1_WINDOW_BARS, T2_WINDOW_SESSIONS = 375, 60
T1_LAST_SETUP, T1_FIRST_FILL, T1_LAST_FILL, T1_EXIT_BAR = 1415, 1000, 1445, 1500
T2_ORDER_DAYS, T2_HOLD_DAYS = 10, 20


def fname(sym):
    return sym.replace("&", "_")


# ---- data ------------------------------------------------------------------------------------------------------------
def load5(sym, end=None):
    d = pd.read_parquet(D5 / f"{fname(sym)}_5m.parquet")
    d["ts"] = d.ts.dt.tz_localize(None)
    if end is not None:
        d = d[d.ts <= pd.Timestamp(end)]
    d["day"] = d.ts.dt.normalize()
    d["hm"] = d.ts.dt.hour * 100 + d.ts.dt.minute
    d = d[d.hm <= 1535]
    d = d[d.groupby("day").ts.transform("size") >= 60].reset_index(drop=True)
    return d


def bars15(d5):
    """15-minute bars starting 09:15..15:00, with the index of their last 5-minute bar (for the profile window)."""
    x = d5[d5.hm <= 1510].copy()
    x["start"] = x.ts.dt.floor("15min")
    x["i5"] = x.index
    g = x.groupby("start")
    b = pd.DataFrame(dict(open=g.open.first(), high=g.high.max(), low=g.low.min(), close=g.close.last(),
                          volume=g.volume.sum(), end5=g.i5.max())).reset_index()
    b["day"] = b.start.dt.normalize()
    b["hm"] = b.start.dt.hour * 100 + b.start.dt.minute
    return b.rename(columns={"start": "ts"})


def bars_daily(sym, d5, end=None):
    """Official daily candles on the days present in the 5-minute data, with the last 5-minute index of each day."""
    d = pd.read_parquet(DD / f"{fname(sym)}.parquet")
    if end is not None:
        d = d[d.date <= pd.Timestamp(end).normalize()]
    idx = pd.Series(d5.index.to_numpy(), index=d5.day.to_numpy())
    last5, first5 = idx.groupby(level=0).max(), idx.groupby(level=0).min()
    d = d[d.date.isin(last5.index)].reset_index(drop=True)
    d["end5"] = d.date.map(last5).astype(int)
    d["start5"] = d.date.map(first5).astype(int)
    d["day"] = d.date
    d["ts"] = d.date
    d["hm"] = 0
    return d


# ---- volume profile --------------------------------------------------------------------------------------------------
def profile(lo, hi, vol, rows=ROWS):
    """Row edges and row volumes: each bar's volume spread evenly over [low, high] (one row if low == high)."""
    pmin, pmax = float(lo.min()), float(hi.max())
    if not pmax > pmin:
        return None, None
    edges = np.linspace(pmin, pmax, rows + 1)
    rng = hi - lo
    ov = np.clip(np.minimum(hi[:, None], edges[None, 1:]) - np.maximum(lo[:, None], edges[None, :-1]), 0, None)
    pos = rng > 0
    frac = np.zeros_like(ov)
    frac[pos] = ov[pos] / rng[pos, None]
    if (~pos).any():
        k = np.clip(np.searchsorted(edges, lo[~pos], side="right") - 1, 0, rows - 1)
        frac[np.flatnonzero(~pos), k] = 1.0
    return edges, (frac * vol[:, None]).sum(0)


def value_area(rv, share=VA_SHARE):
    """POC row and the value-area row range, grown one row at a time toward the side with more volume."""
    poc = int(np.argmax(rv))
    lo = hi = poc
    acc, total = rv[poc], rv.sum()
    while acc < share * total and (lo > 0 or hi < len(rv) - 1):
        up = rv[hi + 1] if hi < len(rv) - 1 else -1.0
        dn = rv[lo - 1] if lo > 0 else -1.0
        if up >= dn:
            hi += 1
            acc += rv[hi]
        else:
            lo -= 1
            acc += rv[lo]
    return poc, lo, hi


def levels(edges, rv):
    poc, lo, hi = value_area(rv)
    hvn = np.flatnonzero(rv >= HVN_SHARE * rv[poc])
    return dict(val=edges[lo], vah=edges[hi + 1], poc=poc, hvn_bottoms=edges[hvn], hvn_tops=edges[hvn + 1],
                pmin=edges[0], pmax=edges[-1])


def next_level(lv, p, side):
    if side == 1:
        c = [x for x in lv["hvn_bottoms"] if x > p] + ([lv["pmax"]] if lv["pmax"] > p else [])
        return min(c) if c else None
    c = [x for x in lv["hvn_tops"] if x < p] + ([lv["pmin"]] if lv["pmin"] < p else [])
    return max(c) if c else None


# ---- setups ----------------------------------------------------------------------------------------------------------
def setups(b, d5, tf, side, arm, prof_cache=None):
    """Valid setups keyed by the candle-3 bar index: (entry, stop, target)."""
    O, H, L, C = (b[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    day, hm, ts = b.day.to_numpy(), b.hm.to_numpy(), b.ts.to_numpy()
    lo5, hi5, v5 = (d5[c].to_numpy(float) for c in ("low", "high", "volume"))
    out = {}
    prof_cache = {} if prof_cache is None else prof_cache
    for t in range(2, len(b)):
        if ts[t] < np.datetime64(WIN_START) or ts[t] >= WIN_END_X:
            continue
        if tf == "T1" and not (day[t - 2] == day[t] and hm[t] <= T1_LAST_SETUP):
            continue
        if side == 1:
            fvg = L[t] > H[t - 2] and C[t - 1] > O[t - 1]
            entry, stop = L[t], L[t - 2]
        else:
            fvg = H[t] < L[t - 2] and C[t - 1] < O[t - 1]
            entry, stop = H[t], H[t - 2]
        if not fvg:
            continue
        risk = abs(entry - stop)
        if risk <= 0:
            continue
        if arm == "A0":
            out[t] = (entry, stop, entry + side * 2 * risk)
            continue
        k = t - 2
        if k not in prof_cache:
            e5 = int(b.end5.iat[k])
            if tf == "T1":
                s5 = e5 - T1_WINDOW_BARS + 1
            else:
                s5 = int(b.start5.iat[max(0, k - T2_WINDOW_SESSIONS + 1)])
            if s5 < 0:
                prof_cache[k] = None
            else:
                edges, rv = profile(lo5[s5:e5 + 1], hi5[s5:e5 + 1], v5[s5:e5 + 1])
                prof_cache[k] = None if edges is None else levels(edges, rv)
        lv = prof_cache[k]
        if lv is None:
            continue
        if not (lv["val"] <= C[k] <= lv["vah"]):
            continue
        if not ((C[t] > lv["vah"]) if side == 1 else (C[t] < lv["val"])):
            continue
        if arm == "A1b":
            out[t] = (entry, stop, entry + side * 2 * risk)
            continue
        tgt = next_level(lv, entry, side)
        if tgt is None:
            tgt = entry + side * 2 * risk
        elif abs(tgt - entry) < risk:
            continue
        out[t] = (entry, stop, tgt)
    return out


# ---- exits -----------------------------------------------------------------------------------------------------------
def exit_batch(Ow, Hw, Lw, Cw, n_valid, entry, stop, target, side, mode):
    """First exit for N trades over forward windows (N x K) starting at the entry bar.
    mode 'limit': filled inside bar 0, where only the stop can trigger; 'open': filled at bar 0's open.
    Returns exit price and the window offset of the exit."""
    N, K = Ow.shape
    s = np.asarray(side, float)[:, None]
    st = np.asarray(stop, float)[:, None]
    tg = np.asarray(target, float)[:, None]
    # work in "long" space: multiply prices by side so that a long's rules apply to both sides
    O, H, L = Ow * s, np.where(s > 0, Hw, -Lw), np.where(s > 0, Lw, -Hw)
    st_, tg_ = st * s, tg * s
    j = np.arange(K)[None, :]
    valid = j < np.asarray(n_valid)[:, None]
    first = j == 0
    gap_stop = ~first & (O <= st_)
    gap_tgt = ~first & (O >= tg_)
    hit_stop = L <= st_
    hit_tgt = (H >= tg_) & ~(first & (np.asarray(mode)[:, None] == "limit"))
    ev = valid & (gap_stop | gap_tgt | hit_stop | hit_tgt)
    any_ev = ev.any(1)
    jj = np.where(any_ev, ev.argmax(1), np.asarray(n_valid) - 1)
    r = np.arange(N)
    gs, gt, hs, ht = gap_stop[r, jj], gap_tgt[r, jj], hit_stop[r, jj], hit_tgt[r, jj]
    px = np.where(gs | gt, Ow[r, jj], np.where(hs, stop, np.where(ht, target, Cw[r, jj])))
    reason = np.where(~any_ev, "time", np.where(gs | (hs & ~gt), "stop", "target"))
    return px, jj, reason


def window_ends(b, tf):
    """For every bar, the index of the last bar a position filled there may be held to (inclusive)."""
    n = len(b)
    if tf == "T1":
        last_of_day = pd.Series(np.arange(n)).groupby(b.day.to_numpy()).transform("max").to_numpy()
        return last_of_day  # bars only run to the 15:00 bar, so this is the 15:15 time exit
    return np.minimum(np.arange(n) + T2_HOLD_DAYS, n - 1)


def windows(arrs, idx, ends, K):
    """Forward windows (N x K) of O, H, L, C from each start index to its end; NaN beyond the end."""
    n = len(arrs[0])
    k = np.arange(K)[None, :]
    pos = np.minimum(idx[:, None] + k, n - 1)
    m = ends - idx + 1
    ok = k < m[:, None]
    return [np.where(ok, a[pos], np.nan) for a in arrs], m


# ---- event simulation ------------------------------------------------------------------------------------------------
def simulate(b, sets, tf, side, cost, sym=""):
    O, H, L, C = (b[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    day, hm, ts = b.day.to_numpy(), b.hm.to_numpy(), b.ts.to_numpy()
    n = len(b)
    K = 24 if tf == "T1" else T2_HOLD_DAYS + 1
    ends = window_ends(b, tf)
    trades, counts = [], dict(setups=0, filled=0, cancel_target=0, expired=0, replaced=0, gap_through_stop=0)
    pend, pos_exit = None, -1
    i = max(0, int(np.searchsorted(ts, np.datetime64(WIN_START))) - 2)
    while i < n:
        if ts[i] >= WIN_END_X:
            break
        if pend is not None and i > pend["t"]:
            entry, stop, tgt = pend["px"]
            ok = (day[i] == day[pend["t"]] and hm[i] <= T1_LAST_FILL) if tf == "T1" else (i - pend["t"] <= T2_ORDER_DAYS)
            if not ok:
                counts["expired"] += 1
                pend = None
            elif (H[i] >= tgt) if side == 1 else (L[i] <= tgt):
                counts["cancel_target"] += 1
                pend = None
            elif (L[i] <= entry) if side == 1 else (H[i] >= entry):
                gap = (O[i] < entry) if side == 1 else (O[i] > entry)
                fill = O[i] if gap else entry
                if (fill <= stop) if side == 1 else (fill >= stop):
                    counts["gap_through_stop"] += 1
                    pend = None
                else:
                    (wo, wh, wl, wc), m = windows((O, H, L, C), np.array([i]), ends[[i]], K)
                    px, jj, why = exit_batch(wo, wh, wl, wc, m, [fill], [stop], [tgt], [side], np.array(["limit"]))
                    xi = i + int(jj[0])
                    gross = side * (px[0] - fill) / fill
                    trades.append(dict(sym=sym, tf=tf, side=side, setup_ts=ts[pend["t"]], fill_ts=ts[i], fill=fill,
                                       stop=stop, target=tgt, exit_ts=ts[xi], exit=px[0], reason=why[0],
                                       gross=gross, net=gross - cost, R=side * (px[0] - fill) / abs(fill - stop),
                                       risk_pct=abs(fill - stop) / fill, reward_pct=abs(tgt - fill) / fill,
                                       fill_i=i, exit_i=xi, gap_fill=bool(gap)))
                    counts["filled"] += 1
                    pend = None
                    pos_exit = xi
        if i in sets and i >= pos_exit:
            if pend is not None:
                counts["replaced"] += 1
            pend = dict(t=i, px=sets[i])
            counts["setups"] += 1
        if pos_exit > i and pend is None:
            i = pos_exit  # skip bars while the position is open (no new setups)
            continue
        i += 1
    if pend is not None:
        counts["expired"] += 1
    return trades, counts


# ---- null --------------------------------------------------------------------------------------------------------------
def null_means(books, trades, tf, cost, runs=1000, seed=20261210):
    """Bracket-matched random entries: same stock, side, stop and target distances, entry at a random bar's open."""
    rng = np.random.default_rng(seed)
    K = 24 if tf == "T1" else T2_HOLD_DAYS + 1
    pre = {}
    for sym, b in books.items():
        ts = b.ts.to_numpy()
        inwin = (ts >= np.datetime64(WIN_START)) & (ts < WIN_END_X)
        if tf == "T1":
            hm = b.hm.to_numpy()
            cand = np.flatnonzero(inwin & (hm >= T1_FIRST_FILL) & (hm <= T1_LAST_FILL))
        else:
            cand = np.flatnonzero(inwin)[:-1]
        arrs = tuple(b[c].to_numpy(float) for c in ("open", "high", "low", "close"))
        pre[sym] = (cand, arrs, window_ends(b, tf))
    t = trades.reset_index(drop=True)
    groups = [(sym, g.side.to_numpy(), g.risk_pct.to_numpy(), g.reward_pct.to_numpy()) for sym, g in t.groupby("sym")]
    out = np.empty(runs)
    for r in range(runs):
        tot = 0.0
        for sym, sd, rk, rw in groups:
            cand, arrs, ends = pre[sym]
            idx = cand[rng.integers(0, len(cand), size=len(sd))]
            (wo, wh, wl, wc), m = windows(arrs, idx, ends[idx], K)
            o = wo[:, 0]
            px, _, _ = exit_batch(wo, wh, wl, wc, m, o, o * (1 - sd * rk), o * (1 + sd * rw), sd,
                                  np.array(["open"] * len(sd)))
            tot += (sd * (px - o) / o - cost).sum()
        out[r] = tot / len(t)
    return out


# ---- statistics --------------------------------------------------------------------------------------------------------
def month_boot(net, months, reps=10_000, seed=20261210):
    groups = pd.Series(net).groupby(pd.Series(months))
    sums, cnts = groups.sum().to_numpy(), groups.size().to_numpy()
    if len(sums) < 2:
        return np.nan, np.nan
    idx = np.random.default_rng(seed).integers(0, len(sums), size=(reps, len(sums)))
    m = sums[idx].sum(1) / cnts[idx].sum(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def diff_boot(a, b, reps=10_000, seed=20261210):
    """Month-resampled interval for mean(a.net) - mean(b.net); a and b are trade frames with a 'month' column."""
    months = sorted(set(a.month) | set(b.month))
    sa = a.groupby("month").net.agg(["sum", "size"]).reindex(months, fill_value=0)
    sb = b.groupby("month").net.agg(["sum", "size"]).reindex(months, fill_value=0)
    idx = np.random.default_rng(seed).integers(0, len(months), size=(reps, len(months)))
    da = sa["sum"].to_numpy()[idx].sum(1) / np.maximum(sa["size"].to_numpy()[idx].sum(1), 1)
    db = sb["sum"].to_numpy()[idx].sum(1) / np.maximum(sb["size"].to_numpy()[idx].sum(1), 1)
    d = da - db
    return float(a.net.mean() - b.net.mean()), float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))


def year_of(ts):
    return np.where(pd.to_datetime(ts) <= pd.Timestamp("2025-12-09 23:59"), 1, 2)
