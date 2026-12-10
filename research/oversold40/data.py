"""Market data for Oversold-40F (DESIGN.md section 5).

Live source: Upstox v3 historical daily candles, GET requests only, through research/upstox_client.py (which has no
order endpoints). The token is read from the UPSTOX_ACCESS_TOKEN environment variable and is never written anywhere.
Offline source (tests): the stored research panel, cut at an as-of date.

The intraday endpoint is deliberately not used: its same-day close matches the official close (carried by the
historical daily candle, which the backtest used) only on days with a closing-session print. RELIANCE, 8 December 2026:
no closing print, last trade 1322.1, official close 1327.1.
"""
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import numpy as np
import pandas as pd

import core

HERE = Path(__file__).resolve().parent
IST = timezone(timedelta(hours=5, minutes=30))
COLS = ["date", "open", "high", "low", "close", "volume"]


def now_ist():
    return datetime.now(IST)


def _norm(df):
    if not len(df):
        return pd.DataFrame(columns=COLS)
    df = df.copy()
    df["date"] = df.ts.dt.tz_localize(None).dt.normalize()
    df = df.drop_duplicates("date", keep="last").sort_values("date").reset_index(drop=True)
    return df[COLS]


def fetch_live(cfg, uni, end=None, log=print):
    """One request per instrument for about cfg.data.history_days calendar days ending today (IST)."""
    sys.path.insert(0, str(HERE.parent))
    from upstox_client import Upstox
    client = Upstox(min_interval_s=0.15)
    end = end or now_ist().date()
    start = end - timedelta(days=cfg["data"]["history_days"])

    def get(key):
        p = f"/v3/historical-candle/{quote(key, safe='')}/days/1/{end:%Y-%m-%d}/{start:%Y-%m-%d}"
        return _norm(Upstox._to_df(client._get(p)["data"]["candles"]))

    t0 = time.time()
    nifty = get(uni["index"]["key"])
    raw = {}
    for i, s in enumerate(uni["stocks"]):
        raw[s["sym"]] = get(s["key"])
        if (i + 1) % 50 == 0:
            log(f"  fetched {i + 1}/{len(uni['stocks'])} ({time.time() - t0:.0f}s)")
    log(f"  fetched {len(raw)} stocks and Nifty in {time.time() - t0:.0f}s, {client.n_requests} requests")
    return nifty, raw


def fetch_offline(cfg, uni, asof):
    """The stored panel cut at `asof`, over the same window length as a live run."""
    import replay
    asof = pd.Timestamp(asof)
    start = asof - pd.Timedelta(days=cfg["data"]["history_days"])

    def get(sym):
        d = replay.panel_raw(sym, end=min(asof, replay.END))
        return d.loc[d.date >= start, COLS].reset_index(drop=True)

    return get("NIFTY"), {s["sym"]: get(s["sym"]) for s in uni["stocks"]}


def validate(nifty, raw, cfg):
    """Checks before any decision (DESIGN.md section 5, step 4). Returns (ok, report)."""
    rep = dict(problems=[])
    if not len(nifty):
        rep["problems"].append("no Nifty data")
        return False, rep
    latest = nifty.date.max()
    rep["latest"] = latest
    if nifty.date.duplicated().any():
        rep["problems"].append("duplicate Nifty dates")
    if (nifty[["open", "high", "low", "close"]] <= 0).any().any():
        rep["problems"].append("non-positive Nifty price")
    have = [s for s, d in raw.items() if len(d) and (d.date == latest).any()]
    rep["coverage"] = len(have) / len(raw)
    rep["missing"] = sorted(set(raw) - set(have))
    if rep["coverage"] < cfg["data"]["min_coverage"]:
        rep["problems"].append(f"only {len(have)} of {len(raw)} stocks have a candle for {latest.date()}")
    dups = [s for s, d in raw.items() if d.date.duplicated().any()]
    if dups:
        rep["problems"].append(f"duplicate dates: {dups[:5]}")
    ahead = [s for s, d in raw.items() if len(d) and d.date.max() > latest]
    if ahead:
        rep["problems"].append(f"stocks with candles after Nifty's latest date: {ahead[:5]}")
    return not rep["problems"], rep


def prepare(nifty, raw, cfg, uni):
    """Indicator frames per stock on the Nifty calendar of the window. A stock with recorded breaks gets its
    indicators computed per segment (each segment restarts its warm-up) and the segments are stacked by date."""
    n = nifty[~(nifty[["open", "high", "low", "close"]] <= 0).any(axis=1)].reset_index(drop=True)
    cal = pd.DatetimeIndex(n.date)
    up = core.market_up(n, cfg)
    frames, cleaned = {}, {}
    for s in uni["stocks"]:
        sym = s["sym"]
        d = core.clean(raw[sym], cal, cfg["restart_gap"], uni["drop_before"].get(sym))
        cleaned[sym] = d
        segs = core.split(d, uni["breaks"].get(sym, []))
        parts = []
        for k, seg in enumerate(segs):
            if len(seg):
                parts.append(core.indicators(seg, cal, up, cfg).assign(seg=k))
        frames[sym] = (pd.concat(parts, ignore_index=True) if parts
                       else core.indicators(d.iloc[:0], cal, up, cfg).assign(seg=0))
    return frames, cleaned, cal, n, up


def matrices(frames, syms, cal):
    """Session arrays over the window calendar: open, close, RSI5, both signals, last known close, and the stock's
    own session dates (for the time stop)."""
    nt, ns = len(cal), len(syms)
    out = {k: np.full((nt, ns), np.nan) for k in ("open", "close", "rsi5", "signal", "setup")}
    own = {}
    for j, s in enumerate(syms):
        d = frames[s]
        idx = cal.get_indexer(d.date)
        keep = idx >= 0
        for k in out:
            out[k][idx[keep], j] = d[k].to_numpy(float)[keep]
        own[s] = np.sort(d.date.to_numpy()[keep])
    out["signal"] = out["signal"] == 1
    out["setup"] = out["setup"] == 1
    out["cf"] = pd.DataFrame(out["close"]).ffill().to_numpy()
    out["own"] = own
    return out


def jumps(cleaned, day, limit):
    """Stocks whose overnight gap or daily move on `day` is beyond +-limit (possible corporate action)."""
    rows = []
    for sym, d in cleaned.items():
        i = np.flatnonzero(d.date.to_numpy() == np.datetime64(day))
        if not len(i) or i[0] == 0:
            continue
        i = i[0]
        pc = d.close.iloc[i - 1]
        gap, move = d.open.iloc[i] / pc - 1, d.close.iloc[i] / pc - 1
        if abs(gap) >= limit or abs(move) >= limit:
            rows.append(dict(sym=sym, prev_date=d.date.iloc[i - 1].date(), prev_close=pc, open=d.open.iloc[i],
                             close=d.close.iloc[i], gap=gap, move=move))
    return pd.DataFrame(rows, columns=["sym", "prev_date", "prev_close", "open", "close", "gap", "move"])
