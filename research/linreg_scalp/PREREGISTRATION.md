# "Master Scalping Strategy": EMA 9/20 + LinReg candles + ADX on 3-minute Nifty, pre-registered 2-year test

*Written 10 December 2026, before any backtest of these rules was run. The data was fetched and checked first (section
3). Nothing below changes after results are seen; any deviation is logged in the report.*

## 1. The image, transcribed
A frame (0:28 of 2:57) from a Facebook video by Investalogy, titled "Master Scalping Strategy".

**The chart:** TradingView, "NIFTY 50 · 3 · IDX", the Nifty 50 index on 3-minute candles, dated Friday 30 October
2026.

**Indicators, as labelled:**
- EMA 9 (blue) and EMA 20 (black), on closes;
- "Humble LinReg Candles 11 11": candles redrawn from linear-regression values of open, high, low and close over 11
  candles;
- ADX 14 14, in a lower pane, reading 28.33.

**Trades drawn:**
- Two long and two short position boxes. Each target zone is about twice the stop zone.
- The longs start as EMA 9 crosses above EMA 20 with green LinReg candles.
- The shorts start as price turns down through the EMAs with red LinReg candles.
- An arrow points at the ADX line where it turns up from a low.

**Not given in the frame:** any written rule, stop, target size, exit, timing or instrument (index futures or
options).

The request text mentions "different EMA systems"; this image has one pair, EMA 9 and EMA 20.

## 2. A-priori assessment (before results)
- **The rules must be inferred.** Each tool is given the role the chart suggests: EMA 9/20 for direction, the LinReg
  candle's colour change as the trigger, and ADX as a trend-strength filter. The result depends on this reading;
  section 5 also tests the simpler readings.
- **Evidence in this repository:**
  - Twelve intraday indicator setups, including EMA 9/20 with VWAP on 5-minute Nifty futures, earned about zero per
    trade before costs.
  - A 3-minute horizon leaves even less room for an edge to beat costs.
- **Option buying:** the previous study measured what buying at-the-money weekly options needs. The signal must earn
  about 0.019 % per trade on the underlying before costs.
- **Hypotheses:**
  - H1: the setup earns within ±0.02 % per trade before costs.
  - H2: neither the LinReg trigger nor the ADX filter improves on a plain EMA 9/20 crossover by more than its
    uncertainty.

## 3. Data (fetched and checked before this pre-registration)
- **The candles:** Nifty 50 index, 3-minute, from Upstox (`data_prep.py`), 1 November 2024 to 9 December 2026. The
  index is the chart's own series.
- **Checks** (`results/data_check.csv`):
  - **Exact match with the 5-minute data:** 12,954 fifteen-minute candles built from these bars equal those built
    from the 5-minute bars used in earlier studies, with no mismatch.
  - **Clean sessions:** 510 regular sessions have the full 125 candles (09:15–15:27).
  - **Excluded:** the off-grid bars all belong to the 8 November 2026 Muhurat session, which is dropped with the other
    short sessions. A few prints after 15:27 are dropped too.
- **Use:** candles from 09:15 to the 15:12 candle, so every position is flat by 15:15. Indicators run continuously
  across sessions, as on the chart. The month before the window serves as warm-up.
- **Window:** 10 December 2024 to 9 December 2026.

## 4. Definitions (3-minute candles)
- **EMA 9, EMA 20:** exponential averages of closes, α = 2 / (n + 1).
- **LinReg candle (11):**
  - Its open, high, low and close are each the least-squares line through the last 11 values of that series,
    evaluated at the latest candle. This is TradingView's linreg(series, 11, 0).
  - It is **green** when its close is above its open, **red** otherwise.
- **ADX(14, 14):** Wilder's ADX: DI length 14, ADX smoothing 14.

## 5. Rules
**Signal** at the close of candle t, whose start time is between 09:30 and 14:45:

| Code | Long | Short |
|---|---|---|
| T | EMA 9 > EMA 20 | EMA 9 < EMA 20 |
| L | the LinReg candle turns green (red at t−1, green at t) | turns red (green at t−1) |
| A | ADX > 20 | ADX > 20 |

**Arms:**

| Arm | Rule |
|---|---|
| A0 | EMA 9 crosses EMA 20 (the plain "EMA system") |
| A1 | T + L: the LinReg trigger in the EMA trend |
| **A2 (primary)** | T + L + A: with the ADX filter |
| A2b | T + L + ADX > 25 |

**Entry and stop:**
- **Entry:** the open of candle t+1, in the same session.
- **Stop:** the lowest low of candles t−4 to t (long), or the highest high (short): the recent 15-minute swing. The
  trade is skipped if the entry is at or beyond the stop.

**Exits:**
- **X1 (primary):** a target at 2 × the risk, as the chart's boxes suggest.
- **X2:** the next open after the LinReg candle turns against the trade.
- **Both:**
  - the stop stays in place, and everything closes at 15:15;
  - stops and targets fill at their level, or at the open on a gap;
  - a stop and a target in one candle count as the stop.

**One position at a time per side.** A new signal candle must start at or after the previous exit candle.

**Cost:** 0.05 % per round trip (Nifty futures; the index price stands in for the future within the day), with 0.10 %
stress.

## 6. Tests and pass criteria
**Primary cell:** A2 with exit X1, long and short trades together, at α = 0.05. It passes only if all three hold:
- **P1:** mean net return per trade > 0, with a 95 % confidence interval that excludes 0. The interval comes from a
  bootstrap that resamples calendar months (10,000 resamples).
- **P2:** it beats random entries at p < 0.05:
  - each trade is replaced by an entry at the open of a random candle starting 09:33–14:48;
  - the side, the stop and target distances in % and the 15:15 limit stay the same;
  - 1,000 runs; p is the share of runs whose mean net return is at least the setup's.
- **P3:** mean net return per trade > 0 in each year of the window. Year 1 is entries up to 9 December 2025.

**Also reported:**
- each side separately;
- every arm and exit X2;
- the cost stress;
- comparisons with month-resampled intervals: A1 − A0 (the LinReg trigger), A2 − A1 (the ADX filter) and A2b − A2;
- the trades on 30 October 2026, the chart's day, set beside the chart.

**No parameter search.**

## 7. Checks before results
- **K1:** EMA 9/20, LinReg OHLC and ADX against step-by-step loops.
- **K2:** signal detection on hand-built series.
- **K3:** no look-ahead: trades from data cut at random times equal the full-data trades that ended before the cut.
- **K4:** trades against a candle-by-candle loop (all arms, both sides, both exits).
- **K5:** printed trades checked by hand.
