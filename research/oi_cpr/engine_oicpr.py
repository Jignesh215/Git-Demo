"""Engine for the OI + CPR + EMA 20 study (PREREGISTRATION.md sections 3-7). Nifty 50, 5-minute bars, intraday.
Long side described; the short side is the mirror (side = -1)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH / "vp_fvg"))
import engine_vpfvg as VP  # noqa: E402  (month_boot, diff_boot, year_of; read-only)

D = RESEARCH / "data_cache" / "oi_cpr"
DAILY = RESEARCH / "data_cache" / "ema_system" / "NIFTY.parquet"
WIN_START, WIN_END = pd.Timestamp("2024-12-10"), pd.Timestamp("2026-12-09")
SIG_FIRST, SIG_LAST, LAST_BAR = 925, 1425, 1510
STEP, NSTR = 50, 10
NO_DATA = {"2024-12-26"}
K = 72  # 09:30 to 15:10 is 69 five-minute bars
month_boot, diff_boot, year_of = VP.month_boot, VP.diff_boot, VP.year_of


# ---- data ---------------------------------------------------------------------------------------------------------------
def load_spot(end=None):
    d = pd.read_parquet(D / "NIFTY_5m.parquet")
    d["ts"] = d.ts.dt.tz_localize(None)
    if end is not None:
        d = d[d.ts <= pd.Timestamp(end)]
    d["day"] = d.ts.dt.normalize()
    d["hm"] = d.ts.dt.hour * 100 + d.ts.dt.minute
    d = d[d.groupby("day").ts.transform("size") >= 60]
    d = d[d.hm <= LAST_BAR].reset_index(drop=True)
    d["ema"] = d.close.ewm(span=20, adjust=False).mean()
    return d


def cpr_table():
    """Levels for each session from the previous regular session. The one-hour Muhurat sessions (fewer than 60
    five-minute bars: 21 Oct 2025 and 8 Nov 2026 in the window) are skipped, as the OI base already skips them."""
    x = pd.read_parquet(DAILY).set_index("date")
    s = pd.read_parquet(D / "NIFTY_5m.parquet", columns=["ts"])
    n = s.ts.dt.tz_localize(None).dt.normalize().value_counts()
    x = x.drop(index=[d for d in n.index[n < 60] if d in x.index])
    p = (x.high + x.low + x.close) / 3
    bc = (x.high + x.low) / 2
    t = pd.DataFrame(dict(P=p, BC=bc, TC=2 * p - bc, R1=2 * p - x.low, S1=2 * p - x.high, R2=p + (x.high - x.low),
                          S2=p - (x.high - x.low), close=x.close))
    out = t.shift(1)  # levels for a session come from the previous session
    out["prev_close"] = x.close.shift(1)
    return out


def plan(days, cpr, expiries):
    rows = []
    for d in days:
        e = min(x for x in expiries if x > d.strftime("%Y-%m-%d") and x not in NO_DATA)
        atm = round(cpr.prev_close[d] / STEP) * STEP
        rows.append(dict(day=d, expiry=e, strikes=[atm + STEP * k for k in range(-NSTR, NSTR + 1)]))
    return pd.DataFrame(rows).set_index("day")


def load_opt(expiry, end=None):
    o = pd.read_parquet(D / f"opt_{expiry}.parquet", columns=["ts", "oi", "strike", "type", "key"])
    o["ts"] = o.ts.dt.tz_localize(None)
    if end is not None:
        o = o[o.ts <= pd.Timestamp(end)]
    # Correction (10 Dec 2026): for the 3 Apr, 24 Apr and 30 Apr 2025 expiries, Upstox's expired-instruments API also
    # returns a second 5-minute series shifted by one minute and a bar stamped 03:30; keep only 09:15-aligned bars.
    o = o[(o.ts.dt.minute % 5 == 0) & ((o.ts.dt.hour * 100 + o.ts.dt.minute) >= 915)].copy()
    o["day"] = o.ts.dt.normalize()
    return o


def oi_change(o, day, prev_day, strikes, bar_ts):
    """Change in total call and put OI from the previous session's last bar, at each spot bar of `day`."""
    sub = o[o.strike.isin(strikes)]
    base = sub[sub.day == prev_day].sort_values("ts").groupby("key").agg(oi=("oi", "last"), type=("type", "first"))
    today = sub[(sub.day == day) & sub.key.isin(base.index)]
    piv = today.pivot_table(index="ts", columns="key", values="oi", aggfunc="last").reindex(bar_ts)
    piv = piv.reindex(columns=base.index).ffill()
    piv = piv.fillna(base.oi)  # no bar yet today: OI unchanged since yesterday's close
    out = {}
    for typ in ("CE", "PE"):
        cols = base.index[base.type == typ]
        b = base.oi[cols].sum()
        out[typ] = (piv[cols].sum(axis=1) / b - 1).to_numpy() if b > 0 else np.full(len(bar_ts), np.nan)
    return out["CE"], out["PE"], len(base)


