import numpy as np
import pandas as pd

from microalpha.bars import abdi_ranaldo_bps, bars_to_events, infer_tick


def _synthetic_bars(n_days=30, spread_bps=6.0, seed=0, tick=0.05):
    """1-minute candles built from trades at mid +/- half-spread on a random walk."""
    rng = np.random.default_rng(seed)
    rows = []
    price = 1000.0
    for day in pd.bdate_range("2026-01-05", periods=n_days):
        for m in range(375):
            ts = day + pd.Timedelta(hours=9, minutes=15 + m)
            n = 30
            mids = price * np.exp(np.cumsum(rng.normal(0, 0.6e-4, n)))
            side = rng.choice([-1, 1], n)
            px = np.round(mids * (1 + side * spread_bps / 2e4) / tick) * tick
            vol = rng.integers(100, 1000, n)
            rows.append((ts, px[0], px.max(), px.min(), px[-1], int(vol.sum())))
            price = mids[-1]
    return pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "volume"])


def test_infer_tick():
    assert infer_tick(np.array([100.0, 100.05, 100.10, 100.30])) == 0.05
    assert infer_tick(np.array([10.0, 10.01, 10.05])) == 0.01


def test_abdi_ranaldo_recovers_spread_roughly():
    bars = _synthetic_bars(n_days=3, spread_bps=8.0)
    est = abdi_ranaldo_bps(bars["high"], bars["low"], bars["close"])
    assert 4.0 < est < 14.0


def test_bar_events_timing_and_identities():
    bars = _synthetic_bars(n_days=6)
    ev = bars_to_events(bars, "X", spread_mode="tick")
    for _, g in ev.groupby("day"):
        first = bars[bars["ts"] == g["ts"].iloc[0]].iloc[0]
        assert g["mid"].iloc[0] == first["open"]                 # first bar starts at its open
        total = g["r"].sum()
        assert abs(total - 1e4 * np.log(g["price"].iloc[-1] / first["open"])) < 1e-6
    # executable prices straddle the bar's open
    o = bars.set_index("ts").loc[ev["ts"], "open"].to_numpy()
    assert np.all(ev["bid"].to_numpy() < o) and np.all(ev["ask"].to_numpy() > o)
    assert ev["sign"].between(-1, 1).all()
    assert (np.sign(ev["sign"]) == np.sign(ev["r"]))[ev["r"].abs() > 1].mean() > 0.99


def test_bar_events_are_causal():
    bars = _synthetic_bars(n_days=12)
    cut_day = bars["ts"].dt.normalize().unique()[8]
    a = bars_to_events(bars, "X", spread_mode="ar")
    b_bars = bars.copy()
    late = b_bars["ts"] >= cut_day
    b_bars.loc[late, "volume"] *= 7                              # change only the future
    b_bars.loc[late, ["open", "high", "low", "close"]] *= 1.1
    b = bars_to_events(b_bars, "X", spread_mode="ar")
    early = a["ts"] < cut_day
    cols = ["sign", "size", "bid", "ask", "mid", "r", "log_duration"]
    pd.testing.assert_frame_equal(a.loc[early, cols].reset_index(drop=True),
                                  b.loc[b["ts"] < cut_day, cols].reset_index(drop=True))
