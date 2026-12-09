"""Trade and quote (TAQ-style) data pipeline -> event-time panel.

Input schemas (one row per print / per quote update, exchange local time):

    trades: symbol, ts, price, size            [optional: side, true_sign]
    quotes: symbol, ts, bid, ask               [optional: bid_size, ask_size]

Output of :func:`build_events` -- one row per (aggregated) trade, ordered by
symbol, day and time, with the quote prevailing before the trade and the
quote revision that followed it (PAPER xiv-xvii, xxiii):

    symbol, day, ts, pos, price, size, value, bid, ask, mid,
    sign, r (bps), duration (s), log_duration
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .classify import from_aggressor, lee_ready
from .config import DataConfig, SessionConfig


def _check(df: pd.DataFrame, cols: list[str], name: str) -> None:
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"{name} is missing columns {missing}")


def _time_of_day_seconds(ts: pd.Series) -> np.ndarray:
    return (ts - ts.dt.normalize()).dt.total_seconds().to_numpy()


def _hms_to_seconds(hms: str) -> float:
    h, m, s = (float(v) for v in hms.split(":"))
    return h * 3600 + m * 60 + s


def filter_session(df: pd.DataFrame, session: SessionConfig) -> pd.DataFrame:
    tod = _time_of_day_seconds(df["ts"])
    keep = (tod >= _hms_to_seconds(session.open_time)) & (tod <= _hms_to_seconds(session.close_time))
    return df.loc[keep]


def clean_quotes(quotes: pd.DataFrame, max_rel_spread: float) -> pd.DataFrame:
    """Drop non-positive, locked/crossed and implausibly wide quotes."""
    q = quotes
    mid = (q["bid"] + q["ask"]) / 2
    ok = (q["bid"] > 0) & (q["ask"] > q["bid"]) & ((q["ask"] - q["bid"]) / mid <= max_rel_spread)
    return q.loc[ok]


def clean_trades(trades: pd.DataFrame) -> pd.DataFrame:
    return trades.loc[(trades["price"] > 0) & (trades["size"] > 0)]


def aggregate_trades(trades: pd.DataFrame, resolution: str = "1s") -> pd.DataFrame:
    """PAPER xxiii: prints with the same price in the same second are one order.

    Keeps the timestamp of the first print and sums the size.
    """
    t = trades.sort_values(["symbol", "ts"], kind="stable")
    key = t["ts"].dt.floor(resolution)
    agg = {"ts": ("ts", "first"), "size": ("size", "sum"), "n_prints": ("size", "size")}
    for extra in ("side", "true_sign"):
        if extra in t.columns:
            agg[extra] = (extra, "first")
    out = (
        t.assign(_k=key)
        .groupby(["symbol", "_k", "price"], sort=False)
        .agg(**agg)
        .reset_index()
        .drop(columns="_k")
    )
    return out.sort_values(["symbol", "ts"], kind="stable").reset_index(drop=True)


def attach_prevailing_quote(
    trades: pd.DataFrame, quotes: pd.DataFrame, lag_seconds: float = 0.0
) -> pd.DataFrame:
    """For each trade: the last quote strictly before (trade time - lag), same day.

    A quote stamped at exactly the trade time is treated as a post-trade
    revision (conservative; PAPER xvii).
    """
    t = trades.copy()
    q = quotes[["symbol", "ts", "bid", "ask"]].copy()
    t["day"] = t["ts"].dt.normalize()
    q["day"] = q["ts"].dt.normalize()
    t["_lookup"] = t["ts"] - pd.to_timedelta(lag_seconds, unit="s")
    q = q.rename(columns={"ts": "quote_ts"})
    t = t.sort_values("_lookup", kind="stable")
    q = q.sort_values("quote_ts", kind="stable")
    out = pd.merge_asof(
        t,
        q,
        left_on="_lookup",
        right_on="quote_ts",
        by=["symbol", "day"],
        direction="backward",
        allow_exact_matches=False,
    )
    return out.drop(columns="_lookup").sort_values(["symbol", "ts"], kind="stable")


def build_events(
    trades: pd.DataFrame,
    quotes: pd.DataFrame,
    data_cfg: DataConfig | None = None,
    session: SessionConfig | None = None,
) -> pd.DataFrame:
    """Build the event-time panel used by every other module."""
    data_cfg = data_cfg or DataConfig()
    session = session or SessionConfig()
    _check(trades, ["symbol", "ts", "price", "size"], "trades")
    _check(quotes, ["symbol", "ts", "bid", "ask"], "quotes")

    t = clean_trades(filter_session(trades, session))
    q = clean_quotes(filter_session(quotes, session), data_cfg.max_rel_spread)
    if data_cfg.aggregate_resolution:
        t = aggregate_trades(t, data_cfg.aggregate_resolution)

    ev = attach_prevailing_quote(t, q, data_cfg.quote_lag_seconds)
    ev = ev.dropna(subset=["bid", "ask"]).reset_index(drop=True)
    ev["mid"] = (ev["bid"] + ev["ask"]) / 2
    ev["value"] = ev["price"] * ev["size"]

    groups = [ev["symbol"], ev["day"]]
    if "side" in ev.columns:
        ev["sign"] = from_aggressor(ev["side"])
    else:
        ev["sign"] = lee_ready(ev["price"], ev["mid"], groups)

    # Quote revision following trade t: mid prevailing before trade t+1 minus
    # mid prevailing before trade t, in basis points (Hasbrouck 1991).
    # Last trade of the day: revision up to the day's last valid quote.
    q_last = (
        q.assign(day=q["ts"].dt.normalize(), last_lm=np.log((q["bid"] + q["ask"]) / 2))
        .sort_values("ts", kind="stable")
        .groupby(["symbol", "day"], as_index=False)["last_lm"]
        .last()
    )
    ev = ev.merge(q_last, on=["symbol", "day"], how="left")
    g = ev.groupby(["symbol", "day"], sort=False)
    log_mid = np.log(ev["mid"])
    next_log_mid = log_mid.groupby([ev["symbol"], ev["day"]], sort=False).shift(-1)
    next_log_mid = next_log_mid.fillna(ev["last_lm"])
    ev["r"] = 1e4 * (next_log_mid - log_mid)

    # Durations between trades (PAPER xliv, Dufour & Engle 2000).
    tod = _time_of_day_seconds(ev["ts"])
    prev_tod = pd.Series(tod, index=ev.index).groupby([ev["symbol"], ev["day"]], sort=False).shift(1)
    prev_tod = prev_tod.fillna(_hms_to_seconds(session.open_time))
    ev["duration"] = np.maximum(tod - prev_tod.to_numpy(), data_cfg.min_duration_seconds)
    ev["log_duration"] = np.log(ev["duration"])
    ev["pos"] = g.cumcount().astype(np.int64)

    cols = [
        "symbol", "day", "ts", "pos", "price", "size", "value", "bid", "ask", "mid",
        "sign", "r", "duration", "log_duration",
    ]
    extra = [c for c in ("n_prints", "true_sign") if c in ev.columns]
    return ev[cols + extra].reset_index(drop=True)


def iter_days(events: pd.DataFrame):
    """Yield (symbol, day, frame) in chronological order."""
    for (sym, day), frame in events.groupby(["symbol", "day"], sort=True):
        yield sym, day, frame
