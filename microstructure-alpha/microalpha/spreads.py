"""Spread and trading-cost measures (PAPER i-x, xxiv).

Per trade (D = trade sign, P = price, M = prevailing midpoint, all in bps of M):

  quoted spread      (A - B) / M
  effective spread   2 D (P - M) / M          -- what a liquidity taker paid
  absolute effective 2 |P - M| / M            -- sign-free version
  realized spread    2 D (P - M_{t+h}) / M    -- what the liquidity provider kept
  price impact       2 D (M_{t+h} - M) / M    -- adverse selection / information

effective = realized + impact: the realized part pays order-processing and
inventory costs, the impact part is the asymmetric-information cost (PAPER i-iii).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

_GROUP = ["symbol", "day"]


def trade_spreads(events: pd.DataFrame, horizon_events: int = 10) -> pd.DataFrame:
    ev = events
    m = ev["mid"].to_numpy(float)
    p = ev["price"].to_numpy(float)
    d = ev["sign"].to_numpy(float)
    fut = ev.groupby(_GROUP, sort=False)["mid"].shift(-horizon_events).to_numpy(float)
    out = pd.DataFrame(index=ev.index)
    out["quoted_bps"] = 1e4 * (ev["ask"] - ev["bid"]).to_numpy(float) / m
    out["effective_bps"] = 1e4 * 2 * d * (p - m) / m
    out["abs_effective_bps"] = 1e4 * 2 * np.abs(p - m) / m
    out["realized_bps"] = 1e4 * 2 * d * (p - fut) / m
    out["impact_bps"] = 1e4 * 2 * d * (fut - m) / m
    return out


def daily_spread_summary(events: pd.DataFrame, horizon_events: int = 10) -> pd.DataFrame:
    """Value-weighted daily averages per symbol."""
    sp = trade_spreads(events, horizon_events)
    w = events["value"].to_numpy(float)
    df = sp.assign(symbol=events["symbol"].to_numpy(), day=events["day"].to_numpy(), _w=w)
    cols = list(sp.columns)

    def _wavg(g: pd.DataFrame) -> pd.Series:
        out = {}
        for c in cols:
            ok = np.isfinite(g[c].to_numpy())
            ww = g["_w"].to_numpy()[ok]
            out[c] = float(np.sum(g[c].to_numpy()[ok] * ww) / np.sum(ww)) if ww.sum() > 0 else np.nan
        out["n_trades"] = len(g)
        return pd.Series(out)

    return df.groupby(["symbol", "day"]).apply(_wavg, include_groups=False).reset_index()
