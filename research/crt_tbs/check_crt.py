"""Checks K1-K5 of PREREGISTRATION.md section 8. Run from the repository root:
    python research/crt_tbs/check_crt.py > research/crt_tbs/results/checks_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_crt as X  # noqa: E402


def synth(c1, c2, c3=(100, 101, 99, 100)):
    d = pd.DataFrame([c1, c2, c3], columns=["open", "high", "low", "close"], dtype=float)
    d["ts"] = pd.date_range("2025-03-03", periods=3, freq="D")
    d["day"], d["hm"], d["valid"] = d.ts, 0, True
    d.attrs.update(i0=0, iend=2)
    return d


def exit_scalar(O, H, L, C, j0, last, entry, stop, target, side):
    for j in range(j0, last + 1):
        if j > j0:
            if side * O[j] <= side * stop:
                return O[j], "stop"
            if side * O[j] >= side * target:
                return O[j], "target"
        if (L[j] <= stop) if side == 1 else (H[j] >= stop):
            return stop, "stop"
        if (H[j] >= target) if side == 1 else (L[j] <= target):
            return target, "target"
    return C[last], "time"


def main():
    rng = np.random.default_rng(9)
    cal, uni = X.EM.calendar(), X.EM.core.load_universe()
    out = []

    # K1 pattern detection
    c1 = (100, 105, 95, 101)
    cases = [
        ("sweep below, body inside: CRT and TBS long", synth(c1, (99, 102, 94, 98)), 1, {"CRT": [1], "TBS": [1]}),
        ("gap below, close inside: CRT only", synth(c1, (94.5, 102, 94, 98)), 1, {"CRT": [1], "TBS": []}),
        ("outside candle: no long, no short", synth(c1, (99, 106, 94, 98)), 1, {"CRT": [], "TBS": []}),
        ("outside candle: no short", synth(c1, (99, 106, 94, 98)), -1, {"CRT": [], "TBS": []}),
        ("no sweep: no signal", synth(c1, (99, 102, 96, 98)), 1, {"CRT": [], "TBS": []}),
        ("close below the range: no signal", synth(c1, (99, 102, 94, 94.5)), 1, {"CRT": [], "TBS": []}),
        ("sweep above, body inside: short", synth(c1, (102, 106, 99, 103)), -1, {"CRT": [1], "TBS": [1]}),
    ]
    ok1 = []
    for name, d, side, exp in cases:
        got = {arm: list(X.signals(d, "T1", side, arm)) for arm in ("CRT", "TBS")}
        ok1.append((name, got == exp))
    d = synth(c1, (99, 102, 94, 98), (97, 104.5, 96.5, 104))  # high stays below the 105 target
    tr, _ = X.trades(d, "T1", 1, "TBS", "X1", 0.0)
    ok1.append(("entry 97 at candle 3, stop 94, target 105, exit at the 104 close",
                len(tr) == 1 and tr.entry.iat[0] == 97 and tr.stop.iat[0] == 94 and tr.target.iat[0] == 105
                and tr.exit.iat[0] == 104 and tr.reason.iat[0] == "time"))
    d = synth(c1, (99, 102, 94, 98), (97, 105.5, 96.5, 104))
    tr, _ = X.trades(d, "T1", 1, "TBS", "X1", 0.0)
    ok1.append(("target reached inside candle 3", len(tr) == 1 and tr.exit.iat[0] == 105 and tr.reason.iat[0] == "target"))
    d = synth(c1, (99, 102, 94, 98), (93, 99, 92, 98))
    tr, sk = X.trades(d, "T1", 1, "TBS", "X1", 0.0)
    ok1.append(("candle 3 opens below the stop: skipped", len(tr) == 0 and sk == 1))
    out.append(("K1", all(v for _, v in ok1), "; ".join(f"{n} {'ok' if v else 'WRONG'}" for n, v in ok1)))

    # K2 hourly candles vs their 5-minute bars
    worst, n2 = 0.0, 0
    for sym in ("NIFTY", "BANKNIFTY", "RELIANCE", "TCS"):
        h = X.hourly_frame(sym)
        f = X.load_5m(sym)
        for i in rng.integers(0, len(h), 25):
            r = h.iloc[i]
            b = f[(f.ts >= r.ts) & (f.ts < r.ts + pd.Timedelta(hours=1)) & (f.hm <= 1510)]
            exp = (b.open.iloc[0], b.high.max(), b.low.min(), b.close.iloc[-1])
            worst = max(worst, max(abs(a - e) for a, e in zip((r.open, r.high, r.low, r.close), exp)))
            n2 += 1
    out.append(("K2", worst == 0.0, f"{n2} random hourly candles (Nifty, Bank Nifty, 2 stocks) vs their 5-minute bars: "
                f"max diff {worst}"))

    # K3 truncation
    bad, n3 = 0, 0
    for sym in ("RELIANCE", "INFY", "NIFTY"):
        full_d = X.daily_frame(sym, cal, uni)
        full_h = X.hourly_frame(sym)
        for _ in range(2):
            cut_day = pd.Timestamp(rng.choice(full_d.ts.iloc[full_d.attrs["i0"] + 30:full_d.attrs["iend"] - 30].to_numpy()))
            part_d = X.daily_frame(sym, cal, uni, end=cut_day)
            cut_t = cut_day + pd.Timedelta(hours=12, minutes=5 * int(rng.integers(0, 30)))
            part_h = X.hourly_frame(sym, end=cut_t)
            for tf, f, p in (("T1", full_d, part_d), ("T2", full_h, part_h)):
                last = p.ts.iloc[-1]
                for side in (1, -1):
                    for arm in ("CRT", "TBS"):
                        for mode in ("X1", "X2"):
                            a, _ = X.trades(f, tf, side, arm, mode, 0.001, sym)
                            b, _ = X.trades(p, tf, side, arm, mode, 0.001, sym)
                            ka = [] if not len(a) else list(a[a.exit_ts < last][["entry_ts", "entry", "exit"]].itertuples(index=False))
                            kb = [] if not len(b) else list(b[b.exit_ts < last][["entry_ts", "entry", "exit"]].itertuples(index=False))
                            n3 += len(ka)
                            bad += int(ka != kb)
    out.append(("K3", bad == 0, f"trades from data cut at 6 random times (3 instruments, daily and hourly, both arms, "
                f"exits and sides) equal the full-data trades that ended before the cut: {n3} compared, {bad} mismatches"))

    # K4 exits vs step-by-step
    mism, n4 = 0, 0
    for tf, d in (("T1", X.daily_frame("HDFCBANK", cal, uni)), ("T2", X.hourly_frame("HDFCBANK"))):
        arrs = tuple(d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
        lo = d.attrs["i0"] if tf == "T1" else len(d) // 2
        for mode in ("X1", "X2"):
            j0 = rng.integers(lo, len(d) - 8, 300)
            ends = X.last_index(d, tf, mode, j0)
            K = 1 if mode == "X1" else (X.T1_HOLD_X2 if tf == "T1" else 6)
            sd = rng.choice([1, -1], 300)
            o = arrs[0][j0]
            stop = o * (1 - sd * rng.uniform(0.002, 0.03, 300))
            tgt = o * (1 + sd * rng.uniform(0.002, 0.04, 300))
            (wo, wh, wl, wc), m = X.VP.windows(arrs, j0, ends, K)
            px, _, why = X.VP.exit_batch(wo, wh, wl, wc, m, o, stop, tgt, sd, np.array(["open"] * 300))
            for k in range(300):
                rp, rw = exit_scalar(*arrs, j0[k], int(ends[k]), o[k], stop[k], tgt[k], sd[k])
                n4 += 1
                mism += int(not (np.isclose(rp, px[k]) and rw == why[k]))
    out.append(("K4", mism == 0, f"vectorised exits vs a step-by-step reference, {n4} random brackets (daily and hourly, "
                f"both exits, both sides): {mism} differ"))

    # K5 listings
    lines = []
    for tf, d, side in (("T1", X.daily_frame("RELIANCE", cal, uni), 1), ("T2", X.hourly_frame("RELIANCE"), -1)):
        tr, _ = X.trades(d, tf, side, "TBS", "X1", 0.003 if tf == "T1" else 0.001, "RELIANCE")
        lines.append(f"{tf} RELIANCE TBS {'long' if side == 1 else 'short'} X1: first 3 of {len(tr)} trades")
        for r in tr.head(3).itertuples():
            c1_, c2_, c3_ = (d.iloc[r.entry_i - 2], d.iloc[r.entry_i - 1], d.iloc[r.entry_i])
            lines.append(f"  c1 {c1_.ts} H {c1_.high:.2f} L {c1_.low:.2f} | c2 O {c2_.open:.2f} H {c2_.high:.2f} "
                         f"L {c2_.low:.2f} C {c2_.close:.2f} | c3 O {c3_.open:.2f} H {c3_.high:.2f} L {c3_.low:.2f} "
                         f"C {c3_.close:.2f}")
            lines.append(f"    entry {r.entry:.2f} stop {r.stop:.2f} target {r.target:.2f} -> exit {r.exit:.2f} "
                         f"({r.reason}), net {r.net:+.3%}")
    out.append(("K5", True, "trade listings printed below for a manual check"))

    print("CRT + TBS checks\n")
    for k, ok, msg in out:
        print(f"{'PASS' if ok else 'FAIL'}  {k} {msg}")
    print(f"\n{sum(ok for _, ok, _ in out)} of {len(out)} checks passed.\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
