"""EXPLORATORY (not pre-registered) sensitivity checks for the VWAP + Keltner study:
(a) the other reading of the exit (first close below the HIGHER of VWAP and the lower band), 5-minute;
(b) the pre-registered rule on 15-minute bars instead of 5-minute."""
import json, sys, time
import numpy as np, pandas as pd
import study_vwap as sv
from engine_vwap import load_vwap, signals_vwap, A0, A3

sv.N_NULL = 300
t0 = time.time(); rows = []
which = sys.argv[1] if len(sys.argv) > 1 else "both"
for tf, exit_on in [("5m", "higher"), ("15m", "lower")]:
    if which != "both" and which != tf:
        continue
    data = {s: load_vwap(str(sv.DATA / "panel" / f"{s}_{tf}.parquet"), tf=tf) for s in sv.SYMS
            if (sv.DATA / "panel" / f"{s}_{tf}.parquet").exists()}
    sigs = {(s, dr): signals_vwap(d, dr, exit_on=exit_on) for s, d in data.items() for dr in (1, -1)}
    for dr, e in [(1, A0), (1, A3), (-1, A3)]:
        for cost in (sv.BASE, sv.STRESS):
            r, T, port, _ = sv.eval_cell(data, sigs, e, dr, cost, null=(cost == sv.BASE))
            name = f"[{tf}, exit below {exit_on} line] {'Long' if dr == 1 else 'Short'} {e}" + (" @stress" if cost == sv.STRESS else "")
            rows.append(dict(cell=name, stocks=len(data), **r))
            pv = f" pct_vs_null={r['Pctile_vs_null']:.3f} null={r['Null_mean']:.4%}" if cost == sv.BASE else ""
            print(f"{name}: N={r['N']} exp={r['Expectancy']:.4%} gross={r['Gross']:.4%} CI=({r['CI_lo']:.4%},{r['CI_hi']:.4%})"
                  f"{pv} yrs+={r['YearsPositive']}/{r['Years']} avg_bars={r['AvgBars']:.1f} [{time.time()-t0:.0f}s]", flush=True)
pd.DataFrame(rows).to_csv(sv.RES / f"sensitivity_vwap_{which}.csv", index=False)
print("SENSITIVITY DONE")
