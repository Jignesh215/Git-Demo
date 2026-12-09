"""Configuration for the MICRO-ALPHA strategy.

Every default below is either taken from the source paper (marked PAPER) or is
a design choice made when turning the paper's findings into trading rules
(marked DESIGN). Cost presets are ILLUSTRATIVE: verify every rate against the
current SEBI / exchange circulars and your broker's contract note before use.
"""
from __future__ import annotations

from dataclasses import dataclass, field


# --------------------------------------------------------------------------- #
# Market session (NSE cash / F&O continuous session, exchange local time IST)  #
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class SessionConfig:
    open_time: str = "09:15:00"     # NSE continuous session start
    close_time: str = "15:30:00"    # NSE continuous session end
    trade_start: str = "09:30:00"   # DESIGN: skip the opening 15 minutes
    last_entry: str = "15:10:00"    # DESIGN: no new positions after this
    square_off: str = "15:20:00"    # DESIGN: flat before broker auto square-off


# --------------------------------------------------------------------------- #
# Transaction costs                                                            #
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class CostModel:
    """Per-side explicit costs in basis points of traded value.

    The bid-ask spread is NOT included here: the backtest crosses the actual
    quoted spread on entry and exit.
    """

    name: str
    brokerage_bps: float = 0.0
    stt_buy_bps: float = 0.0
    stt_sell_bps: float = 0.0
    exchange_bps: float = 0.0
    regulator_bps: float = 0.0
    stamp_buy_bps: float = 0.0
    gst_rate: float = 0.0           # applied to brokerage + exchange + regulator
    latency_slippage_bps: float = 0.0  # extra adverse move per side (latency haircut)

    def side_cost_bps(self, side: int) -> float:
        fee_base = self.brokerage_bps + self.exchange_bps + self.regulator_bps
        total = fee_base * (1.0 + self.gst_rate) + self.latency_slippage_bps
        if side > 0:
            return total + self.stt_buy_bps + self.stamp_buy_bps
        return total + self.stt_sell_bps

    def round_trip_bps(self) -> float:
        return self.side_cost_bps(+1) + self.side_cost_bps(-1)


# Spread-only: shows the information content before any fees.
FRICTIONLESS = CostModel(name="spread_only")

# NSE cash equity, intraday (MIS), trading through own exchange membership.
# Rates are illustrative (2024-25 schedule); verify before use.
INDIA_EQ_INTRADAY_PROP = CostModel(
    name="india_eq_intraday_prop",
    brokerage_bps=0.0,
    stt_sell_bps=2.5,          # 0.025% on sell side (intraday)
    exchange_bps=0.297,        # NSE cash transaction charge
    regulator_bps=0.01,        # SEBI turnover fee
    stamp_buy_bps=0.3,         # 0.003% on buy side (intraday)
    gst_rate=0.18,
    latency_slippage_bps=0.25,
)

# Same, through a discount retail broker (0.03% or Rs 20 per order -> 0.03%).
INDIA_EQ_INTRADAY_RETAIL = CostModel(
    name="india_eq_intraday_retail",
    brokerage_bps=3.0,
    stt_sell_bps=2.5,
    exchange_bps=0.297,
    regulator_bps=0.01,
    stamp_buy_bps=0.3,
    gst_rate=0.18,
    latency_slippage_bps=1.0,
)

# NSE index / stock futures. STT on futures was raised in Oct-2024 and may have
# changed again since: VERIFY.
INDIA_FUTURES_PROP = CostModel(
    name="india_futures_prop",
    brokerage_bps=0.0,
    stt_sell_bps=2.0,
    exchange_bps=0.173,
    regulator_bps=0.01,
    stamp_buy_bps=0.2,
    gst_rate=0.18,
    latency_slippage_bps=0.25,
)

# Liquid US equities, institutional DMA (the paper's original TAQ setting).
US_EQ_INSTITUTIONAL = CostModel(
    name="us_eq_institutional",
    brokerage_bps=0.2,
    exchange_bps=0.3,
    regulator_bps=0.1,
    latency_slippage_bps=0.25,
)