def build(end=None):
    """Spot bars with CPR levels and OI changes for every window session."""
    s = load_spot(end)
    cpr = cpr_table()
    days = pd.DatetimeIndex(sorted(s.day[(s.day >= WIN_START) & (s.day <= WIN_END)].unique()))
    expiries = sorted({f.stem[4:] for f in D.glob("opt_*.parquet")} | NO_DATA)
    pl = plan(days, cpr, expiries)
    all_days = pd.DatetimeIndex(sorted(s.day.unique()))
    cache, parts, info = {}, [], []
    for d in days:
        e = pl.expiry[d]
        if e not in cache:
            cache = {e: load_opt(e, end)}
        prev = all_days[all_days.get_loc(d) - 1]
        bars = s[s.day == d].copy()
        ce, pe, n = oi_change(cache[e], d, prev, pl.strikes[d], pd.DatetimeIndex(bars.ts))
        bars["dCE"], bars["dPE"] = ce, pe
        for c in ("P", "BC", "TC", "R1", "S1", "R2", "S2"):
            bars[c] = cpr.loc[d, c]
        parts.append(bars)
        info.append(dict(day=d, expiry=e, contracts=n))
    return pd.concat(parts).reset_index(drop=True), pd.DataFrame(info)


# ---- signals --------------------------------------------------------------------------------------------------------------
def signals(b, side, arm):
    """Index of the first qualifying bar per session (or none), for one side and arm."""
    C, E = b.close.to_numpy(), b.ema.to_numpy()
    ce, pe = b.dCE.to_numpy(), b.dPE.to_numpy()
    call_bu = (ce > 0) & (ce > pe)
    put_bu = (pe > 0) & (pe > ce)
    if side == 1:
        lvl = b.TC.to_numpy() if arm == "C1tc" else b.R1.to_numpy()
        cpr_ok, ema_ok = C > lvl, C > E
        oi_ok = {"C0": True, "C1": call_bu, "C1tc": call_bu, "C1r": put_bu}[arm]
    else:
        lvl = b.BC.to_numpy() if arm == "C1tc" else b.S1.to_numpy()
        cpr_ok, ema_ok = C < lvl, C < E
        oi_ok = {"C0": True, "C1": put_bu, "C1tc": put_bu, "C1r": call_bu}[arm]
    hm = b.hm.to_numpy()
    ok = cpr_ok & ema_ok & oi_ok & (hm >= SIG_FIRST) & (hm <= SIG_LAST)
    first = pd.Series(ok).groupby(b.day.to_numpy()).transform(lambda x: x & (x.cumsum() == 1)).to_numpy()
    return np.flatnonzero(first.astype(bool))


# ---- exits ----------------------------------------------------------------------------------------------------------------
def day_last_index(b):
    return pd.Series(np.arange(len(b))).groupby(b.day.to_numpy()).transform("max").to_numpy()


def arrays(b):
    a = {c: b[c].to_numpy(float) for c in ("open", "high", "low", "close", "ema")}
    a["last"] = day_last_index(b)
    return a


