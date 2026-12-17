# Bollinger Bands squeeze breakout (Spider Software infographic): Monte Carlo parameter search, pre-registered

*Written 17 December 2026, before any version of the strategy was simulated. Nothing below changes after results are
seen; any deviation is logged in the report.*

## 1. The setup, read from the infographic ("Breakouts with Bollinger Bands Squeeze", Spider Software)
**Premise:** "when the Bollinger Bands contract it implies that there might be a potential volatility and breakout in
the stock."

**Uptrend:**
1. A Bollinger Band squeeze: the bands contract.
2. "Enter long position when the stock starts trading above the middle line of the Bollinger Band," with "RSI crosses
   above 50 level."
3. "Stoploss below few points of entry."
4. "Book profits when the price moves below the middle band."

**Downtrend:** the mirror image.
- Squeeze, then short when the stock starts trading below the middle line, with RSI crossing below 50.
- Stop a few points above entry; book profits when the price moves above the middle band.

**Not given:** the timeframe, band settings, RSI length, how much contraction counts as a squeeze, and how far "a few
points" is.
- **Starting point:** the standard settings, 20-period bands and RSI 14, on daily candles ("stock", multi-week moves).
- **The band width setting (2 standard deviations) changes nothing:** the squeeze compares band width with its own
  history, so the multiplier cancels, and every entry and exit uses only the middle band.

## 2. Data
- **Prices:** daily Upstox candles (stored panel to 4 Dec 2026, plus the fresh pull to 11 Dec 2026) for the 218
  current NSE F&O stocks and Nifty 50.
  - 231 series after the recorded corporate-action splits; 5,951 sessions from 2003, with about 100 stocks in 2005
    rising to 218.
  - The same data was checked against a fresh Upstox pull in the Oversold-40F work: identical.
- **Trading starts 1 January 2005**; earlier data warms up the indicators.
- **Liquidity:** a stock can only be entered while its median daily turnover over 126 sessions is at least ₹20 crore,
  as in the earlier studies.
- **Bias:** today's F&O list carries survivorship bias, which flatters long trades.

## 3. Rules shared by every version
1. **Indicators,** on each stock's own daily closes:
   - middle band = n-day simple average;
   - band width = 2 × n-day standard deviation ÷ middle band;
   - RSI = r-day Wilder RSI;
   - ATR = 14-day Wilder ATR.
2. **Squeeze on day *t*:** the band width is at or below the *q* quantile of its last *L* values (including *t*).
3. **Long signal at the close of day *t*,** all of:
   - a squeeze on one of the last *W* days;
   - close above the middle band and RSI above θ, with these two not both true on day *t*−1 ("starts trading above");
   - the stock liquid;
   - any optional filter passes.
4. **Short signal:** close below the middle band and RSI below 100 − θ, otherwise the mirror image. Shorts are treated
   as stock futures (no borrowing cost).
5. **Entry at the next day's open.**
   - At most *P* positions, each 1/*P* of the previous close's equity.
   - Signals beyond the free slots are taken tightest squeeze first (lowest band width).
   - No second position in a stock already held.
6. **Stop:** a fixed % or an ATR multiple beyond the entry, checked on every day's low (high, for shorts) from the
   entry day on. It fills at the stop, or at the open if the day opens beyond it.
7. **Exit (the infographic's):**
   - a close below the middle band (above, for shorts) → sell at the next open;
   - optionally, a maximum holding period of *H* days;
   - a series that ends at a corporate-action break is closed at its last close.
8. **Costs:** 0.30 % of the traded value per round trip, half at each fill.
9. **Account:** ₹10,00,000, compounding; idle cash earns nothing.

## 4. The versions searched (Monte Carlo random search)

| Parameter | Values |
|---|---|
| Side | long only, short only, both |
| Middle-band length *n* | 10, 15, 20, 25, 30, 40, 50 |
| Squeeze lookback *L* (days) | 50, 100, 125, 250 |
| Squeeze quantile *q* | 0.02, 0.05, 0.10, 0.15, 0.20, 0.30 |
| Squeeze within the last *W* days | 1, 3, 5, 10, 20 |
| RSI length *r* | 7, 9, 14, 21 |
| RSI threshold θ | 50, 55, 60 |
| Stop | 1 %, 2 %, 3 %, 5 %, 8 %, 1 ATR, 1.5 ATR, 2 ATR, 3 ATR, none |
| Maximum holding *H* | none, 10, 20, 40 days |
| Positions *P* | 5, 10, 20 |
| Volume filter | none; signal-day volume at least 1.5 × its 20-day average |
| Market filter | none; longs only with Nifty above its 200-day average, shorts only below |

- **The grid** has 14,515,200 combinations. **2,000 versions** are drawn uniformly at random without replacement
  (seed 20261217).
- **Baseline: the infographic read literally.**
  - Both sides; *n* = 20; RSI 14 at 50.
  - Squeeze: band width in its lowest 5 % of the last 125 days (about a six-month low), within the last 5 days.
  - 2 % stop; exit on the middle band; 10 positions; no filters.

## 5. Choosing the "best version" and testing it
- **Periods:**
  - In-sample (used for choosing): 1 January 2005 to 31 December 2018.
  - **Out-of-sample (never used for choosing): 1 January 2019 to 11 December 2026.**
  - The last two years (12 December 2024 to 11 December 2026) are also shown separately.
- **Selection rule:** the highest in-sample CAGR among versions with all three of:
  - in-sample maximum drawdown better than −30 %;
  - at least 200 in-sample trades;
  - in-sample profit factor above 1.
- **Reported out-of-sample,** each from a flat ₹10 lakh: the best version, the in-sample top 10, the baseline and
  Nifty buy-and-hold.
  - Metrics: net profit, CAGR, maximum drawdown, Sharpe, trades, win rate, profit factor.
  - The best version with hindsight on the out-of-sample years is shown too, labelled as hindsight.
- **Monte Carlo checks:**
  1. *Overfitting:* probability of backtest overfitting (PBO) by combinatorially symmetric cross-validation, on the
     daily returns of all 2,000 versions (2005–2026, 16 blocks, 12,870 splits).
  2. *Luck in the path:* a stationary block bootstrap of the best version's out-of-sample daily returns (mean block
     20 days, 10,000 paths) gives the range of net profit and maximum drawdown.
  3. *Luck in the entries:* a random-entry null for the best version out-of-sample, 500 runs.
     - Each run takes the same number of entries each day and side, on random eligible stocks (liquid, not held).
     - It uses the same sizing, stops and exits.
- **Verdict:** the best version "works out of sample" only if all of these hold:
  - its out-of-sample net profit is positive;
  - the bootstrap 5th percentile of out-of-sample profit is above zero;
  - it beats the 95th percentile of the random-entry null;
  - the PBO is below 0.5.

## 6. Checks before results are read
- **K1, look-ahead:** signals computed on data cut at random dates equal the full-data signals on those dates.
- **K2, independent re-implementation:**
  - a plain pandas version reproduces the signals of five stocks;
  - a second, simpler simulator reproduces the baseline's trades over 2019–2020.
- **K3, hand checks:** one long and one short trade printed with their candles.
- **K4, accounting:** equity equals the starting capital plus net trade profits.
