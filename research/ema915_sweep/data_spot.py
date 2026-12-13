"""Nifty 50 index 1-minute candles for the 9/15 EMA + liquidity-sweep study (read-only Upstox GET requests).

    python research/ema915_sweep/data_spot.py     (needs UPSTOX_ACCESS_TOKEN)
"""
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "nifty_alpha_edge"))
from upstox_client import Upstox  # noqa: E402
from data_nae import clean  # noqa: E402

OUT = HERE.parent / "data_cache" / "ema915"
UND = "NSE_INDEX|Nifty 50"
START, END = date(2026, 5, 1), date(2026, 12, 11)     # warm-up from May; the test window starts 12 June 2026


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    u = Upstox(min_interval_s=0.15)
    spot = clean(u.candles_v3(UND, "minutes", 1, START, END))
    spot.to_parquet(OUT / "spot_1m.parquet", index=False)
    exps = sorted(u.expiries(UND))
    (OUT / "expiries.txt").write_text("\n".join(exps) + "\n")
    print(len(spot), spot.ts.min(), spot.ts.max(), "expired expiries:", exps[-30:], "requests", u.n_requests)


if __name__ == "__main__":
    main()
