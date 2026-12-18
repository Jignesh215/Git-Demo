"""EMA 9 + VWAP scalping engine. Rules: RULES.md; test plan: PLAN.md.

Bars are one-minute candles. For XAUUSD the chart and the indicators use BID prices, buys fill on ASK and sells on BID.
For MCX the candles are traded prices: both sides use them, stop orders fill 2 ticks worse and target limits need
price to trade one tick through.
"""
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / "data_cache" / "xau_vwap"

PRIMARY = dict(cross_filter=True, patterns=("engulf", "reject"), swing=5, valid=3, min_risk_atr=0.0, rr=2.0,
               news=False, live5=False, trend=True, tol=0.1)
VARIANTS = {
    "A": ({}, "Primary"),
    "B": (dict(cross_filter=False), "No repeated-crossing filter"),
    "C": (dict(patterns=("engulf",)), "Engulfing candle only"),
    "D": (dict(patterns=("reject",)), "Rejection candle only"),
    "E": (dict(swing=3), "Swing over 3 candles"),
    "F": (dict(swing=10), "Swing over 10 candles"),
    "G": (dict(valid=1), "Entry order valid 1 candle"),
    "H": (dict(valid=5), "Entry order valid 5 candles"),
    "I": (dict(min_risk_atr=1.0), "Stop at least 1 ATR wide"),
    "J": (dict(rr=1.5), "Target 1:1.5"),
    "K": (dict(rr=3.0), "Target 1:3"),
    "L": (dict(news=True), "No entries in US data windows"),
    "M": (dict(live5=True), "5-minute conditions on live price"),
    "N": (dict(trend=False), "No 5-minute VWAP/EMA conditions"),
    "O": (dict(tol=0.25), "Near-EMA tolerance 0.25 ATR"),
}
MARKETS = {
    "XAU": dict(tick=0.01, tz="America/New_York", session_shift_h=7, commission=0.07, slip=0.0, through=0.0,
                mcx=False, unit_value=1.0),
    "MCX": dict(tick=1.0, tz="Asia/Kolkata", session_shift_h=0, commission=0.0, slip=2.0, through=1.0,
                mcx=True, unit_value=10.0),          # GOLDM: Rs 1 of price per 10 g = Rs 10 per 100 g lot
}
REASONS = {1: "stop", 2: "target", 3: "session end"}


def version(code):
    p = dict(PRIMARY)
    p.update(VARIANTS[code][0])
    return p