COST_PRESETS = {
    c.name: c
    for c in (
        FRICTIONLESS,
        INDIA_EQ_INTRADAY_PROP,
        INDIA_EQ_INTRADAY_RETAIL,
        INDIA_FUTURES_PROP,
        US_EQ_INSTITUTIONAL,
    )
}


# --------------------------------------------------------------------------- #
# Data pipeline                                                                #
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class DataConfig:
    # PAPER xix: legacy TAQ trades were reported ~5 s late, so the prevailing
    # quote was taken 5 s before the trade. Modern NSE / TAQ timestamps are
    # precise: use 0.
    quote_lag_seconds: float = 0.0
    # PAPER xxiii: combine trades with the same price within the same second.
    aggregate_resolution: str | None = "1s"
    max_rel_spread: float = 0.05     # DESIGN: drop quotes wider than 5% of mid
    min_duration_seconds: float = 1e-3


# --------------------------------------------------------------------------- #
# Hasbrouck (1991) VAR                                                         #
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class VARConfig:
    lags: int = 5                    # PAPER xxxvii: five lags
    x_mode: str = "sign"             # sign | signed_volume | signed_sqrt_volume
    intercept: bool = True           # PAPER xxv: tested, kept
    duration_interaction: bool = True  # PAPER xliv (Dufour & Engle 2000)
    irf_horizon: int = 12            # PAPER xxxix: IRF reported over 12 lags
    permanent_horizon: int = 100     # DESIGN: horizon for the long-run impact


# --------------------------------------------------------------------------- #
# Signal / trading rules                                                       #
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class SignalConfig:
    horizon_events: int = 10         # DESIGN: forecast + holding horizon (trades)
    cost_multiple: float = 1.25      # DESIGN: forecast must beat costs by 25%
    train_days: int = 5              # DESIGN: rolling estimation window
    min_train_events: int = 2_000
    max_hold_seconds: float = 300.0  # DESIGN: time stop
    max_spread_multiple: float = 2.5  # DESIGN: no entries when spread > 2.5x median
    duration_ewm_halflife: float = 20.0  # events, for expected future durations
    allow_short: bool = True


# --------------------------------------------------------------------------- #
# Liquidity regime overlay                                                     #
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class RegimeConfig:
    lookback_days: int = 60
    min_history_days: int = 5
    stressed_z: float = 1.0
    crisis_z: float = 2.5
    exit_buffer: float = 0.5         # hysteresis when stepping down a regime
    min_rel_scale: float = 0.10      # z-score scale >= 10% of the trailing median
    multipliers: dict = field(
        default_factory=lambda: {"normal": 1.0, "stressed": 0.5, "crisis": 0.0, "warmup": 0.5}
    )
    # Higher value of every feature = worse liquidity. Volatility is one input
    # among several, on purpose (PAPER phase 2, x-xi: risk is not volatility).
    weights: dict = field(
        default_factory=lambda: {
            "eff_spread_bps": 0.30,
            "perm_impact_bps": 0.25,
            "amihud": 0.15,
            "trade_intensity": 0.10,
            "realized_vol_bps": 0.20,
        }
    )


# --------------------------------------------------------------------------- #
# Risk                                                                         #
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class RiskConfig:
    capital: float = 10_000_000.0          # Rs 1 crore of risk capital
    base_notional: float = 500_000.0       # per position, before multipliers
    max_trade_value_multiple: float = 2.0  # our order <= 2x median trade value
    daily_loss_limit_frac: float = 0.005   # stop for the day at -0.5% of capital
    es_level: float = 0.975
    stress_mdd_multiple: float = 2.0       # PAPER vi: losses exceeded 2x past MDD


@dataclass(frozen=True)
class StrategyConfig:
    session: SessionConfig = field(default_factory=SessionConfig)
    data: DataConfig = field(default_factory=DataConfig)
    var: VARConfig = field(default_factory=VARConfig)
    signal: SignalConfig = field(default_factory=SignalConfig)
    regime: RegimeConfig = field(default_factory=RegimeConfig)
    risk: RiskConfig = field(default_factory=RiskConfig)
