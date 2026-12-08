import json, time
from datetime import date
from pathlib import Path
import pandas as pd
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upstox_client import Upstox

OUT = Path(__file__).resolve().parent / "panel"
OUT.mkdir(exist_ok=True)
u = Upstox(min_interval_s=0.15)
keys = {"NIFTY": "NSE_INDEX|Nifty 50", "BANKNIFTY": "NSE_INDEX|Nifty Bank"}
keys.update(json.load(open(Path(__file__).resolve().parent / "stock_keys.json")))
END = date(2026, 12, 4)   # last complete session before today
log = []
for i, (sym, k) in enumerate(keys.items()):
    for tf, unit, start in [("1H", "hours", date(2022, 1, 1)), ("1D", "days", date(1995, 1, 1))]:
        f = OUT / f"{sym.replace('&','_')}_{tf}.parquet"
        if f.exists():
            continue
        t0 = time.time()
        df = u.candles_v3(k, unit, 1, start, END)
        df.to_parquet(f)
        log.append((sym, tf, len(df), str(df.ts.min())[:10] if len(df) else None, str(df.ts.max())[:10] if len(df) else None))
        print(i, sym, tf, len(df), log[-1][3], log[-1][4], f"{time.time()-t0:.1f}s req={u.n_requests}", flush=True)
pd.DataFrame(log, columns=["sym", "tf", "rows", "first", "last"]).to_csv(OUT / "_fetch_log.csv", index=False)
print("done, requests:", u.n_requests)
