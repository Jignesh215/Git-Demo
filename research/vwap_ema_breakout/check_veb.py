"""Checks K1-K5 (PREREGISTRATION.md section 8), run before any result. From the repository root:
    python research/vwap_ema_breakout/check_veb.py > research/vwap_ema_breakout/results/checks_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_veb as X  # noqa: E402

MB = X.MB
RNG = np.random.default_rng(20261210)
SIDES, MODES = (1, -1), ("X1", "X2")
COLS = ["signal_ts", "entry_ts", "entry", "stop", "target", "exit_ts", "exit", "reason", "at_open"]


# ---- K1: indicators -------------------------------------------------------------------------------------------------------
def loops(x):
    """VWAP, EMA 9/20, RSI 14, previous 12-candle high/low and 5-candle average volume, one candle at a time."""
    n = len(x)
    H, L, C, V, day = (x[c].to_numpy() for c in ("high", "low", "close", "volume", "day"))
    out = {k: np.full(n, np.nan) for k in ("vwap", "ema9", "ema20", "rsi", "ph12", "pl12", "vavg5")}
    cv = cpv = 0.0
    e9 = e20 = None
    au = ad = 0.0
    for i in range(n):
        if i == 0 or day[i] != day[i - 1]:
            cv = cpv = 0.0
        cv += V[i]
        cpv += (H[i] + L[i] + C[i]) / 3 * V[i]
        out["vwap"][i] = cpv / cv if cv > 0 else np.nan
        e9 = C[i] if e9 is None else e9 + (C[i] - e9) * 2 / 10
        e20 = C[i] if e20 is None else e20 + (C[i] - e20) * 2 / 21
        out["ema9"][i], out["ema20"][i] = e9, e20
        if i:
            ch = C[i] - C[i - 1]
            au += (max(ch, 0.0) - au) / 14
            ad += (max(-ch, 0.0) - ad) / 14
            out["rsi"][i] = 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)
        if i >= 12:
            out["ph12"][i], out["pl12"][i] = max(H[i - 12:i]), min(L[i - 12:i])
        if i >= 5:
            out["vavg5"][i] = sum(V[i - 5:i]) / 5
    return out


def k1(d):
    print("K1  indicators against step-by-step loops (each contract's own bars)")
    worst, n_rows = {}, 0
    contracts = sorted(d.contract.unique())
    pick = sorted(set(RNG.choice(contracts, 5, replace=False)) | {"2025-04-24"})
    for e in pick:
        x = MB._prep(pd.read_parquet(MB.DM / f"NIFTY_{e}.parquet")[["ts", "open", "high", "low", "close", "volume"]], None)
        ref = loops(x)
        ref = pd.DataFrame(ref).assign(ts=x.ts.to_numpy())
        eng = d[d.contract == e]
        m = eng.merge(ref, on="ts", suffixes=("", "_ref"))
        n_rows += len(m)
        for k in ("vwap", "ema9", "ema20", "rsi", "ph12", "pl12", "vavg5"):
            worst[k] = max(worst.get(k, 0.0), float(np.nanmax(np.abs(m[k] - m[f"{k}_ref"]))))
    ok = all(v < 1e-6 for v in worst.values())
    print(f"    contracts {', '.join(pick)}; {n_rows} window bars; largest differences: "
          + ", ".join(f"{k} {v:.1e}" for k, v in worst.items()))
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


# ---- K2: signals ------------------------------------------------------------------------------------------------------------
def signals_loop(d, side, arm):
    O, H, L, C, V = (d[c].to_numpy(float) for c in ("open", "high", "low", "close", "volume"))
    vw, e9, e20, r, va = (d[c].to_numpy(float) for c in ("vwap", "ema9", "ema20", "rsi", "vavg5"))
    lv = d[("ph1" if side == 1 else "pl1") if arm == "A2p" else ("ph12" if side == 1 else "pl12")].to_numpy(float)
    ts, hm, day = d.ts.to_numpy(), d.hm.to_numpy(), d.day.to_numpy()
    lag = 1 if arm == "A2n" else 2
    out = []
    for t in range(len(d) - lag):
        if not (X.SIG_FIRST <= hm[t] <= X.SIG_LAST and np.datetime64(X.WIN_START) <= ts[t] < X.WIN_END_X):
            continue
        if day[t + lag] != day[t]:
            continue
        s = side
        if not ((C[t] - O[t]) * s > 0 and (C[t] - lv[t]) * s > 0):
            continue
        if arm != "A2n" and not (C[t + 1] - lv[t]) * s > 0:
            continue
        if arm != "A0" and not ((C[t] - vw[t]) * s > 0 and (e9[t] - e20[t]) * s > 0):
            continue
        if arm in ("A2", "A2n", "A2p", "A3") and not V[t] > va[t]:
            continue
        if arm == "A3" and not (r[t] - 50) * s > 0:
            continue
        out.append(t)
    return out


def synth(n_days=6, seed=0):
    """Random 5-minute sessions whose indicator columns sit near every threshold."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2025-03-03", periods=n_days)
    ts = pd.DatetimeIndex([dd + pd.Timedelta(minutes=555 + 5 * k) for dd in days for k in range(72)])
    n = len(ts)
    base = 100 + rng.choice([-1, 0, 1], n)
    d = pd.DataFrame(dict(ts=ts, day=ts.normalize(), hm=ts.hour * 100 + ts.minute,
                          open=base + rng.choice([-0.5, 0, 0.5], n), close=base + rng.choice([-0.5, 0, 0.5], n),
                          volume=rng.choice([90, 100, 110], n).astype(float)))
    d["high"] = np.maximum(d.open, d.close) + rng.choice([0, 0.5], n)
    d["low"] = np.minimum(d.open, d.close) - rng.choice([0, 0.5], n)
    for c in ("vwap", "ema9", "ema20", "ph12", "pl12", "ph1", "pl1"):
        d[c] = 100 + rng.choice([-1, -0.5, 0, 0.5, 1], n)
    d["rsi"] = rng.choice([45, 50, 55], n).astype(float)
    d["vavg5"] = rng.choice([95, 100, 105], n).astype(float)
    return d


