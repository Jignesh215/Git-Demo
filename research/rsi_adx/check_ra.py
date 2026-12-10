"""Checks K1-K5 (PREREGISTRATION.md section 7), run before any result. From the repository root:
    python research/rsi_adx/check_ra.py > research/rsi_adx/results/checks_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_ra as X  # noqa: E402

RNG = np.random.default_rng(20261210)
SIDES, ARMS, MODES = (-1, 1), ("R0", "R1", "R2"), ("X1", "X2")
COLS = ["signal_ts", "entry_ts", "entry", "stop", "target", "exit_ts", "exit", "reason"]


# ---- K1: indicators, step by step ---------------------------------------------------------------------------------------
def rsi_loop(c, n=14):
    """The engine's recursion one candle at a time (averages start at 0 on the first candle)."""
    out, au, ad = np.full(len(c), np.nan), 0.0, 0.0
    for i in range(1, len(c)):
        ch = c[i] - c[i - 1]
        au += (max(ch, 0.0) - au) / n
        ad += (max(-ch, 0.0) - ad) / n
        out[i] = 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)
    return out


def rsi_textbook(c, n=14):
    """Wilder's original: averages seeded with the simple mean of the first n changes."""
    ch = np.diff(c)
    g, l_ = np.maximum(ch, 0), np.maximum(-ch, 0)
    out = np.full(len(c), np.nan)
    ag, al = g[:n].mean(), l_[:n].mean()
    out[n] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    for i in range(n + 1, len(c)):
        ag, al = (ag * (n - 1) + g[i - 1]) / n, (al * (n - 1) + l_[i - 1]) / n
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def dm_tr(H, L, C, i):
    tr = max(H[i] - L[i], abs(H[i] - C[i - 1]), abs(L[i] - C[i - 1]))
    up, dn = H[i] - H[i - 1], L[i - 1] - L[i]
    return tr, (up if up > dn and up > 0 else 0.0), (dn if dn > up and dn > 0 else 0.0)


def dx_of(p, m, tr):
    if tr <= 0:
        return 0.0
    pdi, ndi = 100 * p / tr, 100 * m / tr
    return 100 * abs(pdi - ndi) / (pdi + ndi) if pdi + ndi > 0 else 0.0


def adx_loop(H, L, C, n=14):
    """The engine's recursion one candle at a time (every average starts on the first candle)."""
    out = np.full(len(C), np.nan)
    atr, ps, ns, a = H[0] - L[0], 0.0, 0.0, None
    for i in range(len(C)):
        if i:
            tr, p, m = dm_tr(H, L, C, i)
            atr, ps, ns = atr + (tr - atr) / n, ps + (p - ps) / n, ns + (m - ns) / n
        dx = dx_of(ps, ns, atr)
        a = dx if a is None else a + (dx - a) / n
        out[i] = a
    return out


def adx_textbook(H, L, C, n=14):
    """Wilder's original: running sums seeded with the first n values, ADX seeded with the mean of the first n DX."""
    N = len(C)
    trs = np.zeros(N)
    pd_, nd_ = np.zeros(N), np.zeros(N)
    for i in range(1, N):
        trs[i], pd_[i], nd_[i] = dm_tr(H, L, C, i)
    dx = np.full(N, np.nan)
    T, P, M = trs[1:n + 1].sum(), pd_[1:n + 1].sum(), nd_[1:n + 1].sum()
    for i in range(n, N):
        if i > n:
            T, P, M = T - T / n + trs[i], P - P / n + pd_[i], M - M / n + nd_[i]
        dx[i] = dx_of(P, M, T)
    out = np.full(N, np.nan)
    out[2 * n - 1] = dx[n:2 * n].mean()
    for i in range(2 * n, N):
        out[i] = (out[i - 1] * (n - 1) + dx[i]) / n
    return out


