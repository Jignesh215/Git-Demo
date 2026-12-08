import json, time
from datetime import date
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upstox_client import Upstox
OUT = Path(__file__).resolve().parent / "panel"; OUT.mkdir(exist_ok=True)
u = Upstox(min_interval_s=0.15)
keys = {"NIFTY": "NSE_INDEX|Nifty 50", "BANKNIFTY": "NSE_INDEX|Nifty Bank"}
keys.update(json.load(open(Path(__file__).resolve().parent / "stock_keys.json")))
t0 = time.time()
for i, (sym, k) in enumerate(keys.items()):
    f = OUT / f"{sym.replace('&','_')}_15m.parquet"
    if f.exists():
        continue
    df = u.candles_v3(k, "minutes", 15, date(2022, 1, 1), date(2026, 12, 4))
    df.to_parquet(f)
    print(i, sym, len(df), str(df.ts.min())[:16], str(df.ts.max())[:16], f"req={u.n_requests} t={time.time()-t0:.0f}s", flush=True)
print("FETCH DONE", u.n_requests, flush=True)