# ---- preparation --------------------------------------------------------------------------------------------------
def prepare(df, market):
    """df: ts (UTC), o h l c v (chart prices) and, for XAUUSD, ao ah al ac (ask). Returns a dict of numpy arrays."""
    m = MARKETS[market]
    d = df[df.v > 0].sort_values("ts").reset_index(drop=True)
    for k in ("o", "h", "l", "c"):
        if "a" + k not in d:
            d["a" + k] = d[k]
    ts = pd.DatetimeIndex(d.ts).tz_convert("UTC").as_unit("ns")
    local = ts.tz_convert(m["tz"])
    sess_day = (local.tz_localize(None) + pd.Timedelta(hours=m["session_shift_h"])).normalize()
    sess = pd.factorize(sess_day)[0].astype(np.int64)
    out = {k: d[k].to_numpy(np.float64) for k in ("o", "h", "l", "c", "v", "ao", "ah", "al", "ac")}
    out.update(ts=ts.asi8, sess=sess, sess_day=sess_day.values, market=market)
    last = np.r_[sess[1:] != sess[:-1], True]
    out["last"] = last
    first = np.r_[True, sess[1:] != sess[:-1]]
    out["first"] = first
    ny = ts.tz_convert("America/New_York")
    out["ny_min"] = (ny.hour * 60 + ny.minute).to_numpy()
    out["utc_hour"] = ts.hour.to_numpy()

    # 5-minute bars (completed), session VWAP on typical price, EMA 9, crossing count
    bucket = ts.floor("5min").asi8
    g = pd.DataFrame(dict(sess=sess, b=bucket, o=out["o"], h=out["h"], l=out["l"], c=out["c"], v=out["v"]))
    f = g.groupby(["sess", "b"], sort=True).agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"),
                                                v=("v", "sum")).reset_index()
    tp = (f.h + f.l + f.c) / 3
    pv = (tp * f.v).groupby(f.sess).cumsum()
    cv = f.v.groupby(f.sess).cumsum()
    f["vwap"] = pv / cv
    f["ema"] = f.c.ewm(span=9, adjust=False).mean()
    sign = np.sign(f.ema - f.vwap)
    cross = (sign != sign.shift(1)) & (f.sess == f.sess.shift(1))
    f["cross12"] = cross.astype(int).groupby(f.sess).transform(lambda s: s.rolling(12, min_periods=1).sum())
    end5 = f.b.to_numpy() + 5 * 60 * 10 ** 9
    t_close = out["ts"] + 60 * 10 ** 9
    j = np.searchsorted(end5, t_close, side="right") - 1
    ok = (j >= 0)
    jj = np.where(ok, j, 0)
    ok &= f.sess.to_numpy()[jj] == sess
    out["ok5"] = ok
    for k in ("c", "vwap", "ema"):
        out[k + "5"] = np.where(ok, f[k].to_numpy(np.float64)[jj], np.nan)
    out["cross12"] = np.where(ok, f["cross12"].to_numpy(np.float64)[jj], np.nan)
    # live 5-minute values (variant M): 1-minute VWAP of the session, EMA of the forming 5-minute bar
    tp1 = (out["h"] + out["l"] + out["c"]) / 3
    s1 = pd.Series(sess)
    out["vwap_live"] = (pd.Series(tp1 * out["v"]).groupby(s1).cumsum() / pd.Series(out["v"]).groupby(s1).cumsum()
                        ).to_numpy()
    jp = np.searchsorted(end5, bucket, side="right") - 1           # last 5-minute bar ended by this bucket's start
    prev_ema = np.where(jp >= 0, f.ema.to_numpy()[np.maximum(jp, 0)], np.nan)
    a = 2 / 10
    out["ema_live"] = np.where(np.isnan(prev_ema), out["c"], a * out["c"] + (1 - a) * prev_ema)

    # one-minute EMA 9 and Wilder ATR 14
    c = pd.Series(out["c"])
    out["ema1"] = c.ewm(span=9, adjust=False).mean().to_numpy()
    pc = c.shift(1)
    tr = np.fmax(out["h"] - out["l"], np.fmax(np.abs(out["h"] - pc), np.abs(out["l"] - pc)))
    out["atr"] = pd.Series(tr).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()
    return out


def signals(P, v):
    """Signal arrays at the close of each bar: side (+1 long, -1 short, 0 none), entry level, stop level."""
    m = MARKETS[P["market"]]
    tick = m["tick"]
    o, h, l, c = P["o"], P["h"], P["l"], P["c"]
    n = len(c)
    same_prev = np.r_[False, P["sess"][1:] == P["sess"][:-1]]
    po, pc_, ph, pl = (np.r_[np.nan, x[:-1]] for x in (o, c, h, l))
    body = np.abs(c - o)
    rng = h - l
    pats_l = np.zeros(n, bool)
    pats_s = np.zeros(n, bool)
    if "engulf" in v["patterns"]:
        pats_l |= same_prev & (c > o) & (pc_ < po) & (o <= pc_) & (c >= po) & (body > np.abs(pc_ - po))
        pats_s |= same_prev & (c < o) & (pc_ > po) & (o >= pc_) & (c <= po) & (body > np.abs(pc_ - po))
    if "reject" in v["patterns"]:
        pats_l |= (rng > 0) & (np.minimum(o, c) - l >= 0.5 * rng)
        pats_s |= (rng > 0) & (h - np.maximum(o, c) >= 0.5 * rng)
    ema1, atr = P["ema1"], P["atr"]
    pe, pa = np.r_[np.nan, ema1[:-1]], np.r_[np.nan, atr[:-1]]
    tol = v["tol"]
    near_l = ((l <= ema1 + tol * atr) | (same_prev & (pl <= pe + tol * pa))) & (c >= ema1)
    near_s = ((h >= ema1 - tol * atr) | (same_prev & (ph >= pe - tol * pa))) & (c <= ema1)
    if v["trend"]:
        if v["live5"]:
            tl = (c > P["vwap_live"]) & (P["ema_live"] > P["vwap_live"])
            ts_ = (c < P["vwap_live"]) & (P["ema_live"] < P["vwap_live"])
            ok = P["ok5"]
        else:
            tl = (P["c5"] > P["vwap5"]) & (P["ema5"] > P["vwap5"])
            ts_ = (P["c5"] < P["vwap5"]) & (P["ema5"] < P["vwap5"])
            ok = P["ok5"]
    else:
        tl = ts_ = np.ones(n, bool)
        ok = P["ok5"]
    calm = (P["cross12"] < 2) if v["cross_filter"] else np.ones(n, bool)
    allow = ok & calm & ~P["last"]
    if v["news"]:
        t = P["ny_min"] + 1                                            # bar close, New York minutes
        allow &= ~(((t >= 8 * 60 + 15) & (t < 9 * 60)) | ((t >= 9 * 60 + 45) & (t < 10 * 60 + 15)))
    long_ = allow & tl & pats_l & near_l
    short = allow & ts_ & pats_s & near_s
    both = long_ & short
    long_ &= ~both
    short &= ~both
    sw = v["swing"]
    s = pd.Series(P["sess"])
    lo = pd.Series(l).groupby(s).transform(lambda x: x.rolling(sw, min_periods=1).min()).to_numpy()
    hi = pd.Series(h).groupby(s).transform(lambda x: x.rolling(sw, min_periods=1).max()).to_numpy()
    side = np.where(long_, 1, np.where(short, -1, 0)).astype(np.int64)
    entry = np.where(side == 1, h + tick, np.where(side == -1, l - tick, np.nan))
    stop = np.where(side == 1, lo - tick, np.where(side == -1, hi + tick, np.nan))
    if v["min_risk_atr"] > 0:
        narrow = np.abs(entry - stop) < v["min_risk_atr"] * atr
        side[narrow] = 0
    return side, entry, stop


