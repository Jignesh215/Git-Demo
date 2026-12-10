"""Data for the EMA 9/20 + LinReg candles + ADX scalping study. Read-only Upstox GET requests; the token comes from
UPSTOX_ACCESS_TOKEN.

Nifty 50 index, 3-minute candles, 1 November 2024 to 9 December 2026 (warm-up before the 10 December 2024 window).
Checks: bars on the 09:15 grid, bars per session, and 15-minute candles built from them against 15-minute candles
built from the 5-minute bars of research/oi_cpr (they must match exactly).
Output (gitignored): research/data_cache/linreg/NIFTY_3m.parquet; summary in results/data_check.csv.
Run from the repository root:  python research/linreg_scalp/data_prep.py
"""
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH))
from upstox_client import Upstox  # noqa: E402

OUT = RESEARCH / "data_cache" / "linreg"
KEY = "NSE_INDEX|Nifty 50"


def naive(ts):
    ts = pd.to_datetime(ts)
    return ts.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None) if ts.dt.tz is not None else ts


def agg15(x, n_full):
    x = x.copy()
    x["day"] = x.ts.dt.normalize()
    x["k"] = ((x.ts - x.day - pd.Timedelta(minutes=555)).dt.total_seconds() // 900).astype(int)
    g = x.groupby(["day", "k"])
    a = pd.DataFrame(dict(open=g.open.first(), high=g.high.max(), low=g.low.min(), close=g.close.last(), n=g.ts.size()))
    return a[a.n == n_full].drop(columns="n")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (HERE / "results").mkdir(exist_ok=True)
    u = Upstox(min_interval_s=0.25)
    d = u.candles_v3(KEY, "minutes", 3, date(2024, 11, 1), date(2026, 12, 9))
    d["ts"] = naive(d.ts)
    d = d.sort_values("ts").drop_duplicates("ts").reset_index(drop=True)
    mins = (d.ts - d.ts.dt.normalize()).dt.total_seconds() / 60 - 555
    off = (mins < 0) | (mins % 3 != 0)
    per_day = d.groupby(d.ts.dt.normalize()).size()
    late = d.ts.dt.hour * 100 + d.ts.dt.minute > 1527
    d.to_parquet(OUT / "NIFTY_3m.parquet", index=False)

    five = pd.read_parquet(RESEARCH / "data_cache" / "oi_cpr" / "NIFTY_5m.parquet")
    five["ts"] = naive(five.ts)
    lo, hi = d.ts.min(), d.ts.max()
    five = five[(five.ts >= lo) & (five.ts <= hi)]
    f5 = five[((five.ts - five.ts.dt.normalize()).dt.total_seconds() / 60 - 555) % 5 == 0]
    a3 = agg15(d[~off & ~late], 5)
    a5 = agg15(f5[(f5.ts.dt.hour * 100 + f5.ts.dt.minute) <= 1525], 3)
    m = a3.join(a5, rsuffix="_5", how="inner")
    px = ["open", "high", "low", "close"]
    bad = int((~np.isclose(m[px].to_numpy(), m[[p + "_5" for p in px]].to_numpy(), rtol=0, atol=1e-6)).any(axis=1).sum())
    chk = dict(rows=len(d), first=str(d.ts.min()), last=str(d.ts.max()), sessions=len(per_day),
               sessions_125=int((per_day == 125).sum()), sessions_other=str(per_day[per_day != 125].to_dict()),
               off_grid=int(off.sum()), after_1527=int(late.sum()), compared_15min=len(m), mismatched_15min=bad)
    pd.DataFrame([chk]).to_csv(HERE / "results" / "data_check.csv", index=False)
    for k, v in chk.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
