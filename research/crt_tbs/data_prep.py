"""Data for the CRT + TBS study. Only Bank Nifty's 5-minute bars need extending: the stored panel (to 2026-12-04) is
spliced with a read-only Upstox fetch from 2026-12-01 to 2026-12-09; the overlap must match exactly.
Everything else is reused: daily candles from research/data_cache/ema_system, stock 5-minute bars from
research/data_cache/vp_fvg, Nifty 5-minute bars from research/data_cache/oi_cpr (all checked in those studies).
Run from the repository root:  python research/crt_tbs/data_prep.py
"""
import sys
from datetime import date
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH))
from upstox_client import Upstox  # noqa: E402

OUT = RESEARCH / "data_cache" / "crt"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    u = Upstox(min_interval_s=0.15)
    stored = pd.read_parquet(RESEARCH / "ema_pullback" / "panel" / "BANKNIFTY_5m.parquet")
    live = u.candles_v3("NSE_INDEX|Nifty Bank", "minutes", 5, date(2026, 12, 1), date(2026, 12, 9))
    px = ["open", "high", "low", "close"]
    m = stored.merge(live, on="ts", suffixes=("_s", "_l"))
    bad = int((m[[f"{c}_s" for c in px]].to_numpy() != m[[f"{c}_l" for c in px]].to_numpy()).any(axis=1).sum())
    out = pd.concat([stored, live[live.ts > stored.ts.max()]]).drop_duplicates("ts").sort_values("ts")
    out.reset_index(drop=True).to_parquet(OUT / "BANKNIFTY_5m.parquet", index=False)
    row = dict(item="BANKNIFTY 5-minute", overlap=len(m), mismatched=bad, added=int((live.ts > stored.ts.max()).sum()),
               last=str(out.ts.max())[:16])
    pd.DataFrame([row]).to_csv(HERE / "results" / "data_check.csv", index=False)
    print(row)


if __name__ == "__main__":
    main()