# ---- simulator ----------------------------------------------------------------------------------------------------
@njit(cache=True)
def _exit_check(side, i, stop, target, bo, bh, bl, ao, ah, al, slip, through, first_bar):
    """Exit price and reason on bar i, or (nan, 0). Longs exit on BID, shorts on ASK. Stop before target."""
    if side == 1:
        if not first_bar and bo[i] <= stop:
            return bo[i] - slip, 1
        if bl[i] <= stop:
            return stop - slip, 1
        if not first_bar and bo[i] >= target:
            return bo[i], 2
        if bh[i] >= target + through:
            return target, 2
    else:
        if not first_bar and ao[i] >= stop:
            return ao[i] + slip, 1
        if ah[i] >= stop:
            return stop + slip, 1
        if not first_bar and ao[i] <= target:
            return ao[i], 2
        if al[i] <= target - through:
            return target, 2
    return np.nan, 0


@njit(cache=True)
def simulate(sig, entry_lv, stop_lv, bo, bh, bl, bc, ao, ah, al, ac, sess, last, valid, rr, slip, through):
    """One position at a time. Returns per-trade arrays."""
    n = len(sig)
    cap = n // 2 + 10
    t_sig = np.empty(cap, np.int64)
    t_in = np.empty(cap, np.int64)
    t_out = np.empty(cap, np.int64)
    t_side = np.empty(cap, np.int64)
    t_fill = np.empty(cap)
    t_stop = np.empty(cap)
    t_tgt = np.empty(cap)
    t_exit = np.empty(cap)
    t_why = np.empty(cap, np.int64)
    nt = 0
    pend = -1                      # signal bar of the pending order
    pos = 0
    p_side = 0
    p_fill = p_stop = p_tgt = 0.0
    p_in = p_sig = 0
    for i in range(n):
        if pos != 0:
            px, why = _exit_check(p_side, i, p_stop, p_tgt, bo, bh, bl, ao, ah, al, slip, through, False)
            if why == 0 and last[i]:
                px = (bc[i] - slip) if p_side == 1 else (ac[i] + slip)
                why = 3
            if why != 0:
                t_sig[nt] = p_sig; t_in[nt] = p_in; t_out[nt] = i; t_side[nt] = p_side; t_fill[nt] = p_fill
                t_stop[nt] = p_stop; t_tgt[nt] = p_tgt; t_exit[nt] = px; t_why[nt] = why
                nt += 1
                pos = 0
        elif pend >= 0:
            s = pend
            if sess[i] != sess[s] or i - s > valid:
                pend = -1
            else:
                sd = sig[s]
                lv, st = entry_lv[s], stop_lv[s]
                if sd == 1:
                    gone = bo[i] <= st
                    trig = ah[i] >= lv
                    fill = max(lv, ao[i]) + slip
                else:
                    gone = ao[i] >= st
                    trig = bl[i] <= lv
                    fill = min(lv, bo[i]) - slip
                if gone:
                    pend = -1
                elif trig:
                    risk = (fill - st) * sd
                    if risk > 0:
                        tgt = fill + sd * rr * risk
                        pos = 1
                        p_side = sd; p_fill = fill; p_stop = st; p_tgt = tgt; p_in = i; p_sig = s
                        px, why = _exit_check(sd, i, st, tgt, bo, bh, bl, ao, ah, al, slip, through, True)
                        if why == 0 and last[i]:
                            px = (bc[i] - slip) if sd == 1 else (ac[i] + slip)
                            why = 3
                        if why != 0:
                            t_sig[nt] = s; t_in[nt] = i; t_out[nt] = i; t_side[nt] = sd; t_fill[nt] = fill
                            t_stop[nt] = st; t_tgt[nt] = tgt; t_exit[nt] = px; t_why[nt] = why
                            nt += 1
                            pos = 0
                    pend = -1
                else:
                    stopped_thru = (bl[i] <= st) if sd == 1 else (ah[i] >= st)
                    if stopped_thru:
                        pend = -1
        if pos == 0 and sig[i] != 0:
            pend = i
    return (t_sig[:nt], t_in[:nt], t_out[:nt], t_side[:nt], t_fill[:nt], t_stop[:nt], t_tgt[:nt], t_exit[:nt],
            t_why[:nt])


