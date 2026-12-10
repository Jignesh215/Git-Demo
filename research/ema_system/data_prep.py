"""Daily data for the EMA-system study: stored research panel spliced with a fresh read-only Upstox fetch.

For every instrument (218 F&O stocks of research/oversold40/universe.json, Nifty 50, Nifty Bank):
  stored  = research/ema_pullback/panel/<SYM>_1D.parquet up to 2026-12-04 (full history, needed to warm up EMA200)
  live    = Upstox v3 historical daily candles, about 1,100 calendar days to today (official OHLC)
The two must agree exactly on every overlapping date (OHLC); the series is stored rows before the first live date
followed by the live rows. Output: research/data_cache/ema_system/<SYM>.parquet (gitignored) and
results/data_check.csv. GET requests only; the token comes from UPSTOX_ACCESS_TOKEN and is never written.

Run from the repository root:  python research/ema_system/data_prep.py
"""
import sys
import time
from pathlib import Path
from urllib.parse import quote

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH / "oversold40"))
sys.path.insert(0, str(RESEARCH))
import core  # noqa: E402  (read-only reuse of the Oversold-40F universe and hygiene helpers)
import data as os_data  # noqa: E402
import replay  # noqa: E402

OUT = RESEARCH / "data_cache" / "ema_system"
COLS = ["date", "open", "high", "low", "close", "volume"]
BANK = dict(sym="BANKNIFTY", key="NSE_INDEX|Nifty Bank")


def fetch_bank(cfg):
    from upstox_client import Upstox
    client = Upstox(min_interval_s=0.15)
    end = os_data.now_ist().date()
    start = end - pd.Timedelta(days=cfg["data"]["history_days"])
    p = f"/v3/historical-candle/{quote(BANK['key'], safe='')}/days/1/{end:%Y-%m-%d}/{start:%Y-%m-%d}"
    return os_data._norm(Upstox._to_df(client._get(p)["data"]["candles"]))


def splice(sym, live):
    stored = replay.panel_raw(sym)[COLS]
    m = stored.merge(live, on="date", suffixes=("_s", "_l"))
    px = ["open", "high", "low", "close"]
    diff = np.max([np.abs(m[f"{c}_s"] - m[f"{c}_l"]).max() if len(m) else 0.0 for c in px])
    bad = int(((m[[f"{c}_s" for c in px]].to_numpy() != m[[f"{c}_l" for c in px]].to_numpy()).any(axis=1)).sum())
    first_live = live.date.min() if len(live) else pd.Timestamp.max
    out = pd.concat([stored[stored.date < first_live], live[COLS]]).sort_values("date").reset_index(drop=True)
    row = dict(sym=sym, stored_from=stored.date.min().date(), stored_to=stored.date.max().date(),
               live_from=live.date.min().date() if len(live) else None,
               live_to=live.date.max().date() if len(live) else None,
               overlap=len(m), mismatched_rows=bad, max_abs_diff=float(diff),
               added_after_stored=int((live.date > stored.date.max()).sum()), rows=len(out),
               dup_dates=int(out.date.duplicated().sum()))
    return out, row


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cfg, uni = core.load_config(), core.load_universe()
    t0 = time.time()
    nifty, raw = os_data.fetch_live(cfg, uni)
    bank = fetch_bank(cfg)
    print(f"live fetch done in {time.time() - t0:.0f}s")
    rows = []
    for sym, live in [("NIFTY", nifty), ("BANKNIFTY", bank)] + list(raw.items()):
        out, row = splice(sym, live)
        out.to_parquet(OUT / f"{sym}.parquet", index=False)
        rows.append(row)
    chk = pd.DataFrame(rows)
    chk.to_csv(HERE / "results" / "data_check.csv", index=False)
    print(f"instruments: {len(chk)}; overlap rows checked: {chk.overlap.sum():,}; "
          f"mismatched rows: {chk.mismatched_rows.sum()} (max |diff| {chk.max_abs_diff.max():.4g}); "
          f"duplicate dates: {chk.dup_dates.sum()}")
    print("latest date per instrument:", chk.live_to.value_counts().to_dict())
    if chk.mismatched_rows.sum():
        print(chk[chk.mismatched_rows > 0].to_string())


if __name__ == "__main__":
    main()