def k2(d):
    print("K2  signal detection: hand-built cases, random series and the real data against a scalar loop")
    ok = True
    # hand-built session: every condition true at 10:00, then one condition broken at a time
    s = synth(1, 1)
    s[["open", "close", "high", "low"]] = 100.0
    s[["vwap", "ema20", "ph12", "ph1", "pl12", "pl1"]] = 101.0
    s["ema9"], s["volume"], s["vavg5"], s["rsi"] = 102.0, 100.0, 100.0, 60.0
    at = {hm: i for i, hm in enumerate(s.hm)}

    def breakout(hm, close=103.0, hold=103.0):
        i = at[hm]
        s.loc[i, ["open", "close", "high", "low", "volume"]] = [101.5, close, close, 101.4, 150.0]
        s.loc[i + 1, ["open", "close", "high", "low"]] = [close, hold, max(close, hold), min(close, hold)]
        return i

    cases = {}
    cases["all true at 10:00"] = breakout(1000)
    cases["next candle falls back (10:30)"] = breakout(1030, hold=100.5)
    i = breakout(1100)
    s.loc[i, "vwap"] = 104.0
    cases["close below VWAP (11:00)"] = i
    i = breakout(1130)
    s.loc[i, "volume"] = 100.0
    cases["volume not rising (11:30)"] = i
    i = breakout(1200)
    s.loc[i, "rsi"] = 45.0
    cases["RSI 45 (12:00)"] = i
    i = breakout(1230, close=101.6, hold=101.6)
    s.loc[i, "ph1"] = 101.0
    s.loc[i, "ph12"] = 102.0
    cases["above the previous candle's high only (12:30)"] = i
    cases["too early (09:25)"] = breakout(925)
    cases["last allowed (14:30)"] = breakout(1430)
    cases["too late (14:35)"] = breakout(1435)
    want = {"all true at 10:00": "A0 A1 A2 A2n A2p A3", "next candle falls back (10:30)": "A2n",
            "close below VWAP (11:00)": "A0", "volume not rising (11:30)": "A0 A1", "RSI 45 (12:00)": "A0 A1 A2 A2n A2p",
            "above the previous candle's high only (12:30)": "A2p", "too early (09:25)": "",
            "last allowed (14:30)": "A0 A1 A2 A2n A2p A3", "too late (14:35)": ""}
    got = {a: set(X.signals(s, 1, a)[0]) for a in X.ARMS}
    for name, i in cases.items():
        arms = " ".join(a for a in X.ARMS if i in got[a])
        good = arms == want[name]
        ok &= good
        print(f"    {name:46s} signals in: {arms or '-':22s} {'ok' if good else 'MISMATCH, expected ' + want[name]}")
    entry_ok = all((X.signals(s, 1, a)[1] - X.signals(s, 1, a)[0] == (1 if a == "A2n" else 2)).all() for a in X.ARMS)
    ok &= entry_ok
    print(f"    entry two candles after the breakout (one for A2n): {'ok' if entry_ok else 'MISMATCH'}")
    bad = 0
    for seed in range(40):
        r = synth(5, 100 + seed)
        for side in SIDES:
            for a in X.ARMS:
                bad += list(X.signals(r, side, a)[0]) != signals_loop(r, side, a)
    real = sum(list(X.signals(d, side, a)[0]) != signals_loop(d, side, a) for side in SIDES for a in X.ARMS)
    ok &= bad == 0 and real == 0
    print(f"    40 random multi-session series x 2 sides x 6 arms: {bad} differences; the real futures data, every arm "
          f"and side: {real} differences")
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