def mcx_cost_points(buy_px, sell_px):
    """Round-trip charges for one GOLDM lot, in price points (Rs per 10 g)."""
    buy_v, sell_v = buy_px * 10, sell_px * 10
    brokerage = 40.0
    exch = 0.000021 * (buy_v + sell_v)
    sebi = 1e-6 * (buy_v + sell_v)
    ctt = 0.0001 * sell_v
    stamp = 0.00002 * buy_v
    gst = 0.18 * (brokerage + exch + sebi)
    return (brokerage + exch + sebi + ctt + stamp + gst) / 10


def run(P, code="A", v=None, stress=0.0):
    """Trades of version `code` (or explicit params v) as a DataFrame with R multiples after costs."""
    v = v or version(code)
    m = MARKETS[P["market"]]
    side, ent, stp = signals(P, v)
    slip = m["slip"] + stress
    out = simulate(side, ent, stp, P["o"], P["h"], P["l"], P["c"], P["ao"], P["ah"], P["al"], P["ac"], P["sess"],
                   P["last"], int(v["valid"]), float(v["rr"]), float(slip), float(m["through"]))
    t = pd.DataFrame(dict(sig=out[0], i_in=out[1], i_out=out[2], side=out[3], fill=out[4], stop=out[5], target=out[6],
                          exit=out[7], why=out[8]))
    t["risk"] = (t.fill - t.stop) * t.side
    t["gross"] = (t.exit - t.fill) * t.side
    if m["mcx"]:
        buy = np.where(t.side == 1, t.fill, t.exit)
        sell = np.where(t.side == 1, t.exit, t.fill)
        t["cost"] = mcx_cost_points(buy, sell)
    else:
        t["cost"] = m["commission"]
    t["net"] = t.gross - t.cost
    t["R"] = t.net / t.risk
    t["ts_in"] = pd.to_datetime(P["ts"][t.i_in], utc=True)
    t["ts_out"] = pd.to_datetime(P["ts"][t.i_out], utc=True)
    t["sess"] = P["sess"][t.i_in]
    t["day"] = pd.to_datetime(P["sess_day"][t.i_in])
    t["atr"] = P["atr"][t.sig]
    t["minutes"] = (t.ts_out - t.ts_in).dt.total_seconds() / 60 + 1
    return t


