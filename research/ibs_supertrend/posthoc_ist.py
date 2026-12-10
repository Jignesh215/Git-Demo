"""Post-hoc description for the report (not pre-registered; labelled as such). Run from the repository root:
    python research/ibs_supertrend/posthoc_ist.py > research/ibs_supertrend/results/posthoc_output.txt
The raw IBS effect in the window: the next day's close-to-close return after each IBS level, against all days.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_ist as X  # noqa: E402

OUT = HERE / "results"
BUCKETS = [(0.0, 0.1, "below 0.1 (the entry)"), (0.1, 0.5, "0.1 to 0.5"), (0.5, 0.9, "0.5 to 0.9"),
           (0.9, 1.0001, "above 0.9 (the exit)")]


def main():
    cal, uni = X.EM.calendar(), X.EM.core.load_universe()
    groups = {"NIFTY": ["NIFTY"], "BANKNIFTY": ["BANKNIFTY"],
              "stocks": [s["sym"] for s in uni["stocks"]]}
    rows = []
    for name, syms in groups.items():
        parts = []
        for s in syms:
            d = X.daily(s, cal, uni)
            if d is None:
                continue
            i0, iend = d.attrs["i0"], d.attrs["iend"]
            C = d.close.to_numpy(float)
            ib = X.ibs(d)
            t = np.arange(i0, iend)
            parts.append(pd.DataFrame(dict(ibs=ib[t], nxt=C[t + 1] / C[t] - 1,
                                           month=d.ts.iloc[t].dt.to_period("M").astype(str).to_numpy())))
        x = pd.concat(parts)
        x = x[np.isfinite(x.ibs)]
        base = x.nxt.mean()
        for lo, hi, lab in BUCKETS:
            g = x[(x.ibs >= lo) & (x.ibs < hi)]
            dl, dh = X.month_boot((g.nxt - base).to_numpy(), g.month.to_numpy())
            rows.append(dict(group=name, ibs=lab, days=len(g), share=len(g) / len(x), next_day=g.nxt.mean(),
                             all_days=base, excess=g.nxt.mean() - base, ci_lo=dl, ci_hi=dh))
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "posthoc_ibs_next_day.csv", index=False)
    print("Next day's return after each IBS level, window 10 Dec 2024 - 9 Dec 2026 (post-hoc; close to close, before "
          "costs). Excess = minus the all-days average; interval resamples calendar months.")
    for r in out.itertuples():
        print(f"  {r.group:9s} IBS {r.ibs:22s} {r.days:6d} days ({r.share:.0%})  next day {r.next_day * 100:+.3f}%  "
              f"excess {r.excess * 100:+.3f}% [{r.ci_lo * 100:+.3f}%, {r.ci_hi * 100:+.3f}%]")


if __name__ == "__main__":
    main()
