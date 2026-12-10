# RSI & ADX short setup: pre-registered 2-year test

*Written 10 December 2026, before any backtest of these rules was run. All data was already downloaded and checked in
earlier studies. Nothing below changes after results are seen; any deviation is logged in the report.*

## 1. The image, transcribed
Facebook post by Spider Software (an Indian charting-software company, "25 years" logo). Title: "Trading with RSI &
ADX indicator: Short position".

- **Entry:** when the RSI is below the 70 level, and ADX crosses below the 25 level.
- **Stoploss:** "Low of the Entry candle".
- **Chart:**
  - Price tops out. RSI, near 70, turns down, and ADX falls through the 25–30 area; the entry candle is circled.
  - Price then falls for a long time. RSI swings between 30 and 60, and ADX keeps falling to about 15.
  - The stop is drawn above the entry candle.
- **Not specified:** timeframe, instruments, a target or exit, and costs.

**Two problems in the image itself:**
- **The stop is on the wrong side.** For a short, a stop at the entry candle's low is below the entry. The chart draws
  it above, so the stop here is the entry candle's high.
- **The ADX line contradicts how ADX works.** ADX measures trend strength in either direction, so it rises during a
  strong sustained decline. The chart shows it falling throughout one, which suggests an illustration rather than real
  data.

The request text mentions "EMA systems"; this image has none.

## 2. A-priori assessment (before results)
- **RSI below 70 is true most of the time,** so the real trigger is ADX crossing below 25. That means the existing trend
  is weakening, whatever its direction.
- **The setup is therefore a "trend is ending" fade.** It shorts when an uptrend loses strength. But ADX also falls when
  a downtrend weakens, so the literal rule also shorts after declines.
- **The chart's context is narrower:** a top, with RSI just above 70. That reading is tested as its own arm.
- **Evidence in this repository:**
  - Daily-horizon reversal effects in Indian stocks have favoured buying weakness, not shorting strength.
  - Intraday indicator rules (ten studies) have earned about zero before costs.
- **Hypotheses:**
  - H1: the short setup's return before costs is near zero or negative, given the upward drift of these stocks.
  - H2: requiring RSI to have been above 70 recently does not rescue it.
  - H3: the ADX cross alone performs like the image's rule, because RSI below 70 barely filters anything.

## 3. Data, window and universe
- **T1 daily:** official daily candles of the 210 F&O stocks used in `research/ema_system`, plus Nifty 50 and Nifty
  Bank (descriptive).
- **T2 hourly:** hourly candles built from 5-minute bars (09:15–15:15, six a session) for the 40 large caps, Nifty 50
  and Nifty Bank, as in `research/crt_tbs`.
- **Window (the user's "last 2 years"):** 10 December 2024 to 9 December 2026. Indicators use earlier history for
  warm-up.

## 4. Definitions
- **RSI(14):** Wilder's RSI of the closes.
- **ADX(14):** Wilder's ADX: true range, +DM and −DM smoothed with Wilder's method (α = 1/14), DX = 100·|+DI − −DI| /
  (+DI + −DI), and ADX = the Wilder average of DX.
- **Continuity:** indicators run continuously on each instrument's candles (hourly ones across sessions, as on a
  chart).
- **ADX crosses below 25 at candle t:** ADX[t] < 25 and ADX[t−1] ≥ 25.

## 5. Rules (short, primary; the long mirror is secondary)
**Signal** at the close of candle t (the "entry candle"):

| Arm | Conditions |
|---|---|
| R0 | ADX crosses below 25 (no RSI condition) |
| **R1 (the image, primary)** | ADX crosses below 25 and RSI[t] < 70 |
| R2 (the chart's context) | R1, and RSI was above 70 on at least one of the previous 10 candles |

**Entry:** the open of candle t+1. Skip the trade if that open is at or above the stop.

**Stop:** the high of the entry candle t (the image's chart; its text says "low").

**Exits:**
- **X1 (primary):** target at 2 × the initial risk (entry − 2 × (stop − entry)).
- **X2:** cover after the first close with RSI below 30 (at the next open).
- **Both:** the stop stays in place. Stops and targets fill at their level, or at the open on a gap; a stop and a target
  in one candle count as the stop.
- **Time limit:**
  - T1: the close of the 20th candle after entry, or 9 December 2026.
  - T2: 15:15 the same session. The signal candle must start by 13:15 so that at least one hourly candle remains.

**Long mirror:**
- RSI[t] > 30 (R2: RSI below 30 within the previous 10 candles);
- stop at the low of the entry candle (as the image's text reads);
- target 2R above the entry; X2 exits after a close with RSI above 70.

**One position per instrument and side at a time.**

**Costs, round trip:**
- daily stocks 0.10 %, via stock futures (overnight shorts need futures), with 0.20 % stress;
- hourly stocks 0.10 % (intraday) with 0.20 % stress;
- indices 0.05 % with 0.10 % stress.

## 6. Tests and pass criteria
**Primary cells:** R1 short with exit X1, on T1 daily stocks and on T2 hourly stocks (two cells). Each passes only if
all three hold:
- **P1:** mean net return per trade > 0, with a 95 % confidence interval that excludes 0. The interval comes from a
  bootstrap that resamples calendar months (10,000 resamples).
- **P2:** it beats the random-entry null at p < 0.025.
- **P3:** mean net return per trade > 0 in each year of the window.

**Random-entry null:**
- Each R1 X1 trade is replaced by an entry at the open of a random candle of the same instrument (T2: candles starting
  10:15–14:15).
- Same side, the same stop and target distances in %, and the same time limit.
- 1,000 repetitions; p is the share whose mean net return is at least the system's.

**Comparisons:** R1 − R0 and R2 − R1, each a difference in mean net return per trade, with a month-resampled
interval.

**Also reported:**
- the long mirror and exit X2;
- the cost stress;
- indices, descriptive only;
- equal-slice portfolios.

**No parameter search.**

## 7. Checks before results
- **K1:** RSI and ADX against independent step-by-step implementations on random instruments.
- **K2:** signal detection on hand-built series: an ADX cross below 25 with RSI below or above 70, and the "recently
  above 70" window.
- **K3:** no look-ahead: trades from data cut at random times equal the full-data trades that ended before the cut.
- **K4:** exits: fixed brackets via the vectorised exit already checked in `research/vp_fvg` and `research/crt_tbs`;
  the RSI exit against a step-by-step reference.
- **K5:** printed trades for one stock, checked by hand.
