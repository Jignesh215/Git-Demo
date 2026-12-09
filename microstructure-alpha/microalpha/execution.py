"""Execution layer: keep the alpha you have (PAPER vi-x).

* square-root impact law for parent orders,
* Almgren-Chriss optimal slicing ("split into smaller orders", PAPER vii),
* duration-aware participation (Dufour & Engle: fast markets = more informed
  traders = higher impact per trade, PAPER xliv-xlv).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def sqrt_impact_bps(order_value: float, adv_value: float, sigma_daily_bps: float,
                    y: float = 0.8) -> float:
    """Expected impact of a parent order: Y * sigma_daily * sqrt(Q / ADV)."""
    return float(y * sigma_daily_bps * np.sqrt(max(order_value, 0.0) / adv_value))


def almgren_chriss_schedule(shares: float, n_slices: int, horizon: float, sigma: float,
                            eta: float, gamma: float = 0.0, risk_aversion: float = 1e-6
                            ) -> pd.DataFrame:
    """Almgren & Chriss (2000) optimal liquidation trajectory.

    shares: quantity to sell; horizon in days; sigma: price vol per sqrt(day)
    in currency; eta: temporary impact (currency per share per share/day);
    gamma: permanent impact (currency per share per share).
    Returns holdings after each slice and the shares traded in each slice.
    """
    tau = horizon / n_slices
    eta_t = eta - 0.5 * gamma * tau
    if eta_t <= 0:
        raise ValueError("eta too small relative to gamma * tau")
    k_tilde2 = risk_aversion * sigma**2 / eta_t
    t = np.arange(n_slices + 1) * tau
    if k_tilde2 < 1e-14:
        hold = shares * (1 - t / horizon)  # risk neutral -> TWAP
    else:
        kappa = np.arccosh(0.5 * k_tilde2 * tau**2 + 1.0) / tau
        hold = shares * np.sinh(kappa * (horizon - t)) / np.sinh(kappa * horizon)
    trade = -np.diff(hold)
    return pd.DataFrame({"t": t[1:], "holdings": hold[1:], "trade": trade})


def participation_rate(base_rate: float, ld_dev: float, sensitivity: float = 0.5,
                       lo: float = 0.02, hi: float = 0.25) -> float:
    """Slow down when trades arrive fast (ld_dev < 0), speed up when slow."""
    return float(np.clip(base_rate * np.exp(sensitivity * ld_dev), lo, hi))


def order_cost_bps(half_spread_bps: float, fees_bps: float, impact_bps: float) -> float:
    return float(half_spread_bps + fees_bps + impact_bps)