def exit_batch(a, j0, stop, side, mode, target=None):
    """Vectorised exits for entries at the open of bars j0 (N,). mode 'X1': stop, else the first close against EMA 20
    (exit at the next open), else the session's 15:10 close. mode 'X2': stop, target, else the 15:10 close.
    The whole entry bar follows the entry; a stop and a target in one bar count as the stop."""
    O, H, L, C, E = (a[c] for c in ("open", "high", "low", "close", "ema"))
    last = a["last"][j0]
    n = len(O)
    k = np.arange(K)[None, :]
    pos = np.minimum(j0[:, None] + k, n - 1)
    valid = k <= (last - j0)[:, None]
    s = np.asarray(side, float)[:, None]
    st = np.asarray(stop, float)[:, None]
    o, h, lo, c, e = O[pos], H[pos], L[pos], C[pos], E[pos]
    first = k == 0
    if_gap_stop = ~first & (s * o <= s * st)
    hit_stop = np.where(s > 0, lo <= st, h >= st)
    ev_stop = valid & (if_gap_stop | hit_stop)
    if mode == "X1":
        against = valid & (s * c < s * e)
        nxt = np.minimum(pos + 1, n - 1)
        ev_other = against
        other_px = np.where(k < (last - j0)[:, None], O[nxt], c)
        other_why = np.where(k < (last - j0)[:, None], "ema", "time")
    else:
        tg = np.asarray(target, float)[:, None]
        gap_t = ~first & (s * o >= s * tg)
        hit_t = np.where(s > 0, h >= tg, lo <= tg)
        ev_other = valid & (gap_t | hit_t)
        other_px = np.where(gap_t, o, np.broadcast_to(tg, o.shape))
        other_why = np.full(o.shape, "target", dtype=object)
    ev = ev_stop | ev_other
    any_ev = ev.any(1)
    jj = np.where(any_ev, ev.argmax(1), (last - j0))
    r = np.arange(len(j0))
    is_stop = ev_stop[r, jj]
    px = np.where(is_stop, np.where(if_gap_stop[r, jj], o[r, jj], stop), np.where(any_ev, other_px[r, jj], c[r, jj]))
    why = np.where(is_stop, "stop", np.where(any_ev, other_why[r, jj], "time"))
    xi = j0 + jj + np.where(~is_stop & any_ev & (why == "ema"), 1, 0)
    return px, why, xi


def trades(b, side, arm, mode, cost):
    O = b.open.to_numpy(float)
    sig = signals(b, side, arm)
    day = b.day.to_numpy()
    j0 = sig + 1
    keep = (j0 < len(b))
    keep[keep] &= day[j0[keep]] == day[sig[keep]]
    sig, j0 = sig[keep], j0[keep]
    stop = b.P.to_numpy()[sig]
    entry = O[j0]
    target = (b.R2 if side == 1 else b.S2).to_numpy()[sig]
    ok = side * (entry - stop) > 0
    if mode == "X2":
        ok &= side * (target - entry) > 0
    skipped = int((~ok).sum())
    sig, j0, stop, entry, target = sig[ok], j0[ok], stop[ok], entry[ok], target[ok]
    if not len(sig):
        return pd.DataFrame(), skipped
    px, why, xi = exit_batch(arrays(b), j0, stop, np.full(len(j0), side), mode, target)
    gross = side * (px - entry) / entry
    t = pd.DataFrame(dict(side=side, arm=arm, mode=mode, signal_ts=b.ts.to_numpy()[sig], entry_ts=b.ts.to_numpy()[j0],
                          entry=entry, stop=stop, target=target, exit_ts=b.ts.to_numpy()[np.minimum(xi, len(b) - 1)],
                          exit=px, reason=why, gross=gross, net=gross - cost, risk_pct=np.abs(entry - stop) / entry,
                          dCE=b.dCE.to_numpy()[sig], dPE=b.dPE.to_numpy()[sig], entry_i=j0, exit_i=xi))
    t["month"] = pd.to_datetime(t.entry_ts).dt.to_period("M").astype(str)
    t["year"] = year_of(t.entry_ts)
    return t, skipped


# ---- null -----------------------------------------------------------------------------------------------------------------
def null_means(b, t, cost, runs=1000, seed=20261210):
    """Random entries (09:30-14:30) on the trade's side of EMA 20, same stop distance, X1 exit."""
    rng = np.random.default_rng(seed)
    hm, C, E = b.hm.to_numpy(), b.close.to_numpy(), b.ema.to_numpy()
    day = b.day.to_numpy()
    prev_ok_day = np.r_[False, day[1:] == day[:-1]]
    a = arrays(b)
    O = a["open"]
    out = np.empty(runs)
    cands = {}
    for side in (1, -1):
        prev_side = np.r_[False, side * C[:-1] > side * E[:-1]]
        cands[side] = np.flatnonzero((hm >= 930) & (hm <= 1430) & prev_ok_day & prev_side)
    sd = t.side.to_numpy()
    rk = t.risk_pct.to_numpy()
    for r in range(runs):
        tot = 0.0
        for side in (1, -1):
            m = sd == side
            if not m.any():
                continue
            j0 = cands[side][rng.integers(0, len(cands[side]), size=int(m.sum()))]
            o = O[j0]
            stop = o * (1 - side * rk[m])
            px, _, _ = exit_batch(a, j0, stop, np.full(len(j0), side), "X1")
            tot += (side * (px - o) / o - cost).sum()
        out[r] = tot / len(t)
    return out
