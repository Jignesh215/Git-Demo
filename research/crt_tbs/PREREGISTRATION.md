# CRT + TBS (Candle Range Theory + Turtle Body Soup): pre-registered 2-year test

*Written 10 December 2026, before any backtest of these rules was run. Nothing below changes after results are seen;
any deviation is logged in the report.*

## 1. The image, transcribed
Facebook post by "ApexVanta Trading", labelled "AI content" by Facebook, with a Telegram link in the caption.

- **Title:** "Trading strategy study: CRT + TBS (Handwritten in Black Pen with a Blue Highlight Stroke Below)". The
  second line reads like an image-generation prompt left in the picture.
- **Left panel, "Random strategy: messy & inconsistent":** a choppy chart with notes "lower win rate", "poor risk
  management", "target shaded".
- **Right panel, "CRT + TBS strategy":** an "institutional supply zone" at a top, an "FVG (fair value gap)", "BOS (break
  of structure)", "MSS (market structure shift)", "target zones", a "CRT + TBS high-probability entry zone (demand)"
  and a "demand zone".
- **Missing entirely:** rules, timeframe, instruments, entry, stop, target, costs and results.

The request text mentions "EMA systems"; there are none in this image.

## 2. What CRT and TBS mean (definitions from outside the image)
- **CRT, Candle Range Theory:**
  - Each candle's high-to-low range is treated as a liquidity range.
  - When the next candle trades beyond one end of the range (a "sweep") and closes back inside, price is expected to
    travel to the other end.
  - The usual "three-candle model": candle 1 sets the range, candle 2 sweeps it and closes back inside, and candle 3
    delivers to the opposite end.
- **TBS, Turtle Body Soup:** the stricter form. Candle 2's wick goes beyond the range but its body (open and close)
  stays inside. It is a failed breakout in the spirit of Linda Raschke's "Turtle Soup" pattern (1995).
- **Not tested:** the image's other labels (BOS, MSS, FVG, supply and demand zones) are discretionary lower-timeframe
  refinements without fixed definitions. FVG retests were tested in `research/vp_fvg`, with no edge.

## 3. A-priori assessment (before results)
- **What kind of pattern it is:** a short-term reversal, a false-breakout fade.
- **Prior evidence:**
  - Short-term reversal at the daily horizon is documented in equities.
  - This repository's daily oversold work (buying weakness) found some support.
  - Every intraday reversal or continuation pattern tested here (seven studies) has shown about zero before costs.
- **The pattern is common.** Sweeps of the previous candle that close back inside happen often, so costs matter,
  especially for one-day holds at 0.30 % delivery cost.
- **Target and win rate:** the target is the far end of candle 1's range, often further than the stop, so win rates
  below 50 % are expected.
- **Hypotheses:**
  - H1: the daily bullish setup (a failed breakdown) has a positive return before costs, but may not survive 0.30 %
    costs.
  - H2: the bearish setup does worse than the bullish one.
  - H3: the hourly version is about zero before costs.
  - H4: the TBS body condition adds nothing over plain CRT.

## 4. Data, window and universe
- **T1 daily:** official daily candles of the 210 F&O stocks used in `research/ema_system`, plus Nifty 50 and Nifty
  Bank.
- **T2 hourly:**
  - Hourly candles built from 5-minute bars: 09:15–10:15, 10:15–11:15, …, 14:15–15:15, six per session.
  - Instruments: the 40 large caps (data from `research/vp_fvg`), Nifty 50 (from `research/oi_cpr`) and Nifty Bank
    (spliced to 9 December 2026, 0 mismatches).
  - Sessions with fewer than 60 five-minute bars are dropped.
- **Window (the user's "last 2 years"):** 10 December 2024 to 9 December 2026.

## 5. Rules
Candle 1 is the range, candle 2 the sweep. The signal comes at the close of candle 2, and the entry is at the open of
candle 3.

**Bullish CRT:**
- low2 < low1 (sweep of candle 1's low);
- low1 < close2 < high1 (close back inside);
- high2 ≤ high1 (candle 2 does not also sweep the other side).

**Bullish TBS (primary):** bullish CRT, and the body of candle 2 is inside candle 1's range: low1 ≤ open2 ≤ high1 (the
close is already inside).

**Bearish setups:** the mirror image.

**T2 timing:** candles 1–3 are in the same session, so the last possible entry is the 14:15 candle.

**Entry:** the open of candle 3. Skip the trade if that open is already at or beyond the stop or the target.

**Stop:** candle 2's extreme (low2 for longs, high2 for shorts).

**Target:** the far end of candle 1 (high1 for longs, low1 for shorts).

**Exits:**
- Stop and target fill at their level when touched, or at the candle's open if it opens beyond them.
- If one candle touches both, the stop counts first.
- **Time exit:**
  - X1 (primary, the three-candle model): at the close of candle 3.
  - X2: T1 at the close of the fifth candle from entry; T2 at 15:15.

**One position per instrument at a time.**

**Costs, round trip:**
- T1: stocks 0.30 % for delivery (0.10 % futures sensitivity); indices 0.05 %.
- T2: stocks 0.10 % (0.20 % stress); indices 0.05 %.

## 6. Arms
| Arm | Rule | Question |
|---|---|---|
| CRT | close back inside | the plain candle-range sweep |
| **TBS (the image's CRT + TBS, primary)** | close and open inside | does the body condition matter? |

## 7. Tests and pass criteria
**Primary cells:** TBS with exit X1 on T1 stocks and on T2 stocks, long and short, four cells. Each passes only if all
three hold:
- **P1:** mean net return per trade > 0, with a 95 % confidence interval that excludes 0. The interval comes from a
  bootstrap that resamples calendar months (10,000 resamples).
- **P2:** it beats the random-entry null at p < 0.0125 (0.05 split over four cells).
- **P3:** mean net return per trade > 0 in each year of the window.

**Random-entry null:**
- Each trade is replaced by an entry at the open of a random candle of the same instrument, on the same side.
- That entry gets the same stop and target distances in %, and the same time exit.
- T2 draws candles starting 10:15–14:15.
- 1,000 repetitions; p is the share whose mean net return is at least the system's.

**Information test:** TBS − CRT, the difference in mean net return per trade, with a month-resampled interval.

**Also reported:**
- trade counts, win rates, exits by reason and both years;
- the other exit and the cost variants;
- equal-slice portfolios;
- indices, descriptive only (few trades).

**No parameter search.**

## 8. Checks before results
- **K1:** pattern detection on hand-built candles: a sweep with a close inside; a body outside; an outside candle; no
  sweep.
- **K2:** hourly candles equal the aggregation of their 5-minute bars, checked on random candles.
- **K3:** no look-ahead: trades from data cut at random times equal the full-data trades that ended before the cut.
- **K4:** exits: the vectorised exit, already checked in `research/vp_fvg`, against a step-by-step reference on random
  cases here.
- **K5:** printed trades for a sample, checked by hand.
