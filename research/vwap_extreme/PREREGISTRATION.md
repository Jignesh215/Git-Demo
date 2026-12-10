# Extreme distance from VWAP (mean reversion): pre-registered 2-year test

*Written 10 December 2026, before any backtest of these rules was run. Nothing below changes after results are seen;
any deviation is logged in the report.*

## 1. The image, transcribed
Facebook post, "Day 206", signed by a SEBI-registered research analyst (name and registration number on the image).
Title: "Extreme distance from VWAP. Identify overbought & oversold conditions."

- **Setup:** price moves far from VWAP; look for overextension; wait for signs of reversion; trade in the direction of
  mean reversion.
- **Chart:**
  - Price falls far below a VWAP line ("large deviation", "extreme distance from VWAP (oversold)", "high volume at
    oversold") and turns up.
  - Later it rises far above VWAP ("overbought", "high volume at overbought", "volume increases on reversal") and
    turns down.
- **Why it matters:** highlights overbought and oversold zones, helps identify mean-reversion trades, "useful for
  intraday and positional trading".
- **Bullish signals (price far below VWAP):** excessive selling or panic; price stretched below VWAP; look for a
  reversal candlestick; entry on signs of mean reversion.
- **Bearish signals:** the mirror (excessive buying or euphoria; look for rejection or exhaustion).
- **Not specified:** how far "far" is, which VWAP to use for positional trades, the reversal candle, the volume rule,
  the stop, the target and costs.

The request text mentions "EMA systems"; it was carried over from earlier requests. The image has no EMAs, and this test
covers what the image shows.

## 2. A-priori assessment (before results)
- **This is the opposite of the four VWAP setups already tested** on these 40 stocks: VWAP + Keltner, VWAP + RVOL,
  VWAP + CVD and Volume Profile + VWAP.
  - Those bought pullbacks or breakouts in the direction of the trend, and made about 0.01 % per trade before costs.
  - If continuation was worth nothing, fading extremes could be worth something. It could also be worth nothing.
- **Fading a stretch means standing in front of a trend.** On trend days price can stay beyond the band for hours.
  The reversal-candle and volume conditions are meant to filter those out. Whether they do is testable.
- **The natural target is VWAP itself,** so these trades aim further than the earlier VWAP setups did (often 1 % or
  more). Costs matter less per trade if the reversion is real.
- **Positional version:** the repository's daily oversold system (RSI5 below 20, buy, sell on a bounce) is a related
  daily mean-reversion idea that is now in a paper test. This test's positional version is a different
  formalisation of the same family.
- **Hypotheses:**
  - H1: intraday, after costs, the setup makes no money; the gross reversion per trade is small.
  - H2: the reversal candle and the volume rule add nothing over a plain fade of the stretch.
  - H3: the positional long side does better than the short side, as daily mean reversion in Indian stocks has
    favoured buying weakness.

## 3. Data, window and universe
- **Intraday (T1):**
  - 5-minute bars of the 40 large caps in `research/ema_pullback/stock_keys.json`, spliced to 9 December 2026 and
    checked in `research/vp_fvg` (0 mismatches).
  - Sessions with fewer than 60 bars are dropped.
- **Positional (T2):**
  - Official daily candles of the 210 F&O stocks used in `research/ema_system`: at least 200 sessions of history
    before the window, with the same corporate-action breaks.
  - A stock leaves the test at a break.
- **Window (the user's "last 2 years"):** 10 December 2024 to 9 December 2026. Earlier data only warms up the
  indicators.
- **Session end:** from 3 August to 4 December 2026, continuous trading ended at 15:15. Intraday trading here uses only
  bars that end by 15:15, so every day is treated alike.

## 4. Definitions
- **Typical price:** tp = (high + low + close) / 3, TradingView's default VWAP source.
- **T1 session VWAP** from 09:15, with **σ** the volume-weighted standard deviation of tp around it:
  σ = √(Σv·tp² / Σv − VWAP²). This is the TradingView VWAP with standard-deviation bands. Band k = VWAP ± k·σ.
- **T2 positional VWAP:** the same formulas over a rolling window of the last 20 sessions of daily bars.
- **RVOL:**
  - T1: the bar's volume ÷ the median volume of the same time slot over the previous 20 sessions (as in
    `research/vwap_rvol`).
  - T2: the day's volume ÷ the median of the previous 20 days.

## 5. Rules (long; the short side is the exact mirror)
**Signal** at the close of bar t, all conditions required:
1. **Stretch:** the low of bar t−1 or bar t reached the lower 2σ band (low ≤ VWAP − 2σ at that bar).
   - T1: both bars are in the same session, and bar t starts between 10:00 and 14:40.
2. **Reversal candle:** close[t] > open[t] and close[t] > high[t−1].
3. **High volume:** RVOL[t] > 1.5.
4. **Room to the target:** close[t] < VWAP[t].

**Entry:** at the open of the next bar. Skip the trade if that open is at or below the stop, or at or above VWAP[t].

**Stop:** the lower of the two bars' lows, min(low[t−1], low[t]), fixed at entry.

**Target:** VWAP. In each bar the target is the VWAP value at the previous bar's close, so it is known in advance.
Price touching it fills at that value, or at the open if the bar opens beyond it.

**Exits:**
- If a bar opens beyond the stop, the exit is at that open; a stop and a target touched in the same bar count as the
  stop.
- **Time exit:**
  - T1: at 15:15 (the close of the 15:10 bar).
  - T2: at the close of the 20th session after entry. Positions still open on 9 December 2026 close at that day's
    close.

**One position per stock at a time.** A new signal is allowed at or after the close of the bar in which the previous
trade ended.

**Costs, round trip:** T1 0.10 % base and 0.20 % stress; T2 0.30 % (delivery) base and 0.10 % (futures) sensitivity.

## 6. Arms (each on T1 and T2, long and short)
| Arm | Conditions | Question |
|---|---|---|
| B0 Fade the stretch | 1 and 4 | does a plain fade of a 2σ stretch work? |
| B1 + reversal candle | 1, 2 and 4 | does waiting for a reversal candle help? |
| **B2 + high volume (the image)** | 1–4 | the image's full setup (primary) |

**Sensitivity:** B2 with the 3σ band instead of 2σ.

## 7. Tests and pass criteria
**Primary cells:** B2 long and short, on T1 and on T2. The image gives both sides, so there are four cells. Each passes
only if all three hold:
- **P1:** mean net return per trade > 0, with a 95 % confidence interval that excludes 0. The interval comes from a
  bootstrap that resamples calendar months (10,000 resamples).
- **P2:** it beats the random-entry null at p < 0.0125 (0.05 split over four cells).
- **P3:** mean net return per trade > 0 in each year of the window.

**Random-entry null:**
- Each B2 trade is replaced by an entry at the open of a random bar of the same stock, on the same side.
- That entry gets a fixed stop at the trade's initial risk distance and a fixed target at its initial distance to
  VWAP, with the same time exit.
- T1 draws bars starting 10:05–14:45 in a random window session; T2 draws a random window day.
- 1,000 repetitions; p is the share whose mean net return is at least the system's.
- **Limitation:** the system's target moves with VWAP, while the null's target is fixed at the starting distance.

**Information tests:** B1 − B0 (the reversal candle) and B2 − B1 (the volume rule). Each is a difference in mean net
return per trade, with a month-resampled 95 % interval.

**Also reported:**
- trade counts, win rates, exits by reason and both years;
- the cost stress and cost sensitivity;
- equal-slice portfolios with drawdowns;
- for T2, buy-and-hold of the same stocks.

**No parameter search.**

## 8. Checks before results
- **C1:** session VWAP and σ against an independent loop on random sessions; the rolling 20-day VWAP likewise.
- **C2:** no look-ahead: signals and trades from data cut at random times equal the full-data ones that ended before
  the cut.
- **C3:** exit logic on hand-built bar sequences: a gap through the stop, a stop and a target in one bar, a moving VWAP
  target, a time exit, and the entry skips.
- **C4:** RVOL uses only earlier sessions: it is unchanged when later sessions are removed.
- **C5:** a printed list of trades for one stock, checked by hand.
