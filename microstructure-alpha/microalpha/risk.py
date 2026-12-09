"""Risk measures that go beyond volatility (PAPER phase 2: v, vi, x, xi, xx-xxii, xxvi)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def historical_var(pnl, level: float = 0.975) -> float:
    """Loss (positive number) not exceeded with probability ``level``."""
    x = np.asarray(pnl, float)
    x = x[np.isfinite(x)]
    return float(-np.quantile(x, 1 - level)) if len(x) else np.nan


def expected_shortfall(pnl, level: float = 0.975) -> float:
    """Average loss beyond the VaR (positive number). Captures loss magnitude."""
    x = np.asarray(pnl, float)
    x = x[np.isfinite(x)]
    if not len(x):
        return np.nan
    cut = np.quantile(x, 1 - level)
    return float(-x[x <= cut].mean())


def max_drawdown(equity) -> float:
    """Largest peak-to-trough fall of a cumulative P&L / equity curve (positive)."""
    e = np.concatenate([[0.0], np.asarray(equity, float)])  # start from zero P&L
    return float(np.max(np.maximum.accumulate(e) - e))


def stress_capital_scale(hist_mdd: float, risk_budget: float, multiple: float = 2.0) -> float:
    """PAPER vi: plan for losses of ``multiple`` x the historical max drawdown.

    Returns the factor to scale positions by so that multiple * MDD = budget.
    """
    if hist_mdd <= 0:
        return 1.0
    return float(min(1.0, risk_budget / (multiple * hist_mdd)))


def liquidity_adjusted_var(position_value: float, sigma_daily: float, spread_mean: float,
                           spread_std: float, z: float = 2.33, k: float = 3.0,
                           impact_cost: float = 0.0) -> dict:
    """Bangia, Diebold, Schuermann & Stroughair (1999) L-VaR plus an impact term.

    sigma_daily, spread_* are fractions (0.01 = 1%). The exogenous liquidity
    cost is half of a stressed spread (mean + k * std).
    """
    price_var = position_value * z * sigma_daily
    spread_cost = position_value * 0.5 * (spread_mean + k * spread_std)
    impact = position_value * impact_cost
    return {
        "price_var": price_var,
        "spread_cost": spread_cost,
        "impact_cost": impact,
        "lvar": price_var + spread_cost + impact,
        "liquidity_share": (spread_cost + impact) / max(price_var + spread_cost + impact, 1e-12),
    }


def days_to_liquidate(position_value, adv_value, participation: float = 0.10):
    """Days needed to exit when trading at most ``participation`` of ADV."""
    return np.abs(np.asarray(position_value, float)) / (participation * np.asarray(adv_value, float))


def liquidity_coverage(positions: pd.DataFrame, nav: float, notice_days: int,
                       max_redemption_frac: float, participation: float = 0.10) -> dict:
    """PAPER xx-xxii: position liquidity vs fund liquidity.

    positions: columns value, adv_value. Coverage = value that can be sold
    within the redemption notice period / redemptions that can arrive in it.
    < 1 means a run on the fund would force a fire sale.
    """
    v = positions["value"].abs().to_numpy(float)
    cap = participation * positions["adv_value"].to_numpy(float) * notice_days
    sellable = np.minimum(v, cap).sum()
    need = max_redemption_frac * nav
    profile = {}
    for d in (1, 5, 20, 60):
        profile[f"pct_liquid_{d}d"] = float(
            np.minimum(v, participation * positions["adv_value"].to_numpy(float) * d).sum() / v.sum()
        )
    return {"sellable_in_notice": float(sellable), "max_redemption": float(need),
            "coverage_ratio": float(sellable / need) if need > 0 else np.inf, **profile}


def performance_summary(daily_pnl: pd.Series, capital: float, level: float = 0.975) -> dict:
    pnl = daily_pnl.fillna(0.0)
    eq = pnl.cumsum()
    ret = pnl / capital
    sd = ret.std(ddof=1)
    return {
        "days": int(len(pnl)),
        "total_pnl": float(pnl.sum()),
        "mean_daily_pnl": float(pnl.mean()),
        "sharpe_annualised": float(np.sqrt(252) * ret.mean() / sd) if sd and sd > 0 else np.nan,
        "max_drawdown": max_drawdown(eq.to_numpy()),
        "expected_shortfall_daily": expected_shortfall(pnl.to_numpy(), level),
        "worst_day": float(pnl.min()) if len(pnl) else np.nan,
    }
