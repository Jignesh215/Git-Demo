# microstructure-alpha

A trading strategy built on the market-microstructure findings in Malhotra (2018),
SSRN 3306817: Hasbrouck (1991) price-impact VAR, Dufour & Engle (2000) durations,
liquidity regimes and liquidity-aware risk. Adapted for NSE (India) and US equities.

* **[STRATEGY.md](STRATEGY.md)**: the full specification (exact rules, paper traceability,
  India notes, validation protocol, limitations).
* **[reports/demo_results.md](reports/demo_results.md)**: output of the end-to-end demo on
  synthetic data with a known answer.
* **[reports/nse_proxy_results.md](reports/nse_proxy_results.md)**: 12-month walk-forward on
  real NIFTY 50 data (Dec 2025 to Nov 2026) using 1-minute candles from Upstox's public API.
  It is a *proxy*: order flow and spreads are estimated from bars, because tick-by-tick data
  was not available (`microalpha/bars.py`, `run_nse_proxy.py`).

```bash
pip install -r requirements.txt
python -m pytest -q          # 39 tests, ~15 s
python run_demo.py           # ~45 s, rewrites reports/demo_results.md
python run_nse_proxy.py      # downloads ~92k bars x 50 stocks (cached in data/), 20-30 min
```

Minimal use on your own data (exchange local time):

```python
from microalpha import build_events, daily_liquidity_features, regime_path, walk_forward
from microalpha.config import StrategyConfig, INDIA_EQ_INTRADAY_PROP

events = build_events(trades, quotes)        # trades: symbol, ts, price, size[, side]
regime = regime_path(daily_liquidity_features(events))
result = walk_forward(events, StrategyConfig(), INDIA_EQ_INTRADAY_PROP, regime)
print(result.summary)
```

Cost presets are illustrative. Verify every statutory charge against current SEBI and
exchange circulars before use. Synthetic results validate the code; they are not evidence of
live profitability.
