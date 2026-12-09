"""Fetch daily candles (2003 -> 2026-12-04) for the current NSE F&O stocks that are not among the 40 used so far.
Read-only market data; token from UPSTOX_ACCESS_TOKEN. Output goes to the shared (gitignored) panel folder."""
import json
import sys
import time
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from upstox_client import Upstox

OUT = HERE.parent / "ema_pullback" / "panel"
keys = json.load(open(HERE / "fno_keys.json"))
u = Upstox(min_interval_s=0.15)
END = date(2026, 12, 4)
for i, (sym, k) in enumerate(keys.items()):
    f = OUT / f"{sym}_1D.parquet"
    if f.exists():
        continue
    t0 = time.time()
    df = u.candles_v3(k, "days", 1, date(2003, 1, 1), END)
    df.to_parquet(f)
    print(i, sym, len(df), str(df.ts.min())[:10] if len(df) else None, f"{time.time() - t0:.1f}s req={u.n_requests}",
          flush=True)
print("FETCH DONE, requests:", u.n_requests, flush=True)
