"""MCX Gold Mini (GOLDM Jan 2027, MCX_FO|578779) one-minute candles from Upstox, 2 Nov - 17 Dec 2026.

    python research/xau_ema9_vwap/data_mcx.py    -> research/data_cache/xau_vwap/goldm_1m.parquet
Needs UPSTOX_ACCESS_TOKEN in the environment.
"""
import sys
from datetime import date
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from upstox_client import Upstox  # noqa: E402

KEY, START, END = "MCX_FO|578779", date(2026, 11, 2), date(2026, 12, 17)
OUT = HERE.parent / "data_cache" / "xau_vwap" / "goldm_1m.parquet"


def main():
    df = Upstox().candles_v3(KEY, "minutes", 1, START, END)
    df = df.sort_values("ts").drop_duplicates("ts").reset_index(drop=True)
    ts = pd.to_datetime(df.ts)
    df["ts"] = ts.dt.tz_convert("UTC")
    df = df.rename(columns={"open": "o", "high": "h", "low": "l", "close": "c", "volume": "v"})[
        ["ts", "o", "h", "l", "c", "v", "oi"]]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)
    ist = df.ts.dt.tz_convert("Asia/Kolkata")
    day = ist.dt.date
    g = df.groupby(day)
    rep = pd.DataFrame(dict(bars=g.size(), first=ist.groupby(day).min().dt.strftime("%H:%M"),
                            last=ist.groupby(day).max().dt.strftime("%H:%M"), volume=g.v.sum(),
                            zero_vol=g.v.apply(lambda s: int((s == 0).sum()))))
    bad = ((df.h < df[["o", "c"]].max(1)) | (df.l > df[["o", "c"]].min(1)) | (df.h < df.l)).sum()
    print(rep.to_string())
    print(f"rows {len(df)}, days {len(rep)}, OHLC inconsistencies {bad}, price range {df.l.min():.0f}-{df.h.max():.0f}")


if __name__ == "__main__":
    main()
