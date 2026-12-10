"""Checks C1-C5 of PREREGISTRATION.md section 8. Run from the repository root:
    python research/vwap_extreme/check_vwapx.py > research/vwap_extreme/results/checks_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_vwapx as X  # noqa: E402

ARMS, SIDES = ("B0", "B1", "B2"), (1, -1)
COST = {"T1": 0.001, "T2": 0.003}


def key(trs, last_ts):
    return [(t["entry_ts"], t["entry"], t["exit_ts"], t["exit"]) for t in trs if t["exit_ts"] < last_ts]


def main():
    rng = np.random.default_rng(11)
    cal, uni = X.EM.calendar(), X.EM.core.load_universe()
    syms1 = list(X.VP.KEYS)
    syms2 = [s["sym"] for s in uni["stocks"]]
    out = []

    # C1 VWAP and sigma vs loops
    worst = 0.0
    d = X.t1_frame("INFY")
    days = d.day.unique()
    for day in rng.choice(days[-500:], 10, replace=False):
        g = d[d.day == day]
        sv = spv = spv2 = 0.0
        for r in g.itertuples():
            tp = (r.high + r.low + r.close) / 3
            sv += r.volume
            spv += tp * r.volume
            spv2 += tp * tp * r.volume
            if sv > 0:
                vw = spv / sv
                sg = np.sqrt(max(spv2 / sv - vw * vw, 0))
                worst = max(worst, abs(vw - r.vwap) / vw, abs(sg - r.sig) / vw)
    d2 = X.t2_frame("TCS", cal, uni)
    for i in rng.integers(100, len(d2), 30):
        w = d2.iloc[i - 19:i + 1]
        tp = (w.high + w.low + w.close) / 3
        vw = (tp * w.volume).sum() / w.volume.sum()
        sg = np.sqrt(max((tp * tp * w.volume).sum() / w.volume.sum() - vw * vw, 0))
        worst = max(worst, abs(vw - d2.vwap.iat[i]) / vw, abs(sg - d2.sig.iat[i]) / vw)
    out.append(("C1", worst < 1e-9, f"session VWAP and sigma (10 INFY sessions) and rolling 20-day VWAP and sigma "
                f"(30 TCS days) vs loops: max relative diff {worst:.1e}"))

    # C2 truncation
    bad, n_cmp = 0, 0
    for sym in rng.choice(syms1, 4, replace=False):
        full = X.t1_frame(sym)
        wdays = full.day[full.ts >= X.WIN_START].unique()
        for _ in range(2):
            cut = pd.Timestamp(rng.choice(wdays[25:-25])) + pd.Timedelta(hours=10, minutes=5 * int(rng.integers(0, 60)))
            part = X.t1_frame(sym, end=cut)
            last = part.ts.iloc[-1]
            for side in SIDES:
                for arm in ARMS:
                    a = key(X.trades(full, "T1", side, arm, COST["T1"], sym)[0], last)
                    b = key(X.trades(part, "T1", side, arm, COST["T1"], sym)[0], last)
                    n_cmp += len(a)
                    bad += int(a != b)
    for sym in rng.choice(syms2, 6, replace=False):
        full = X.t2_frame(sym, cal, uni)
        if full is None:
            continue
        wd = full.ts.iloc[full.attrs["i0"]:full.attrs["iend"]].to_numpy()
        cut = pd.Timestamp(rng.choice(wd[50:-50]))
        part = X.t2_frame(sym, cal, uni, end=cut)
        last = part.ts.iloc[-1]
        for side in SIDES:
            for arm in ARMS:
                a = key(X.trades(full, "T2", side, arm, COST["T2"], sym)[0], last)
                b = key(X.trades(part, "T2", side, arm, COST["T2"], sym)[0], last)
                n_cmp += len(a)
                bad += int(a != b)
    out.append(("C2", bad == 0, f"trades from data cut at random times (4 stocks x 2 cuts intraday, 6 stocks daily; 3 "
                f"arms, both sides) equal the full-data trades that ended before the cut: {n_cmp} trades compared, "
                f"{bad} mismatching sets"))

    # C3 hand-built sequences
    cases = []
    O = np.array([100, 100, 101, 94.0, 0, 0])
    H = np.array([101, 101, 102, 96.0, 0, 0])
    L = np.array([99, 99, 99.5, 93.0, 0, 0])
    C = np.array([100, 100.5, 101, 95.0, 0, 0])
    vw = np.array([105, 105, 105, 105.0, 0, 0])
    cases.append(("gap through stop", X.trade_exit(O, H, L, C, vw, 1, 3, 95, 1) == (94.0, 3, "stop")))
    H2 = H.copy(); L2 = L.copy(); O2 = O.copy()
    O2[3], H2[3], L2[3] = 100.0, 106.0, 94.0
    cases.append(("stop and target in one bar", X.trade_exit(O2, H2, L2, C, vw, 1, 3, 95, 1) == (95, 3, "stop")))
    vw3 = np.array([105, 105, 104, 103.5, 0, 0.0])
    O3, H3, L3 = O.copy(), H.copy(), L.copy()
    O3[3], H3[3], L3[3] = 101.0, 104.2, 100.5
    cases.append(("moving VWAP target", X.trade_exit(O3, H3, L3, C, vw3, 1, 3, 95, 1) == (104.0, 3, "target")))
    O4, H4, L4, C4 = O.copy(), H.copy(), L.copy(), C.copy()
    O4[3], H4[3], L4[3], C4[3] = 101.0, 102.0, 100.0, 101.5
    cases.append(("time exit", X.trade_exit(O4, H4, L4, C4, vw, 1, 3, 95, 1) == (101.5, 3, "time")))
    O5 = O.copy()
    O5[3] = 106.0
    H5 = H.copy()
    H5[3] = 107.0
    L5 = L.copy()
    L5[3] = 105.5
    cases.append(("target gap", X.trade_exit(O5, H5, L5, C, vw, 1, 3, 95, 1) == (106.0, 3, "target")))
    Os, Hs, Ls = np.array([100, 100, 99, 106.0]), np.array([101, 101, 100.5, 107.0]), np.array([99, 99, 98, 104.0])
    cases.append(("short gap through stop", X.trade_exit(Os, Hs, Ls, Ls, np.array([95.0] * 4), 1, 3, 105, -1)
                  == (106.0, 3, "stop")))
    # entry skips via a synthetic daily frame: signal bars engineered for a long B0 setup
    syn = pd.DataFrame(dict(open=[100, 100, 90, 88, 100, 100, 90, 101], high=[101, 101, 91, 89, 101, 101, 91, 102],
                            low=[99, 99, 89, 87, 99, 99, 89, 100], close=[100, 100, 90, 88, 100, 100, 90, 101]),
                       dtype=float)
    syn["ts"] = pd.date_range("2025-01-01", periods=len(syn), freq="D")
    syn["day"], syn["hm"] = syn.ts, 0
    syn["vwap"] = [100, 100, 99, 98, 98, 98, 97, 97.0]
    syn["sig"] = [1, 1, 1, 1, 1, 1, 1, 1.0]
    syn["rvol"] = 2.0
    syn.attrs.update(i0=1, iend=len(syn) - 1)
    tr, sk = X.trades(syn, "T2", 1, "B0", 0.0)
    cases.append(("skip: next open through the stop", sk["gap_stop"] >= 1))
    cases.append(("skip: next open at or above VWAP", sk["at_target"] >= 1))
    out.append(("C3", all(ok for _, ok in cases), "hand-built sequences: " + "; ".join(
        f"{n} {'ok' if ok else 'WRONG'}" for n, ok in cases)))

    # C4 RVOL uses only earlier sessions
    worst4 = 0.0
    for sym in rng.choice(syms1, 3, replace=False):
        full = X.t1_frame(sym)
        cut = pd.Timestamp("2026-03-16 12:00")
        part = X.t1_frame(sym, end=cut)
        m = full.merge(part[["ts", "rvol"]], on="ts", suffixes=("", "_p"))
        worst4 = max(worst4, float(np.nanmax(np.abs(m.rvol - m.rvol_p))))
    for sym in rng.choice(syms2, 3, replace=False):
        full = X.t2_frame(sym, cal, uni)
        if full is None:
            continue
        part = X.t2_frame(sym, cal, uni, end="2026-03-16")
        m = full.merge(part[["ts", "rvol"]], on="ts", suffixes=("", "_p"))
        worst4 = max(worst4, float(np.nanmax(np.abs(m.rvol - m.rvol_p))))
    out.append(("C4", worst4 == 0.0, f"RVOL on data cut at 16 March 2026 vs full data, 3 stocks per timeframe: max "
                f"difference {worst4:.1e}"))

    # C5 listing
    lines = []
    d = X.t1_frame("RELIANCE")
    d2 = X.t2_frame("RELIANCE", cal, uni)
    for tf, fr, side, k in (("T1", d, 1, 3), ("T1", d, -1, 2), ("T2", d2, 1, 5), ("T2", d2, -1, 5)):
        tr, _ = X.trades(fr, tf, side, "B2", COST[tf], "RELIANCE")
        lines.append(f"{tf} RELIANCE B2 {'long' if side == 1 else 'short'}: first {min(k, len(tr))} of {len(tr)} trades")
        for x in tr[:k]:
            t = x["entry_i"] - 1
            r0, r1 = fr.iloc[t - 1], fr.iloc[t]
            bl = lambda r: r.vwap - 2 * r.sig if side == 1 else r.vwap + 2 * r.sig  # noqa: E731
            ext = "low" if side == 1 else "high"
            lines.append(f"  signal {r1.ts}: {ext}s {getattr(r0, ext):.2f}/{getattr(r1, ext):.2f} vs 2-sigma band "
                         f"{bl(r0):.2f}/{bl(r1):.2f} | candle O {r1.open:.2f} C {r1.close:.2f} vs prior "
                         f"{'high' if side == 1 else 'low'} {r0.high if side == 1 else r0.low:.2f} | RVOL {r1.rvol:.2f} | "
                         f"VWAP {r1.vwap:.2f}")
            lines.append(f"    entry {x['entry_ts']} at {x['entry']:.2f}, stop {x['stop']:.2f}; exit {x['exit_ts']} at "
                         f"{x['exit']:.2f} ({x['reason']}), net {x['net']:+.2%}")
    out.append(("C5", True, "RELIANCE trade listings printed below for a manual check"))

    print("Extreme distance from VWAP checks\n")
    for k, ok, msg in out:
        print(f"{'PASS' if ok else 'FAIL'}  {k} {msg}")
    print(f"\n{sum(ok for _, ok, _ in out)} of {len(out)} checks passed.\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
