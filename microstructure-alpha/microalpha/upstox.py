"""Upstox historical 1-minute candles (public endpoint, no access token needed).

Only candles (OHLCV) are available historically: no trades, no quotes. They feed the
bar-level PROXY of the strategy (see bars.py), not the tick-by-tick version.
Raw data is cached under data/ and is not committed to git.
"""
from __future__ import annotations

import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

API = "https://api.upstox.com/v3/historical-candle/{key}/minutes/1/{to}/{frm}"
MASTER = "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz"
HEADERS = {"Accept": "application/json", "User-Agent": "microalpha-research/1.0"}

# NIFTY 50 composition as of late 2025 (Tata Motors trades as TMPV after its
# Oct-2025 demerger). Index changes made during 2026 are NOT reflected.
NIFTY50 = (
    "ADANIENT ADANIPORTS APOLLOHOSP ASIANPAINT AXISBANK BAJAJ-AUTO BAJFINANCE BAJAJFINSV "
    "BEL BHARTIARTL CIPLA COALINDIA DRREDDY EICHERMOT ETERNAL GRASIM HCLTECH HDFCBANK "
    "HDFCLIFE HINDALCO HINDUNILVR ICICIBANK INDIGO INFY ITC JIOFIN JSWSTEEL KOTAKBANK LT "
    "M&M MARUTI MAXHEALTH NESTLEIND NTPC ONGC POWERGRID RELIANCE SBILIFE SBIN SHRIRAMFIN "
    "SUNPHARMA TATACONSUM TMPV TATASTEEL TCS TECHM TITAN TRENT ULTRACEMCO WIPRO"
).split()


def _get(url: str, retries: int = 5) -> bytes:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise
        except urllib.error.URLError:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise
    raise RuntimeError("unreachable")


def instrument_master(cache_dir: Path) -> pd.DataFrame:
    """NSE cash-equity instruments: trading_symbol, instrument_key, tick (rupees)."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / "NSE.json.gz"
    if not path.exists():
        path.write_bytes(_get(MASTER))
    rows = json.load(gzip.open(path))
    eq = [r for r in rows if r.get("segment") == "NSE_EQ" and r.get("instrument_type") == "EQ"]
    df = pd.DataFrame(eq)[["trading_symbol", "instrument_key", "isin", "name", "tick_size"]]
    df["tick"] = df["tick_size"] / 100.0  # paise -> rupees
    return df.set_index("trading_symbol")


def _month_chunks(start: str, end: str):
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    cur = s
    while cur <= e:
        stop = min(cur + pd.offsets.MonthEnd(0), e)
        yield cur, stop
        cur = stop + pd.Timedelta(days=1)


def fetch_candles(symbol: str, instrument_key: str, start: str, end: str, cache_dir: Path,
                  pause: float = 0.25) -> pd.DataFrame:
    """1-minute candles for [start, end], one request per calendar month, cached."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{symbol}_{start}_{end}.csv.gz"
    if path.exists():
        return pd.read_csv(path, parse_dates=["ts"])
    parts = []
    key = urllib.parse.quote(instrument_key, safe="")
    for frm, to in _month_chunks(start, end):
        url = API.format(key=key, to=to.strftime("%Y-%m-%d"), frm=frm.strftime("%Y-%m-%d"))
        payload = json.loads(_get(url))
        candles = payload.get("data", {}).get("candles", [])
        if candles:
            parts.append(pd.DataFrame(candles, columns=["ts", "open", "high", "low", "close",
                                                        "volume", "oi"]))
        time.sleep(pause)
    df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(
        columns=["ts", "open", "high", "low", "close", "volume", "oi"])
    # exchange local time (IST), tz-naive, oldest first
    df["ts"] = pd.to_datetime(df["ts"]).dt.tz_localize(None)
    df = df.drop(columns="oi").drop_duplicates("ts").sort_values("ts").reset_index(drop=True)
    df.to_csv(path, index=False, compression="gzip")
    return df


def download_universe(symbols, start: str, end: str, cache_dir: Path, log=print) -> dict:
    master = instrument_master(cache_dir)
    out = {}
    for i, s in enumerate(symbols, 1):
        if s not in master.index:
            log(f"[{i}/{len(symbols)}] {s}: not in instrument master, skipped")
            continue
        df = fetch_candles(s, master.loc[s, "instrument_key"], start, end, cache_dir)
        out[s] = df
        log(f"[{i}/{len(symbols)}] {s}: {len(df):,} bars, {df['ts'].dt.normalize().nunique()} days")
    return out
