"""XAUUSD one-minute BID and ASK candles from Dukascopy's public historical feed, 1 Dec 2022 - 17 Dec 2026.

    python -I research/xau_ema9_vwap/data_xau.py   -> research/data_cache/xau_vwap/xauusd_1m.parquet

Each day is one LZMA-compressed file of 1,440 records (24 bytes, big-endian): seconds from 00:00 UTC, open, close,
low, high (integers, price x 1000) and volume (float). Minutes without ticks repeat the last price with zero volume.
Raw files are kept in data_cache/xau_vwap/dukascopy/ and decoded with checks: low <= open, close <= high and a
plausible price.
"""
import lzma
import struct
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RAW = HERE.parent / "data_cache" / "xau_vwap" / "dukascopy"
OUT = HERE.parent / "data_cache" / "xau_vwap" / "xauusd_1m.parquet"
START, END = date(2022, 12, 1), date(2026, 12, 17)
URL = "https://datafeed.dukascopy.com/datafeed/XAUUSD/{y}/{m:02d}/{d:02d}/{side}_candles_min_1.bi5"
SCALE = 1000.0
REC = struct.Struct(">5if")


def fetch(day, side):
    path = RAW / f"{day:%Y%m%d}_{side}.bi5"
    if path.exists():
        return path
    url = URL.format(y=day.year, m=day.month - 1, d=day.day, side=side)
    for attempt in range(6):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-backtest/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            tmp = path.with_suffix(".part")
            tmp.write_bytes(data)
            tmp.rename(path)
            return path
        except urllib.error.HTTPError as e:
            if e.code == 404:
                path.write_bytes(b"")
                return path
            time.sleep(2 ** attempt)
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(2 ** attempt)
    raise RuntimeError(f"could not fetch {url}")


def decode(path, day):
    raw = path.read_bytes()
    if not raw:
        return None
    data = lzma.decompress(raw, format=lzma.FORMAT_ALONE)
    n = len(data) // REC.size
    arr = np.array([REC.unpack_from(data, k * REC.size) for k in range(n)], dtype=np.float64)
    t0 = pd.Timestamp(day, tz="UTC")
    df = pd.DataFrame(dict(ts=t0 + pd.to_timedelta(arr[:, 0], unit="s"), o=arr[:, 1] / SCALE, c=arr[:, 2] / SCALE,
                           l=arr[:, 3] / SCALE, h=arr[:, 4] / SCALE, v=arr[:, 5]))
    bad = (df.l > df[["o", "c"]].min(axis=1) + 1e-9) | (df.h < df[["o", "c"]].max(axis=1) - 1e-9)
    if bad.any() or not df.c.between(500, 20000).all():
        raise ValueError(f"{path.name}: {int(bad.sum())} inconsistent candles or implausible prices")
    return df


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    days = [START + timedelta(k) for k in range((END - START).days + 1)]
    days = [d for d in days if d.weekday() != 5]                     # no trading on Saturdays (UTC)
    jobs = [(d, s) for d in days for s in ("BID", "ASK")]
    t0 = time.time()
    with ThreadPoolExecutor(4) as ex:
        for k, _ in enumerate(ex.map(lambda j: fetch(*j), jobs)):
            if k % 500 == 0:
                print(f"{k:5d}/{len(jobs)} files  {time.time() - t0:5.0f}s", flush=True)
    frames = []
    for d in days:
        b, a = decode(RAW / f"{d:%Y%m%d}_BID.bi5", d), decode(RAW / f"{d:%Y%m%d}_ASK.bi5", d)
        if b is None or a is None:
            continue
        m = b.merge(a, on="ts", suffixes=("", "_a"))
        m = m.rename(columns={"o_a": "ao", "h_a": "ah", "l_a": "al", "c_a": "ac", "v_a": "va"})
        m["v"] = m.v + m.va
        frames.append(m[["ts", "o", "h", "l", "c", "ao", "ah", "al", "ac", "v"]])
    df = pd.concat(frames, ignore_index=True)
    df = df[df.v > 0].reset_index(drop=True)
    df.to_parquet(OUT, index=False)
    spread = df.ac - df.c
    day = df.ts.dt.date
    per_day = df.groupby(day).size()
    print(f"rows {len(df):,} with ticks, days {len(per_day)}, bars per day median {per_day.median():.0f} "
          f"(min {per_day.min()}), {df.ts.min()} to {df.ts.max()}")
    print(f"close spread ask-bid: median {spread.median():.3f}, 95th pct {spread.quantile(0.95):.3f}, "
          f"negative {int((spread < 0).sum())}; price {df.l.min():.2f}-{df.h.max():.2f}")
    yr = df.groupby(df.ts.dt.year).agg(bars=("c", "size"), spread_med=("ac", lambda s: (s - df.c[s.index]).median()))
    print(yr.to_string())


if __name__ == "__main__":
    sys.exit(main())
