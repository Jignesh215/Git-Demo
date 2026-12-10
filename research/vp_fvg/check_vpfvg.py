"""Checks C1-C5 of PREREGISTRATION.md section 8. Run from the repository root:
    python research/vp_fvg/check_vpfvg.py > research/vp_fvg/results/checks_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_vpfvg as E  # noqa: E402

ARMS, SIDES = ("A0", "A1b", "A1"), (1, -1)
COST = {"T1": 0.001, "T2": 0.003}


def exit_scalar(O, H, L, C, i0, last, entry, stop, target, side, mode):
    """Plain step-by-step reference for E.exit_batch."""
    for j in range(i0, last + 1):
        lo_hit = (L[j] <= stop) if side == 1 else (H[j] >= stop)
        hi_hit = (H[j] >= target) if side == 1 else (L[j] <= target)
        if j > i0:
            if (O[j] <= stop) if side == 1 else (O[j] >= stop):
                return O[j], j, "stop"
            if (O[j] >= target) if side == 1 else (O[j] <= target):
                return O[j], j, "target"
        if lo_hit:
            return stop, j, "stop"
        if hi_hit and not (j == i0 and mode == "limit"):
            return target, j, "target"
    return C[last], last, "time"


def synth(rows):
    d = pd.DataFrame(rows, columns=["open", "high", "low", "close"])
    d["ts"] = pd.date_range("2025-01-01", periods=len(d), freq="D")
    d["day"] = d.ts
    d["hm"] = 0
    return d


def main():
    out = []
    syms = list(E.KEYS)

    # C1 profile
    lo = np.array([0, 24, 10.5, 11.5, 9.5, 12.5, 2.0])
    hi = np.array([0, 24, 10.5, 11.5, 9.5, 12.5, 4.0])
    v = np.array([1, 1, 50, 30, 25, 3, 20.0])
    edges, rv = E.profile(lo, hi, v)
    lv = E.levels(edges, rv)
    # total 130, 70 % = 91: POC row 10 (50) + row 11 (30) = 80, then row 9 (25 > row 12's 3) = 105 -> rows 9-11
    ok_hand = (np.isclose(rv.sum(), v.sum()) and lv["poc"] == 10 and np.isclose(lv["val"], 9) and np.isclose(lv["vah"], 12)
               and np.allclose(rv[[2, 3]], [10, 10]) and list(lv["hvn_bottoms"]) == [10.0])
    d5 = E.load5("INFY")
    rng = np.random.default_rng(3)
    worst = 0.0
    for e5 in rng.integers(400, len(d5) - 1, 50):
        s5 = e5 - E.T1_WINDOW_BARS + 1
        _, rv = E.profile(d5.low.to_numpy(float)[s5:e5 + 1], d5.high.to_numpy(float)[s5:e5 + 1],
                          d5.volume.to_numpy(float)[s5:e5 + 1])
        worst = max(worst, abs(rv.sum() / d5.volume.iloc[s5:e5 + 1].sum() - 1))
    out.append(("C1", ok_hand and worst < 1e-9, f"hand-built profile: POC row 10, value area rows 9-11, HVN row 10 "
                f"({'ok' if ok_hand else 'WRONG'}); 50 real windows sum to their volume, max rel diff {worst:.1e}"))

    # C2 truncation (no look-ahead)
    bad, compared = 0, 0
    for sym in rng.choice(syms, 4, replace=False):
        full5 = E.load5(sym)
        books_full = {"T1": E.bars15(full5), "T2": E.bars_daily(sym, full5)}
        win_days = full5.day[(full5.day >= E.WIN_START)].unique()
        for _ in range(2):
            cut_day = pd.Timestamp(rng.choice(win_days[30:-30]))
            for tf in ("T1", "T2"):
                if tf == "T1":
                    cut = cut_day + pd.Timedelta(hours=11, minutes=int(rng.integers(0, 240)))
                    t5 = E.load5(sym, end=cut)
                    bt = E.bars15(t5)
                else:
                    cut = cut_day + pd.Timedelta(hours=23)
                    t5 = E.load5(sym, end=cut)
                    bt = E.bars_daily(sym, t5, end=cut_day)
                bf = books_full[tf]
                cf, ct = {}, {}
                for side in SIDES:
                    for arm in ARMS:
                        tf_full, _ = E.simulate(bf, E.setups(bf, full5, tf, side, arm, cf), tf, side, COST[tf], sym)
                        tf_cut, _ = E.simulate(bt, E.setups(bt, t5, tf, side, arm, ct), tf, side, COST[tf], sym)
                        last_ts = bt.ts.iloc[-1]
                        a = [(x["fill_ts"], x["fill"], x["exit_ts"], x["exit"]) for x in tf_full if x["exit_ts"] < last_ts]
                        b = [(x["fill_ts"], x["fill"], x["exit_ts"], x["exit"]) for x in tf_cut if x["exit_ts"] < last_ts]
                        compared += len(a)
                        bad += int(a != b)
    out.append(("C2", bad == 0, f"trades from data cut at 8 random times (4 stocks, both timeframes, 3 arms, both sides) "
                f"equal the full-data trades that ended before the cut: {compared} trades compared, {bad} mismatching sets"))

    # C3 hand-built sequences (daily mechanics, long unless stated)
    cases = []
    # a) fill at 100, then a gap below the stop -> exit at the open 94
    b = synth([[100, 103, 99, 102]] * 3 + [[101, 102, 99.5, 101], [94, 96, 93, 95]])
    tr, c = E.simulate(b, {2: (100, 95, 110)}, "T2", 1, 0.0)
    cases.append(("gap through stop", len(tr) == 1 and tr[0]["fill"] == 100 and tr[0]["exit"] == 94 and tr[0]["reason"] == "stop"))
    # b) stop and target inside one later bar -> stop first
    b = synth([[100, 103, 99, 102]] * 3 + [[101, 102, 99.5, 101], [101, 111, 94, 100]])
    tr, c = E.simulate(b, {2: (100, 95, 110)}, "T2", 1, 0.0)
    cases.append(("stop and target in one bar", len(tr) == 1 and tr[0]["exit"] == 95))
    # c) gap open into the zone -> fill at the open 99
    b = synth([[100, 103, 99, 102]] * 3 + [[99, 101, 98, 100], [100, 111, 99, 110]])
    tr, c = E.simulate(b, {2: (100, 95, 110)}, "T2", 1, 0.0)
    cases.append(("gap open into the zone", len(tr) == 1 and tr[0]["fill"] == 99 and tr[0]["exit"] == 110))
    # d) target reached before the retest -> cancelled
    b = synth([[100, 103, 99, 102]] * 3 + [[105, 111, 104, 110], [101, 102, 99, 100]])
    tr, c = E.simulate(b, {2: (100, 95, 110)}, "T2", 1, 0.0)
    cases.append(("target before retest", len(tr) == 0 and c["cancel_target"] == 1))
    # e) time exit at the close of the 20th session after the fill
    b = synth([[100, 103, 99, 102]] * 3 + [[101, 102, 99.5, 101]] + [[101, 102, 100.5, 101.5]] * 25)
    tr, c = E.simulate(b, {2: (100, 95, 110)}, "T2", 1, 0.0)
    cases.append(("time exit", len(tr) == 1 and tr[0]["reason"] == "time" and tr[0]["exit_i"] == 3 + 20))
    # f1) one bar reaches both the target and the limit -> cancelled (pre-registered rule)
    b = synth([[100, 103, 99, 102]] * 3 + [[101, 111, 99.5, 101], [101, 102, 99, 101]])
    tr, c = E.simulate(b, {2: (100, 95, 110)}, "T2", 1, 0.0)
    cases.append(("target and limit in one bar cancels", len(tr) == 0 and c["cancel_target"] == 1))
    # f2) exit_batch: a target inside bar 0 counts for an open fill, not for a limit fill
    w = [np.array([[101.0, 101, 101]]), np.array([[111.0, 102, 102]]), np.array([[99.5, 100.5, 100.5]]),
         np.array([[101.0, 101.5, 101.5]])]
    pl, jl, _ = E.exit_batch(*w, [3], [100.0], [95.0], [110.0], [1], np.array(["limit"]))
    po, jo, _ = E.exit_batch(*w, [3], [101.0], [95.0], [110.0], [1], np.array(["open"]))
    cases.append(("bar-0 target: limit ignores, open takes", jl[0] == 2 and pl[0] == 101.5 and jo[0] == 0 and po[0] == 110))
    # g) short mirror of (a): fill at 100, gap above the stop -> exit at the open 106
    b = synth([[100, 101, 97, 98]] * 3 + [[99, 100.5, 98, 99], [106, 107, 104, 105]])
    tr, c = E.simulate(b, {2: (100, 105, 90)}, "T2", -1, 0.0)
    cases.append(("short gap through stop", len(tr) == 1 and tr[0]["exit"] == 106 and tr[0]["gross"] < 0))
    out.append(("C3", all(ok for _, ok in cases), "hand-built sequences: " + "; ".join(f"{n} {'ok' if ok else 'WRONG'}"
                                                                                       for n, ok in cases)))

    # C4 vectorised exits vs the step-by-step reference
    mism, n = 0, 0
    for sym in rng.choice(syms, 5, replace=False):
        d5 = E.load5(sym)
        for tf, b in (("T1", E.bars15(d5)), ("T2", E.bars_daily(sym, d5))):
            arrs = tuple(b[c].to_numpy(float) for c in ("open", "high", "low", "close"))
            ends = E.window_ends(b, tf)
            K = 24 if tf == "T1" else E.T2_HOLD_DAYS + 1
            idx = rng.integers(len(b) // 2, len(b) - 2, 200)
            sd = rng.choice([1, -1], 200)
            mode = rng.choice(["limit", "open"], 200)
            o = arrs[0][idx]
            ent = np.where(mode == "open", o, o * (1 - sd * rng.uniform(0, 0.003, 200)))
            stop = ent * (1 - sd * rng.uniform(0.002, 0.02, 200))
            tgt = ent * (1 + sd * rng.uniform(0.002, 0.04, 200))
            (wo, wh, wl, wc), m = E.windows(arrs, idx, ends[idx], K)
            px, jj, why = E.exit_batch(wo, wh, wl, wc, m, ent, stop, tgt, sd, mode)
            for k in range(200):
                rp, rj, rw = exit_scalar(*arrs, idx[k], ends[idx[k]], ent[k], stop[k], tgt[k], sd[k], mode[k])
                n += 1
                mism += int(not (np.isclose(rp, px[k]) and rj == idx[k] + jj[k] and rw == why[k]))
    out.append(("C4", mism == 0, f"vectorised exits vs a step-by-step reference, {n} random brackets on real bars "
                f"(5 stocks, both timeframes, both sides, limit and open fills): {mism} differ"))

    # C5 printed trades for one stock
    sym = "RELIANCE"
    d5 = E.load5(sym)
    lines = []
    for tf, b in (("T1", E.bars15(d5)), ("T2", E.bars_daily(sym, d5))):
        cache = {}
        sets = E.setups(b, d5, tf, 1, "A1", cache)
        tr, _ = E.simulate(b, sets, tf, 1, COST[tf], sym)
        lines.append(f"{tf} RELIANCE, A1 long: first 4 of {len(tr)} trades")
        for x in tr[:4]:
            t = int(np.flatnonzero(b.ts.to_numpy() == x["setup_ts"])[0])
            lv = cache[t - 2]
            lines.append(f"  candles {b.ts.iloc[t - 2]}..{b.ts.iloc[t]}: H1 {b.high.iloc[t - 2]:.2f} L1 {b.low.iloc[t - 2]:.2f}"
                         f" C1 {b.close.iloc[t - 2]:.2f} | C2 {b.close.iloc[t - 1]:.2f} > O2 {b.open.iloc[t - 1]:.2f} | "
                         f"L3 {b.low.iloc[t]:.2f} C3 {b.close.iloc[t]:.2f} | VAL {lv['val']:.2f} VAH {lv['vah']:.2f} "
                         f"high {lv['pmax']:.2f}")
            lines.append(f"    order buy {x['fill']:.2f}? stop {x['stop']:.2f} target {x['target']:.2f} -> filled "
                         f"{x['fill_ts']} at {x['fill']:.2f}, exit {x['exit_ts']} at {x['exit']:.2f} ({x['reason']}), "
                         f"R {x['R']:+.2f}")
    out.append(("C5", True, "RELIANCE trade listings printed below for a manual check"))

    print("Volume Profile + FVG checks\n")
    for k, ok, msg in out:
        print(f"{'PASS' if ok else 'FAIL'}  {k} {msg}")
    print(f"\n{sum(ok for _, ok, _ in out)} of {len(out)} checks passed.\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