def k1(samples):
    print("K1  RSI(14) and ADX(14) against step-by-step loops")
    worst = dict(rsi_loop=0.0, adx_loop=0.0, rsi_book=0.0, adx_book=0.0)
    flips = 0
    for tf, sym, d in samples:
        H, L, C = (d[c].to_numpy(float) for c in ("high", "low", "close"))
        r, a = X.rsi(C), X.adx(H, L, C)
        w = d.ts.to_numpy() >= np.datetime64(X.WIN_START)
        worst["rsi_loop"] = max(worst["rsi_loop"], np.nanmax(np.abs(r - rsi_loop(C))))
        worst["adx_loop"] = max(worst["adx_loop"], np.nanmax(np.abs(a - adx_loop(H, L, C))))
        rb, ab = rsi_textbook(C), adx_textbook(H, L, C)
        worst["rsi_book"] = max(worst["rsi_book"], np.nanmax(np.abs(r - rb)[w]))
        worst["adx_book"] = max(worst["adx_book"], np.nanmax(np.abs(a - ab)[w]))
        alt = d.copy()
        alt["rsi"], alt["adx"] = rb, ab
        for side in SIDES:
            for arm in ARMS:
                flips += len(set(X.signals(d, tf, side, arm)) ^ set(X.signals(alt, tf, side, arm)))
    print(f"    {len(samples)} instruments (daily and hourly). Largest difference from the engine's own recursion run "
          f"step by step: RSI {worst['rsi_loop']:.1e}, ADX {worst['adx_loop']:.1e}.")
    print(f"    Against Wilder's original seeding, inside the window: RSI {worst['rsi_book']:.1e}, ADX "
          f"{worst['adx_book']:.1e} points; signals that differ: {flips}.")
    ok = max(worst["rsi_loop"], worst["adx_loop"]) < 1e-9 and max(worst["rsi_book"], worst["adx_book"]) < 1e-3 and not flips
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


# ---- K2: signals on hand-built series ---------------------------------------------------------------------------------
def synth_daily(rsi, adx, start="2024-11-20"):
    ts = pd.bdate_range(start, periods=len(rsi))
    d = pd.DataFrame(dict(ts=ts, rsi=np.asarray(rsi, float), adx=np.asarray(adx, float)))
    d.attrs.update(i0=int(np.searchsorted(ts.values, np.datetime64(X.WIN_START))), iend=len(d) - 1)
    return d


