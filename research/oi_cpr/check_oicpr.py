"""Checks K1-K5 of PREREGISTRATION.md section 8. Run from the repository root:
    python research/oi_cpr/check_oicpr.py > research/oi_cpr/results/checks_output.txt
Optional argument: an end date to run on part of the data (used while the option data was downloading).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_oicpr as X  # noqa: E402

COST = 0.0005


def exit_scalar(O, H, L, C, E, last, j0, stop, side, mode, target=None):
    for j in range(j0, last + 1):
        if j > j0 and side * O[j] <= side * stop:
            return O[j], "stop"
        if (L[j] <= stop) if side == 1 else (H[j] >= stop):
            return stop, "stop"
        if mode == "X2":
            if j > j0 and side * O[j] >= side * target:
                return O[j], "target"
            if (H[j] >= target) if side == 1 else (L[j] <= target):
                return target, "target"
        elif side * C[j] < side * E[j]:
            return (O[j + 1], "ema") if j < last else (C[j], "time")
    return C[last], "time"


def synth(rows):
    b = pd.DataFrame(rows, columns=["open", "high", "low", "close", "ema"], dtype=float)
    b["ts"] = pd.date_range("2025-01-01 09:30", periods=len(b), freq="5min")
    b["day"] = b.ts.dt.normalize()
    b["hm"] = b.ts.dt.hour * 100 + b.ts.dt.minute
    return b


def main(end=None):
    rng = np.random.default_rng(5)
    b, info = X.build(end)
    out = []

    # K1 CPR and EMA
    daily = pd.read_parquet(X.DAILY).set_index("date")
    worst = 0.0
    for d in rng.choice(b.day.unique(), 5, replace=False):
        prev = daily.index[daily.index < d][-1]
        H, L, C = daily.loc[prev, ["high", "low", "close"]]
        P = (H + L + C) / 3
        exp = dict(P=P, R1=2 * P - L, S1=2 * P - H, R2=P + H - L, S2=P - (H - L), BC=(H + L) / 2, TC=2 * P - (H + L) / 2)
        row = b[b.day == d].iloc[0]
        worst = max(worst, max(abs(row[k] - v) for k, v in exp.items()))
    s = X.load_spot(end)
    e, out_e = s.close.iloc[0], []
    for c in s.close:
        e = c * 2 / 21 + e * 19 / 21
        out_e.append(e)
    ew = float(np.max(np.abs(np.array(out_e[-3000:]) - s.ema.to_numpy()[-3000:])))
    out.append(("K1", worst < 1e-9 and ew < 1e-6, f"CPR levels on 5 random sessions vs hand formulas: max diff {worst:.1e}; "
                f"EMA 20 vs a loop over the last 3,000 bars: max diff {ew:.1e}"))

    # K2 OI aggregation by hand
    cpr = X.cpr_table()
    worst2, checked = 0.0, 0
    days = pd.DatetimeIndex(sorted(b.day.unique()))
    for d in rng.choice(days[1:], 3, replace=False):
        d = pd.Timestamp(d)
        e_ = info.set_index("day").expiry[d]
        o = X.load_opt(e_, end)
        atm = round(cpr.prev_close[d] / 50) * 50
        strikes = [atm + 50 * k for k in range(-10, 11)]
        allspot = pd.DatetimeIndex(sorted(X.load_spot(end).day.unique()))
        prev = allspot[allspot.get_loc(d) - 1]
        bars = b[b.day == d]
        for _, r in bars.sample(3, random_state=1).iterrows():
            tot = {"CE": [0.0, 0.0], "PE": [0.0, 0.0]}
            for key, g in o[o.strike.isin(strikes)].groupby("key"):
                gp = g[g.day == prev]
                if not len(gp):
                    continue
                base = gp.sort_values("ts").oi.iloc[-1]
                gt = g[(g.day == d) & (g.ts <= r.ts)].sort_values("ts")
                cur = gt.oi.iloc[-1] if len(gt) else base
                tot[g.type.iloc[0]][0] += cur
                tot[g.type.iloc[0]][1] += base
            worst2 = max(worst2, abs(tot["CE"][0] / tot["CE"][1] - 1 - r.dCE), abs(tot["PE"][0] / tot["PE"][1] - 1 - r.dPE))
            checked += 1
    out.append(("K2", worst2 < 1e-12, f"OI change rebuilt by hand from the raw contracts at {checked} random bars on 3 "
                f"sessions: max diff {worst2:.1e}"))

    # K3 truncation
    bad, n = 0, 0
    for _ in range(3):
        d = pd.Timestamp(rng.choice(days[5:-2]))
        cut = d + pd.Timedelta(hours=11, minutes=5 * int(rng.integers(0, 40)))
        bc, _ = X.build(cut)
        m = b.merge(bc[["ts", "dCE", "dPE", "ema"]], on="ts", suffixes=("", "_c"))
        diff = max(np.nanmax(np.abs(m.dCE - m.dCE_c)), np.nanmax(np.abs(m.dPE - m.dPE_c)), np.nanmax(np.abs(m.ema - m.ema_c)))
        bad += int(diff > 1e-12)
        for side in (1, -1):
            for arm in ("C0", "C1", "C1r"):
                for mode in ("X1", "X2"):
                    tf, _ = X.trades(b, side, arm, mode, COST)
                    tc, _ = X.trades(bc, side, arm, mode, COST)
                    last = bc.ts.iloc[-1]
                    a_ = [] if not len(tf) else list(tf[tf.exit_ts < last][["entry_ts", "entry", "exit_ts", "exit"]].itertuples(index=False))
                    b_ = [] if not len(tc) else list(tc[tc.exit_ts < last][["entry_ts", "entry", "exit_ts", "exit"]].itertuples(index=False))
                    n += len(a_)
                    bad += int(a_ != b_)
    out.append(("K3", bad == 0, f"OI changes, EMA and trades from data cut at 3 random times equal the full-data values "
                f"before the cut: {n} trades compared, {bad} mismatches"))

    # K4 exits: hand-built and scalar vs vectorised
    cases = []
    sb = synth([[100, 100.5, 99.6, 100.2, 99.0], [98.5, 99, 98, 98.6, 99.0], [98, 98, 98, 98, 99.0]])
    px, why, _ = X.exit_batch(X.arrays(sb), np.array([0]), np.array([99.0]), np.array([1]), "X1")
    cases.append(("gap through the stop", px[0] == 98.5 and why[0] == "stop"))
    sb = synth([[100, 100.5, 99.6, 100.2, 99.0], [100.2, 100.6, 99.8, 100.4, 100.0], [100.4, 100.5, 99.7, 99.8, 100.1],
                [99.9, 100.0, 99.5, 99.6, 100.0]])
    px, why, xi = X.exit_batch(X.arrays(sb), np.array([0]), np.array([99.0]), np.array([1]), "X1")
    cases.append(("close below EMA, exit next open", px[0] == 99.9 and why[0] == "ema" and xi[0] == 3))
    sb = synth([[100, 100.5, 99.6, 100.2, 99.0], [100.2, 100.6, 99.8, 100.4, 99.5], [100.4, 100.9, 100.1, 100.8, 99.8]])
    px, why, _ = X.exit_batch(X.arrays(sb), np.array([0]), np.array([99.0]), np.array([1]), "X1")
    cases.append(("time exit at the last close", px[0] == 100.8 and why[0] == "time"))
    px, why, _ = X.exit_batch(X.arrays(sb), np.array([0]), np.array([99.0]), np.array([1]), "X2", np.array([100.7]))
    cases.append(("target", px[0] == 100.7 and why[0] == "target"))
    sb2 = synth([[100, 100.5, 99.6, 100.2, 99.0], [100.2, 101.0, 98.9, 100.4, 99.5]])
    px, why, _ = X.exit_batch(X.arrays(sb2), np.array([0]), np.array([99.0]), np.array([1]), "X2", np.array([100.7]))
    cases.append(("stop and target in one bar: stop", px[0] == 99.0 and why[0] == "stop"))
    sb3 = synth([[100, 100.4, 99.5, 99.8, 101.0], [101.5, 102, 101, 101.2, 101.0]])
    px, why, _ = X.exit_batch(X.arrays(sb3), np.array([0]), np.array([101.0]), np.array([-1]), "X1")
    cases.append(("short gap through the stop", px[0] == 101.5 and why[0] == "stop"))
    a = X.arrays(b)
    mism = 0
    for _ in range(400):
        j0 = int(rng.integers(0, len(b) - 80))
        side = int(rng.choice([1, -1]))
        mode = str(rng.choice(["X1", "X2"]))
        o = a["open"][j0]
        stop = o * (1 - side * rng.uniform(0.001, 0.008))
        tgt = o * (1 + side * rng.uniform(0.001, 0.01))
        px, why, _ = X.exit_batch(a, np.array([j0]), np.array([stop]), np.array([side]), mode, np.array([tgt]))
        rp, rw = exit_scalar(a["open"], a["high"], a["low"], a["close"], a["ema"], int(a["last"][j0]), j0, stop, side,
                             mode, tgt)
        mism += int(not (np.isclose(px[0], rp) and why[0] == rw))
    out.append(("K4", all(ok for _, ok in cases) and mism == 0, "hand-built: " + "; ".join(
        f"{c} {'ok' if ok else 'WRONG'}" for c, ok in cases) + f"; vectorised vs step-by-step on 400 random cases: "
        f"{mism} differ"))

    # K5 listing
    lines = []
    for side in (1, -1):
        t, _ = X.trades(b, side, "C1", "X1", COST)
        lines.append(f"C1 X1 {'long' if side == 1 else 'short'}: first 3 of {len(t)} trades")
        for r in t.head(3).itertuples():
            sig = b.iloc[r.entry_i - 1]
            lvl = sig.R1 if side == 1 else sig.S1
            lines.append(f"  signal {sig.ts}: dCE {sig.dCE:+.2%} dPE {sig.dPE:+.2%} | close {sig.close:.2f} vs "
                         f"{'R1' if side == 1 else 'S1'} {lvl:.2f} and EMA {sig.ema:.2f} | P {sig.P:.2f}")
            lines.append(f"    entry {r.entry_ts} at {r.entry:.2f}, stop {r.stop:.2f}; exit {r.exit_ts} at {r.exit:.2f} "
                         f"({r.reason}), net {r.net:+.3%}")
    out.append(("K5", True, "trade listings printed below for a manual check"))

    print(f"OI + CPR + EMA 20 checks{'' if end is None else f' (data to {end})'}\n")
    for k, ok, msg in out:
        print(f"{'PASS' if ok else 'FAIL'}  {k} {msg}")
    print(f"\n{sum(ok for _, ok, _ in out)} of {len(out)} checks passed.\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
