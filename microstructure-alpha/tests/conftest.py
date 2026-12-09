import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from microalpha import SimParams, SymbolParams, build_events, simulate_market  # noqa: E402


def _params(**kw) -> SimParams:
    base = dict(
        symbols={
            "AAA": SymbolParams(1000.0, 2.0, 0.5, 3.0, 100.0),
            "BBB": SymbolParams(500.0, 4.0, 1.0, 4.0, 100.0),
        },
        n_days=8,
        seed=11,
    )
    base.update(kw)
    return SimParams(**base)


@pytest.fixture(scope="session")
def sim_params():
    return _params()


@pytest.fixture(scope="session")
def sim_data(sim_params):
    return simulate_market(sim_params)


@pytest.fixture(scope="session")
def sim_events(sim_data):
    trades, quotes = sim_data
    return build_events(trades, quotes)


@pytest.fixture(scope="session")
def placebo_events():
    trades, quotes = simulate_market(_params(adjust_speed=1.0, inventory_shade_bps=0.0, seed=12))
    return build_events(trades, quotes)
