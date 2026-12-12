"""5-minute Upstox candles for the VWAP + 10 EMA pullback study (read-only GET requests).

    python research/vwap_ema10_pullback/data_v10.py      (needs UPSTOX_ACCESS_TOKEN)

Writes research/data_cache/v10/bars_5m.parquet (stocks and indices, 2022-01-01 to 2026-12-11).
"""
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from upstox_client import Upstox  # noqa: E402

OUT = HERE.parent / "data_cache" / "v10"
START, END = date(2022, 1, 1), date(2026, 12, 11)

# The video's list, in the order it was named (core list first, then the sector suggestions).
STOCKS = {
    "BAJFINANCE": ("NSE_EQ|INE296A01032", "Nifty Fin Service"),
    "BAJAJFINSV": ("NSE_EQ|INE918I01026", "Nifty Fin Service"),
    "RELIANCE": ("NSE_EQ|INE002A01018", "NIFTY OIL AND GAS"),
    "TRENT": ("NSE_EQ|INE849A01020", "Nifty Consumption"),
    "TITAN": ("NSE_EQ|INE280A01028", "NIFTY CONSR DURBL"),
    "MARUTI": ("NSE_EQ|INE585B01010", "Nifty Auto"),
    "HINDUNILVR": ("NSE_EQ|INE030A01027", "Nifty FMCG"),
    "BRITANNIA": ("NSE_EQ|INE216A01030", "Nifty FMCG"),
    "HDFCBANK": ("NSE_EQ|INE040A01034", "Nifty Bank"),
    "HINDPETRO": ("NSE_EQ|INE094A01015", "NIFTY OIL AND GAS"),
    "DIXON": ("NSE_EQ|INE935N01020", "NIFTY CONSR DURBL"),
    "PHOENIXLTD": ("NSE_EQ|INE211B01039", "Nifty Realty"),
    "DLF": ("NSE_EQ|INE271C01023", "Nifty Realty"),
    "GODREJPROP": ("NSE_EQ|INE484J01027", "Nifty Realty"),
    "FORTIS": ("NSE_EQ|INE061F01013", "NIFTY HEALTHCARE"),
    "GLENMARK": ("NSE_EQ|INE935A01035", "NIFTY HEALTHCARE"),
    "GLAND": ("NSE_EQ|INE068V01023", "NIFTY HEALTHCARE"),
}
CORE = ["BAJFINANCE", "BAJAJFINSV", "RELIANCE", "TRENT", "TITAN", "MARUTI", "HINDUNILVR", "BRITANNIA"]
INDICES = sorted({s for _, s in STOCKS.values()} | {"Nifty 50"})


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    u = Upstox(min_interval_s=0.15)
    t0 = time.time()
    frames = []
    for name in list(STOCKS) + INDICES:
        key = STOCKS[name][0] if name in STOCKS else f"NSE_INDEX|{name}"
        df = u.candles_v3(key, "minutes", 5, START, END)
        df = df.assign(sym=name, kind="stock" if name in STOCKS else "index")
        frames.append(df)
        print(f"{name:20s} {len(df):7d} bars {df.ts.min()} .. {df.ts.max()}  ({u.n_requests} requests, "
              f"{time.time() - t0:.0f}s)", flush=True)
    bars = pd.concat(frames, ignore_index=True)
    bars["ts"] = pd.to_datetime(bars.ts).dt.tz_localize(None)
    bars.to_parquet(OUT / "bars_5m.parquet", index=False)
    print("saved", len(bars), "rows")


if __name__ == "__main__":
    main()
