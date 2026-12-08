"""Read-only Upstox market-data client for research/backtesting.

- Uses only GET market-data endpoints. No order endpoints exist in this module.
- Token is read from the UPSTOX_ACCESS_TOKEN env var (never hard-coded).
- Responses are cached on disk (parquet) so backtests are reproducible offline.
"""
from __future__ import annotations

import os
import time
import json
import hashlib
from collections import deque
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import requests

BASE = "https://api.upstox.com"
CACHE = Path(os.environ.get("UPSTOX_CACHE", Path(__file__).resolve().parent / "data_cache"))
CACHE.mkdir(parents=True, exist_ok=True)

CANDLE_COLS = ["ts", "open", "high", "low", "close", "volume", "oi"]


class Upstox:
    def __init__(self, token: str | None = None, min_interval_s: float = 0.12):
        self.token = token or os.environ["UPSTOX_ACCESS_TOKEN"]
        self.s = requests.Session()
        self.s.headers.update({"Accept": "application/json", "Authorization": f"Bearer {self.token}"})
        self.min_interval_s = min_interval_s  # stay well under ~10 req/s
        self._last = 0.0
        self.n_requests = 0
        # Upstox limits: 50/s, 500/min, 2000/30min -> stay safely under the minute and 30-minute windows
        self._hist = deque()
        self.limits = [(60.0, 450), (1800.0, 1900)]

    # ------------------------------------------------------------------ http
    def _get(self, path: str, params: dict | None = None, retries: int = 5) -> dict:
        url = BASE + path
        for attempt in range(retries):
            wait = self.min_interval_s - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            for window, cap in self.limits:          # sliding-window throttle
                now = time.time()
                while self._hist and now - self._hist[0] > max(w for w, _ in self.limits):
                    self._hist.popleft()
                recent = [t for t in self._hist if now - t <= window]
                if len(recent) >= cap:
                    time.sleep(window - (now - recent[0]) + 0.5)
            self._last = time.time()
            self._hist.append(self._last)
            self.n_requests += 1
            try:
                r = self.s.get(url, params=params, timeout=60)
            except requests.RequestException:
                time.sleep(2 ** attempt)
                continue
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(2 ** attempt)
                continue
            try:
                body = r.json()
            except ValueError:
                raise RuntimeError(f"HTTP {r.status_code} non-JSON from {path}: {r.text[:200]}")
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code} {path} {params}: {json.dumps(body)[:400]}")
            return body
        raise RuntimeError(f"Exhausted retries for {path}")

    @staticmethod
    def _to_df(candles: list) -> pd.DataFrame:
        if not candles:
            return pd.DataFrame(columns=CANDLE_COLS)
        df = pd.DataFrame(candles, columns=CANDLE_COLS[: len(candles[0])])
        df["ts"] = pd.to_datetime(df["ts"])
        return df.sort_values("ts").drop_duplicates("ts").reset_index(drop=True)

    def _cached(self, key: str, fn) -> pd.DataFrame:
        f = CACHE / (hashlib.sha1(key.encode()).hexdigest()[:20] + ".parquet")
        if f.exists():
            return pd.read_parquet(f)
        df = fn()
        df.to_parquet(f)
        return df

    # ------------------------------------------------------ live instruments
    def candles_v3(self, key: str, unit: str, interval: int, start: date, end: date) -> pd.DataFrame:
        """Historical candles for a live instrument (index / equity / current F&O).
        unit: minutes|hours|days|weeks|months. Chunks the range to respect per-call limits."""
        span = {"minutes": 28 if interval <= 15 else 88, "hours": 88, "days": 3600, "weeks": 3600 * 3, "months": 3600 * 3}[unit]
        frames, cur_end = [], end
        while cur_end >= start:
            cur_start = max(start, cur_end - timedelta(days=span))
            k = f"v3|{key}|{unit}|{interval}|{cur_start}|{cur_end}"
            def fetch(cs=cur_start, ce=cur_end):
                p = f"/v3/historical-candle/{quote(key, safe='')}/{unit}/{interval}/{ce:%Y-%m-%d}/{cs:%Y-%m-%d}"
                return self._to_df(self._get(p)["data"]["candles"])
            # do not cache a window that includes today (incomplete)
            frames.append(fetch() if cur_end >= date.today() else self._cached(k, fetch))
            cur_end = cur_start - timedelta(days=1)
        frames = [f for f in frames if len(f)]
        if not frames:
            return pd.DataFrame(columns=CANDLE_COLS)
        return pd.concat(frames).sort_values("ts").drop_duplicates("ts").reset_index(drop=True)

    # --------------------------------------------------- expired derivatives
    def expiries(self, underlying_key: str) -> list[str]:
        return self._get("/v2/expired-instruments/expiries", {"instrument_key": underlying_key})["data"]

    def expired_option_contracts(self, underlying_key: str, expiry: str) -> pd.DataFrame:
        k = f"expopt|{underlying_key}|{expiry}"
        return self._cached(k, lambda: pd.DataFrame(self._get(
            "/v2/expired-instruments/option/contract", {"instrument_key": underlying_key, "expiry_date": expiry})["data"]))

    def expired_future_contracts(self, underlying_key: str, expiry: str) -> pd.DataFrame:
        k = f"expfut|{underlying_key}|{expiry}"
        return self._cached(k, lambda: pd.DataFrame(self._get(
            "/v2/expired-instruments/future/contract", {"instrument_key": underlying_key, "expiry_date": expiry})["data"]))

    def expired_candles(self, expired_key: str, interval: str, start: date, end: date) -> pd.DataFrame:
        """interval: 1minute|3minute|5minute|15minute|30minute|day"""
        k = f"expc|{expired_key}|{interval}|{start}|{end}"
        def fetch():
            p = f"/v2/expired-instruments/historical-candle/{quote(expired_key, safe='')}/{interval}/{end:%Y-%m-%d}/{start:%Y-%m-%d}"
            return self._to_df(self._get(p)["data"]["candles"])
        return self._cached(k, fetch)

    # ------------------------------------------------------ current options
    def option_contracts(self, underlying_key: str, expiry: str | None = None) -> pd.DataFrame:
        params = {"instrument_key": underlying_key}
        if expiry:
            params["expiry_date"] = expiry
        return pd.DataFrame(self._get("/v2/option/contract", params)["data"])
