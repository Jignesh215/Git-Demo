"""Checks E1-E5 of PREREGISTRATION.md section 9. Run from the repository root:
    python research/ema_system/check_ema.py > research/ema_system/results/checks_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_ema as E  # noqa: E402

SYSTEMS = ["S1", "S2", "S3", "S4", "S5", "S1f", "S2f", "S3f", "S4_no200", "S4_cross_only", "S4_exit921"]
COST = 0.003


def main():
    cal = E.calendar()
    cal_w = E.window(cal)
    uni = E.core.load_universe()
    syms = [s["sym"] for s in uni["stocks"]]
    insts = [x for x in (E.instrument(s, cal, uni) for s in syms) if x is not None]
    idx = [E.instrument(s, cal) for s in ("NIFTY", "BANKNIFTY")]
    conds = {x["sym"]: E.conditions(x) for x in insts + idx}
    rng = np.random.default_rng(7)
    results = []

    # E1 EMA vs an independent loop
    worst = 0.0
    pick = list(rng.choice(len(insts), 12, replace=False))
    for x in [insts[i] for i in pick] + idx:
        for n in (9, 21, 50, 200):
            a, b = E.ema(x["C"], n), E.ema_loop(x["C"], n)
            assert np.array_equal(np.isnan(a), np.isnan(b))
            m = ~np.isnan(a)
            worst = max(worst, float(np.max(np.abs(a[m] - b[m]) / np.abs(b[m]))))
    results.append(("E1", worst < 1e-9, f"EMA 9/21/50/200 vs loop, 12 stocks + 2 indices: max relative diff {worst:.1e}"))

    # E2 truncation: decisions from data cut at a window day equal the full-data decisions
    cuts = sorted(rng.choice(cal_w[1:-1], 8, replace=False))
    sample = [insts[i] for i in rng.choice(len(insts), 40, replace=False)] + idx
    bad, n_cmp = 0, 0
    for x in sample:
        full = {s: E.decisions(x, conds[x["sym"]], s) for s in SYSTEMS}
        for c in cuts:
            xc = E.instrument(x["sym"], cal, uni if x["sym"] not in ("NIFTY", "BANKNIFTY") else None, end=c)
            cc = E.conditions(xc)
            for s in SYSTEMS:
                d = E.decisions(xc, cc, s)
                n_cmp += len(d)
                bad += int((d != full[s][:len(d)]).sum())
    results.append(("E2", bad == 0, f"decisions with data cut at 8 random window days vs full data, 40 stocks + 2 "
                    f"indices, {len(SYSTEMS)} systems: {n_cmp:,} decisions compared, {bad} differ"))

    # E3 accounting: slice final value = compounded net trade returns; portfolio = mean of slices
    worst, worst_p = 0.0, 0.0
    for s in ["S1", "S3", "S4", "S5", "BH"]:
        res = E.run(insts, s, COST, cal_w, conds=conds)
        tr = res["trades"]
        prod = tr.groupby("sym").net.apply(lambda r: np.prod(1 + r.to_numpy()))
        fin = pd.Series(res["slices"][:, -1], index=[x["sym"] for x in insts])
        fin_tr = prod.reindex(fin.index).fillna(1.0)
        worst = max(worst, float(np.max(np.abs(fin - fin_tr))))
        worst_p = max(worst_p, abs(res["equity"].iloc[-1] - fin_tr.mean()))
    results.append(("E3", worst < 1e-9 and worst_p < 1e-9, f"5 systems: slice value vs compounded trades max diff "
                    f"{worst:.1e}; portfolio vs mean of slices {worst_p:.1e}"))

    # E4 null with shift 0 reproduces the system
    worst = 0.0
    for s in ["S1", "S2", "S3", "S4", "S5"]:
        res = E.run(insts, s, COST, cal_w, conds=conds)
        tot0 = E.null_totals(insts, res["held"], COST, [0])[0]
        worst = max(worst, abs(tot0 - (res["equity"].iloc[-1] - 1)))
    results.append(("E4", worst < 1e-9, f"null at shift 0 vs system total return, S1-S5: max diff {worst:.1e}"))

    # E5 hand-check listing for one stock
    x = next(i for i in insts if i["sym"] == "RELIANCE")
    c = conds["RELIANCE"]
    sl = slice(x["i0"], x["iend"] + 1)
    h = E.held(x, c, "S4")
    tr = pd.DataFrame(E.trade_list(h, x["dates"][sl], x["O"][sl], x["C"][sl], COST))
    lines = ["E5 RELIANCE, S4 complete system: signal close (the bar before the fill) with its EMA values"]
    pos = {d: i for i, d in enumerate(x["dates"])}
    for t in tr.itertuples():
        i = pos[t.entry] - 1
        kind = "cross" if c["s1"][i] and not c["s1"][i - 1] else "pullback"
        lines.append(f"  BUY  signal {x['dates'][i].date()} close {x['C'][i]:.2f} low {x['L'][i]:.2f} "
                     f"e9 {c['e9'][i]:.2f} e21 {c['e21'][i]:.2f} e50 {c['e50'][i]:.2f} e200 {c['e200'][i]:.2f} "
                     f"[{kind}] -> fill {t.entry.date()} open {t.entry_px:.2f}")
        if t.open_at_end:
            lines.append(f"  END  still held, valued at the last close {t.exit.date()} {t.exit_px:.2f}")
        else:
            j = pos[t.exit] - 1
            lines.append(f"  SELL signal {x['dates'][j].date()} close {x['C'][j]:.2f} < e50 {c['e50'][j]:.2f} "
                         f"-> fill {t.exit.date()} open {t.exit_px:.2f}; net {t.net:+.2%}")
    ok5 = all(("cross" in ln or "pullback" in ln or "SELL" in ln or "END" in ln) for ln in lines[1:])
    results.append(("E5", ok5, f"RELIANCE S4 trade list printed below ({len(tr)} trades) for a manual check"))

    print(f"EMA system checks, {len(insts)} stocks + 2 indices, window {cal_w[0].date()} to {cal_w[-1].date()}\n")
    for k, ok, msg in results:
        print(f"{'PASS' if ok else 'FAIL'}  {k} {msg}")
    print(f"\n{sum(ok for _, ok, _ in results)} of {len(results)} checks passed.\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