# ---- random-entry check ---------------------------------------------------------------------------------------------
@njit(cache=True)
def _null(sess_start, sess_end, t_sess, t_risk, bo, bh, bl, bc, ao, ah, al, ac, rr, slip, through, cost_pts, reps,
          seed, mcx):
    np.random.seed(seed)
    nt = len(t_sess)
    means = np.empty(reps)
    for r in range(reps):
        tot = 0.0
        for k in range(nt):
            s0, s1 = sess_start[t_sess[k]], sess_end[t_sess[k]]
            lo_i = s0 + 5
            hi_i = s1 - 1
            if hi_i <= lo_i:
                lo_i, hi_i = s0, s1
            i = lo_i + np.random.randint(0, hi_i - lo_i + 1)
            sd = 1 if np.random.random() < 0.5 else -1
            fill = (ao[i] + slip) if sd == 1 else (bo[i] - slip)
            risk = t_risk[k]
            st = fill - sd * risk
            tgt = fill + sd * rr * risk
            px = np.nan
            j = i
            while j <= s1:
                px, why = _exit_check(sd, j, st, tgt, bo, bh, bl, ao, ah, al, slip, through, j == i)
                if why != 0:
                    break
                if j == s1:
                    px = (bc[j] - slip) if sd == 1 else (ac[j] + slip)
                    break
                j += 1
            gross = (px - fill) * sd
            if mcx:
                buy = fill if sd == 1 else px
                sell = px if sd == 1 else fill
                bv, sv = buy * 10, sell * 10
                ex = 0.000021 * (bv + sv)
                se = 1e-6 * (bv + sv)
                c = (40.0 + ex + se + 0.0001 * sv + 0.00002 * bv + 0.18 * (40.0 + ex + se)) / 10
            else:
                c = cost_pts
            tot += (gross - c) / risk
        means[r] = tot / nt
    return means


def null_means(P, trades, rr=2.0, reps=1000, seed=20261218, stress=0.0):
    m = MARKETS[P["market"]]
    sess = P["sess"]
    ns = sess.max() + 1
    start = np.searchsorted(sess, np.arange(ns), side="left")
    end = np.searchsorted(sess, np.arange(ns), side="right") - 1
    return _null(start, end, trades.sess.to_numpy(np.int64), trades.risk.to_numpy(np.float64), P["o"], P["h"], P["l"],
                 P["c"], P["ao"], P["ah"], P["al"], P["ac"], float(rr), float(m["slip"] + stress),
                 float(m["through"]), float(m["commission"]), int(reps), int(seed), bool(m["mcx"]))


# ---- statistics ------------------------------------------------------------------------------------------------------
def day_bootstrap(trades, n=10_000, seed=20261218):
    """95 % interval of the average R, resampling whole sessions."""
    g = trades.groupby("sess").R.agg(["sum", "count"])
    s, c = g["sum"].to_numpy(), g["count"].to_numpy()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), (n, len(g)))
    means = s[idx].sum(1) / c[idx].sum(1)
    return np.percentile(means, [2.5, 97.5])


def summary(trades, sessions):
    t = trades
    if len(t) == 0:
        return dict(trades=0)
    R = t.R.to_numpy()
    cum = np.cumsum(R)
    dd = (cum - np.maximum.accumulate(np.r_[0, cum])[1:]).min()
    losing = (R <= 0).astype(int)
    streak = best = 0
    for x in losing:
        streak = streak + 1 if x else 0
        best = max(best, streak)
    wins, losses = R[R > 0], R[R <= 0]
    be = -losses.mean() / (wins.mean() - losses.mean()) if len(wins) and len(losses) else np.nan
    lo, hi = day_bootstrap(t)
    return dict(trades=len(t), per_day=len(t) / sessions, win=(R > 0).mean(), breakeven_win=be, avg_R=R.mean(),
                ci_lo=lo, ci_hi=hi, pf=wins.sum() / -losses.sum() if losses.sum() < 0 else np.inf, total_R=R.sum(),
                maxdd_R=dd, max_losing_streak=best, stop_share=(t.why == 1).mean(), target_share=(t.why == 2).mean(),
                eod_share=(t.why == 3).mean(), avg_win_R=wins.mean() if len(wins) else np.nan,
                avg_loss_R=losses.mean() if len(losses) else np.nan, med_risk=t.risk.median(),
                med_risk_atr=(t.risk / t.atr).median(), med_minutes=t.minutes.median(),
                cost_R=(t.cost / t.risk).median(), gross_avg_R=(t.gross / t.risk).mean(),
                long_avg_R=t.R[t.side == 1].mean(), short_avg_R=t.R[t.side == -1].mean(),
                n_long=int((t.side == 1).sum()), n_short=int((t.side == -1).sum()))


def account(trades, start=10_000.0, risk=0.01, max_lev=100.0):
    """XAUUSD: risk 1 % of equity per trade, at most 1:100 leverage. Returns equity path and how often the cap bound."""
    eq = start
    path, capped = [], 0
    for fill, rsk, net in zip(trades.fill, trades.risk, trades.net):
        units = risk * eq / rsk
        cap = max_lev * eq / fill
        if units > cap:
            units, capped = cap, capped + 1
        eq += units * net
        path.append(eq)
    return np.array(path), capped
