"""Checks K1-K5 for the EMA 9 + VWAP engine, run before results are read. Prints pass/fail and counts, no averages.

    python research/xau_ema9_vwap/check_ev.py [MCX|XAU ...]
"""
import sys
from collections import deque
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_ev as E  # noqa: E402

RESULTS = []
FILES = {"MCX": "goldm_1m.parquet", "XAU": "xauusd_1m.parquet"}


def report(name, ok, detail=""):
    RESULTS.append((name, bool(ok)))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}  {detail}")


def load(market):
    return pd.read_parquet(E.CACHE / FILES[market])


# ---- independent re-implementation: plain loops written from RULES.md --------------------------------------------
def indep_trades(df, market, v):
    m = E.MARKETS[market]
    tick = m["tick"]
    d = df[df.v > 0].sort_values("ts").reset_index(drop=True)
    has_ask = "ao" in d
    rows = []
    for r in d.itertuples(index=False):
        ts = pd.Timestamp(r.ts).tz_convert("UTC")
        loc = ts.tz_convert(m["tz"]).tz_localize(None) + pd.Timedelta(hours=m["session_shift_h"])
        rows.append(dict(ts=ts, sess=loc.normalize(), o=r.o, h=r.h, l=r.l, c=r.c, v=r.v,
                         ao=r.ao if has_ask else r.o, ah=r.ah if has_ask else r.h, al=r.al if has_ask else r.l,
                         ac=r.ac if has_ask else r.c))
    # five-minute bars in time order
    fives = []
    for r in rows:
        b = r["ts"].floor("5min")
        if fives and fives[-1]["sess"] == r["sess"] and fives[-1]["b"] == b:
            f = fives[-1]
            f["h"], f["l"], f["c"], f["v"] = max(f["h"], r["h"]), min(f["l"], r["l"]), r["c"], f["v"] + r["v"]
        else:
            fives.append(dict(sess=r["sess"], b=b, o=r["o"], h=r["h"], l=r["l"], c=r["c"], v=r["v"]))
    ema, cum_pv, cum_v, prev = None, 0.0, 0.0, None
    window = deque()
    for f in fives:
        if prev is None or prev["sess"] != f["sess"]:
            cum_pv = cum_v = 0.0
            window = deque()
        cum_pv += (f["h"] + f["l"] + f["c"]) / 3 * f["v"]
        cum_v += f["v"]
        f["vwap"] = cum_pv / cum_v
        ema = f["c"] if ema is None else 0.2 * f["c"] + 0.8 * ema
        f["ema"] = ema
        crossed = prev is not None and prev["sess"] == f["sess"] and np.sign(f["ema"] - f["vwap"]) != np.sign(
            prev["ema"] - prev["vwap"])
        window.append(1 if crossed else 0)
        if len(window) > 12:
            window.popleft()
        f["cross12"] = sum(window)
        f["end"] = f["b"] + pd.Timedelta(minutes=5)
        prev = f
    # one-minute indicators and signals
    e1 = None
    atr = None
    pc = None
    k = -1
    sig = []
    for i, r in enumerate(rows):
        e1 = r["c"] if e1 is None else 0.2 * r["c"] + 0.8 * e1
        trv = r["h"] - r["l"] if pc is None else max(r["h"] - r["l"], abs(r["h"] - pc), abs(r["l"] - pc))
        atr = trv if atr is None else atr + (trv - atr) / 14
        pc = r["c"]
        r["e1"], r["atr"] = e1, atr
        while k + 1 < len(fives) and fives[k + 1]["end"] <= r["ts"] + pd.Timedelta(minutes=1):
            k += 1
        last = i == len(rows) - 1 or rows[i + 1]["sess"] != r["sess"]
        side = 0
        if k >= 0 and fives[k]["sess"] == r["sess"] and not last:
            f = fives[k]
            p = rows[i - 1] if i > 0 and rows[i - 1]["sess"] == r["sess"] else None
            calm = (f["cross12"] < 2) or not v["cross_filter"]
            for sd in (1, -1):
                if v["trend"]:
                    if v["live5"]:
                        raise NotImplementedError
                    trend = (f["c"] - f["vwap"]) * sd > 0 and (f["ema"] - f["vwap"]) * sd > 0
                else:
                    trend = True
                rng_ = r["h"] - r["l"]
                pat = False
                if "engulf" in v["patterns"] and p is not None:
                    if sd == 1:
                        pat |= (r["c"] > r["o"] and p["c"] < p["o"] and r["o"] <= p["c"] and r["c"] >= p["o"]
                                and abs(r["c"] - r["o"]) > abs(p["c"] - p["o"]))
                    else:
                        pat |= (r["c"] < r["o"] and p["c"] > p["o"] and r["o"] >= p["c"] and r["c"] <= p["o"]
                                and abs(r["c"] - r["o"]) > abs(p["c"] - p["o"]))
                if "reject" in v["patterns"] and rng_ > 0:
                    wick = (min(r["o"], r["c"]) - r["l"]) if sd == 1 else (r["h"] - max(r["o"], r["c"]))
                    pat |= wick >= 0.5 * rng_
                if sd == 1:
                    near = (r["l"] <= e1 + v["tol"] * atr or (p is not None and p["l"] <= p["e1"] + v["tol"] * p["atr"])
                            ) and r["c"] >= e1
                else:
                    near = (r["h"] >= e1 - v["tol"] * atr or (p is not None and p["h"] >= p["e1"] - v["tol"] * p["atr"])
                            ) and r["c"] <= e1
                if calm and trend and pat and near:
                    side = sd if side == 0 else 99
        side = 0 if side == 99 else side
        if side:
            same = [x for x in rows[max(0, i - v["swing"] + 1):i + 1] if x["sess"] == r["sess"]]
            lvl = r["h"] + tick if side == 1 else r["l"] - tick
            stp = (min(x["l"] for x in same) - tick) if side == 1 else (max(x["h"] for x in same) + tick)
            if v["min_risk_atr"] and abs(lvl - stp) < v["min_risk_atr"] * atr:
                side = 0
            sig.append((side, lvl, stp) if side else None)
        else:
            sig.append(None)
    # orders and positions
    slip, thru, rr = m["slip"], m["through"], v["rr"]
    trades, pend, pos = [], None, None
    for i, r in enumerate(rows):
        last = i == len(rows) - 1 or rows[i + 1]["sess"] != r["sess"]
        if pos is not None:
            sd, fill, st, tg = pos["side"], pos["fill"], pos["stop"], pos["tgt"]
            out = None
            if sd == 1:
                if r["o"] <= st:
                    out = (r["o"] - slip, 1)
                elif r["l"] <= st:
                    out = (st - slip, 1)
                elif r["o"] >= tg:
                    out = (r["o"], 2)
                elif r["h"] >= tg + thru:
                    out = (tg, 2)
            else:
                if r["ao"] >= st:
                    out = (r["ao"] + slip, 1)
                elif r["ah"] >= st:
                    out = (st + slip, 1)
                elif r["ao"] <= tg:
                    out = (r["ao"], 2)
                elif r["al"] <= tg - thru:
                    out = (tg, 2)
            if out is None and last:
                out = ((r["c"] - slip) if sd == 1 else (r["ac"] + slip), 3)
            if out:
                trades.append((pos["in"], i, sd, fill, st, tg, out[0], out[1]))
                pos = None
        elif pend is not None:
            s, (sd, lvl, st) = pend
            if rows[s]["sess"] != r["sess"] or i - s > v["valid"]:
                pend = None
            else:
                if (sd == 1 and r["o"] <= st) or (sd == -1 and r["ao"] >= st):
                    pend = None
                elif (sd == 1 and r["ah"] >= lvl) or (sd == -1 and r["l"] <= lvl):
                    fill = max(lvl, r["ao"]) + slip if sd == 1 else min(lvl, r["o"]) - slip
                    risk = (fill - st) * sd
                    pend = None
                    if risk > 0:
                        tg = fill + sd * rr * risk
                        out = None
                        if sd == 1 and r["l"] <= st:
                            out = (st - slip, 1)
                        elif sd == -1 and r["ah"] >= st:
                            out = (st + slip, 1)
                        elif sd == 1 and r["h"] >= tg + thru:
                            out = (tg, 2)
                        elif sd == -1 and r["al"] <= tg - thru:
                            out = (tg, 2)
                        elif last:
                            out = ((r["c"] - slip) if sd == 1 else (r["ac"] + slip), 3)
                        if out:
                            trades.append((i, i, sd, fill, st, tg, out[0], out[1]))
                        else:
                            pos = dict(side=sd, fill=fill, stop=st, tgt=tg, **{"in": i})
                elif (sd == 1 and r["l"] <= st) or (sd == -1 and r["ah"] >= st):
                    pend = None
        if pos is None and sig[i] is not None:
            pend = (i, sig[i])
    return pd.DataFrame(trades, columns=["i_in", "i_out", "side", "fill", "stop", "target", "exit", "why"])


