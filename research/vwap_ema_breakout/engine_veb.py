"""Engine for the Nifty VWAP + EMA 9/20 breakout study (PREREGISTRATION.md sections 3-7). 5-minute bars, intraday.
Long side ("CALL BUY") described; the short side ("PUT BUY") is the mirror (side = -1).

Signals, stops and targets run on front-month Nifty futures (research/macd_bb_vwap data, corrected loader); option
trades buy the at-the-money weekly option (research/oi_cpr data) when the futures trade opens and sell it when the
futures trade closes."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH / "macd_bb_vwap"))
import engine_mbv as MB  # noqa: E402  (futures plan and the corrected bar cleaning; read-only)

VP = MB.VP
month_boot, diff_boot, year_of = MB.month_boot, MB.diff_boot, MB.year_of
WIN_START, WIN_END, WIN_END_X = MB.WIN_START, MB.WIN_END, MB.WIN_END_X
OPT_DIR = RESEARCH / "data_cache" / "oi_cpr"
SIG_FIRST, SIG_LAST, NULL_FIRST, NULL_LAST = 930, 1430, 940, 1440
STEP, PH_N, VOL_N = 50, 12, 5
ARMS = ("A0", "A1", "A2", "A2n", "A2p", "A3")


# ---- indicators ---------------------------------------------------------------------------------------------------------
def rsi(close, n=14):
    d = pd.Series(np.asarray(close, float)).diff()
    up = d.clip(lower=0).fillna(0).ewm(alpha=1 / n, adjust=False).mean().to_numpy()
    dn = (-d).clip(lower=0).fillna(0).ewm(alpha=1 / n, adjust=False).mean().to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        r = 100 - 100 / (1 + up / dn)
    r = np.where(dn == 0, 100.0, r)
    r[0] = np.nan
    return r


def add_indicators(d):
    d = d.copy()
    c = d.close
    d["ema9"] = c.ewm(span=9, adjust=False).mean()
    d["ema20"] = c.ewm(span=20, adjust=False).mean()
    d["rsi"] = rsi(c)
    tp = (d.high + d.low + d.close) / 3
    g = d.day.to_numpy()
    cv = d.volume.groupby(g).cumsum()
    cpv = (tp * d.volume).groupby(g).cumsum()
    d["vwap"] = np.where(cv > 0, cpv / cv.where(cv > 0), np.nan)
    d["ph12"] = d.high.shift(1).rolling(PH_N, min_periods=PH_N).max()
    d["pl12"] = d.low.shift(1).rolling(PH_N, min_periods=PH_N).min()
    d["ph1"], d["pl1"] = d.high.shift(1), d.low.shift(1)
    d["vavg5"] = d.volume.shift(1).rolling(VOL_N, min_periods=VOL_N).mean()
    return d


def futures_frame(end=None):
    """Front-month Nifty futures bars for the window sessions; indicators on each contract's own bars."""
    plan = MB.futures_plan("NIFTY")
    parts = []
    for e in sorted(set(plan.values())):
        x = MB._prep(pd.read_parquet(MB.DM / f"NIFTY_{e}.parquet")[["ts", "open", "high", "low", "close", "volume"]], end)
        if not len(x):  # a contract with no bars before a truncation cut
            continue
        x = add_indicators(x)
        use = [d for d, ee in plan.items() if ee == e]
        parts.append(x[x.day.isin(use)].assign(contract=e))
    return pd.concat(parts).sort_values("ts").reset_index(drop=True)


def day_last(d):
    return pd.Series(np.arange(len(d))).groupby(d.day.to_numpy()).transform("max").to_numpy()


# ---- signals ----------------------------------------------------------------------------------------------------------
def conditions(d, side, arm):
    O, H, L, C, V = (d[c].to_numpy(float) for c in ("open", "high", "low", "close", "volume"))
    vw, e9, e20, r, va = (d[c].to_numpy(float) for c in ("vwap", "ema9", "ema20", "rsi", "vavg5"))
    lvl = d[("ph1" if side == 1 else "pl1") if arm == "A2p" else ("ph12" if side == 1 else "pl12")].to_numpy(float)
    Cn = np.r_[C[1:], np.nan]
    with np.errstate(invalid="ignore"):
        if side == 1:
            c1, c2, c3, c5, rs = C > vw, e9 > e20, (C > O) & (C > lvl), Cn > lvl, r > 50
        else:
            c1, c2, c3, c5, rs = C < vw, e9 < e20, (C < O) & (C < lvl), Cn < lvl, r < 50
        c4 = V > va
    return c1, c2, c3, c4, c5, rs


