"""5-minute data for the Volume Profile + FVG study: the stored panel (to 2026-12-04) spliced with a read-only Upstox
fetch from 2026-12-01 to 2026-12-09 for the 40 large caps. The overlap (1-4 December) must match exactly.
Output: research/data_cache/vp_fvg/<SYM>_5m.parquet (gitignored) and results/data_check.csv.
Run from the repository root:  python research/vp_fvg/data_prep.py
"""
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH))
from upstox_client import Upstox  # noqa: E402

PANEL = RESEARCH / "ema_pullback" / "panel"
OUT = RESEARCH / "data_cache" / "vp_fvg"
KEYS = json.load(open(RESEARCH / "ema_pullback" / "stock_keys.json"))
PX = ["open", "high", "low", "close", "volume"]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    u = Upstox(min_interval_s=0.15)
    rows = []
    for sym, key in KEYS.items():
        f = sym.replace("&", "_")
        stored = pd.read_parquet(PANEL / f"{f}_5m.parquet")[["ts"] + PX]
        live = u.candles_v3(key, "minutes", 5, date(2026, 12, 1), date(2026, 12, 9))[["ts"] + PX]
        m = stored.merge(live, on="ts", suffixes=("_s", "_l"))
        bad = int((m[[f"{c}_s" for c in PX]].to_numpy() != m[[f"{c}_l" for c in PX]].to_numpy()).any(axis=1).sum())
        out = pd.concat([stored, live[live.ts > stored.ts.max()]]).drop_duplicates("ts").sort_values("ts")
        out.reset_index(drop=True).to_parquet(OUT / f"{f}_5m.parquet", index=False)
        rows.append(dict(sym=sym, overlap=len(m), mismatched=bad, added=int((live.ts > stored.ts.max()).sum()),
                         last=str(out.ts.max())[:16], rows=len(out), dup=int(out.ts.duplicated().sum())))
    chk = pd.DataFrame(rows)
    chk.to_csv(HERE / "results" / "data_check.csv", index=False)
    print(f"{len(chk)} stocks; overlap bars {chk.overlap.sum():,}; mismatched {chk.mismatched.sum()}; "
          f"added {chk.added.sum():,}; duplicates {chk.dup.sum()}; last bars {chk['last'].value_counts().to_dict()}; "
          f"requests {u.n_requests}")
    if chk.mismatched.sum():
        print(chk[chk.mismatched > 0].to_string())


if __name__ == "__main__":
    main()
