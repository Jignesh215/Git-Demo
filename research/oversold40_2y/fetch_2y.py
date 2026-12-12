"""Fresh Upstox pull for the 2-year Oversold-40F backtest (read-only GET requests).

Reuses the production fetch code of research/oversold40/data.py unchanged (imported, not edited) with a longer
history, so that every indicator is fully warmed up before the window starts on 12 December 2024.

    python research/oversold40_2y/fetch_2y.py        (needs UPSTOX_ACCESS_TOKEN in the environment)
"""
import json
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
OS40 = HERE.parent / "oversold40"
sys.path.insert(0, str(OS40))
import core  # noqa: E402
import data  # noqa: E402

OUT = HERE.parent / "data_cache" / "os40_2y"
FETCH_START = date(2022, 1, 1)


def main():
    cfg, uni = core.load_config(), core.load_universe()
    end = data.now_ist().date()
    cfg = dict(cfg, data=dict(cfg["data"], history_days=(end - FETCH_START).days))
    t0 = time.time()
    nifty, raw = data.fetch_live(cfg, uni, end=end)
    OUT.mkdir(parents=True, exist_ok=True)
    nifty.to_parquet(OUT / "nifty.parquet", index=False)
    pd.concat([d.assign(sym=s) for s, d in raw.items()], ignore_index=True).to_parquet(OUT / "stocks.parquet",
                                                                                        index=False)
    meta = dict(fetched_at_ist=data.now_ist().isoformat(timespec="seconds"), start=str(FETCH_START), end=str(end),
                seconds=round(time.time() - t0, 1), n_stocks=len(raw), config_hash=cfg["_hash"],
                nifty_rows=len(nifty), nifty_last=str(nifty.date.max().date()))
    (OUT / "fetch_meta.json").write_text(json.dumps(meta, indent=1))
    print(meta)


if __name__ == "__main__":
    main()
