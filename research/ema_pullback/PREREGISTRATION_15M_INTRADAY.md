# Addendum — 15-minute, intraday-only version (pre-registered)

Written and committed **before** any 15-minute result was computed. Same rule family as
[PREREGISTRATION.md](PREREGISTRATION.md); only the differences are listed here.

## Data
- 15-minute candles, **2022-01-03 → 2026-12-04** (Upstox; one-month-per-request limit).
- Same universe: NIFTY 50, NIFTY BANK, and the same 40 large caps (no changes to the list).
- Sessions with fewer than 20 bars (Muhurat / special sessions) are dropped. A normal session has 25 bars (09:15 … 15:15).
- EMA20/50/100 and ATR(14) run **continuously across sessions**, as on a standard chart (100 bars ≈ 4 sessions).
  Warm-up: first 300 bars (~12 sessions), no signals.

## Rules (identical definitions, intraday constraints added)
- Trend filter: EMA20 > EMA50 > EMA100 at the close of signal bar t.
- Entry variants `ANY` (**primary**), `T20`, `T50`, `T100`: touch-and-hold of the EMA (low ≤ EMA and close > EMA).
- Fill at the **open of bar t+1**, only if bar t+1 is in the **same session** and starts between **09:30 and 14:45**.
- **Forced square-off at the open of the 15:15 bar** (≈ broker MIS square-off time). **No position is ever held overnight.**
- `X1` (**primary**): 2×ATR stop (intrabar; fill at min(open, stop)), trend exit at next open after EMA20 < EMA50, square-off at 15:15.
- `X2`: 2×ATR stop, 4×ATR target (stop assumed first if both inside one bar), square-off at 15:15 (time stop = end of day).
- One position per instrument, no pyramiding, 100 % of sleeve notional, no leverage.

## Costs (round trip)
- Indices (index futures, intraday): base **0.05 %**, stress **0.10 %**.
- Stocks (intraday MIS / stock futures): base **0.10 %** (STT 0.025 % sell, exchange + SEBI + stamp + GST ≈ 0.012 %,
  brokerage ≈ 0.04 % at ₹1 lakh/order, ~1 bp/side slippage), stress **0.20 %**.

## Baselines
1. **Random-in-trend null (key test):** while flat, the trend filter holds and the entry window is open, enter with
   probability p (trade count matched); same exits, square-off and costs; 1,000 runs.
2. **Intraday trend-only:** long whenever stacked inside the entry window, exit when the stack fails or at 15:15.
3. **Intraday always-long:** buy the 09:30 open, sell the 15:15 open, every session (measures pure intraday drift).
4. **Mirrored short:** intraday shorting is permitted in futures and MIS equity, so it is reported as a tradeable
   variant as well as a drift diagnostic. It is *not* the primary spec.

## Pass criteria (primary ANY × X1), all required
1. Net expectancy per trade > 0 with the month-clustered bootstrap 95 % CI excluding 0.
2. Beats the random-in-trend null at ≥ 95th percentile.
3. Still positive at stress cost.
4. Positive in at least 3 of the 5 calendar years 2022–2026.

## Pre-declared diagnostics
Expectancy by entry-time bucket (09:30–11:00, 11:00–13:00, 13:00–14:45), exit composition (stop / trend / square-off),
all 8 grid cells per universe reported.
