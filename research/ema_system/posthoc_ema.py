"""Post-hoc comparisons for the report (not pre-registered; labelled as such). Run from the repository root after
study_ema.py:  python research/ema_system/posthoc_ema.py > research/ema_system/results/posthoc_output.txt
1. Returns by market phase, from the saved equity paths.
2. A static mix with the same average exposure as a system: that share of buy-and-hold of the same stocks, the rest
   in cash, never rebalanced.
"""
from pathlib import Path

import numpy as np
import pandas as pd

RES = Path(__file__).resolve().parent / "results"
COLS = ["BH", "NIFTY_BH", "S1", "S2", "S3", "S4", "S5"]
PHASES = [("2024-12-10", "2025-02-28", "Fall"), ("2025-03-01", "2025-09-30", "Rally"),
          ("2025-10-01", "2026-02-27", "Grind higher"), ("2026-03-01", "2026-10-31", "Chop, Nifty below its 200-day"),
          ("2026-11-01", "2026-12-09", "Rebound")]


def main():
    eq = pd.read_csv(RES / "equity_paths.csv", index_col=0, parse_dates=True)
    s = pd.read_csv(RES / "summary_stocks.csv").set_index("system")
    rows = []
    for a, b, name in PHASES:
        before = eq.loc[:pd.Timestamp(a) - pd.Timedelta(days=1)]
        base = before.iloc[-1] if len(before) else pd.Series(1.0, index=eq.columns)
        seg = eq.loc[a:b]
        row = dict(phase=name, start=seg.index[0].date(), end=seg.index[-1].date())
        row.update({c: seg[c].iloc[-1] / base[c] - 1 for c in COLS})
        rows.append(row)
    ph = pd.DataFrame(rows)
    ph.to_csv(RES / "posthoc_phases.csv", index=False)
    print("Returns by phase (post-hoc):")
    print(ph.to_string(index=False, float_format=lambda v: f"{v:+.1%}"))

    r = 1.06 ** (1 / 252) - 1
    cash = pd.Series((1 + r) ** np.arange(1, len(eq) + 1), index=eq.index)
    print(f"\nAll money in cash at 6 % a year: {cash.iloc[-1] - 1:+.2%}")
    mix_rows = []
    for k in ["S3", "S4"]:
        w = s.loc[k, "exposure"]
        for rate, c in (("0 %", 1.0), ("6 %", cash)):
            mix = w * eq["BH"] + (1 - w) * c
            path = np.r_[1.0, mix.to_numpy()]
            dd = (path / np.maximum.accumulate(path) - 1).min()
            mix_rows.append(dict(like=k, equity_share=w, cash_rate=rate, total=mix.iloc[-1] - 1, maxdd=dd))
            print(f"Static {w:.0%} in buy-and-hold + rest in cash at {rate} (same average exposure as {k}): "
                  f"total {mix.iloc[-1] - 1:+.2%}, max drawdown {dd:.1%}")
    pd.DataFrame(mix_rows).to_csv(RES / "posthoc_static_mix.csv", index=False)


if __name__ == "__main__":
    main()