# ---- K4 reference: the whole futures trade, candle by candle -----------------------------------------------------------
def trades_loop(d, side, arm, mode):
    O, H, L, C = (d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    cond = X.exit_condition(d, side)
    ts, day = d.ts.to_numpy(), d.day.to_numpy()
    lag = 1 if arm == "A2n" else 2
    out, busy = [], -1
    for t in signals_loop(d, side, arm):
        if t < busy:
            continue
        j0 = t + lag
        e, s = O[j0], (L[t] if side == 1 else H[t])
        if side * (e - s) <= 0:
            continue
        tg = e + side * 2 * abs(e - s)
        last = j0
        while last + 1 < len(d) and day[last + 1] == day[j0]:
            last += 1
        flag, res = False, None
        for j in range(j0, last + 1):
            if j > j0:
                if mode == "X2" and flag:
                    res = (O[j], "signal", j, True)
                elif (O[j] <= s) if side == 1 else (O[j] >= s):
                    res = (O[j], "stop", j, True)
                elif mode == "X1" and ((O[j] >= tg) if side == 1 else (O[j] <= tg)):
                    res = (O[j], "target", j, True)
                if res:
                    break
            if (L[j] <= s) if side == 1 else (H[j] >= s):
                res = (s, "stop", j, False)
            elif mode == "X1" and ((H[j] >= tg) if side == 1 else (L[j] <= tg)):
                res = (tg, "target", j, False)
            elif j == last:
                res = (C[j], "time", j, False)
            if res:
                break
            if mode == "X2":
                flag = bool(cond[j])
        px, why, xi, at_open = res
        out.append((ts[t], ts[j0], e, s, tg, ts[xi], px, why, at_open))
        busy = xi
    return pd.DataFrame(out, columns=COLS)


def same(a, b, cols=COLS):
    if len(a) != len(b):
        return False
    if not len(a):
        return True
    a, b = a[cols].reset_index(drop=True), b[cols].reset_index(drop=True)
    num = [c for c in ("entry", "stop", "target", "exit") if c in cols]
    rest = [c for c in cols if c not in num]
    return bool((a[rest] == b[rest]).all().all() and np.allclose(a[num], b[num], rtol=1e-12))


def raw_option(expiry, strike, typ):
    o = pd.read_parquet(X.OPT_DIR / f"opt_{expiry}.parquet")
    o["ts"] = o.ts.dt.tz_localize(None)
    o = o[(o.strike == strike) & (o.type == typ)]
    return o[(o.ts.dt.minute % 5 == 0) & ((o.ts.dt.hour * 100 + o.ts.dt.minute) >= 915)].set_index("ts").sort_index()


def k4(d, opt):
    print("K4  exits and option prices")
    n_tr, bad, by = 0, 0, {}
    for side in SIDES:
        for a in X.ARMS:
            for mode in MODES:
                e, _ = X.trades(d, side, a, mode, 0.0005)
                r = trades_loop(d, side, a, mode)
                n_tr += len(r)
                bad += not same(e, r)
                for why in r.reason:
                    by[why] = by.get(why, 0) + 1
    print(f"    futures: {n_tr} trades (every arm, side and exit) against a candle-by-candle loop "
          f"({', '.join(f'{k} {v}' for k, v in sorted(by.items()))}): {bad} cells differ")
    ok = bad == 0
    # option prices against the raw files, read independently
    tr = pd.concat([X.trades(d, s, "A2", m, 0.0005)[0] for s in SIDES for m in MODES], ignore_index=True)
    ot, _ = X.option_trades(tr, opt, 0.005)
    sample = ot.sample(min(60, len(ot)), random_state=7)
    mism = 0
    spot = pd.read_parquet(X.OPT_DIR / "NIFTY_5m.parquet")
    spot["ts"] = spot.ts.dt.tz_localize(None)
    spot = spot.set_index("ts").open
    for r in sample.itertuples():
        day = pd.Timestamp(r.entry_ts).normalize()
        exp = min(f.stem[4:] for f in X.OPT_DIR.glob("opt_*.parquet") if f.stem[4:] > day.strftime("%Y-%m-%d"))
        k = round(spot[pd.Timestamp(r.entry_ts)] / 50) * 50
        o = raw_option(exp, k, "CE" if r.side == 1 else "PE")
        buy = o.open.get(pd.Timestamp(r.entry_ts))
        xt = pd.Timestamp(r.exit_ts)
        if r.at_open:
            sell = o.open.get(xt, o.close[o.index < xt].iloc[-1])
        else:
            sell = o.close.get(xt, o.close[o.index <= xt].iloc[-1])
        mism += not (exp == r.expiry and k == r.strike and np.isclose(buy, r.premium) and np.isclose(sell, r.sell))
    print(f"    options: {len(sample)} random option trades re-priced from the raw files (expiry, strike, buy, sell): "
          f"{mism} differ")
    ok &= mism == 0
    # the random-entry tables give the same prices as the trades (buys, and sells at a candle's close)
    tabs = {1: X.option_tables(d, opt, "CE"), -1: X.option_tables(d, opt, "PE")}
    j = ot.join(tr[["entry_i", "exit_i"]], on="trade")
    tb = np.array([tabs[s][0][i] for s, i in zip(j.side, j.entry_i)])
    cl = j[~j.at_open]
    ts_ = np.array([tabs[s][1][i, x - i] for s, i, x in zip(cl.side, cl.entry_i, cl.exit_i)])
    t_ok = np.allclose(tb, j.premium) and np.allclose(ts_, cl.sell)
    ok &= t_ok
    print(f"    random-entry tables reproduce {len(j)} buy prices and {len(cl)} sell-at-close prices: "
          f"{'yes' if t_ok else 'NO'}")
    corr = np.corrcoef(ot.gross[ot.side == 1], ot.fut_gross[ot.side == 1])[0, 1]
    print(f"    sanity: call returns move with the futures (correlation {corr:.2f} over {(ot.side == 1).sum()} call trades)")
    ok &= corr > 0.5
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


# ---- K3: no look-ahead ----------------------------------------------------------------------------------------------------
def k3(d):
    print("K3  no look-ahead: data cut at random times; trades finished by the cut must be unchanged (futures and options)")
    days = pd.DatetimeIndex(sorted(d.day[d.ts >= X.WIN_START].unique()))[:-3]
    full_opt = None
    checked, bad, extra, o_checked, o_bad = 0, 0, 0, 0, 0
    cuts = [pd.Timestamp(x) + (pd.Timedelta(hours=14, minutes=40) if i % 2 else pd.Timedelta(hours=15, minutes=30))
            for i, x in enumerate(RNG.choice(days, 6, replace=False))]
    for cut in cuts:
        part = X.futures_frame(end=cut)
        popt = X.Options(end=cut)
        for side in SIDES:
            for a in ("A0", "A2", "A2n"):
                for mode in MODES:
                    f, _ = X.trades(d, side, a, mode, 0.0005)
                    p, _ = X.trades(part, side, a, mode, 0.0005)
                    done = f[pd.to_datetime(f.exit_ts) + pd.Timedelta(minutes=5) <= cut]
                    q = p[p.entry_ts.isin(done.entry_ts)] if len(p) else p
                    checked += len(done)
                    bad += not same(done, q)
                    if len(p):
                        extra += int((~p.entry_ts.isin(f.entry_ts)).sum())
                    if a == "A2" and len(done):
                        if full_opt is None:
                            full_opt = X.Options()
                        of, _ = X.option_trades(done.reset_index(drop=True), full_opt, 0.005)
                        op, _ = X.option_trades(q.reset_index(drop=True), popt, 0.005)
                        o_checked += len(of)
                        o_bad += not (len(of) == len(op) and np.allclose(of[["premium", "sell"]], op[["premium", "sell"]]))
    print(f"    {len(cuts)} cuts (3 at 14:40, 3 at session end): {checked} finished futures trades compared, {bad} cells "
          f"differ, {extra} trades only in the cut data; {o_checked} option trades compared, {o_bad} cells differ")
    ok = bad == 0 and extra == 0 and o_bad == 0 and checked > 0
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


# ---- K5: printed trades ---------------------------------------------------------------------------------------------------
def k5(d, opt):
    print("K5  printed trades for checking by hand (A2 long, exit X1: the image's call buy)")
    tr, _ = X.trades(d, 1, "A2", "X1", 0.0005)
    ot, _ = X.option_trades(tr, opt, 0.005)
    for r in tr.head(4).itertuples():
        t = r.entry_i - 2
        row = d.iloc[t]
        o = ot[ot.trade == r.Index].iloc[0]
        print(f"  breakout {pd.Timestamp(row.ts):%Y-%m-%d %H:%M}: O {row.open:.2f} C {row.close:.2f} | previous 12-candle high "
              f"{row.ph12:.2f} | VWAP {row.vwap:.2f} | EMA9 {row.ema9:.2f} > EMA20 {row.ema20:.2f} | volume {row.volume:.0f} vs "
              f"5-candle avg {row.vavg5:.0f} | next close {d.close.iloc[t + 1]:.2f}")
        print(f"    futures: entry {pd.Timestamp(r.entry_ts):%H:%M} at {r.entry:.2f}, stop {r.stop:.2f}, target {r.target:.2f} -> "
              f"{r.reason} {pd.Timestamp(r.exit_ts):%H:%M} at {r.exit:.2f} ({r.gross * 100:+.3f}% before costs)")
        print(f"    option: {o.type} {o.strike:.0f} expiring {o.expiry} ({o.dte} days): bought {o.premium:.2f}, sold "
              f"{o.sell:.2f} at the candle's {'open' if o.at_open else 'close'} ({o.gross * 100:+.2f}% before costs)")
    r = tr.iloc[0]
    o = ot.iloc[0]
    print(f"  candles of the first trade, futures (O H L C) and the option's open/close:")
    s = opt.series[(o.expiry, o.strike, o.type)]
    for i in range(int(r.entry_i), int(r.exit_i) + 1):
        tsi = pd.Timestamp(d.ts.iloc[i])
        so = s.loc[tsi] if tsi in s.index else None
        print(f"    {tsi:%H:%M}  {d.open.iloc[i]:.2f} {d.high.iloc[i]:.2f} {d.low.iloc[i]:.2f} {d.close.iloc[i]:.2f}  | "
              f"option {'%.2f / %.2f' % (so.open, so.close) if so is not None else 'no candle'}")
    print()


def main():
    d = X.futures_frame()
    opt = X.Options()
    res = [k1(d), k2(d), k3(d), k4(d, opt)]
    k5(d, opt)
    print("All checks pass." if all(res) else "SOME CHECKS FAILED.")


if __name__ == "__main__":
    main()
