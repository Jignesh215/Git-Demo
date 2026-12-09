# Addendum — 5-minute, intraday-only version (pre-registered)

Written and committed **before** any 5-minute result was computed. Everything not listed here is identical to
[PREREGISTRATION_15M_INTRADAY.md](PREREGISTRATION_15M_INTRADAY.md), on the same clock times, so the two tests are directly comparable.

## Context
This is the fourth timeframe tested (daily, 1H, 15m, now 5m). It is a **confirmation test of the same rule**, not a search
for a working setting: no parameter is tuned and every cell is reported. With four timeframes tested, a single passing
timeframe would need to be confirmed out-of-sample before it is taken seriously.

## Data
- 5-minute candles, **2022-01-03 → 2026-12-04** (Upstox; one-month-per-request limit), same 42 instruments.
- A normal session has 75 bars (09:15 … 15:25). Bars after 15:25 (post-close prints) are dropped. Sessions with fewer
  than 60 bars (Muhurat / special sessions) are dropped.
- EMA20/50/100 and ATR(14) run continuously across sessions (EMA100 ≈ 1.3 sessions). Warm-up: first 300 bars (4 sessions).

## Rules (unchanged)
- Trend filter EMA20 > EMA50 > EMA100. Entries `ANY` (**primary**), `T20`, `T50`, `T100` (touch-and-hold).
- Fill at the next bar's open, only if that bar is in the same session and starts **09:30–14:45**.
- **Forced square-off at the open of the 15:15 bar.** No overnight positions.
- `X1` (**primary**): 2×ATR stop + trend exit (EMA20 < EMA50) + square-off. `X2`: 2×ATR stop, 4×ATR target, square-off.

## Costs (unchanged, round trip)
Indices 0.05 % (stress 0.10 %); stocks 0.10 % (stress 0.20 %). Note that per-trade costs do not shrink on shorter bars,
while the typical move per trade does, so the cost hurdle is relatively higher on 5-minute bars than on 15-minute bars.

## Baselines, pass criteria, diagnostics (unchanged)
Random-in-trend null (1,000 runs, trade-count matched), intraday trend-only, intraday always-long, mirrored short.
Pass requires all four: CI > 0, ≥ 95th percentile vs random, positive at stress cost, positive in ≥ 3 of 5 years.
Diagnostics: entry-time buckets, exit composition, year-by-year, all 16 long cells + mirror reported.
