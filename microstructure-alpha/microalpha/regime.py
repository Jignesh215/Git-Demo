"""Liquidity regime overlay (PAPER phase 2: iv, viii, xii, xiii, xxvi).

Daily liquidity features per symbol -> market median -> robust z-score against
the trailing window (strictly past days) -> weighted stress score -> regime
with hysteresis -> exposure multiplier applied on the NEXT day.

High trading activity counts as stress, not as liquidity (PAPER viii, xlv).
Outside indicators (India VIX, AAA-G-sec credit spread, MIBOR-OIS, term
spread...) can be added through ``external`` (PAPER xiii).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import RegimeConfig, VARConfig
from .spreads import trade_spreads
from .var_model import HasbrouckVAR


def daily_liquidity_features(events: pd.DataFrame, fit_var: bool = True,
                             var_cfg: VARConfig | None = None) -> pd.DataFrame:
    """One row per symbol-day. Higher = worse liquidity for every column."""
    var_cfg = var_cfg or VARConfig()
    sp = trade_spreads(events, horizon_events=10)
    rows = []
    for (sym, day), g in events.groupby(["symbol", "day"], sort=True):
        s = sp.loc[g.index]
        w = g["value"].to_numpy(float)
        session_minutes = max((g["ts"].iloc[-1] - g["ts"].iloc[0]).total_seconds() / 60.0, 1.0)
        ret_bps = 1e4 * np.log(g["mid"].iloc[-1] / g["mid"].iloc[0])
        value_cr = w.sum() / 1e7  # Rs crore
        row = {
            "symbol": sym,
            "day": day,
            "eff_spread_bps": float(np.sum(s["abs_effective_bps"].to_numpy() * w) / w.sum()),
            "quoted_spread_bps": float(s["quoted_bps"].median()),
            "amihud": float(abs(ret_bps) / max(value_cr, 1e-9)),
            "trade_intensity": len(g) / session_minutes,
            "realized_vol_bps": float(np.sqrt(np.nansum(g["r"].to_numpy() ** 2))),
            "traded_value": float(w.sum()),
            "median_trade_value": float(np.median(w)),
            "n_trades": len(g),
        }
        if fit_var:
            try:
                f = HasbrouckVAR(var_cfg).fit(g)
                row["perm_impact_bps"] = f.permanent_impact()
                row["info_share"] = f.information_share()
            except (ValueError, np.linalg.LinAlgError):
                row["perm_impact_bps"] = np.nan
                row["info_share"] = np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def _robust_z(series: pd.Series, lookback: int, min_hist: int, min_rel_scale: float) -> pd.Series:
    """z of today vs a trailing window that ENDS YESTERDAY (no look-ahead).

    The scale is floored at ``min_rel_scale`` x |median| so that a calm
    period with a tiny MAD does not turn a 3% move into a "5-sigma" event.
    """
    past = series.shift(1)
    roll = past.rolling(lookback, min_periods=min_hist)
    med = roll.median()
    mad = roll.apply(lambda a: np.median(np.abs(a[np.isfinite(a)] - np.median(a[np.isfinite(a)]))),
                     raw=True)
    scale = np.maximum(1.4826 * mad, min_rel_scale * med.abs())
    scale = scale.where(scale > 0)
    return (series - med) / scale


def stress_score(features: pd.DataFrame, cfg: RegimeConfig | None = None,
                 external: pd.DataFrame | None = None,
                 external_weights: dict | None = None) -> pd.DataFrame:
    """Market-level daily stress score (median across symbols, then robust z)."""
    cfg = cfg or RegimeConfig()
    cols = [c for c in cfg.weights if c in features.columns]
    mkt = features.groupby("day")[cols].median().sort_index()
    weights = {c: cfg.weights[c] for c in cols}
    if external is not None:
        ext = external.copy()
        ext.index = pd.to_datetime(ext.index).normalize()
        mkt = mkt.join(ext, how="left")
        for c, w in (external_weights or {}).items():
            weights[c] = w
    z = pd.DataFrame({
        c: _robust_z(mkt[c], cfg.lookback_days, cfg.min_history_days, cfg.min_rel_scale)
        for c in weights
    })
    z = z.clip(-5, 5)
    wsum = sum(abs(w) for w in weights.values())
    score = sum(z[c] * w for c, w in weights.items()) / wsum
    out = z.add_prefix("z_")
    out["score"] = score
    return out


def classify_regimes(score: pd.Series, cfg: RegimeConfig | None = None) -> pd.DataFrame:
    """Regime on day d from the score of day d, with hysteresis.

    The multiplier to TRADE with on day d is the one decided at the close of
    day d-1 (column ``multiplier_next_day`` shifted by one in :func:`regime_path`).
    """
    cfg = cfg or RegimeConfig()
    state = "warmup"
    states = []
    for s in score.to_numpy():
        if not np.isfinite(s):
            states.append("warmup")
            continue
        if s >= cfg.crisis_z:
            state = "crisis"
        elif state == "crisis":
            state = "crisis" if s >= cfg.crisis_z - cfg.exit_buffer else (
                "stressed" if s >= cfg.stressed_z - cfg.exit_buffer else "normal")
        elif s >= cfg.stressed_z:
            state = "stressed"
        elif state == "stressed":
            state = "stressed" if s >= cfg.stressed_z - cfg.exit_buffer else "normal"
        else:
            state = "normal"
        states.append(state)
    return pd.DataFrame({"score": score.to_numpy(), "regime": states}, index=score.index)


def regime_path(features: pd.DataFrame, cfg: RegimeConfig | None = None, **kw) -> pd.DataFrame:
    """Score, regime and the exposure multiplier to use on each day (from d-1)."""
    cfg = cfg or RegimeConfig()
    st = stress_score(features, cfg, **kw)
    reg = classify_regimes(st["score"], cfg)
    reg["regime_used"] = reg["regime"].shift(1).fillna("warmup")
    reg["multiplier"] = reg["regime_used"].map(cfg.multipliers).astype(float)
    return st.drop(columns="score").join(reg)
