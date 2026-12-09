import numpy as np
import pandas as pd
import pytest

from microalpha.classify import (
    aggressor_from_order_times, from_aggressor, lee_ready, quote_test, tick_test,
)
from microalpha.config import DataConfig
from microalpha.data import aggregate_trades, attach_prevailing_quote, build_events


def test_quote_test_signs():
    price = pd.Series([10.05, 9.95, 10.00])
    mid = pd.Series([10.0, 10.0, 10.0])
    assert quote_test(price, mid).tolist() == [1, -1, 0]


def test_tick_test_zero_ticks_inherit_and_reset_per_group():
    price = pd.Series([10.0, 10.1, 10.1, 10.0, 10.0, 5.0, 5.0])
    grp = pd.Series(["a"] * 5 + ["b"] * 2)
    # first print unknown; up; zero-up; down; zero-down; new group unknown x2
    assert tick_test(price, grp).tolist() == [0, 1, 1, -1, -1, 0, 0]


def test_lee_ready_uses_tick_test_only_at_midpoint():
    price = pd.Series([10.0, 10.1, 10.05, 10.05])
    mid = pd.Series([10.0, 10.05, 10.05, 10.10])
    grp = pd.Series(["a"] * 4)
    # t0: at mid, no tick -> 0; t1: above mid -> +1; t2: at mid, downtick -> -1;
    # t3: below mid -> -1
    assert lee_ready(price, mid, grp).tolist() == [0, 1, -1, -1]


def test_aggressor_helpers():
    assert from_aggressor(pd.Series(["B", "sell", "Buy", "S"])).tolist() == [1, -1, 1, -1]
    assert from_aggressor(pd.Series([1, -1, 0])).tolist() == [1, -1, 0]
    b = pd.Series(pd.to_datetime(["2026-01-01 10:00:01", "2026-01-01 10:00:00"]))
    s = pd.Series(pd.to_datetime(["2026-01-01 10:00:00", "2026-01-01 10:00:02"]))
    assert aggressor_from_order_times(b, s).tolist() == [1, -1]


def test_aggregate_same_price_same_second():
    t = pd.DataFrame({
        "symbol": ["X"] * 4,
        "ts": pd.to_datetime(["2026-01-05 10:00:00.100", "2026-01-05 10:00:00.700",
                              "2026-01-05 10:00:00.800", "2026-01-05 10:00:01.100"]),
        "price": [100.0, 100.0, 100.05, 100.0],
        "size": [10, 20, 5, 7],
    })
    out = aggregate_trades(t, "1s")
    assert len(out) == 3
    first = out.iloc[0]
    assert first["size"] == 30 and first["n_prints"] == 2
    assert first["ts"] == pd.Timestamp("2026-01-05 10:00:00.100")


def test_prevailing_quote_is_strictly_before_and_same_day():
    q = pd.DataFrame({
        "symbol": ["X"] * 3,
        "ts": pd.to_datetime(["2026-01-05 15:29:00", "2026-01-06 10:00:00", "2026-01-06 10:00:05"]),
        "bid": [99.0, 100.0, 101.0], "ask": [99.1, 100.1, 101.1],
    })
    t = pd.DataFrame({
        "symbol": ["X"] * 3,
        "ts": pd.to_datetime(["2026-01-06 09:59:00", "2026-01-06 10:00:05", "2026-01-06 10:00:06"]),
        "price": [100.0, 100.1, 101.1], "size": [1, 1, 1],
    })
    out = attach_prevailing_quote(t, q, 0.0).reset_index(drop=True)
    assert np.isnan(out.loc[0, "bid"])       # no quote yet that day (no carry-over)
    assert out.loc[1, "bid"] == 100.0         # quote at the same instant is post-trade
    assert out.loc[2, "bid"] == 101.0
    lagged = attach_prevailing_quote(t, q, 5.0).reset_index(drop=True)
    assert lagged.loc[2, "bid"] == 100.0      # 5-second legacy-TAQ rule


def test_events_revisions_add_up_and_signs_are_accurate(sim_data, sim_events):
    ev = sim_events
    for (_, _), g in ev.groupby(["symbol", "day"]):
        total = g["r"].sum()
        first = np.log(g["mid"].iloc[0])
        assert np.isfinite(total)
        # sum of revisions = (last quote of the day) - (first prevailing mid)
        assert abs(total - 1e4 * (np.log(g["mid"].iloc[-1]) - first) - g["r"].iloc[-1]) < 1e-6
    assert (ev["duration"] > 0).all()
    assert (ev["sign"] == ev["true_sign"]).mean() > 0.95


def test_build_events_with_aggressor_column_is_exact(sim_data):
    trades, quotes = sim_data
    t = trades.assign(side=np.where(trades["true_sign"] > 0, "B", "S"))
    ev = build_events(t, quotes, DataConfig(aggregate_resolution=None))
    assert (ev["sign"] == ev["true_sign"]).all()


def test_missing_columns_raise():
    with pytest.raises(ValueError):
        build_events(pd.DataFrame({"symbol": []}), pd.DataFrame({"symbol": []}))
