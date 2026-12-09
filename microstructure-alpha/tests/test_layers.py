"""Spreads, regime, risk and execution layers."""
import numpy as np
import pandas as pd
import pytest

from microalpha.config import RegimeConfig
from microalpha.execution import almgren_chriss_schedule, participation_rate, sqrt_impact_bps
from microalpha.regime import classify_regimes, regime_path, stress_score
from microalpha.risk import (
    days_to_liquidate, expected_shortfall, historical_var, liquidity_adjusted_var,
    liquidity_coverage, max_drawdown, stress_capital_scale,
)
from microalpha.spreads import trade_spreads


# ------------------------------------------------------------------ spreads
def test_effective_equals_realized_plus_impact(sim_events):
    sp = trade_spreads(sim_events, 10).dropna()
    np.testing.assert_allclose(sp["effective_bps"], sp["realized_bps"] + sp["impact_bps"], atol=1e-9)


def test_effective_spread_hand_example():
    ev = pd.DataFrame({"symbol": "X", "day": pd.Timestamp("2026-01-05"), "mid": [100.0, 100.0],
                       "bid": [99.95, 99.95], "ask": [100.05, 100.05],
                       "price": [100.05, 99.95], "sign": [1, -1]})
    sp = trade_spreads(ev, 1)
    assert sp["effective_bps"].tolist() == pytest.approx([10.0, 10.0])
    assert sp["quoted_bps"].tolist() == pytest.approx([10.0, 10.0])


# ------------------------------------------------------------------- regime
def _features(values: dict, n_days=30, spike_day=None, spike=1.0):
    days = pd.bdate_range("2026-01-05", periods=n_days)
    rng = np.random.default_rng(1)
    rows = []
    for k, d in enumerate(days):
        mult = spike if k == spike_day else 1.0
        row = {"symbol": "X", "day": d}
        for c, v in values.items():
            row[c] = v * mult * (1 + 0.02 * rng.standard_normal())
        rows.append(row)
    return pd.DataFrame(rows)


BASE = {"eff_spread_bps": 3.0, "perm_impact_bps": 2.0, "amihud": 1.0,
        "trade_intensity": 15.0, "realized_vol_bps": 120.0}


def test_regime_flags_a_liquidity_shock_and_trades_it_next_day():
    reg = regime_path(_features(BASE, spike_day=20, spike=3.0))
    day = reg.index[20]
    assert reg.loc[day, "regime"] == "crisis"
    assert reg.loc[day, "multiplier"] == 1.0          # decided at today's close...
    assert reg.iloc[21]["multiplier"] == 0.0          # ...applied tomorrow
    calm = reg.iloc[6:20]
    assert (calm["regime"] == "normal").all()


def test_regime_has_no_look_ahead():
    f1 = _features(BASE)
    f2 = f1.copy()
    f2.loc[f2.index[-1], "eff_spread_bps"] *= 10      # change only the last day
    s1, s2 = stress_score(f1)["score"], stress_score(f2)["score"]
    pd.testing.assert_series_equal(s1.iloc[:-1], s2.iloc[:-1])
    r1, r2 = regime_path(f1), regime_path(f2)
    assert r1["multiplier"].iloc[-1] == r2["multiplier"].iloc[-1]


def test_small_moves_are_not_stress():
    f = _features(BASE)
    f.loc[f.index[-1], "eff_spread_bps"] *= 1.04
    z = stress_score(f)["z_eff_spread_bps"].iloc[-1]
    assert abs(z) < 1.0


def test_hysteresis():
    cfg = RegimeConfig()
    s = pd.Series([0.0, 3.0, 2.2, 1.8, 1.2, 0.9, 0.4, 1.1])
    reg = classify_regimes(s, cfg)["regime"].tolist()
    assert reg == ["normal", "crisis", "crisis", "stressed", "stressed", "stressed",
                   "normal", "stressed"]


# --------------------------------------------------------------------- risk
def test_drawdown_var_es():
    assert max_drawdown([1, 3, 2, 5, 1]) == 4
    assert max_drawdown([-2, -1]) == 2
    pnl = np.arange(-50, 51, dtype=float)
    assert expected_shortfall(pnl, 0.95) >= historical_var(pnl, 0.95) > 0


def test_lvar_and_liquidity_checks():
    lv = liquidity_adjusted_var(1_000_000, 0.02, 0.001, 0.0005, z=2.33, k=3.0)
    assert lv["price_var"] == pytest.approx(46_600)
    assert lv["spread_cost"] == pytest.approx(1_250)
    assert days_to_liquidate(1e6, 1e6, 0.1) == pytest.approx(10.0)
    book = pd.DataFrame({"value": [100.0, 100.0], "adv_value": [1000.0, 10.0]})
    cov = liquidity_coverage(book, nav=200.0, notice_days=5, max_redemption_frac=0.5)
    # sellable in 5 days: min(100, 500) + min(100, 5) = 105 vs redemptions of 100
    assert cov["coverage_ratio"] == pytest.approx(1.05)
    assert stress_capital_scale(100.0, 100.0, 2.0) == pytest.approx(0.5)


# ---------------------------------------------------------------- execution
def test_almgren_chriss_properties():
    kw = dict(shares=10_000, n_slices=10, horizon=1.0, sigma=20.0, eta=1e-4, gamma=1e-6)
    twap = almgren_chriss_schedule(risk_aversion=0.0, **kw)
    np.testing.assert_allclose(twap["trade"], 1_000)
    urgent = almgren_chriss_schedule(risk_aversion=1e-6, **kw)
    assert urgent["trade"].sum() == pytest.approx(10_000)
    assert urgent["holdings"].iloc[-1] == pytest.approx(0, abs=1e-6)
    assert np.all(np.diff(urgent["trade"]) < 0)             # front-loaded
    assert urgent["trade"].iloc[0] > twap["trade"].iloc[0]


def test_sqrt_impact_and_participation():
    assert sqrt_impact_bps(4e6, 1e8, 100) == pytest.approx(2 * sqrt_impact_bps(1e6, 1e8, 100))
    assert participation_rate(0.1, -1.0) < 0.1 < participation_rate(0.1, 1.0)