def signals(d, side, arm):
    """Breakout candles t and entry candles j0 (t + 2, or t + 1 for A2n)."""
    c1, c2, c3, c4, c5, rs = conditions(d, side, arm)
    ok = c3.copy()
    if arm != "A2n":
        ok &= c5
    if arm != "A0":
        ok &= c1 & c2
    if arm in ("A2", "A2n", "A2p", "A3"):
        ok &= c4
    if arm == "A3":
        ok &= rs
    n = len(d)
    lag = 1 if arm == "A2n" else 2
    ts, hm, day = d.ts.to_numpy(), d.hm.to_numpy(), d.day.to_numpy()
    t = np.arange(n - lag)
    ok = ok[t] & (hm[t] >= SIG_FIRST) & (hm[t] <= SIG_LAST) & (ts[t] >= np.datetime64(WIN_START)) & (ts[t] < WIN_END_X)
    ok &= day[t + lag] == day[t]
    t = t[ok]
    return t, t + lag


# ---- exits ----------------------------------------------------------------------------------------------------------------
def exit_condition(d, side):
    """X2: a close on the wrong side of VWAP, or an EMA 9 / EMA 20 cross against the trade."""
    C, vw, e9, e20 = (d[c].to_numpy(float) for c in ("close", "vwap", "ema9", "ema20"))
    p9, p20 = np.r_[np.nan, e9[:-1]], np.r_[np.nan, e20[:-1]]
    with np.errstate(invalid="ignore"):
        if side == 1:
            return (C < vw) | ((e9 < e20) & (p9 >= p20))
        return (C > vw) | ((e9 > e20) & (p9 <= p20))


