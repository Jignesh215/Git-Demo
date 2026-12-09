"""MICRO-ALPHA: order-flow information + liquidity-regime strategy built on
Hasbrouck (1991) and Dufour & Engle (2000), as summarised in Malhotra (2018),
SSRN 3306817. See STRATEGY.md for the full specification."""
from .backtest import BacktestResult, walk_forward
from .classify import lee_ready, quote_test, tick_test
from .config import COST_PRESETS, StrategyConfig
from .data import aggregate_trades, build_events
from .regime import daily_liquidity_features, regime_path
from .simulate import SimParams, SymbolParams, simulate_market
from .spreads import daily_spread_summary, trade_spreads
from .var_model import HasbrouckVAR, VARFit, select_lags, specification_check

__all__ = [
    "BacktestResult", "walk_forward", "lee_ready", "quote_test", "tick_test",
    "COST_PRESETS", "StrategyConfig", "aggregate_trades", "build_events",
    "daily_liquidity_features", "regime_path", "SimParams", "SymbolParams",
    "simulate_market", "daily_spread_summary", "trade_spreads", "HasbrouckVAR",
    "VARFit", "select_lags", "specification_check",
]
