"""The pre-registered 2-year study (PREREGISTRATION.md sections 4-8). Run from the repository root:
    python research/ema_system/study_ema.py > research/ema_system/results/study_output.txt
Writes CSV tables to research/ema_system/results/.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_ema as E  # noqa: E402

OUT = HERE / "results"
MAIN = ["S1", "S2", "S3", "S4", "S5"]
NAMES = {"BH": "Buy and hold (same stocks)", "S1": "9/21", "S2": "21/50", "S3": "50/200",
         "S4": "Complete system", "S5": "Pair chosen by volatility", "S1f": "9/21, fresh crosses only",
         "S2f": "21/50, fresh crosses only", "S3f": "50/200, fresh crosses only",
         "S4_no200": "Complete, without the 200 filter", "S4_cross_only": "Complete, crossover entries only",
         "S4_exit921": "Complete, exit on 9/21 cross down", "NIFTY_BH": "Nifty 50 buy and hold"}
COST, COST_LOW, IDX_COST, IDX_STRESS = 0.003, 0.001, 0.0005, 0.001
R_CASH = 1.06 ** (1 / 252) - 1


def pct(x, d=1):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x * 100:+.{d}f}%"


def halves(eq, cal_w):
    cut = cal_w[cal_w <= pd.Timestamp("2025-12-09")][-1]
    e1 = eq[cut]
    return e1 - 1, eq.iloc[-1] / e1 - 1


def dd_dates(eq):
    path = np.r_[1.0, eq.to_numpy()]
    peak = np.maximum.accumulate(path)
    dd = path / peak - 1
    t = int(dd.argmin())
    p = int(np.argmax(path[:t + 1])) if t > 0 else 0
    idx = [None] + list(eq.index)
    return (idx[p].date() if idx[p] is not None else "start"), (idx[t].date() if idx[t] is not None else "start")


def main():
    cal = E.calendar()
    cal_w = E.window(cal)
    uni = E.core.load_universe()
    insts = [x for x in (E.instrument(s["sym"], cal, uni) for s in uni["stocks"]) if x is not None]
    nifty, bank = E.instrument("NIFTY", cal), E.instrument("BANKNIFTY", cal)
    conds = {x["sym"]: E.conditions(x) for x in insts + [nifty, bank]}
    T = len(cal_w)
    ks = np.arange(20, T - 20 + 1)
    print(f"EMA system study. Window {cal_w[0].date()} to {cal_w[-1].date()} ({T} sessions), "
          f"{len(insts)} stocks, cost {COST:.2%} round trip.\n")

    # market context
    nc = conds["NIFTY"]
    sl = slice(nifty["i0"], nifty["iend"] + 1)
    above = (nifty["C"][sl] > nc["e200"][sl]).mean()
    nres = E.run([nifty], "BH", IDX_COST, cal_w, conds=conds)
    print(f"Market: Nifty buy-and-hold {pct(nres['equity'].iloc[-1] - 1)}, max drawdown "
          f"{pct(E.stats(nres, cal_w)['maxdd'])}; Nifty closed above its EMA200 on {above:.0%} of sessions.\n")

    # main systems, base cost
    rows, eqs, nulls, trades_all = [], {"NIFTY_BH": nres["equity"]}, {}, []
    bh = E.run(insts, "BH", COST, cal_w, conds=conds)
    bhs = E.stats(bh, cal_w)
    for s in ["BH"] + MAIN:
        res = bh if s == "BH" else E.run(insts, s, COST, cal_w, conds=conds)
        st = E.stats(res, cal_w)
        h1, h2 = halves(res["equity"], cal_w)
        pk, tr = dd_dates(res["equity"])
        row = dict(system=s, name=NAMES[s], **st, half1=h1, half2=h2, dd_peak=pk, dd_trough=tr)
        eqs[s] = res["equity"]
        if s != "BH":
            t = res["trades"]
            lo, hi = E.month_boot_ci(t)
            null = E.null_totals(insts, res["held"], COST, ks)
            nulls[s] = null
            p = float((null >= st["total"]).mean())
            row.update(ci_lo=lo, ci_hi=hi, null_median=float(np.median(null)), null_p05=float(np.percentile(null, 5)),
                       null_p95=float(np.percentile(null, 95)), p_null=p,
                       start_entries=int((t.entry == cal_w[0]).sum()),
                       P1=bool(st["mean_net"] > 0 and lo > 0), P2=bool(p < (0.05 if s == "S4" else 0.01)),
                       P3=bool(st["sharpe"] >= bhs["sharpe"] and st["maxdd"] > bhs["maxdd"]))
            row["verdict"] = "pass" if row["P1"] and row["P2"] and row["P3"] else "not validated"
            trades_all.append(t.assign(system=s))
        rows.append(row)
    main_tab = pd.DataFrame(rows)
    main_tab.to_csv(OUT / "summary_stocks.csv", index=False)
    pd.DataFrame(eqs).to_csv(OUT / "equity_paths.csv", index_label="date")
    pd.DataFrame(nulls, index=ks).to_csv(OUT / "null_totals.csv", index_label="shift")
    pd.concat(trades_all).to_csv(OUT / "trades_main.csv", index=False)

    print("1. Stocks, 0.30 % cost (equal slices, idle cash 0 %)")
    for r in main_tab.itertuples():
        print(f"  {r.system:3s} {r.name:28s} total {pct(r.total)}  a year {pct(r.cagr)}  Sharpe {r.sharpe:5.2f}  "
              f"maxDD {pct(r.maxdd)} ({r.dd_peak}..{r.dd_trough})  invested {r.exposure:.0%}  "
              f"year1 {pct(r.half1)}  year2 {pct(r.half2)}")
    print()
    for r in main_tab[main_tab.system != "BH"].itertuples():
        print(f"  {r.system:3s} trades {r.trades:5d} (start {r.start_entries}, open at end {r.open_at_end})  "
              f"win {r.win:.0%}  mean {pct(r.mean_net, 2)} [{pct(r.ci_lo, 2)}, {pct(r.ci_hi, 2)}]  "
              f"median {pct(r.median_net, 2)}  avg win {pct(r.avg_win, 2)}  avg loss {pct(r.avg_loss, 2)}  "
              f"PF {r.pf:.2f}  held {r.bars:.1f} sessions")
    print()
    for r in main_tab[main_tab.system != "BH"].itertuples():
        print(f"  {r.system:3s} null (same-shift timing, {len(ks)} shifts): median {pct(r.null_median)}, "
              f"5-95 % {pct(r.null_p05)}..{pct(r.null_p95)}; system {pct(r.total)}, p = {r.p_null:.3f}  "
              f"| P1 {r.P1} P2 {r.P2} P3 {r.P3} -> {r.verdict}")

    # diagnostics
    print("\n2. Diagnostics (0.30 % cost)")
    drows = []
    for s in ["S1f", "S2f", "S3f", "S4_no200", "S4_cross_only", "S4_exit921"]:
        res = E.run(insts, s, COST, cal_w, conds=conds)
        st = E.stats(res, cal_w)
        null = E.null_totals(insts, res["held"], COST, ks)
        st.update(system=s, name=NAMES[s], p_null=float((null >= st["total"]).mean()))
        h1, h2 = halves(res["equity"], cal_w)
        st.update(half1=h1, half2=h2)
        drows.append(st)
        print(f"  {s:13s} {NAMES[s]:36s} total {pct(st['total'])}  Sharpe {st['sharpe']:5.2f}  maxDD {pct(st['maxdd'])}"
              f"  invested {st['exposure']:.0%}  trades {st.get('trades', 0):5d}  win {st.get('win', np.nan):.0%}  "
              f"mean {pct(st.get('mean_net'), 2)}  p {st['p_null']:.3f}")
    pd.DataFrame(drows).to_csv(OUT / "diagnostics.csv", index=False)

    # sensitivities
    print("\n3. Sensitivities")
    srows = []
    for s in ["BH"] + MAIN:
        a = E.stats(E.run(insts, s, COST_LOW, cal_w, conds=conds), cal_w)
        b = E.stats(E.run(insts, s, COST, cal_w, r_cash=R_CASH, conds=conds), cal_w)
        srows.append(dict(system=s, total_cost010=a["total"], sharpe_cost010=a["sharpe"], maxdd_cost010=a["maxdd"],
                          mean_net_cost010=a.get("mean_net", np.nan), total_cash6=b["total"],
                          sharpe_cash6=b["sharpe"], maxdd_cash6=b["maxdd"]))
        print(f"  {s:3s} cost 0.10 %: total {pct(a['total'])}, Sharpe {a['sharpe']:.2f}, mean/trade "
              f"{pct(a.get('mean_net'), 2)} | 0.30 % with 6 % on idle cash: total {pct(b['total'])}, "
              f"Sharpe {b['sharpe']:.2f}")
    pd.DataFrame(srows).to_csv(OUT / "sensitivity.csv", index=False)

    # indices
    print("\n4. Indices (descriptive; base 0.05 %, stress 0.10 %)")
    irows = []
    for ins in (nifty, bank):
        for s in ["BH"] + MAIN:
            r0 = E.run([ins], s, IDX_COST, cal_w, conds=conds)
            st = E.stats(r0, cal_w)
            st1 = E.stats(E.run([ins], s, IDX_STRESS, cal_w, conds=conds), cal_w)
            irows.append(dict(index=ins["sym"], system=s, name=NAMES[s], **st, total_stress=st1["total"]))
            print(f"  {ins['sym']:9s} {s:3s} {NAMES[s]:28s} total {pct(st['total'])} (stress {pct(st1['total'])})  "
                  f"Sharpe {st['sharpe']:5.2f}  maxDD {pct(st['maxdd'])}  invested {st['exposure']:.0%}  "
                  f"trades {st.get('trades', 0):3d}  win {st.get('win', np.nan):.0%}  "
                  f"PF {st.get('pf', np.nan):.2f}")
    pd.DataFrame(irows).to_csv(OUT / "indices.csv", index=False)


if __name__ == "__main__":
    main()
