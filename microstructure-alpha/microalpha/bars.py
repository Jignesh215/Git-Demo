"""Bar-level PROXY of the strategy, for data with candles only (1-minute OHLCV).

Tick-by-tick data gives each trade's sign and the quotes around it. Candles give
neither, so every ingredient is replaced by a published bar-level estimator:

  trade sign x_t        -> bulk volume classification (Easley, Lopez de Prado &
                           O'Hara, 2012): buy share = Phi(r_t / sigma), so
                           x_t = (2 Phi - 1) x relative volume
  quote revision r_t    -> close-to-close 1-minute return (bps)
  duration (D&E)        -> 60 s / relative volume (busy minute = fast trading)
  bid-ask spread        -> Abdi & Ranaldo (2017) high-low-close estimator,
                           floored at one tick

Timing is causal: the decision uses data up to the CLOSE of bar t, the trade is
filled at the OPEN of bar t+1 (+/- half the estimated spread), and every
normaliser (volatility, volume profile, spread) uses past data only.

Limitation: x_t is a function of the bar's own price move, not an independent
measurement of order flow, so the "information content of trades" measured here
is a volume-weighted return effect (cf. Llorente, Michaely, Saar & Wang, 2002).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .config import VARConfig
from .var_model import HasbrouckVAR

_PHI = np.vectorize(lambda z: 0.5 * math.erfc(-z / math.sqrt(2.0)), otypes=[float])


def infer_tick(prices: np.ndarray) -> float:
    """Smallest price step present in the data (rounded to paise)."""
    u = np.unique(np.round(np.asarray(prices, float), 2))
    d = np.diff(u)
    d = d[d >= 0.0099]
    return float(np.round(d.min(), 2)) if len(d) else 0.05


def abdi_ranaldo_bps(high, low, close) -> float:
    """Abdi & Ranaldo (2017) spread estimate from consecutive bars, in bps."""
    h, lo, c = (np.log(np.asarray(v, float)) for v in (high, low, close))
    eta = 0.5 * (h + lo)
    prod = 4.0 * (c[:-1] - eta[:-1]) * (c[:-1] - eta[1:])
    s = np.sqrt(np.maximum(prod, 0.0))
    return float(1e4 * np.mean(s)) if len(s) else np.nan


def _relative_volume(df: pd.DataFrame, window: int = 20, min_days: int = 3) -> np.ndarray:
    """Volume / mean volume at the same minute over the previous ``window`` days."""
    minute = df["ts"].dt.hour * 60 + df["ts"].dt.minute
    piv = df.pivot_table(index="day", columns=minute, values="volume", aggfunc="sum")
    prof = piv.rolling(window, min_periods=min_days).mean().shift(1)
    key = pd.MultiIndex.from_arrays([df["day"], minute])
    stacked = prof.stack(future_stack=True)
    base = stacked.reindex(key).to_numpy(float)
    rel = df["volume"].to_numpy(float) / base
    rel = np.where(np.isfinite(rel) & (rel > 0), rel, 1.0)
    return np.clip(rel, 0.05, 20.0)


def bars_to_events(bars: pd.DataFrame, symbol: str, min_bars_per_day: int = 300,
                   spread_window: int = 20, sigma_halflife: float = 375.0,
                   spread_mode: str = "tick") -> pd.DataFrame:
    """Turn one symbol's 1-minute candles into the event panel used by the strategy.

    spread_mode: "tick" = one tick (typical touch spread of NIFTY 50 stocks for small
    orders; optimistic), "ar" = max(one tick, Abdi-Ranaldo estimate) (conservative).
    Either way the value used on day d comes from the previous ``spread_window`` days.
    """
    df = bars.sort_values("ts").reset_index(drop=True).copy()
    df["day"] = df["ts"].dt.normalize()
    tod = df["ts"].dt.hour * 60 + df["ts"].dt.minute
    df = df[(tod >= 9 * 60 + 15) & (tod <= 15 * 60 + 29)]
    counts = df.groupby("day")["ts"].transform("size")
    df = df[(counts >= min_bars_per_day) & (df["volume"] > 0)].reset_index(drop=True)

    g = df.groupby("day", sort=False)
    prev_close = g["close"].shift(1)
    mid = prev_close.fillna(df["open"])                    # price known before bar j
    r = 1e4 * (np.log(df["close"]) - np.log(mid))          # = mid_{j+1} - mid_j

    # causal volatility for BVC: EWMA of r^2 up to the previous bar
    var = (r**2).ewm(halflife=sigma_halflife, min_periods=60).mean().shift(1)
    sigma = np.sqrt(var).fillna(10.0).to_numpy()          # 10 bps until enough history
    buy_share = _PHI(np.clip(r.to_numpy() / np.maximum(sigma, 1e-9), -8, 8))
    rel_vol = _relative_volume(df)

    # per-day spread estimate and tick; trade with the trailing median (causal)
    daily = df.groupby("day").apply(
        lambda d: pd.Series({
            "ar_spread_bps": abdi_ranaldo_bps(d["high"], d["low"], d["close"]),
            "tick": infer_tick(d[["open", "high", "low", "close"]].to_numpy().ravel()),
            "price": float(d["close"].median()),
        }), include_groups=False)
    daily["tick_bps"] = 1e4 * daily["tick"] / daily["price"]
    if spread_mode == "tick":
        raw = daily["tick_bps"]
    elif spread_mode == "ar":
        raw = np.maximum(daily["ar_spread_bps"], daily["tick_bps"])
    else:
        raise ValueError(f"unknown spread_mode {spread_mode!r}")
    used = raw.rolling(spread_window, min_periods=3).median().shift(1)
    daily["spread_used_bps"] = used.fillna(raw.expanding().median().shift(1)).fillna(raw)
    hs = df["day"].map(daily["spread_used_bps"]).to_numpy(float) / 2e4

    open_ = df["open"].to_numpy(float)
    value = df["volume"].to_numpy(float) * (df["high"] + df["low"] + df["close"]).to_numpy(float) / 3
    ev = pd.DataFrame({
        "symbol": symbol,
        "day": df["day"],
        "ts": df["ts"],
        "price": df["close"].to_numpy(float),
        "size": rel_vol,                       # relative volume (x_mode signed_volume)
        "volume": df["volume"].to_numpy(float),
        "value": value,
        "bid": open_ * (1 - hs),               # executable at the bar's open
        "ask": open_ * (1 + hs),
        "mid": mid.to_numpy(float),
        "sign": 2.0 * buy_share - 1.0,         # BVC order imbalance in [-1, 1]
        "r": r.to_numpy(float),
        "duration": 60.0 / rel_vol,
        "log_duration": np.log(60.0 / rel_vol),
        "high": df["high"].to_numpy(float),
        "low": df["low"].to_numpy(float),
    })
    ev["pos"] = ev.groupby("day").cumcount()
    return ev


def bar_liquidity_features(events: pd.DataFrame, var_cfg: VARConfig | None = None) -> pd.DataFrame:
    """Daily liquidity features from bars, same columns as regime.daily_liquidity_features."""
    var_cfg = var_cfg or VARConfig(x_mode="signed_volume")
    rows = []
    for (sym, day), g in events.groupby(["symbol", "day"], sort=True):
        value_cr = g["value"].sum() / 1e7
        ret_bps = 1e4 * np.log(g["price"].iloc[-1] / g["mid"].iloc[0])
        row = {
            "symbol": sym, "day": day,
            "eff_spread_bps": abdi_ranaldo_bps(g["high"], g["low"], g["price"]),
            "amihud": abs(ret_bps) / max(value_cr, 1e-9),
            "trade_intensity": value_cr / len(g),
            "realized_vol_bps": float(np.sqrt(np.sum(g["r"].to_numpy() ** 2))),
            "traded_value": float(g["value"].sum()),
        }
        try:
            row["perm_impact_bps"] = HasbrouckVAR(var_cfg).fit(g).permanent_impact()
        except (ValueError, np.linalg.LinAlgError):
            row["perm_impact_bps"] = np.nan
        rows.append(row)
    return pd.DataFrame(rows)
