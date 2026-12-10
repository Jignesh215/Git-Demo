# IBS mean reversion and Supertrend(10, 3): pre-registered 2-year test on Indian markets

*Written 10 December 2026, before any backtest of these rules was run. All data was already downloaded and checked in
earlier studies. Nothing below changes after results are seen; any deviation is logged in the report.*

## 1. The images, transcribed
Both are posts by QuantifiedStrategies.com, about US exchange-traded funds.

**Image 1, "RSI & ADX Trading Strategies (Backtest and Rules)":**
- The text says RSI and ADX suit short-term reversals and ADX suits trend following. It names IBS (internal bar
  strength) too.
- **The rules actually shown use only IBS:**
  - "If the IBS is below 0.1, we buy QQQ at the close."
  - "We sell at the close when the IBS is above 0.9."
- **The claim:** an equity curve from 2001 to 2022 ending at 1,534,981 (starting capital not stated). No RSI or ADX
  rule is given.

**Image 2, "Supertrend Indicator Strategy (11.07 % Profit per Trade!) – Backtested":**
- "Buy when the close of a bar crosses above the previous value of the Supertrend indicator."
- "Sell when the close of a bar crosses below the previous value of the Supertrend indicator."
- **The example chart:** SPY, weekly candles, SuperTrend(10, 3).
- **The claims:** 11.07 % profit per trade, and "most of the market's returns while avoiding some of the worst
  drawdowns".

**Not given:** costs, position size, and whether the Supertrend test used weekly or daily candles (the chart is weekly).

The request text mentions "different EMA systems"; neither image has an EMA.

## 2. What can and cannot be tested here
- **US data is not available.** This environment cannot reach a source for QQQ or SPY prices, and Upstox covers
  Indian markets only. The images' own results are therefore not re-checked.
- **The rules are tested on what the user can trade:**
  - the Nifty 50 index, the closest analogue of a broad index fund like QQQ or SPY;
  - Nifty Bank;
  - the 210 F&O stocks used in earlier daily studies.

## 3. A-priori assessment (before results)
- **IBS has published support.** Buying US index funds after a close near the day's low has historically earned more
  than random days. The effect is reported to have weakened over time and to be strongest in indices.
- **Earlier daily evidence in this repository:** in Indian stocks, buying short-term weakness has had some support;
  that is the oversold system now in paper testing.
- **Supertrend is an ATR trailing stop.** Trend following can cut drawdowns, but in a two-year window a weekly
  Supertrend on one index makes only a handful of trades.
- **"11.07 % per trade" is a statement about long holding periods,** not an edge per day.
- **Hypotheses:**
  - H1: IBS entries on Nifty 50 earn more per trade than random entries held just as long. The prior is moderate.
  - H2: on individual stocks the IBS effect is weaker, and short holds plus costs make it hard to profit.
  - H3: Supertrend on these markets gives back much of the buy-and-hold return in exchange for lower time in the
    market, with no timing edge over random entries.

## 4. Data and window
- **Daily candles:** official daily candles from `research/ema_system`, which spliced the stored history with a live
  fetch; overlap checked, no mismatches.
  - The 210 F&O stocks with enough history, Nifty 50 and Nifty Bank.
  - For stocks, the data segment active at the window start, after the corporate-action cleaning of that study.
- **Weekly candles:** built from the daily ones, a week running Monday to Friday. A weekly bar counts as inside the
  window if its last day is.
- **Window (the user's "last 2 years"):** 10 December 2024 to 9 December 2026. Indicators use earlier history as
  warm-up.

## 5. Rules
### Strategy A, IBS (image 1)
- **IBS:** IBS[t] = (close − low) / (high − low). If high = low, IBS is undefined and the day gives neither an entry
  nor an exit.
- **Entry:** IBS[t] < 0.1 → buy.
- **Exit:** the first later day with IBS > 0.9 → sell.
- **Also:**
  - long only, one position per instrument;
  - no stop and no time limit, as in the image;
  - a position still open on 9 December 2026 is valued at that close;
  - no entry on the window's last day.

### Strategy B, Supertrend(10, 3) (image 2)
- **The indicator:** ATR(10) with Wilder smoothing, as in TradingView's Supertrend, and multiplier 3.
  - Bands: (high + low) / 2 ± 3 × ATR.
  - The lower band can only rise while the previous close stays above it; the upper band can only fall while the
    previous close stays below it.
  - The trend turns up when a close is above the previous upper band, and down when a close is below the previous
    lower band.
- **Entry:** buy on the bar whose close turns the trend up, the image's "crosses above the previous value".
- **Exit:** sell on the bar whose close turns it down.
- **Long only,** one position per instrument, entries only from turns inside the window.
- **Timeframes:** weekly (the image's chart; primary) and daily.

### Execution
- **E1 (primary, the images):** at the close of the signal bar.
  - "At the close" needs the bar's own close, so in practice the order goes into the closing session just before it.
    This flatters every close-based backtest a little.
- **E2:** at the next bar's open.

### Costs (round trip)
- Indices: 0.05 % (index futures or an index fund), with 0.10 % stress.
- Stocks: 0.10 % (stock futures), with 0.30 % (delivery) as the stress.

## 6. Tests and pass criteria
**Primary cells**, each at α = 0.05 / 3 ≈ 0.0167:
1. IBS, Nifty 50, E1.
2. IBS, the 210 stocks, E1.
3. Supertrend weekly, the 210 stocks, E1.

Each passes only if all three hold:
- **P1:** mean net return per trade > 0, with a 95 % confidence interval that excludes 0. The interval comes from a
  bootstrap that resamples calendar months (10,000 resamples).
- **P2:** it beats random timing at p < 0.0167.
  - Each trade is replaced by an entry at the close of a random bar of the same instrument in the window.
  - The random trade is held for the same number of bars, with the same cost; entry bars are drawn so that the hold
    ends inside the window.
  - 1,000 runs; p is the share of runs whose mean net return is at least the strategy's.
- **P3:** mean net return per trade > 0 in each year of the window. Year 1 is entries up to 9 December 2025.

**Also reported (descriptive):**
- Nifty Bank;
- Supertrend weekly on the two indices (few trades);
- Supertrend daily;
- execution E2 and the cost stress.

**Money and risk:**
- **Indices:** fully invested while in a position.
- **Stocks:** one equal slice per stock, never rebalanced, marked at each close.
- **Both:** total return, worst drawdown and time in the market, against buy and hold. Also against a fixed mix with
  the same average time in the market: that share in buy and hold, the rest in cash.

**No parameter search.**

## 7. Checks before results
- **K1:** IBS, ATR and Supertrend against step-by-step loops written independently of the engine.
- **K2:** signals and fills on hand-built series.
- **K3:** no look-ahead: trades from data cut at random dates equal the full-data trades that ended before the cut.
- **K4:** trades against a bar-by-bar loop, for both strategies, both timeframes and both executions.
- **K5:** printed trades checked by hand.
