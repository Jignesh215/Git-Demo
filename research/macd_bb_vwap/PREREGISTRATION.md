# MACD + Bollinger + VWAP (intraday trend setup): pre-registered 2-year test

*Written 10 December 2026, before any backtest of these rules was run. Data was fetched and checked first (section 3).
Nothing below changes after results are seen; any deviation is logged in the report.*

## 1. The image, transcribed
Facebook post, "Day 366", signed by a SEBI-registered research analyst (name and registration number on the image).
Title: "MACD + Bollinger + VWAP: intraday trend setup".

- **Long position, entry:**
  - Bullish candle closes above the middle band (20) of Bollinger.
  - MACD gives a bullish crossover (above zero or rising).
  - Price is above VWAP (trend confirmation).
- **Exit:**
  - Price closes below the middle band / VWAP.
  - OR MACD gives a bearish crossover.
- **Chart:**
  - Bollinger Bands (20, 2), a "Middle Band (20 EMA)", VWAP, and MACD (12, 26, 9) with a histogram.
  - The marked entry is where price dips to the middle band, then a bullish candle closes back above it as MACD
    crosses up.
- **Summary box:**
  - Long entry: MACD bullish crossover, price above the middle band, above VWAP.
  - Exit: price closes below the middle band or VWAP, or a MACD bearish crossover.
- **Not specified:** timeframe, instruments, the short side, a stop, and costs.

The request text mentions "EMA systems". The image labels the middle band "20 EMA", although Bollinger's middle band
is normally a 20-period simple average; both are tested.

## 2. A-priori assessment (before results)
- **Three trend tools on the same prices:** MACD crossovers, the Bollinger middle band (a 20-bar average) and VWAP.
  They are lagging and closely related, so requiring all three mostly delays entries.
- **The exits fire quickly.** A trade ends on the first close below the middle band or VWAP, or on a MACD bearish
  crossover. Many trades will be short, and choppy sessions will whipsaw.
- **Evidence in this repository:** nine intraday entry rules on these instruments have all made about zero before
  costs:
  - EMA pullback on 15-minute bars;
  - VWAP + Keltner, VWAP + RVOL, VWAP + CVD;
  - Volume Profile + VWAP, Volume Profile + FVG;
  - extreme VWAP distance;
  - OI + CPR + EMA 20;
  - CRT + TBS (hourly).
- **Index futures are included** because VWAP needs volume, which the index itself does not have.
- **Hypotheses:**
  - H1: the return per trade before costs is about zero, on stocks and on index futures.
  - H2: the full setup does not beat random entries made in the same state (price above VWAP and the middle band).
  - H3: neither the VWAP condition nor the Bollinger condition improves on the MACD crossover alone.

## 3. Data, window and universe
- **Stocks:** 5-minute bars of the 40 large caps, spliced to 9 December 2026 and checked in `research/vp_fvg`.
- **Index futures:** front-month Nifty and Bank Nifty futures, 5-minute bars with volume (`results/futures_plan.csv`).
  - The front month is the nearest monthly expiry strictly after the session, so an expiry day trades the next month.
  - Two expired contracts return no vendor data at all: NIFTY December 2024 and BANKNIFTY March 2025. Their sessions
    (10–24 December 2024; 27 February – 26 March 2025) use the next month's contract.
  - The live December 2026 contracts were identified from Upstox's public instrument list.
  - All 496 sessions are covered for both indices.
- **Indicators** run on each contract's own bars, with at least 10 days of warm-up.
- **Window (the user's "last 2 years"):** 10 December 2024 to 9 December 2026.
- **Sessions with fewer than 60 five-minute bars are dropped.**
- **Trading bars:** 09:15–15:10. Every trade is flat by 15:15, before the closing session that changed in 2026.

## 4. Definitions
- **Bollinger middle band:** the 20-bar simple moving average of 5-minute closes, as in TradingView's default. The
  ±2σ bands are drawn in the image but not used by its rules. Sensitivity: a 20-bar EMA, as the image's label says.
- **MACD (12, 26, 9):** EMA12 − EMA26 of the closes; the signal line is the EMA9 of MACD.
- **Bullish crossover at bar t:** MACD[t] > signal[t] and MACD[t−1] ≤ signal[t−1]. "Above zero or rising" means
  MACD[t] > 0 or MACD[t] > MACD[t−1].
- **Session VWAP** from 09:15, typical price × volume.
- **Indicators run continuously across sessions,** as on a chart, on each instrument's or contract's own bars.

## 5. Rules (long; the short side is the mirror, reported as secondary)
**Signal** at the close of bar t, with t starting 09:30–14:30. All of:
1. a MACD bullish crossover at t, with MACD above zero or rising;
2. a bullish candle closing above the middle band: close[t] > open[t] and close[t] > middle[t];
3. a close above VWAP: close[t] > VWAP[t].

**Entry:** the next bar's open. One position per instrument at a time; several trades a day are allowed.

**Exit X1 (the image's rule):**
- At the next bar's open after the first close below the middle band, or below VWAP, or a MACD bearish crossover.
- Otherwise at 15:15, the close of the 15:10 bar.
- No stop-loss, because the image gives none.

**Exit X2 (sensitivity):** only a close below VWAP or a MACD bearish crossover.

**Costs, round trip:** stocks 0.10 % (0.20 % stress); index futures 0.05 % (0.10 % stress).

## 6. Arms
| Arm | Conditions | Question |
|---|---|---|
| A0 | 1 | MACD crossover alone |
| A1 | 1, 3 | does VWAP help? |
| A2 | 1, 2 | does the Bollinger candle condition help? |
| **A3 (the image, primary)** | 1, 2, 3 | the full setup |
| A3e (sensitivity) | A3 with an EMA-20 middle band | the image's label |

## 7. Tests and pass criteria
**Primary cells:** A3 long with exit X1, on stocks and on index futures (two cells). Each passes only if all three
hold:
- **P1:** mean net return per trade > 0, with a 95 % confidence interval that excludes 0. The interval comes from a
  bootstrap that resamples calendar months (10,000 resamples).
- **P2:** it beats the null at p < 0.025.
- **P3:** mean net return per trade > 0 in each year of the window.

**Null: random entries in the same state.**
- Each A3 trade is replaced by an entry at the open of a random bar (09:35–14:35) of the same instrument in the window.
- The previous bar must have closed above both VWAP and the middle band; for shorts, below both.
- Same X1 exit; 1,000 repetitions.
- This asks whether the MACD crossover and the bullish candle add anything beyond being above VWAP and the middle band.

**Information tests:** A3 − A0, A3 − A1 and A3 − A2. Each is a difference in mean net return per trade, with a
month-resampled 95 % interval.

**Also reported:**
- the short side and exit X2;
- the cost stress;
- trade counts, holding times and both years;
- equity curves.

**No parameter search.**

## 8. Checks before results
- **K1:** MACD, the Bollinger middle band and VWAP against independent loops.
- **K2:** futures mapping: every session uses the nearest expiry strictly after it (apart from the two missing
  contracts), and its bars come from that contract.
- **K3:** no look-ahead: trades from data cut at random times equal the full-data trades that ended before the cut.
- **K4:** exit logic on hand-built bar sequences.
- **K5:** printed trades, checked by hand.
