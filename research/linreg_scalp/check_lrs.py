"""Checks K1-K5 (PREREGISTRATION.md section 7), run before any result. From the repository root:
    python research/linreg_scalp/check_lrs.py > research/linreg_scalp/results/checks_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rsi_adx"))
import engine_lrs as X  # noqa: E402
import check_ra as CRA  # noqa: E402  (the step-by-step ADX loop of research/rsi_adx)

RNG = np.random.default_rng(20261210)
COLS = ["signal_ts", "entry_ts", "entry", "stop", "target", "exit_ts", "exit", "reason"]


# ---- K1 ---------------------------------------------------------------------------------------------------------------------
def k1(d):
    print("K1  EMA 9/20, LinReg candles and ADX against independent calculations")
    C = d.close.to_numpy(float)
    e9 = np.empty(len(C))
    e20 = np.empty(len(C))
    e9[0] = e20[0] = C[0]
    for i in range(1, len(C)):
        e9[i] = e9[i - 1] + (C[i] - e9[i - 1]) * 2 / 10
        e20[i] = e20[i - 1] + (C[i] - e20[i - 1]) * 2 / 21
    w_ema = max(np.abs(e9 - d.ema9).max(), np.abs(e20 - d.ema20).max())
    pos = RNG.choice(np.arange(20, len(d)), 3000, replace=False)
    w_lr = 0.0
    for col in ("open", "high", "low", "close"):
        y = d[col].to_numpy(float)
        ref = np.array([np.polyval(np.polyfit(np.arange(11), y[i - 10:i + 1], 1), 10) for i in pos])
        w_lr = max(w_lr, np.abs(ref - d[f"lr_{col}"].to_numpy()[pos]).max())
    H, L = d.high.to_numpy(float), d.low.to_numpy(float)
    w_adx = np.nanmax(np.abs(CRA.adx_loop(H, L, C) - d.adx.to_numpy()))
    ok = w_ema < 1e-8 and w_lr < 1e-6 and w_adx < 1e-8
    print(f"    {len(d)} candles: largest differences EMA {w_ema:.1e}, LinReg (3,000 random candles against a least-squares "
          f"fit) {w_lr:.1e}, ADX (step-by-step loop) {w_adx:.1e}")
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


# ---- K2 ---------------------------------------------------------------------------------------------------------------------
def signals_loop(d, side, arm):
    e9, e20, adx = (d[c].to_numpy(float) for c in ("ema9", "ema20", "adx"))
    g, v = d.green.to_numpy(), d.lr_valid.to_numpy()
    ts, hm, day = d.ts.to_numpy(), d.hm.to_numpy(), d.day.to_numpy()
    out = []
    for t in range(1, len(d) - 1):
        if not (X.SIG_FIRST <= hm[t] <= X.SIG_LAST and np.datetime64(X.WIN_START) <= ts[t] < X.WIN_END_X
                and day[t + 1] == day[t]):
            continue
        s = side
        if arm == "A0":
            if (e9[t] - e20[t]) * s > 0 and (e9[t - 1] - e20[t - 1]) * s <= 0:
                out.append(t)
            continue
        if not (e9[t] - e20[t]) * s > 0:
            continue
        if not (v[t] and v[t - 1] and (g[t] if s == 1 else not g[t]) and (not g[t - 1] if s == 1 else g[t - 1])):
            continue
        if arm == "A2" and not adx[t] > 20:
            continue
        if arm == "A2b" and not adx[t] > 25:
            continue
        out.append(t)
    return out


def synth(n_days, seed):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2025-02-03", periods=n_days)
    ts = pd.DatetimeIndex([dd + pd.Timedelta(minutes=555 + 3 * k) for dd in days for k in range(120)])
    n = len(ts)
    d = pd.DataFrame(dict(ts=ts, day=ts.normalize(), hm=ts.hour * 100 + ts.minute,
                          ema9=100 + rng.choice([-1.0, 0.0, 1.0], n), ema20=np.full(n, 100.0),
                          green=rng.random(n) < 0.5, lr_valid=rng.random(n) > 0.02,
                          adx=rng.choice([15.0, 20.0, 22.0, 25.0, 30.0], n)))
    d["green"] &= d.lr_valid
    return d


def k2(d):
    print("K2  signal detection: hand-built cases, random series and the real data against a scalar loop")
    s = synth(1, 1)
    s["ema9"], s["green"], s["lr_valid"], s["adx"] = 99.0, False, True, 30.0
    at = {hm: i for i, hm in enumerate(s.hm)}
    i = at[1000]
    s.loc[i - 1:i + 3, "ema9"] = 101.0
    s.loc[i:i + 3, "green"] = True          # turns green at 10:00 in an uptrend (ema9 crossed above at 09:57)
    j = at[1100]
    s.loc[j - 2:j + 3, "ema9"] = 101.0
    s.loc[j:j + 3, "green"] = True
    s.loc[j, "adx"] = 22.0                   # ADX 22: passes A2, not A2b
    k = at[1200]
    s.loc[k:k + 3, "green"] = True           # green turn but EMA 9 below EMA 20: no long
    m = at[1448]
    s.loc[m:m + 1, "ema9"] = 101.0
    s.loc[m:m + 1, "green"] = True           # cross and green turn at 14:48: after the last allowed signal candle
    got = {a: [int(v) for v in X.signals(s, 1, a)] for a in X.ARMS}
    want = {"A0": [i - 1, j - 2], "A1": [i, j], "A2": [i, j], "A2b": [i]}
    ok = got == want
    print(f"    long signals by arm: {got} expected {want} {'ok' if ok else 'MISMATCH'}")
    bad = 0
    for seed in range(30):
        r = synth(3, 100 + seed)
        for side in (1, -1):
            for a in X.ARMS:
                bad += list(X.signals(r, side, a)) != signals_loop(r, side, a)
    real = sum(list(X.signals(d, side, a)) != signals_loop(d, side, a) for side in (1, -1) for a in X.ARMS)
    ok &= bad == 0 and real == 0
    print(f"    30 random series x 2 sides x 4 arms: {bad} differences; the real data, every arm and side: {real}")
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


# ---- K4 -----------------------------------------------------------------------------------------------------------------------
def trades_loop(d, side, arm, mode):
    O, H, L, C = (d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    g, v = d.green.to_numpy(), d.lr_valid.to_numpy()
    ts, day = d.ts.to_numpy(), d.day.to_numpy()
    out, busy = [], -1
    for t in signals_loop(d, side, arm):
        if t < busy:
            continue
        j0 = t + 1
        e = O[j0]
        s = min(L[t - 4:t + 1]) if side == 1 else max(H[t - 4:t + 1])
        if side * (e - s) <= 0:
            continue
        tg = e + side * 2 * abs(e - s)
        last = j0
        while last + 1 < len(d) and day[last + 1] == day[j0]:
            last += 1
        flag, res = False, None
        for jx in range(j0, last + 1):
            if jx > j0:
                if mode == "X2" and flag:
                    res = (O[jx], "signal", jx)
                elif (O[jx] <= s) if side == 1 else (O[jx] >= s):
                    res = (O[jx], "stop", jx)
                elif mode == "X1" and ((O[jx] >= tg) if side == 1 else (O[jx] <= tg)):
                    res = (O[jx], "target", jx)
                if res:
                    break
            if (L[jx] <= s) if side == 1 else (H[jx] >= s):
                res = (s, "stop", jx)
            elif mode == "X1" and ((H[jx] >= tg) if side == 1 else (L[jx] <= tg)):
                res = (tg, "target", jx)
            elif jx == last:
                res = (C[jx], "time", jx)
            if res:
                break
            if mode == "X2":
                flag = (v[jx] and not g[jx]) if side == 1 else bool(g[jx])
        px, why, xi = res
        out.append((ts[t], ts[j0], e, s, tg, ts[xi], px, why))
        busy = xi
    return pd.DataFrame(out, columns=COLS)


def same(a, b):
    if len(a) != len(b):
        return False
    if not len(a):
        return True
    a, b = a[COLS].reset_index(drop=True), b[COLS].reset_index(drop=True)
    num = ["entry", "stop", "target", "exit"]
    return bool((a.drop(columns=num) == b.drop(columns=num)).all().all() and np.allclose(a[num], b[num], rtol=1e-12))


def k4(d):
    print("K4  trades against a candle-by-candle loop (every arm, both sides, both exits)")
    n, bad, by = 0, 0, {}
    for side in (1, -1):
        for a in X.ARMS:
            for mode in ("X1", "X2"):
                e, _ = X.trades(d, side, a, mode, 0.0005)
                r = trades_loop(d, side, a, mode)
                n += len(r)
                bad += not same(e, r)
                for why in r.reason:
                    by[why] = by.get(why, 0) + 1
    ok = bad == 0
    print(f"    {n} trades ({', '.join(f'{k} {v}' for k, v in sorted(by.items()))}): {bad} cells differ")
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


# ---- K3 -----------------------------------------------------------------------------------------------------------------------
def k3(d):
    print("K3  no look-ahead: data cut at random times; trades finished by the cut must be unchanged")
    days = pd.DatetimeIndex(sorted(d.day[d.ts >= X.WIN_START].unique()))[5:-3]
    checked, bad, extra = 0, 0, 0
    cuts = [pd.Timestamp(x) + (pd.Timedelta(hours=14, minutes=31) if i % 2 else pd.Timedelta(hours=15, minutes=30))
            for i, x in enumerate(RNG.choice(days, 8, replace=False))]
    for cut in cuts:
        p_ = X.load(end=cut)
        for side in (1, -1):
            for a in X.ARMS:
                for mode in ("X1", "X2"):
                    f, _ = X.trades(d, side, a, mode, 0.0005)
                    p, _ = X.trades(p_, side, a, mode, 0.0005)
                    done = f[pd.to_datetime(f.exit_ts) + pd.Timedelta(minutes=3) <= cut]
                    q = p[p.signal_ts.isin(done.signal_ts)] if len(p) else p
                    checked += len(done)
                    bad += not same(done, q)
                    if len(p):
                        fin = p[pd.to_datetime(p.exit_ts) + pd.Timedelta(minutes=3) <= cut]
                        extra += int((~fin.signal_ts.isin(f.signal_ts)).sum())
    ok = bad == 0 and extra == 0 and checked > 0
    print(f"    {len(cuts)} cuts (half at 14:31, half after the session): {checked} finished trades compared, {bad} cells "
          f"differ, {extra} finished trades only in the cut data")
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


# ---- K5 -----------------------------------------------------------------------------------------------------------------------
def k5(d):
    print("K5  printed trades for checking by hand (A2, exit X1)")
    for side in (1, -1):
        tr, _ = X.trades(d, side, "A2", "X1", 0.0005)
        for r in tr.head(2).itertuples():
            t = r.entry_i - 1
            row, prev = d.iloc[t], d.iloc[t - 1]
            print(f"  {'long ' if side == 1 else 'short'} signal {pd.Timestamp(r.signal_ts):%Y-%m-%d %H:%M}: EMA9 "
                  f"{row.ema9:.2f} vs EMA20 {row.ema20:.2f} | LinReg candle {'green' if prev.green else 'red'} -> "
                  f"{'green' if row.green else 'red'} (O {row.lr_open:.2f} C {row.lr_close:.2f}) | ADX {row.adx:.1f} | "
                  f"lows/highs of last 5: stop {r.stop:.2f}")
            print(f"      entry {pd.Timestamp(r.entry_ts):%H:%M} at {r.entry:.2f}, target {r.target:.2f} -> {r.reason} "
                  f"{pd.Timestamp(r.exit_ts):%H:%M} at {r.exit:.2f} ({r.gross * 100:+.3f}% before costs)")
    print("  30 October 2026 (the chart's day), A2 X1:")
    for side in (1, -1):
        tr, _ = X.trades(d, side, "A2", "X1", 0.0005)
        day = tr[pd.to_datetime(tr.entry_ts).dt.normalize() == "2026-10-30"]
        for r in day.itertuples():
            print(f"    {'long ' if side == 1 else 'short'} entry {pd.Timestamp(r.entry_ts):%H:%M} at {r.entry:.2f}, stop "
                  f"{r.stop:.2f}, target {r.target:.2f} -> {r.reason} {pd.Timestamp(r.exit_ts):%H:%M} at {r.exit:.2f} "
                  f"({r.gross * 100:+.3f}%)")
    print()


def main():
    d = X.load()
    res = [k1(d), k2(d), k3(d), k4(d)]
    k5(d)
    print("All checks pass." if all(res) else "SOME CHECKS FAILED.")


if __name__ == "__main__":
    main()
