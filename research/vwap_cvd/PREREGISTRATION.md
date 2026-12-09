# VWAP + Cumulative Volume Delta (CVD) breakout — pre-registered test

Written and committed **before** any result was computed. Same data, conventions and costs as `../vwap_rvol/`.

## 1. The image, transcribed
*"VWAP + Cumulative Volume Delta (CVD)"* — "Take trades in the direction of VWAP when Cumulative Volume Delta (CVD)
supports the price move with rising or falling delta."
- Chart notes: price ranges around VWAP; "Price breakout above VWAP"; "CVD rising (buying pressure)". In the lower panel,
  CVD is negative (red) during the decline and turns positive and rising (green) at the breakout.
- Trade setup: **Price breaks above/below VWAP → CVD moves in the same direction (rising/falling) → Entry on next candle
  open → Trade with VWAP trend (Buy/Sell).**

Not specified: timeframe, instruments, how much CVD must move, stop, target, exit.

## 2. The data problem (stated before testing)
True CVD is the running sum of **aggressor-signed volume**: each trade is buyer-initiated (at the ask) or
seller-initiated (at the bid). That requires trade-by-trade prints with the prevailing bid/ask. The Upstox historical API
returns **candles only** (OHLCV + OI): no trades, no quotes. True CVD therefore **cannot be reconstructed accurately** from
the available history. This test uses standard *candle-based estimates* of delta:
- **P1, Bulk Volume Classification (primary)**, after Easley, López de Prado & O'Hara. Buy fraction of a bar = Φ(r / σ),
  where r is the bar's log return (close vs previous close; for the 09:15 bar, close vs open, so the overnight gap is
  excluded) and σ is the standard deviation of 5-minute returns over the previous 20 sessions. delta = volume × (2Φ − 1).
- **P2, close location (variant)**: delta = volume × (2·close − high − low) / (high − low); 0 when high = low.
- CVD = cumulative delta within the session, reset at 09:15 (as intraday CVD indicators do).

**Consequence:** both estimates are computed *from price*, so "delta confirms the price move" is partly circular. A pass
would be a pass of a price/volume momentum rule that can be traded; a fail does not prove real order-flow CVD is useless.
Both are reported as such.

## 3. Rule (long; the short is the exact mirror)
Signal at bar t (5-minute), all required:
1. **Breakout above VWAP**: close[t] > VWAP[t] and close[t−1] ≤ VWAP[t−1], with t−1 in the same session.
2. **CVD rising**: CVD[t] − CVD[t−3] > 0, with t−3 in the same session.

Entry at the open of bar t+1, only 09:30–14:45; one position per stock; square-off at the 15:15 open.

Exits (none in the image):
- **X1 (primary): "trade with the VWAP trend"**: exit at the next open after a close back below VWAP, else 15:15.
- X2: stop at the breakout bar's low (intrabar, filled at min(open, stop)), else 15:15.
- X4: no exit until 15:15. A pure test of whether the signal predicts the rest of the day.

**Primary cell: Long, P1 (BVC), X1.**

Ablation (exit X1, both sides):
- C0 = breakout only (no CVD condition).
- C1 = breakout + CVD rising, P1 (= primary).
- C1-clv = breakout + CVD rising, P2.
- C1-opp = breakout with CVD *falling* (P1). If CVD direction carries information, this should be worse than C1.

Random-entry null: while flat, inside the entry window, with close > VWAP, enter with probability p. The trade count is
matched per stock; same exit and costs; 1,000 runs.

Costs: 0.10 % round trip (base), 0.20 % (stress).

## 4. Pass criteria (primary), all required
1. Net expectancy > 0 with the month-clustered bootstrap 95 % CI excluding 0.
2. ≥ 95th percentile against the random-entry null.
3. Positive at stress cost.
4. Positive in ≥ 3 of 5 calendar years.

## 5. Information test (does the delta estimate add anything beyond price?)
On every long breakout bar (condition 1 only) and every short breakout bar:
- Sort by the 3-bar delta imbalance, (CVD[t] − CVD[t−3]) / (volume over the same 3 bars), into quintiles. Report the
  forward gross return from the next open to the X1 exit, and to 15:15.
- Run OLS of the forward return (to 15:15) on the 3-bar price return and the 3-bar delta imbalance, with standard errors
  clustered by month, separately for P1 and P2. If the delta coefficient is indistinguishable from zero once price is
  controlled for, the estimated delta carries no extra information.
- Report the same quintile sort separately for 2022–2024 and 2025–2026 as a stability check.