def cond_exit_batch(d, j0, last, stop, side, cond):
    """Stop (gap-aware, intrabar) or the next open after the first close meeting `cond`; otherwise the close of `last`.
    Returns price, exit index, reason and whether the fill was at a candle's open."""
    O, H, L, C = (d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    n = len(O)
    K = int((last - j0).max()) + 1
    k = np.arange(K)[None, :]
    pos = np.minimum(j0[:, None] + k, n - 1)
    lastoff = last - j0
    valid = k <= lastoff[:, None]
    st = stop[:, None]
    gap = (k > 0) & ((O[pos] <= st) if side == 1 else (O[pos] >= st))
    hit = (L[pos] <= st) if side == 1 else (H[pos] >= st)
    ev_s, ev_c = valid & (gap | hit), valid & cond[pos]
    big = 10 ** 9
    ks = np.where(ev_s.any(1), ev_s.argmax(1), big)
    kc = np.where(ev_c.any(1), ev_c.argmax(1), big)
    r = np.arange(len(j0))
    by_stop = (ks <= kc) & (ks < big)
    by_sig = ~by_stop & (kc < lastoff)
    ksafe = np.minimum(ks, K - 1)
    stop_gap = gap[r, ksafe]
    px = np.where(by_stop, np.where(stop_gap, O[pos[r, ksafe]], stop),
                  np.where(by_sig, O[np.minimum(j0 + kc + 1, n - 1)], C[last]))
    xi = np.where(by_stop, j0 + ks, np.where(by_sig, j0 + kc + 1, last))
    why = np.where(by_stop, "stop", np.where(by_sig, "signal", "time"))
    at_open = np.where(by_stop, stop_gap, by_sig)
    return px, xi, why, at_open


def trades(d, side, arm, mode, cost, dl=None):
    O, H, L, C = (d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    dl = day_last(d) if dl is None else dl
    t, j0 = signals(d, side, arm)
    if not len(t):
        return pd.DataFrame(), 0
    entry = O[j0]
    stop = L[t] if side == 1 else H[t]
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
        Ox = O[xi]
        gap = (jj > 0) & (((Ox <= stop) | (Ox >= target)) if side == 1 else ((Ox >= stop) | (Ox <= target)))
        at_open = gap & (why != "time")
    else:
        px, xi, why, at_open = cond_exit_batch(d, j0, last, stop, side, exit_condition(d, side))
    keep, busy = np.zeros(len(t), bool), -1
    for k in range(len(t)):  # one position at a time: a breakout candle at or after the previous exit candle
        if t[k] >= busy:
            keep[k] = True
            busy = xi[k]
    gross = side * (px - entry) / entry
    ts = d.ts.to_numpy()
    out = pd.DataFrame(dict(side=side, arm=arm, mode=mode, signal_ts=ts[t], entry_ts=ts[j0], entry=entry, stop=stop,
                            target=target, exit_ts=ts[xi], exit=px, reason=why, at_open=at_open, gross=gross,
                            net=gross - cost, risk_pct=np.abs(entry - stop) / entry,
                            reward_pct=np.abs(target - entry) / entry, bars=xi - j0, entry_i=j0, exit_i=xi))[keep]
    out["month"] = pd.to_datetime(out.entry_ts).dt.to_period("M").astype(str)
    out["year"] = year_of(out.entry_ts)
    return out.reset_index(drop=True), skipped


# ---- options --------------------------------------------------------------------------------------------------------------
def load_spot(end=None):
    s = pd.read_parquet(OPT_DIR / "NIFTY_5m.parquet")[["ts", "open"]]
    s["ts"] = s.ts.dt.tz_localize(None)
    if end is not None:
        s = s[s.ts <= pd.Timestamp(end)]
    return s.set_index("ts").open


class Options:
    """Nifty weekly option candles (09:15-aligned only), keyed by (expiry, strike, type)."""

    def __init__(self, end=None):
        self.series = {}
        self.expiries = []
        for f in sorted(OPT_DIR.glob("opt_*.parquet")):
            e = f.stem[4:]
            o = pd.read_parquet(f, columns=["ts", "open", "close", "strike", "type"])
            o["ts"] = o.ts.dt.tz_localize(None)
            if end is not None:
                o = o[o.ts <= pd.Timestamp(end)]
            hm = o.ts.dt.hour * 100 + o.ts.dt.minute
            o = o[(o.ts.dt.minute % 5 == 0) & (hm >= 915)]
            self.expiries.append(e)
            for (k, typ), g in o.groupby(["strike", "type"]):
                self.series[(e, float(k), typ)] = g.drop_duplicates("ts").set_index("ts")[["open", "close"]].sort_index()
        self.spot = load_spot(end)

    def expiry_for(self, day):
        s = pd.Timestamp(day).strftime("%Y-%m-%d")
        return min(e for e in self.expiries if e > s)

    def strike_at(self, ts):
        v = self.spot.get(pd.Timestamp(ts))
        return None if v is None or not np.isfinite(v) else float(round(v / STEP) * STEP)

    def price(self, key, ts, field):
        """Exact candle value at ts, or None."""
        s = self.series.get(key)
        if s is None:
            return None
        ts = pd.Timestamp(ts)
        return float(s.at[ts, field]) if ts in s.index else None

    def last_close_before(self, key, ts, inclusive):
        s = self.series[key]
        sub = s.close[s.index <= ts] if inclusive else s.close[s.index < ts]
        return float(sub.iloc[-1]) if len(sub) else None


def option_trades(tr, opt, cost):
    """Price each futures trade as an at-the-money option bought at entry and sold at exit (PREREGISTRATION 6)."""
    rows, skipped = [], {"no strike": 0, "no contract": 0, "no candle at entry": 0}
    for r in tr.itertuples():
        day = pd.Timestamp(r.entry_ts).normalize()
        e = opt.expiry_for(day)
        k = opt.strike_at(r.entry_ts)
        if k is None:
            skipped["no strike"] += 1
            continue
        key = (e, k, "CE" if r.side == 1 else "PE")
        if key not in opt.series:
            skipped["no contract"] += 1
            continue
        buy = opt.price(key, r.entry_ts, "open")
        if buy is None or not buy > 0:
            skipped["no candle at entry"] += 1
            continue
        xt = pd.Timestamp(r.exit_ts)
        if r.at_open:
            sell = opt.price(key, xt, "open")
            sell = opt.last_close_before(key, xt, inclusive=False) if sell is None else sell
        else:
            sell = opt.price(key, xt, "close")
            sell = opt.last_close_before(key, xt, inclusive=True) if sell is None else sell
        g = sell / buy - 1
        rows.append(dict(trade=r.Index, side=r.side, arm=r.arm, mode=r.mode, entry_ts=r.entry_ts, exit_ts=r.exit_ts,
                         expiry=e, strike=k, type=key[2], dte=(pd.Timestamp(e) - day).days, premium=buy, sell=sell,
                         gross=g, net=g - cost, fut_gross=r.gross, bars=r.bars, at_open=r.at_open, reason=r.reason,
                         month=r.month, year=r.year))
    return pd.DataFrame(rows), skipped


def option_tables(d, opt, typ, dl=None):
    """For every futures candle i: the at-the-money option's open at i (NaN if it has no candle), and its closes over
    the rest of the session (the last earlier close where a candle is missing), offset by 0..71 candles."""
    dl = day_last(d) if dl is None else dl
    n = len(d)
    OPEN = np.full(n, np.nan)
    CL = np.full((n, 72), np.nan)
    ts = d.ts.to_numpy()
    for day, idx in pd.Series(np.arange(n)).groupby(d.day.to_numpy()):
        idx = idx.to_numpy()
        e = opt.expiry_for(day)
        dts = pd.DatetimeIndex(ts[idx])
        strikes = np.array([opt.strike_at(x) if opt.strike_at(x) is not None else np.nan for x in dts])
        for k in np.unique(strikes[np.isfinite(strikes)]):
            s = opt.series.get((e, float(k), typ))
            if s is None:
                continue
            op = s.open.reindex(dts).to_numpy()
            prior = s.close[s.index < dts[0]]
            cl = s.close.reindex(dts)
            if len(prior):
                cl = pd.concat([prior.iloc[-1:], cl]).ffill().iloc[1:]
            cl = cl.ffill().to_numpy()
            for loc in np.flatnonzero(strikes == k):
                OPEN[idx[loc]] = op[loc]
                tail = cl[loc:]
                CL[idx[loc], :len(tail)] = tail
    return OPEN, CL


# ---- nulls ------------------------------------------------------------------------------------------------------------------
def null_candidates(d):
    ts, hm = d.ts.to_numpy(), d.hm.to_numpy()
    return np.flatnonzero((ts >= np.datetime64(WIN_START)) & (ts < WIN_END_X) & (hm >= NULL_FIRST) & (hm <= NULL_LAST))


def null_futures(d, tr, cost, runs=1000, seed=20261210, dl=None):
    """Random entries with each trade's side, stop and target distances (in %) and the 15:15 time exit."""
    rng = np.random.default_rng(seed)
    dl = day_last(d) if dl is None else dl
    cand = null_candidates(d)
    arrs = tuple(d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    sd, rk, rw = tr.side.to_numpy(), tr.risk_pct.to_numpy(), tr.reward_pct.to_numpy()
    out = np.empty(runs)
    for r in range(runs):
        idx = cand[rng.integers(0, len(cand), size=len(tr))]
        (wo, wh, wl, wc), m = VP.windows(arrs, idx, dl[idx], 72)
        o = wo[:, 0]
        px, _, _ = VP.exit_batch(wo, wh, wl, wc, m, o, o * (1 - sd * rk), o * (1 + sd * rw), sd,
                                 np.array(["open"] * len(tr)))
        out[r] = (sd * (px - o) / o - cost).mean()
    return out


def null_options(d, ot, tables, cost, runs=1000, seed=20261210, dl=None):
    """Random at-the-money option buys (same type as each trade) held for the trade's number of candles."""
    rng = np.random.default_rng(seed)
    dl = day_last(d) if dl is None else dl
    base = null_candidates(d)
    out = np.empty(runs)
    sides, hold = ot.side.to_numpy(), ot.bars.to_numpy()
    groups = [(s, np.flatnonzero(sides == s)) for s in (1, -1) if (sides == s).any()]
    for r in range(runs):
        tot = 0.0
        for s, rows in groups:
            OPEN, CL = tables[s]
            cand = base[np.isfinite(OPEN[base])]
            idx = cand[rng.integers(0, len(cand), size=len(rows))]
            h = np.minimum(hold[rows], dl[idx] - idx)
            tot += (CL[idx, h] / OPEN[idx] - 1 - cost).sum()
        out[r] = tot / len(ot)
    return out