def synthetic_walk(n_days=60, seed=3):
    """Driftless random walk, 600 one-minute bars per session, zero spread, constant volume."""
    rng = np.random.default_rng(seed)
    rows = []
    px = 2000.0
    t0 = pd.Timestamp("2026-01-05 03:30", tz="UTC")
    for d in range(n_days):
        for k in range(600):
            steps = rng.normal(0, 0.3, 10)
            path = px + np.cumsum(steps)
            o, c = px, path[-1]
            rows.append(dict(ts=t0 + pd.Timedelta(days=d, minutes=k), o=o, h=max(o, path.max()),
                             l=min(o, path.min()), c=c, v=100.0))
            px = c
    return pd.DataFrame(rows)


def main(markets):
    for market in markets:
        df = load(market)
        P = E.prepare(df, market)
        n = len(P["c"])
        print(f"\n== {market}: {n:,} one-minute bars with volume, {P['sess'].max() + 1} sessions")
        rng = np.random.default_rng(11)

        # K1 look-ahead
        cuts = np.sort(rng.choice(np.arange(n // 5, n - 10), 5, replace=False))
        bad_sig = bad_tr = 0
        tested = n_sig = n_tr = 0
        for code in ("A", "B", "M", "N", "E"):
            v = E.version(code)
            s_full = E.signals(P, v)
            t_full = E.run(P, code)
            d = df[df.v > 0].sort_values("ts").reset_index(drop=True)
            for cut in cuts:
                Pc = E.prepare(d.iloc[:cut + 1], market)
                s_cut = E.signals(Pc, v)
                k = cut - 1                       # the cut bar itself becomes a "last bar" in the truncated data
                for a, b in zip(s_full, s_cut):
                    bad_sig += not np.allclose(a[:k], b[:k], equal_nan=True)
                n_sig += int((s_full[0][:k] != 0).sum())
                t_cut = E.run(Pc, code)
                a = t_full[t_full.i_out < k][["i_in", "i_out", "side", "fill", "exit"]].reset_index(drop=True)
                b = t_cut[t_cut.i_out < k][["i_in", "i_out", "side", "fill", "exit"]].reset_index(drop=True)
                bad_tr += not (len(a) == len(b) and np.allclose(a.to_numpy(float), b.to_numpy(float)))
                n_tr += len(a)
                tested += 1
        report(f"K1 {market} look-ahead: data cut at 5 random minutes gives the same signals and trades before the cut",
               bad_sig == 0 and bad_tr == 0 and n_sig > 0 and n_tr > 0,
               f"({tested} cut x version runs, {n_sig:,} signals and {n_tr:,} trades compared; signal diffs {bad_sig}, "
               f"trade diffs {bad_tr})")

        # K2 independent re-implementation on a slice
        d = df[df.v > 0].sort_values("ts").reset_index(drop=True)
        sl = d.iloc[: min(len(d), 9000)]
        Ps = E.prepare(sl, market)
        for code in ("A", "B", "C", "F", "I", "N"):
            v = E.version(code)
            a = E.run(Ps, code)[["i_in", "i_out", "side", "fill", "stop", "target", "exit", "why"]]
            b = indep_trades(sl, market, v)
            same = len(a) == len(b) and np.allclose(a.to_numpy(float), b.to_numpy(float), rtol=0, atol=1e-6)
            report(f"K2 {market} version {code}: plain-loop re-implementation reproduces the trades",
                   same, f"({len(a)} engine trades, {len(b)} independent, {len(sl):,} bars)")

        # K3 hand checks of a long and a short trade
        t = E.run(P, "A")
        for sd in (1, -1):
            tt = t[(t.side == sd) & (t.why != 3)]
            if not len(tt):
                report(f"K3 {market} hand check ({'long' if sd == 1 else 'short'})", False, "(no trade)")
                continue
            x = tt.iloc[len(tt) // 2]
            s, i_in, i_out = int(x.sig), int(x.i_in), int(x.i_out)
            ts = pd.to_datetime(P["ts"], utc=True).tz_convert(E.MARKETS[market]["tz"])
            print(f"\nK3 {market} {'long' if sd == 1 else 'short'}: signal {ts[s]}, entry {ts[i_in]} at {x.fill:.2f}, "
                  f"stop {x.stop:.2f}, target {x.target:.2f}, exit {ts[i_out]} at {x.exit:.2f} ({E.REASONS[int(x.why)]})")
            print(f"   5-min context at signal: close {P['c5'][s]:.2f}, VWAP {P['vwap5'][s]:.2f}, EMA9 {P['ema5'][s]:.2f}, "
                  f"crosses in last hour {P['cross12'][s]:.0f}")
            print("   time              open      high      low       close     ema9(1m)  atr")
            for j in range(max(s - 5, 0), min(i_out + 2, n)):
                mark = " <signal" if j == s else (" <entry" if j == i_in else (" <exit" if j == i_out else ""))
                print(f"   {ts[j].strftime('%m-%d %H:%M')}  {P['o'][j]:9.2f} {P['h'][j]:9.2f} {P['l'][j]:9.2f} "
                      f"{P['c'][j]:9.2f} {P['ema1'][j]:9.2f} {P['atr'][j]:6.2f}{mark}")
            tick = E.MARKETS[market]["tick"]
            lows = P["l"][max(s - 4, 0):s + 1][P["sess"][max(s - 4, 0):s + 1] == P["sess"][s]]
            highs = P["h"][max(s - 4, 0):s + 1][P["sess"][max(s - 4, 0):s + 1] == P["sess"][s]]
            ok_trend = (P["c5"][s] - P["vwap5"][s]) * sd > 0 and (P["ema5"][s] - P["vwap5"][s]) * sd > 0
            ok_stop = np.isclose(x.stop, lows.min() - tick if sd == 1 else highs.max() + tick)
            lvl = P["h"][s] + tick if sd == 1 else P["l"][s] - tick
            ok_entry = (x.fill - lvl) * sd >= -1e-9 and 1 <= i_in - s <= 3
            ok_tgt = np.isclose(x.target, x.fill + 2 * (x.fill - x.stop))
            report(f"K3 {market} hand check of a {'long' if sd == 1 else 'short'} (trend, stop, entry, target)",
                   ok_trend and ok_stop and ok_entry and ok_tgt,
                   f"(trend {ok_trend}, stop {ok_stop}, entry {ok_entry}, target {ok_tgt})")

        # K4 accounting
        bad = dict(R=0, inside=0, levels=0, overlap=0)
        for code in E.VARIANTS:
            t = E.run(P, code)
            if not len(t):
                continue
            R = ((t.exit - t.fill) * t.side - t.cost) / t.risk
            bad["R"] += not np.allclose(R, t.R)
            slipm = E.MARKETS[market]["slip"]
            lo = np.minimum(P["l"][t.i_out], P["al"][t.i_out]) - slipm - 1e-9
            hi = np.maximum(P["h"][t.i_out], P["ah"][t.i_out]) + slipm + 1e-9
            bad["inside"] += int(((t.exit < lo) | (t.exit > hi)).sum())
            st = t[t.why == 1]
            bad["levels"] += int((((st.exit - st.stop) * st.side) > 1e-9).sum())
            tg = t[t.why == 2]
            bad["levels"] += int((((tg.exit - tg.target) * tg.side) < -1e-9).sum())
            bad["overlap"] += int((t.i_in.to_numpy()[1:] <= t.i_out.to_numpy()[:-1]).sum())
        report(f"K4 {market} R = (side x (exit - fill) - costs) / risk, for all 15 versions", bad["R"] == 0)
        report(f"K4 {market} every exit inside its candle's range; stops at or beyond the stop; targets at the target",
               bad["inside"] + bad["levels"] == 0, f"(outside {bad['inside']}, level errors {bad['levels']})")
        report(f"K4 {market} one position at a time", bad["overlap"] == 0)
        if market == "MCX":
            x = E.run(P, "A").iloc[0]
            buy, sell = (x.fill, x.exit) if x.side == 1 else (x.exit, x.fill)
            bv, sv = buy * 10, sell * 10
            hand = (40 + 0.000021 * (bv + sv) + 1e-6 * (bv + sv) + 0.0001 * sv + 0.00002 * bv
                    + 0.18 * (40 + 0.000021 * (bv + sv) + 1e-6 * (bv + sv))) / 10
            report("K4 MCX charges by hand equal the engine's for the first trade", np.isclose(hand, x.cost),
                   f"(Rs {hand * 10:,.2f} per lot)")

    # K5 simulator on a driftless random walk, no costs: random entries with 1:2 brackets should win about 1/3
    df = synthetic_walk()
    P = E.prepare(df, "MCX")
    fake = pd.DataFrame(dict(sess=np.repeat(np.arange(P["sess"].max() + 1), 20), risk=6.0))
    saved = dict(E.MARKETS["MCX"])
    E.MARKETS["MCX"].update(slip=0.0, through=0.0, mcx=False, commission=0.0)
    try:
        means = E.null_means(P, fake, rr=2.0, reps=200)
    finally:
        E.MARKETS["MCX"].clear()
        E.MARKETS["MCX"].update(saved)
    se = means.std()
    report("K5 random walk, no costs: random 1:2 brackets average about 0 R", abs(means.mean()) < 0.05,
           f"(mean {means.mean():+.3f} R over {len(fake)} trades x 200 runs; run-to-run sd {se:.3f})")
    print(f"\n{sum(ok for _, ok in RESULTS)}/{len(RESULTS)} checks pass")


if __name__ == "__main__":
    main(sys.argv[1:] or ["MCX"])
