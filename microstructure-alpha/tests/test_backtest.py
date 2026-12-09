import dataclasses

import numpy as np
import pandas as pd

from microalpha import StrategyConfig, walk_forward
from microalpha.config import FRICTIONLESS, INDIA_EQ_INTRADAY_PROP, INDIA_EQ_INTRADAY_RETAIL

CFG = StrategyConfig()
CFG = dataclasses.replace(CFG, signal=dataclasses.replace(CFG.signal, train_days=3))


def test_walk_forward_has_no_look_ahead(sim_events):
    days = sorted(sim_events["day"].unique())
    full = walk_forward(sim_events, CFG, FRICTIONLESS)
    cut = walk_forward(sim_events[sim_events["day"] <= days[5]], CFG, FRICTIONLESS)
    a = full.trades[full.trades["day"] <= days[5]].reset_index(drop=True)
    pd.testing.assert_frame_equal(a, cut.trades.reset_index(drop=True))
    # models for day d are estimated on the train_days days strictly before d
    for (sym, day), fit in full.fits.items():
        assert day > days[CFG.signal.train_days - 1]


def test_signal_is_informative_and_calibrated(sim_events):
    res = walk_forward(sim_events, CFG, FRICTIONLESS)
    assert res.summary["mean_daily_ic"] > 0.1
    d = res.deciles
    assert np.all(np.diff(d["mean_realized_bps"]) > 0)       # monotone deciles


def test_placebo_market_has_no_signal(placebo_events):
    res = walk_forward(placebo_events, CFG, FRICTIONLESS)
    assert abs(res.summary["mean_daily_ic"]) < 0.05
    assert res.summary["n_trades"] <= 5


def test_costs_reduce_trading(sim_events):
    n = [walk_forward(sim_events, CFG, c).summary["n_trades"]
         for c in (FRICTIONLESS, INDIA_EQ_INTRADAY_PROP, INDIA_EQ_INTRADAY_RETAIL)]
    assert n[0] >= n[1] >= n[2]


def test_regime_zero_multiplier_blocks_trading(sim_events):
    days = sorted(sim_events["day"].unique())
    reg = pd.DataFrame({"multiplier": 0.0, "regime_used": "crisis"}, index=pd.Index(days, name="day"))
    res = walk_forward(sim_events, CFG, FRICTIONLESS, reg)
    assert res.summary["n_trades"] == 0


def test_trade_accounting(sim_events):
    res = walk_forward(sim_events, CFG, INDIA_EQ_INTRADAY_PROP)
    t = res.trades
    if len(t):
        np.testing.assert_allclose(t["net_bps"], t["gross_bps"] - t["fees_bps"])
        np.testing.assert_allclose(t["pnl"], t["notional"] * t["net_bps"] / 1e4)
        assert (np.sign(t["forecast_bps"]) == t["side"]).all()
        assert (np.abs(t["forecast_bps"]) > t["hurdle_bps"]).all()
    assert res.daily["pnl"].sum() == np.float64(t["pnl"].sum() if len(t) else 0.0)


def test_daily_gates(placebo_events, sim_events):
    # informative market: every model passes acceptance and yesterday's IC > 0
    good = walk_forward(sim_events, CFG, FRICTIONLESS).summary["pct_symbol_days_tradeable"]
    assert good == 1.0
    # placebo: trades still move prices (models pass) but IC hovers around 0,
    # so the previous-day-IC gate switches the stock off on some days
    res = walk_forward(placebo_events, CFG, FRICTIONLESS)
    assert res.ic["model_accepted"].all()
    assert res.summary["pct_symbol_days_tradeable"] < 1.0
