# 9/15 EMA + liquidity sweep on Nifty options: pre-registered 6-month backtest

*Written 13 December 2026, before any trade was simulated. The rules come from the screenshot (`RULES.md`). Nothing
below changes after results are seen; any deviation is logged in the report.*

## 1. Data
- **Nifty 50 index:** Upstox 1-minute candles, 4 May to 11 December 2026.
  - May to 11 June only warms up the indicators.
  - **Test window: 12 June to 11 December 2026** (126 sessions).
  - 125 sessions are complete (375 candles); the special session of 8 November 2026 (70 candles) is skipped.
  - No duplicates or broken candles.
- **Options:** for each entry, the 1-minute candles of the chosen contract for that day.
  - Expired contracts (expiries 16 June to 8 December 2026) come from Upstox's expired-instruments data.
  - The 15 December 2026 contract was still live and comes from the regular historical API, using Upstox's public
    instrument list.

## 2. Rules (primary run)
1. **Candles:**
   - 5-minute candles built from the 1-minute data (09:15–15:29);
   - 9 EMA and 15 EMA of closes, continuous across sessions;
   - swing highs and lows are pivots with two candles each side, known two candles later.
2. **Bullish setup (buy the ATM call):**
   1. *Equal lows:* two swing lows *a* and *b*, at least 3 candles apart, within 0.04 % of each other. The level is the
      lower of the two.
   2. *Sweep:* candle *s*, the first after *b* (once *b* is known) to trade below the level. It must close back above
      the level, with the 9 EMA below the 15 EMA, and at most 48 candles after *a*. If that first break closes below
      the level, the level is dead.
   3. *Arming:* within 12 candles after *s*, both must happen; the setup arms at the later of the two.
      - the 9 EMA crosses above the 15 EMA;
      - a candle closes above the highest high between *b* and *s* (MSS).
      - A close below the sweep low first voids the setup.
   4. *Retest:* within 12 candles after arming, the first candle whose low is at or below the 9 EMA and whose close is
      above the 15 EMA. A close below the 15 EMA or below the sweep low first voids the setup.
   5. *Trigger:* the first green candle closing above the 9 EMA, from the retest candle to 3 candles after it.
   6. *Entry:* at the open of the next candle, if that is between 09:30 and 14:30.
   7. *Stop:* the lowest low from the retest to the trigger candle. If that is less than 10 points below the entry, the
      stop is 10 points below it.
   8. *Target:* entry + 4 × (entry − stop).
3. **Bearish setup (buy the ATM put):** the mirror image. Equal highs; a sweep above that closes back below; the 9 EMA
   above the 15 EMA at the sweep, then crossing below it. The MSS is a close below the lowest low between *b* and *s*.
   The retest touches the 9 EMA from below and closes below the 15 EMA; the trigger is a red candle closing below the
   9 EMA.
4. **Exits, on 1-minute Nifty candles from the entry minute:**
   - the stop if a candle's low (high, for puts) reaches it; if a candle reaches both, the stop counts first;
   - the target if its high (low) reaches it;
   - otherwise square-off at 15:15.
5. **One position at a time.** A setup whose entry comes while a position is open is skipped.
6. **The option:**
   - *Contract:* the ATM strike (50-point grid, nearest to Nifty at entry) of the nearest weekly expiry after the
     trading day.
   - *Prices:* the last traded price at an instant is the close of the latest 1-minute candle stamped before it.
     - Entry at the entry instant.
     - Exit at the end of the 1-minute Nifty candle that hit the stop or target, or at 15:15.
     - A price more than 5 minutes old skips the trade.
   - *Costs:* 0.25 point slippage per fill, plus Upstox charges:
     - ₹20 per order;
     - STT 0.15 % of the sell value;
     - NSE 0.03503 %, SEBI 0.0001 %, stamp 0.003 % of the buy value, GST 18 %.
   - *Size:* ₹10,00,000 account, 10 lots per trade (650 units at the lot size of 65). Results are also given per lot.

## 3. Variants (each changes one thing)

| Variant | Change | Claim |
|---|---|---|
| B, C | 3-minute or 15-minute candles | – |
| D, E | equal-low tolerance 0.02 % or 0.08 % | – |
| F | no equal lows, sweep or MSS: 9/15 crossover, then the same retest, trigger, stop and target | S3 |
| G | no retest: enter at the open after arming; stop below the sweep low | S2 |
| H, I | target 2R or 3R | S1 |
| J | on expiry days, trade the expiring contract | – |
| K | slippage 0 or 0.5 point | – |

## 4. Tests and metrics
- **Effective on options:** mean net rupees per trade above zero, with a 95 % interval from resampling trading days
  (10,000 resamples) that excludes zero. Also net profit in at least 4 of the 6 months.
- **Edge on the Nifty chart:** mean result per trade in R (index points ÷ risk), compared with 1,000 random-entry runs.
  - Each random run enters each trade at a random minute between 09:30 and 14:30 of the same day, same direction.
  - It uses the same stop distance, a 4R target and 15:15 square-off.
  - The setup adds value only if it beats the 95th percentile.
- **S1:** the share of trades reaching 4R. Before costs a 1:4 trade breaks even at 20 % winners.
- **S4:** the average best move after entry, in R.
- **Metrics:**
  - trades; win rate; average win and loss in points and rupees; payoff ratio; profit factor; expectancy;
  - total and per-lot profit; return on ₹10 lakh; maximum drawdown; Sharpe; worst day;
  - longest losing streak; exits by type; holding time; long against short; month by month; charges.

## 5. Checks before results are read
- **K1, look-ahead:** setups found on data cut at random times equal those found with full data.
- **K2:** an independent row-by-row re-implementation finds the same entries.
- **K3:** one call trade and one put trade printed with their candles and option prices.
- **K4:** one trade's charges recomputed by hand.
- **K5:** no overlapping positions; no entries outside 09:30–14:30.