def synth_hourly(rsi, adx, valid=None, start="2025-01-01"):
    n = len(rsi)
    days = pd.bdate_range(start, periods=n // 6 + 1)
    k = np.arange(n)
    day = days[k // 6]
    ts = day + pd.to_timedelta(9 * 60 + 15 + 60 * (k % 6), unit="m")
    d = pd.DataFrame(dict(ts=ts, day=day, rsi=np.asarray(rsi, float), adx=np.asarray(adx, float)))
    d["hm"] = d.ts.dt.hour * 100 + d.ts.dt.minute
    d["valid"] = True if valid is None else valid
    return d


def signals_loop(d, tf, side, arm):
    R, A, ts = d.rsi.to_numpy(), d.adx.to_numpy(), d.ts.to_numpy()
    out = []
    for t in range(10, len(d) - 1):
        if not (A[t] < 25 and A[t - 1] >= 25):
            continue
        if arm != "R0" and not (R[t] < 70 if side == -1 else R[t] > 30):
            continue
        if arm == "R2":
            past = [R[t - k] for k in range(1, 11) if not np.isnan(R[t - k])]
            if not any((v > 70) if side == -1 else (v < 30) for v in past):
                continue
        if not (np.datetime64(X.WIN_START) <= ts[t] < X.WIN_END_X):
            continue
        if tf == "T1":
            if not (d.attrs["i0"] <= t < d.attrs["iend"]):
                continue
        elif not (d.day.iloc[t + 1] == d.day.iloc[t] and d.valid.iloc[t] and d.valid.iloc[t + 1]
                  and d.hm.iloc[t] <= X.T2_LAST_SIGNAL):
            continue
        out.append(t)
    return out


def k2():
    print("K2  signal detection on hand-built series")
    ok = True
    n = 120
    rsi, adx = np.full(n, 50.0), np.full(n, 30.0)
    adx[11] = 24                     # a cross on 5 Dec 2024, before the window: ignored
    adx[16], rsi[16] = 24, 65        # a cross with RSI 65: R0 and R1 on both sides
    adx[17] = 24                     # still below 25: no new cross
    adx[29], adx[30], rsi[30] = 25.0, 24.9, 75  # 25.0 counts as "at or above": a cross at 30; RSI 75 blocks the short
    adx[42], adx[43], rsi[43] = 25.0, 24.0, 25  # a cross at 43, not 42 (25.0 is not below 25); RSI 25 blocks the long
    rsi[55], adx[65], rsi[65] = 72, 24, 60      # RSI above 70 ten candles before the cross: R2 short
    rsi[76], adx[87], rsi[87] = 72, 24, 60      # RSI above 70 eleven candles before: not R2
    rsi[98], adx[99], rsi[99] = 28, 24, 35      # RSI below 30 one candle before: R2 long
    adx[108], adx[109] = np.nan, 24  # ADX missing on the previous candle: no cross
    adx[114] = 24                    # an ordinary cross late in the series
    adx[119] = 24                    # a cross on the last candle: no next open, no signal
    d = synth_daily(rsi, adx)
    all_ = [16, 30, 43, 65, 87, 99, 114]
    want = {(-1, "R0"): all_, (1, "R0"): all_, (-1, "R1"): [16, 43, 65, 87, 99, 114],
            (1, "R1"): [16, 30, 65, 87, 99, 114], (-1, "R2"): [65], (1, "R2"): [99]}
    for (side, arm), exp in want.items():
        got = [int(v) for v in X.signals(d, "T1", side, arm)]
        good = got == exp and got == signals_loop(d, "T1", side, arm)
        ok &= good
        print(f"    daily {('short', 'long')[side == 1]:5s} {arm}: {got} expected {exp} {'ok' if good else 'MISMATCH'}")
    # hourly: six candles a session; the signal candle must start by 13:15 and both candles must be complete
    m = 48
    rsi, adx, valid = np.full(m, 50.0), np.full(m, 30.0), np.ones(m, bool)
    adx[16] = 24          # 13:15 candle: entry at 14:15
    adx[23] = 24          # 14:15 candle: no candle left in the session
    adx[26] = 24          # 11:15 candle whose next candle is incomplete
    valid[27] = False
    adx[30] = 24          # 09:15 candle: entry at 10:15
    adx[33] = 24          # incomplete signal candle
    valid[33] = False
    d = synth_hourly(rsi, adx, valid)
    got, exp = [int(v) for v in X.signals(d, "T2", -1, "R1")], [16, 30]
    good = got == exp and got == signals_loop(d, "T2", -1, "R1")
    ok &= good
    print(f"    hourly short R1: {got} expected {exp} {'ok' if good else 'MISMATCH'}")
    # random series near the thresholds, against the loop
    bad = 0
    for rep in range(300):
        n = int(RNG.integers(30, 120))
        rsi = RNG.choice([20, 29.9, 30, 30.1, 50, 69.9, 70, 70.1, 80], n)
        adx = RNG.choice([20, 24.9, 25, 25.1, 30], n).astype(float)
        rsi = np.where(RNG.random(n) < 0.05, np.nan, rsi)
        adx = np.where(RNG.random(n) < 0.05, np.nan, adx)
        if rep % 2:
            d, tf = synth_daily(rsi, adx), "T1"
        else:
            d, tf = synth_hourly(rsi, adx, RNG.random(n) > 0.1), "T2"
        for side in SIDES:
            for arm in ARMS:
                bad += list(X.signals(d, tf, side, arm)) != signals_loop(d, tf, side, arm)
    ok &= bad == 0
    print(f"    300 random series near 25, 30 and 70, every arm and side: {bad} differences from the loop")
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


# ---- K4 reference: the whole trade, one candle at a time ---------------------------------------------------------------
def trades_loop(d, tf, side, arm, mode):
    O, H, L, C, R = (d[c].to_numpy(float) for c in ("open", "high", "low", "close", "rsi"))
    ts, day = d.ts.to_numpy(), d.day.to_numpy()
    out, busy = [], -1
    for t in signals_loop(d, tf, side, arm):
        if t < busy:
            continue
        j0 = t + 1
        e, s = O[j0], (H[t] if side == -1 else L[t])
        if side * (e - s) <= 0:
            continue
        tg = e + side * 2 * abs(e - s)
        if tf == "T1":
            last = min(j0 + 19, d.attrs["iend"])
        else:
            last = j0
            while last + 1 < len(d) and day[last + 1] == day[j0]:
                last += 1
        flag, res = False, None
        for j in range(j0, last + 1):
            if j > j0:
                if mode == "X2" and flag:
                    res = (O[j], "rsi", j)
                elif (O[j] >= s) if side == -1 else (O[j] <= s):
                    res = (O[j], "stop", j)
                elif mode == "X1" and ((O[j] <= tg) if side == -1 else (O[j] >= tg)):
                    res = (O[j], "target", j)
                if res:
                    break
            if (H[j] >= s) if side == -1 else (L[j] <= s):
                res = (s, "stop", j)
            elif mode == "X1" and ((L[j] <= tg) if side == -1 else (H[j] >= tg)):
                res = (tg, "target", j)
            elif j == last:
                res = (C[j], "time", j)
            if res:
                break
            if mode == "X2":
                flag = (R[j] < 30) if side == -1 else (R[j] > 70)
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


def k4(samples):
    print("K4  exits: the engine's trades against a candle-by-candle loop (both exits, every arm and side)")
    n_tr, bad, by = 0, 0, {}
    for tf, sym, d in samples:
        for side in SIDES:
            for arm in ARMS:
                for mode in MODES:
                    e, _ = X.trades(d, tf, side, arm, mode, 0.001, sym)
                    r = trades_loop(d, tf, side, arm, mode)
                    n_tr += len(r)
                    bad += not same(e, r)
                    for why in r.reason:
                        by[why] = by.get(why, 0) + 1
    print(f"    {len(samples)} instruments, {n_tr} trades compared ({', '.join(f'{k} {v}' for k, v in sorted(by.items()))}): "
          f"{bad} cells differ")
    # the random-entry null uses the trade's stop and target distances in %; at the trade's own entry it must give
    # the trade's own result
    tot, off, worst = 0, 0, 0.0
    for tf, sym, d in samples:
        arrs = tuple(d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
        for side in SIDES:
            e, _ = X.trades(d, tf, side, "R1", "X1", 0.001, sym)
            if not len(e):
                continue
            j0 = e.entry_i.to_numpy()
            g = X.bracket_from_open(arrs, j0, X.last_index(d, tf, j0), tf, e.side.to_numpy(), e.risk_pct.to_numpy(),
                                    e.reward_pct.to_numpy())
            diff = np.abs(g - e.gross.to_numpy())
            tot += len(e)
            off += int((diff > 1e-9).sum())
            worst = max(worst, diff.max())
    print(f"    null bracket at the trades' own entries: {tot - off} of {tot} trades reproduce the trade's return "
          f"(largest difference {worst:.1e})")
    ok = bad == 0 and off <= max(1, tot // 1000)
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


# ---- K3: no look-ahead ----------------------------------------------------------------------------------------------------
def k3(cal, uni, t1_syms, t2_syms):
    print("K3  no look-ahead: data cut at random times, trades that ended before the cut must be unchanged")
    checked, bad, extra = 0, 0, 0
    cuts = []
    for sym in t1_syms:
        full = X.frame("T1", sym, cal, uni)
        win = full.ts[(full.ts >= X.WIN_START)].to_numpy()
        for cut in RNG.choice(win[:-25], 3, replace=False):
            cuts.append(("T1", sym, full, pd.Timestamp(cut), X.frame("T1", sym, cal, uni, end=pd.Timestamp(cut))))
    for sym in t2_syms:
        full = X.frame("T2", sym)
        days = pd.DatetimeIndex(sorted(set(full.day[full.ts >= X.WIN_START])))[:-5]
        for k, dd in enumerate(RNG.choice(days, 4, replace=False)):
            cut = pd.Timestamp(dd) + (pd.Timedelta(hours=15, minutes=30) if k % 2 else pd.Timedelta(hours=14, minutes=40))
            cuts.append(("T2", sym, full, cut, X.frame("T2", sym, end=cut)))
    for tf, sym, full, cut, part in cuts:
        for side in SIDES:
            for arm in ARMS:
                for mode in MODES:
                    f, _ = X.trades(full, tf, side, arm, mode, 0.001, sym)
                    p, _ = X.trades(part, tf, side, arm, mode, 0.001, sym)
                    if not len(f):
                        continue
                    # finished trades: the exit candle has closed by the cut (a daily cut keeps the whole cut day)
                    xt = pd.to_datetime(f.exit_ts)
                    done = f[xt <= cut] if tf == "T1" else f[xt + pd.Timedelta(hours=1) <= cut]
                    q = p[p.entry_ts.isin(done.entry_ts)] if len(p) else p
                    checked += len(done)
                    bad += not same(done, q)
                    if len(p):  # no trade may appear in the cut data that the full data does not have
                        extra += int((~p.entry_ts.isin(f.entry_ts)).sum())
    print(f"    {len(cuts)} cuts ({sum(c[0] == 'T1' for c in cuts)} daily, {sum(c[0] == 'T2' for c in cuts)} hourly, "
          f"half of them mid-session), {checked} finished trades compared: {bad} cells differ; trades only in the cut "
          f"data: {extra}")
    ok = bad == 0 and extra == 0 and checked > 0
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


# ---- K5: printed trades -------------------------------------------------------------------------------------------------
def k5(cal, uni):
    print("K5  printed trades, RELIANCE (R1 short, exit X1), for checking by hand")
    for tf in ("T1", "T2"):
        d = X.frame(tf, "RELIANCE", cal, uni) if tf == "T1" else X.frame(tf, "RELIANCE")
        e, sk = X.trades(d, tf, -1, "R1", "X1", 0.001, "RELIANCE")
        print(f"  {tf} {'daily' if tf == 'T1' else 'hourly'}: {len(e)} trades, {sk} skipped (entry at or above the stop)")
        for r in e.head(6).itertuples():
            t = r.entry_i - 1
            print(f"    signal {pd.Timestamp(r.signal_ts):%Y-%m-%d %H:%M}  ADX {d.adx.iloc[t - 1]:.2f} -> {d.adx.iloc[t]:.2f}  "
                  f"RSI {d.rsi.iloc[t]:.1f}  high {d.high.iloc[t]:.2f} | entry {pd.Timestamp(r.entry_ts):%Y-%m-%d %H:%M} at "
                  f"{r.entry:.2f}  stop {r.stop:.2f}  target {r.target:.2f} | exit {pd.Timestamp(r.exit_ts):%Y-%m-%d %H:%M} "
                  f"{r.reason} at {r.exit:.2f}  gross {r.gross * 100:+.2f}%")
        r = e.iloc[0]
        print(f"    candles of the first trade, entry to exit (open, high, low, close):")
        for i in range(int(r.entry_i), int(r.exit_i) + 1):
            print(f"      {pd.Timestamp(d.ts.iloc[i]):%Y-%m-%d %H:%M}  {d.open.iloc[i]:.2f}  {d.high.iloc[i]:.2f}  "
                  f"{d.low.iloc[i]:.2f}  {d.close.iloc[i]:.2f}")
    print()


def main():
    cal, uni = X.EM.calendar(), X.EM.core.load_universe()
    stocks = [s["sym"] for s in uni["stocks"]]
    t1 = list(RNG.choice(stocks, 14, replace=False)) + ["NIFTY", "BANKNIFTY"]
    t2 = list(RNG.choice(list(X.VP.KEYS), 6, replace=False)) + ["NIFTY", "BANKNIFTY"]
    samples = [("T1", s, f) for s in t1 if (f := X.frame("T1", s, cal, uni)) is not None]
    samples += [("T2", s, X.frame("T2", s)) for s in t2]
    res = [k1(samples), k2(), k3(cal, uni, t1[:6], t2[:4]), k4(samples)]
    k5(cal, uni)
    print("All checks pass." if all(res) else "SOME CHECKS FAILED.")


if __name__ == "__main__":
    main()
