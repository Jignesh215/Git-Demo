"""XAUUSD one-minute BID and ASK candles from Dukascopy's public historical feed, 1 Dec 2022 - 17 Dec 2026.

    python -I research/xau_ema9_vwap/data_xau.py   -> research/data_cache/xau_vwap/xauusd_1m.parquet

Each day is one LZMA-compressed file of 1,440 records (24 bytes, big-endian): seconds from 00:00 UTC, open, close,
low, high (integers, price x 1000) and volume (float). Minutes without ticks repeat the last price with zero volume.
Raw files are kept in data_cache/xau_vwap/dukascopy/ and decoded with checks: low <= open, close <= high and a
plausible price.
"""
import lzma
import os
import struct
import sys
import time
import urllib.error
import urllib.request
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


PACE = {"delay": 1.2}                      # seconds between requests; the feed answers 429 when hit too fast


def fetch(day, side):
    path = RAW / f"{day:%Y%m%d}_{side}.bi5"
    if path.exists():
        return path
    url = URL.format(y=day.year, m=day.month - 1, d=day.day, side=side)
    for attempt in range(40):
        time.sleep(PACE["delay"])
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-backtest/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            tmp = path.with_suffix(".part")
            tmp.write_bytes(data)
            tmp.rename(path)
            PACE["delay"] = max(1.0, PACE["delay"] * 0.97)
            return path
        except urllib.error.HTTPError as e:
            if e.code == 404:
                path.write_bytes(b"")
                return path
            if e.code == 429:
                PACE["delay"] = min(PACE["delay"] * 1.5, 10.0)
                wait = e.headers.get("Retry-After")
                time.sleep(float(wait) if wait and wait.isdigit() else 60)
            else:
                time.sleep(min(2 ** attempt, 60))
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(min(2 ** attempt, 60))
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
    """Downloads newest day first, within a time budget (minutes, env XAU_BUDGET_MIN), then builds the parquet from
    the longest unbroken run of downloaded days that ends at the newest day. `--build` skips downloading."""
    RAW.mkdir(parents=True, exist_ok=True)
    days = [START + timedelta(k) for k in range((END - START).days + 1)]
    days = [d for d in days if d.weekday() != 5]                     # no trading on Saturdays (UTC)
    if "--build" not in sys.argv:
        budget = float(os.environ.get("XAU_BUDGET_MIN", "110")) * 60
        t0 = time.time()
        for k, d in enumerate(reversed(days)):
            for side in ("BID", "ASK"):
                fetch(d, side)
            if k % 20 == 0:
                print(f"{d}  {k + 1:4d}/{len(days)} days  {time.time() - t0:6.0f}s  pace {PACE['delay']:.2f}s", flush=True)
            if time.time() - t0 > budget:
                print(f"time budget reached at {d}", flush=True)
                break
    span = []
    for d in reversed(days):
        if all((RAW / f"{d:%Y%m%d}_{s}.bi5").exists() for s in ("BID", "ASK")):
            span.append(d)
        else:
            break
    span.sort()
    frames = []
    for d in span:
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
    print(f"span {span[0]} to {span[-1]} ({len(span)} calendar days with files); rows {len(df):,} with ticks, "
          f"trading days {len(per_day)}, bars per day median {per_day.median():.0f}")
    print(f"close spread ask-bid: median {spread.median():.3f}, 95th pct {spread.quantile(0.95):.3f}, "
          f"negative {int((spread < 0).sum())}; price {df.l.min():.2f}-{df.h.max():.2f}")


if __name__ == "__main__":
    sys.exit(main())
