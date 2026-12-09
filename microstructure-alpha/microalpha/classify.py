"""Trade-direction inference (PAPER xx-xxii; Lee & Ready, 1991).

* Quote test (Q): a trade above the prevailing midpoint is buyer-initiated,
  below it seller-initiated.
* Tick test (T): a trade above the previous different price is
  buyer-initiated, below it seller-initiated (zero-ticks inherit the last
  non-zero tick).
* Lee-Ready: quote test first, tick test for trades exactly at the midpoint.

If the feed carries the aggressor side (or both order ids, as order-level
exchange feeds do), use :func:`from_aggressor` instead: it is exact.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def quote_test(price: pd.Series, mid: pd.Series) -> pd.Series:
    """+1 above the midpoint, -1 below, 0 at the midpoint or without a quote."""
    s = np.sign(price.to_numpy(float) - mid.to_numpy(float))
    s = np.where(np.isnan(s), 0.0, s)
    return pd.Series(s.astype(np.int8), index=price.index)


def tick_test(price: pd.Series, groups) -> pd.Series:
    """Sign of the last non-zero price change within each group (symbol-day).

    The first trades of a group, before any price change, are 0 (unknown).
    """
    diff = price.groupby(groups, sort=False).diff()
    tick = np.sign(diff).replace(0.0, np.nan)
    tick = tick.groupby(groups, sort=False).ffill()
    return tick.fillna(0.0).astype(np.int8)


def lee_ready(price: pd.Series, mid: pd.Series, groups) -> pd.Series:
    q = quote_test(price, mid)
    t = tick_test(price, groups)
    return pd.Series(np.where(q != 0, q, t).astype(np.int8), index=price.index)


def from_aggressor(side: pd.Series) -> pd.Series:
    """Map an aggressor-side column ('B'/'S', 'BUY'/'SELL', +1/-1) to +1/-1."""
    if pd.api.types.is_numeric_dtype(side):
        return np.sign(side).astype(np.int8)
    s = side.astype(str).str.upper().str[0]
    return s.map({"B": 1, "S": -1}).fillna(0).astype(np.int8)


def aggressor_from_order_times(buy_order_ts: pd.Series, sell_order_ts: pd.Series) -> pd.Series:
    """Order-level feeds: the order that arrived later is the aggressor."""
    later_buy = buy_order_ts.to_numpy() > sell_order_ts.to_numpy()
    later_sell = sell_order_ts.to_numpy() > buy_order_ts.to_numpy()
    out = np.where(later_buy, 1, np.where(later_sell, -1, 0)).astype(np.int8)
    return pd.Series(out, index=buy_order_ts.index)
