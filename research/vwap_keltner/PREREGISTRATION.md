# VWAP + Keltner Channel pullback — pre-registered test specification

Written and committed **before** any backtest result was computed. Definitions for the parts the image leaves vague were
proposed by me and **approved by the user** on 2026-12-09 (timeframe, instruments, exit reading, definitions).

## 1. The image, transcribed exactly
*"VWAP + Keltner Channel — Trend continuation setup on low volume pullback"* (social-media infographic, "Day 251").

| Section | Text in the image |
|---|---|
| Lines on chart | Upper Keltner Channel (red), VWAP (blue, middle), Lower Keltner Channel (green) |
| Long entry | "Price pulls back to VWAP or lower Keltner Channel on low volume." · "Look for bullish reversal candle and resumes uptrend." |
| Exit | "Price closes below VWAP or lower Keltner Channel." |
| Bullish signal | Price near VWAP or lower Keltner Channel · Low volume pullback · Bullish reversal candle · Volume increase on breakout |
| Bearish signal | Price rejects at upper Keltner channel · High volume selling · Bearish candle near upper band · Price closes below VWAP |
| Chart notes | "Low Volume Pullback", "Volume increases on breakout" |

Not specified: timeframe, instrument, Keltner settings, definition of uptrend / low volume / reversal candle,
stop-loss, profit target, position size.

## 2. Data
- **5-minute** candles, **2022-01-03 → 2026-12-04**, Upstox (read-only), the same **40 large-cap NSE stocks** as earlier studies.
- Index spot data carries no volume, so VWAP cannot be computed for Nifty / Bank Nifty spot; indices are excluded.
- 75 bars per session (09:15 … 15:25). Bars after 15:25 dropped; sessions with < 60 bars dropped.
- Warm-up: first 21 sessions (needed for the 20-session volume baseline); no signals before that.

## 3. Indicators (all known at the close of the bar they are stamped on)
- **Keltner Channel:** middle = EMA(20) of close; bands = middle ± 2 × ATR(10) (Wilder). Continuous across sessions.
- **VWAP:** session VWAP from 09:15, typical price (H+L+C)/3 weighted by volume, reset every session.
- **Relative volume (RVOL):** bar volume ÷ median volume of the *same time-of-day slot* over the previous 20 sessions.

## 4. Long rule (primary)
1. **Uptrend** at touch bar t: EMA20 > VWAP **and** EMA20 > EMA20 five bars earlier.
2. **Pullback touch** at t: low ≤ VWAP **or** low ≤ lower band (i.e. low ≤ max(VWAP, lower band)).
3. **Low volume** at t: RVOL < 1.
4. **Bullish reversal candle** at bar r, with t ≤ r ≤ t+3, same session: green (close > open) and close > previous bar's high.
5. **Volume increase on breakout:** RVOL at r > RVOL at t (most recent qualifying touch used).
6. *Consistency rules (implementation, not in the image):* the setup is cancelled if any close from t to r is below the
   exit line (support already broken); a setup cannot span two sessions.
7. **Entry:** open of bar r+1, only if that bar starts 09:30–14:45. One position per stock, no pyramiding.
8. **Exit (approved reading):** at the next bar's open after a **close below the lower of VWAP and the lower band**
   (support fully broken); **forced square-off at the open of the 15:15 bar**. No profit target, no stop.

## 5. Variants (reported separately; not the primary)
- `+Stop`: protective stop at the pullback low (lowest low from t to r), intrabar, fill at min(open, stop).
- `Mirror short`: exact mirror (downtrend EMA20 < VWAP and falling; rally to VWAP or upper band on RVOL < 1; red candle
  closing below the previous low with higher RVOL; exit on a close above the higher of VWAP and upper band). The image's
  bearish checklist reads as this mirror. Reported with and without the stop.
- **Ablation ladder (diagnostic):** A0 = enter on any uptrend touch; A1 = + low volume; A2 = + reversal candle;
  A3 = + breakout volume (= the full rule). Shows which component, if any, adds value.

## 6. Costs (round trip, intraday MIS)
Base **0.10 %** (STT 0.025 % sell, exchange + SEBI + stamp + GST ≈ 0.012 %, brokerage ≈ 0.04 % at ₹1 lakh/order,
~1 bp/side slippage); stress **0.20 %**.

## 7. Baselines
- **Random-in-uptrend null (key test):** while flat, inside the entry window, in an uptrend with the close above the exit
  line, enter with probability p (trade count matched per stock); same exits, square-off and costs; 1,000 runs.
- **Always-long intraday:** buy 09:30 open, sell 15:15 open, every session.

## 8. Pass criteria (primary: long full rule, line exit), all required
1. Net expectancy per trade > 0 with the month-clustered bootstrap 95 % CI excluding 0.
2. Beats the random-in-uptrend null at ≥ 95th percentile.
3. Still positive at stress cost.
4. Positive in at least 3 of the 5 calendar years 2022–2026.

Diagnostics: per-stock sign test vs own null, entry-time buckets, exit composition, holding time, gross (pre-cost) expectancy.
