"""Checks K1-K5 (PREREGISTRATION.md section 7), run before any result. From the repository root:
    python research/ibs_supertrend/check_ist.py > research/ibs_supertrend/results/checks_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_ist as X  # noqa: E402

RNG = np.random.default_rng(20261210)
COLS = ["signal_ts", "entry_ts", "entry", "entry_at", "exit_ts", "exit", "exit_at", "reason"]


# ---- K1: indicators, written independently -------------------------------------------------------------------------------
def atr_loop(H, L, C, n=10):
    out = np.full(len(C), np.nan)
    trs = []
    for i in range(len(C)):
        tr = H[i] - L[i] if i == 0 else max(H[i] - L[i], abs(H[i] - C[i - 1]), abs(L[i] - C[i - 1]))
        trs.append(tr)
        if i == n - 1:
            out[i] = sum(trs) / n
        elif i >= n:
            out[i] = (out[i - 1] * (n - 1) + tr) / n
    return out


def st_loop(H, L, C, n=10, m=3.0):
    """Supertrend with the flip defined literally as the image does: the close crossing the previous Supertrend value."""
    a = atr_loop(H, L, C, n)
    trend_out, st_out = np.ones(len(C), int), np.full(len(C), np.nan)
    fu = fl = st_prev = None
    trend = 1
    for i in range(len(C)):
        if np.isnan(a[i]):
            trend_out[i] = trend
            continue
        mid = (H[i] + L[i]) / 2
        bu, bl = mid + m * a[i], mid - m * a[i]
        if fu is None:
            fu, fl = bu, bl
        else:
            new_fl = max(bl, fl) if C[i - 1] > fl else bl
            new_fu = min(bu, fu) if C[i - 1] < fu else bu
            if trend == -1 and C[i] > st_prev:
                trend = 1
            elif trend == 1 and C[i] < st_prev:
                trend = -1
            fu, fl = new_fu, new_fl
        st = fl if trend == 1 else fu
        st_prev = st
        trend_out[i], st_out[i] = trend, st
    return trend_out, st_out


def k1(frames):
    print("K1  IBS, ATR(10) and Supertrend(10, 3) against loops written independently (the flip as the close crossing "
          "the previous Supertrend value)")
    w_ibs = w_atr = w_st = 0.0
    tdiff = 0
    for name, d in frames:
        H, L, C = (d[c].to_numpy(float) for c in ("high", "low", "close"))
        ib = np.array([(c - l) / (h - l) if h > l else np.nan for h, l, c in zip(H, L, C)])
        w_ibs = max(w_ibs, np.nanmax(np.abs(ib - X.ibs(d))))
        w_atr = max(w_atr, np.nanmax(np.abs(atr_loop(H, L, C) - X.atr(H, L, C))))
        tr_e, st_e = X.supertrend(d)
        tr_l, st_l = st_loop(H, L, C)
        tdiff += int((tr_e != tr_l).sum())
        w_st = max(w_st, np.nanmax(np.abs(st_e - st_l)))
    ok = w_ibs < 1e-12 and w_atr < 1e-8 and w_st < 1e-8 and tdiff == 0
    print(f"    {len(frames)} daily and weekly series: largest differences IBS {w_ibs:.1e}, ATR {w_atr:.1e}, Supertrend "
          f"{w_st:.1e}; bars with a different trend: {tdiff}")
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


# ---- K2: signals and fills on hand-built series --------------------------------------------------------------------------
def k2():
    print("K2  IBS signals and fills on a hand-built series")
    ts = pd.bdate_range("2025-01-06", periods=16)
    #            IBS: 0.5  0.05 0.5  0.95 0.1  0.5  0.08 flat 0.9  0.5  0.92 0.04 0.5  0.5  0.5  0.5
    lows = np.full(16, 100.0)
    highs = np.full(16, 110.0)
    ibs = [0.5, 0.05, 0.5, 0.95, 0.1, 0.5, 0.08, None, 0.9, 0.5, 0.92, 0.04, 0.5, 0.5, 0.5, 0.5]
    close = np.array([100 + 10 * (v if v is not None else 0) for v in ibs])
    highs[7] = lows[7] = close[7] = 101.0
    opens = close - 0.25
    opens[7] = 101.0
    d = pd.DataFrame(dict(ts=ts, open=opens, high=highs, low=lows, close=close))
    d["first_ts"] = d.ts
    d.attrs.update(i0=int(np.searchsorted(ts.values, np.datetime64(X.WIN_START))), iend=len(d) - 1)
    ok = True
    e1 = X.trades(d, "IBS", "E1", 0.0, "T", "D")
    want = [(1, 3), (6, 10), (11, 15)]
    got = list(zip(e1.signal_i, e1.exit_i))
    good = got == want and list(e1.reason) == ["signal", "signal", "end"]
    ok &= good
    print(f"    E1 (signal bar, exit bar): {got} expected {want} (0.10 and 0.90 exactly do not count; a flat day is "
          f"skipped; the last trade ends with the window) {'ok' if good else 'MISMATCH'}")
    e2 = X.trades(d, "IBS", "E2", 0.0, "T", "D")
    good = (list(e2.entry_i) == [2, 7, 12] and list(e2.exit_i) == [4, 11, 15]
            and np.allclose(e2.entry, opens[[2, 7, 12]]) and np.allclose(e2.exit[:2], opens[[4, 11]])
            and np.isclose(e2.exit.iloc[2], close[15]))
    ok &= good
    print(f"    E2 fills at the next open (entries {list(e2.entry_i)}, exits {list(e2.exit_i)}; the open trade is valued "
          f"at the last close) {'ok' if good else 'MISMATCH'}")
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


def k2b(frames):
    print("K2b Supertrend turns on real data: every turn up is a close above the previous Supertrend value while it was "
          "a down-trend, and no close did so without a turn (and the mirror for turns down)")
    bad = 0
    for name, d in frames:
        C = d.close.to_numpy(float)
        tr, st = X.supertrend(d)
        for i in range(1, len(C)):
            if np.isnan(st[i - 1]):
                continue
            want = 1 if (tr[i - 1] == -1 and C[i] > st[i - 1]) else -1 if (tr[i - 1] == 1 and C[i] < st[i - 1]) else tr[i - 1]
            bad += want != tr[i]
    ok = bad == 0
    print(f"    {len(frames)} series: {bad} bars disagree")
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


# ---- K4 reference: positions bar by bar ---------------------------------------------------------------------------------
def trades_loop(d, strat, mode):
    O, H, L, C = (d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    if strat == "IBS":
        ib = np.array([(c - l) / (h - l) if h > l else np.nan for h, l, c in zip(H, L, C)])
        ent = [v < 0.1 if v == v else False for v in ib]
        ext = [v > 0.9 if v == v else False for v in ib]
    else:
        tr, _ = st_loop(H, L, C)
        ent = [i > 0 and tr[i] == 1 and tr[i - 1] == -1 for i in range(len(C))]
        ext = [i > 0 and tr[i] == -1 and tr[i - 1] == 1 for i in range(len(C))]
    i0, iend = d.attrs["i0"], d.attrs["iend"]
    out, holding, sig = [], False, None
    for i in range(i0, iend + 1):
        if holding and ext[i]:
            if mode == "E1" or i == iend:
                out.append((sig, i, C[i], "close", "signal"))
            else:
                out.append((sig, i + 1, O[i + 1], "open", "signal"))
            holding = False
            continue
        if not holding and ent[i] and i < iend:
            holding, sig = True, i
    if holding:
        out.append((sig, iend, C[iend], "close", "end"))
    rows = []
    for s, x, xpx, xat, why in out:
        j, epx, eat = (s, C[s], "close") if mode == "E1" else (s + 1, O[s + 1], "open")
        ets = d.first_ts.iloc[j] if eat == "open" else d.ts.iloc[j]
        xts = d.first_ts.iloc[x] if xat == "open" else d.ts.iloc[x]
        rows.append((d.ts.iloc[s], ets, epx, eat, xts, xpx, xat, why))
    return pd.DataFrame(rows, columns=COLS)


def same(a, b):
    if len(a) != len(b):
        return False
    if not len(a):
        return True
    a, b = a[COLS].reset_index(drop=True), b[COLS].reset_index(drop=True)
    num = ["entry", "exit"]
    rest = [c for c in COLS if c not in num]
    return bool((a[rest] == b[rest]).all().all() and np.allclose(a[num], b[num], rtol=1e-12))


def k4(frames, daily_of):
    print("K4  trades against a bar-by-bar loop (both strategies, daily and weekly, both executions); slices; the null")
    n, bad = 0, 0
    for name, d in frames:
        tf = "W" if name.endswith("/W") else "D"
        for strat in ("IBS", "ST"):
            if strat == "IBS" and tf == "W":
                continue
            for mode in ("E1", "E2"):
                e = X.trades(d, strat, mode, 0.001, name, tf)
                r = trades_loop(d, strat, mode)
                n += len(r)
                bad += not same(e, r)
    print(f"    {n} trades compared: {bad} cells differ")
    ok = bad == 0
    # a slice ends at the product of its trades' net returns, and is marked at closes in between
    sbad = 0
    for name, d in frames[:8]:
        dd = daily_of[name.split("/")[0]]
        tf = "W" if name.endswith("/W") else "D"
        for strat, mode in (("ST", "E1"), ("ST", "E2")) if tf == "W" else (("IBS", "E1"), ("IBS", "E2")):
            tr = X.trades(d, strat, mode, 0.001, name, tf)
            if not len(tr):
                continue
            v = X.slice_value(dd, tr, pd.DatetimeIndex(dd.ts[dd.ts >= X.WIN_START]))
            sbad += not np.isclose(v.iloc[-1], np.prod(1 + tr.net))
            r = tr.iloc[0]
            pos = pd.Series(np.arange(len(dd)), index=pd.DatetimeIndex(dd.ts))
            j, x = int(pos[pd.Timestamp(r.entry_ts)]), int(pos[pd.Timestamp(r.exit_ts)])
            if x - j >= 2:
                k = j + 1
                sbad += not np.isclose(v[pd.Timestamp(dd.ts.iloc[k])], dd.close.iloc[k] / r.entry)
    print(f"    slices: final value = product of (1 + net) and mark-to-market inside a trade: {sbad} failures")
    ok &= sbad == 0
    # one run of the random-timing null, reproduced with a scalar loop and the same random numbers
    fr = {name: d for name, d in frames if not name.endswith("/W")}
    tr = pd.concat([X.trades(d, "IBS", "E1", 0.001, name, "D") for name, d in fr.items()])
    got = X.null_means(fr, tr, 0.001, runs=1, seed=7)[0]
    rng, tot = np.random.default_rng(7), 0.0
    for sym, g in tr.groupby("sym"):
        d = fr[sym]
        C = d.close.to_numpy(float)
        i0, iend = d.attrs["i0"], d.attrs["iend"]
        u = rng.random(len(g))
        for h, uu in zip(g.bars, u):
            h = max(int(h), 1)
            e = i0 + int(uu * max(iend - h - i0 + 1, 1))
            assert i0 <= e and e + h <= iend
            tot += C[e + h] / C[e] - 1 - 0.001
    ref = tot / len(tr)
    nok = np.isclose(got, ref)
    print(f"    null: one run reproduced by a loop ({got * 100:+.4f}% vs {ref * 100:+.4f}%), every random hold inside the "
          f"window: {'ok' if nok else 'MISMATCH'}")
    ok &= nok
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


# ---- K3: no look-ahead ----------------------------------------------------------------------------------------------------
def k3(cal, uni, syms):
    print("K3  no look-ahead: data cut at random dates; trades finished by the cut must be unchanged")
    checked, bad, extra, cuts = 0, 0, 0, 0
    for sym in syms:
        full_d = X.daily(sym, cal, uni)
        full_w = X.weekly(full_d)
        days = full_d.ts[(full_d.ts >= X.WIN_START)].to_numpy()[20:-5]
        for cut in RNG.choice(days, 3, replace=False):
            cut = pd.Timestamp(cut)
            cuts += 1
            part_d = X.daily(sym, cal, uni, end=cut)
            part_w = X.weekly(part_d)
            for tf, f, p in (("D", full_d, part_d), ("W", full_w, part_w)):
                for strat in ("IBS", "ST"):
                    if strat == "IBS" and tf == "W":
                        continue
                    for mode in ("E1", "E2"):
                        a = X.trades(f, strat, mode, 0.001, sym, tf)
                        b = X.trades(p, strat, mode, 0.001, sym, tf)
                        if not len(a):
                            continue
                        done = a[(a.reason != "end") & (f.ts.to_numpy()[a.exit_i.to_numpy()] <= np.datetime64(cut))]
                        q = b[b.signal_ts.isin(done.signal_ts)] if len(b) else b
                        checked += len(done)
                        bad += not same(done, q)
                        if len(b):
                            fin = b[b.reason != "end"]
                            extra += int((~fin.signal_ts.isin(a.signal_ts)).sum())
    ok = bad == 0 and extra == 0 and checked > 0
    print(f"    {cuts} cuts on {len(syms)} instruments (daily and weekly): {checked} finished trades compared, {bad} cells "
          f"differ, {extra} finished trades only in the cut data")
    print(f"    -> {'pass' if ok else 'FAIL'}\n")
    return ok


# ---- K5: printed trades ---------------------------------------------------------------------------------------------------
def k5(cal, uni):
    print("K5  printed trades, Nifty 50, for checking by hand")
    d = X.daily("NIFTY", cal, uni)
    ib = X.ibs(d)
    tr = X.trades(d, "IBS", "E1", 0.0005, "NIFTY", "D")
    print(f"  IBS, daily, E1: {len(tr)} trades; first four:")
    for r in tr.head(4).itertuples():
        s, x = r.signal_i, r.exit_i
        row = d.iloc[s]
        print(f"    buy {pd.Timestamp(r.entry_ts):%Y-%m-%d} at {r.entry:.2f} (H {row.high:.2f} L {row.low:.2f} C "
              f"{row.close:.2f}, IBS {ib[s]:.3f}) -> sell {pd.Timestamp(r.exit_ts):%Y-%m-%d} at {r.exit:.2f} (IBS "
              f"{ib[x]:.3f}); days in between with IBS: {', '.join(f'{v:.2f}' for v in ib[s + 1:x])} | "
              f"{r.gross * 100:+.2f}%")
    w = X.weekly(d)
    trw, stw = X.supertrend(w)
    tr = X.trades(w, "ST", "E1", 0.0005, "NIFTY", "W")
    print(f"  Supertrend(10, 3), weekly, E1: {len(tr)} trades")
    for r in tr.itertuples():
        s = r.signal_i
        print(f"    signal week ending {pd.Timestamp(r.signal_ts):%Y-%m-%d}: close {w.close.iloc[s]:.2f} vs previous "
              f"Supertrend {stw[s - 1]:.2f} (trend {trw[s - 1]:+d} -> {trw[s]:+d}) | buy {r.entry:.2f}, "
              f"{r.reason} {pd.Timestamp(r.exit_ts):%Y-%m-%d} at {r.exit:.2f} | {r.gross * 100:+.2f}%")
    print()


def main():
    cal, uni = X.EM.calendar(), X.EM.core.load_universe()
    stocks = [s["sym"] for s in uni["stocks"]]
    pick = list(RNG.choice(stocks, 10, replace=False)) + ["NIFTY", "BANKNIFTY"]
    daily_of, frames = {}, []
    for s in pick:
        d = X.daily(s, cal, uni)
        if d is None:
            continue
        daily_of[s] = d
        frames += [(s, d), (f"{s}/W", X.weekly(d))]
    res = [k1(frames), k2(), k2b(frames), k3(cal, uni, pick[:5]), k4(frames, daily_of)]
    k5(cal, uni)
    print("All checks pass." if all(res) else "SOME CHECKS FAILED.")


if __name__ == "__main__":
    main()
