"""Correctness checks for engine_trsi: independent slow re-implementation, truncation (look-ahead) test, trade checks."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine_trsi as E

FAIL = []


def check(cond, msg):
    if not cond:
        FAIL.append(msg)
        print("FAIL:", msg)


def ref_rsi(closes, n=5):
    """Classic Wilder RSI: seed with the simple mean of the first n changes, then recursive smoothing."""
    out = [np.nan] * len(closes)
    ch = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    if len(ch) < n:
        return out
    ag = sum(max(x, 0) for x in ch[:n]) / n
    al = sum(max(-x, 0) for x in ch[:n]) / n
    out[n] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    for i in range(n, len(ch)):
        ag = (ag * (n - 1) + max(ch[i], 0)) / n
        al = (al * (n - 1) + max(-ch[i], 0)) / n
        out[i + 1] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def ref_trades(d, fill):
    """Row-by-row reference of the full rule and exit, written without the engine's helpers."""
    c = list(d.close)
    o = list(d.open)
    ok = list(d.ok)
    rsi = ref_rsi(c)
    sma = [np.nan] * len(c)
    run = 0.0
    for i in range(len(c)):
        run += c[i]
        if i >= 200:
            run -= c[i - 200]
        if i >= 199:
            sma[i] = run / 200
    out = []
    i = 3
    n = len(c)
    while i < n:
        r0, r1, r2, r3 = rsi[i], rsi[i - 1], rsi[i - 2], rsi[i - 3]
        good = (ok[i] and not any(np.isnan(x) for x in (r0, r1, r2, r3, sma[i]))
                and r0 < 30 and r0 < r1 - 1e-9 and r1 < r2 - 1e-9 and r2 < r3 - 1e-9 and r3 < 60 and c[i] > sma[i])
        if not good:
            i += 1
            continue
        a = i if fill == "close" else i + 1
        if a >= n:
            break
        j = next((k for k in range(i + 1, n) if rsi[k] > 50), None)
        if j is None or (fill == "open" and j + 1 >= n):
            break
        b = j if fill == "close" else j + 1
        px_in = c[i] if fill == "close" else o[a]
        px_out = c[j] if fill == "close" else o[b]
        out.append((i, a, j, b, round(px_out / px_in - 1, 12)))
        i = j + 1 if fill == "close" else b
    return out


syms = ["NIFTY", "BANKNIFTY", "RELIANCE", "INFY", "KOTAKBANK", "BAJFINANCE", "COALINDIA", "TITAN"]
for s in syms:
    d = E.load_daily(s)
    ref = np.array(ref_rsi(list(d.close)), float)
    tail = slice(300, None)
    check(np.nanmax(np.abs(ref[tail] - d.rsi5.to_numpy()[tail])) < 1e-6, f"{s}: RSI differs from classic Wilder")
    check(np.nanmin(d.rsi5) >= 0 and np.nanmax(d.rsi5) <= 100, f"{s}: RSI out of range")
    for fill in ("close", "open"):
        sig = E.signal(d, "A4_full")
        tr = E.simulate(d, sig, fill=fill, cost=0.0005)
        rt = ref_trades(d, fill)
        mine = list(zip(tr.t, tr.a, tr.u, tr.b, tr.gross.round(12)))
        check(len(mine) == len(rt) and all(m[:4] == r[:4] and abs(m[4] - r[4]) < 1e-9 for m, r in zip(mine, rt)),
              f"{s} {fill}: engine trades differ from reference ({len(mine)} vs {len(rt)})")
        # trade-level checks
        c, o, r = d.close.to_numpy(), d.open.to_numpy(), d.rsi5.to_numpy()
        prev_b = -1
        for x in tr.itertuples():
            check(sig[x.t] and d.ok.iloc[x.t], f"{s} {fill}: entry without valid signal at {x.sig_date}")
            check(x.t > prev_b - (0 if fill == "close" else 1), f"{s} {fill}: overlapping trades at {x.sig_date}")
            check(r[x.u] > 50 and np.all(r[x.t + 1:x.u] <= 50), f"{s} {fill}: exit is not the first RSI>50 day")
            if fill == "close":
                check(x.a == x.t and x.b == x.u and x.entry == c[x.t] and x.exit == c[x.u], f"{s}: E1 fill prices")
            else:
                check(x.a == x.t + 1 and x.b == x.u + 1 and x.entry == o[x.a] and x.exit == o[x.b], f"{s}: E2 fills")
            check(abs(x.net - (x.gross - 0.0005)) < 1e-12, f"{s}: cost not applied once")
            check(x.mae <= 1e-12, f"{s}: MAE positive")
            prev_b = x.b
        dr, pos = E.daily_returns(d, tr, fill=fill, cost=0.0)
        comp = np.prod(1 + dr.to_numpy())
        ref_comp = np.prod(1 + tr.gross.to_numpy())
        check(abs(comp / ref_comp - 1) < 1e-9, f"{s} {fill}: daily returns do not compound to trade returns")
    # truncation test: data cut at several dates must reproduce every trade completed before the cut
    full = E.simulate(d, E.signal(d, "A4_full"), fill="close")
    for cut in pd.to_datetime(["2008-06-30", "2013-03-29", "2020-03-31", "2024-12-31"]):
        dc = d[d.date <= cut].copy().reset_index(drop=True)
        # recompute indicators on truncated raw data only
        raw = E._raw(s)
        raw = raw[raw.date <= cut]
        rs = E.wilder_rsi(raw.close.reset_index(drop=True))
        sm = raw.close.reset_index(drop=True).rolling(200, min_periods=200).mean()
        check(np.allclose(rs.to_numpy(), d.rsi5.to_numpy()[:len(rs)], equal_nan=True), f"{s}: RSI uses future data")
        check(np.allclose(sm.to_numpy(), d.sma200.to_numpy()[:len(sm)], equal_nan=True), f"{s}: SMA uses future data")
        dc["rsi5"], dc["sma200"] = rs.to_numpy(), sm.to_numpy()
        tc = E.simulate(dc, E.signal(dc, "A4_full"), fill="close")
        done = full[full.exit_date <= cut]
        check(len(tc) == len(done) and (tc.t.values == done.t.values).all()
              and np.allclose(tc.gross.values, done.gross.values), f"{s}: truncation at {cut.date()} changes trades")
    print(f"{s}: rows {len(d)}, trades E1 {len(full)}, gaps {d.attrs['gaps'][:3]}, excluded {sorted(d.attrs['excluded'])[:20]}")

# pre-registered exclusions inside the trading period
for s in E.stock_list():
    d = E.load_daily(s)
    got = {y for y in d.attrs["excluded"] if y >= 2005}
    check(got == E.EXPECTED_EXCLUDED.get(s, set()), f"{s}: excluded years {sorted(got)} differ from pre-registration")

print("ALL CHECKS PASSED" if not FAIL else f"{len(FAIL)} FAILURES")
