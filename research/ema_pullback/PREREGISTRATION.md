# EMA 20/50/100 pullback — pre-registered test specification

Written and committed **before** any backtest result was computed. Any change after
results are seen must be logged in REPORT.md as a deviation.

## 1. What the screenshot actually specifies (facts)
- Three EMAs on close: 20, 50, 100.
- Filter: EMA20 > EMA50 > EMA100 ("stacked" uptrend).
- "BUY" annotations at pullbacks that touch the 20, the 50 and the 100 EMA.
- "Higher timeframes, starting from 1H."

## 2. What it does NOT specify (the parts that decide P&L)
| Missing | Why it matters |
|---|---|
| Exit / profit target | Expectancy is determined by exits far more than by entries. |
| Stop-loss | Determines tail risk; the image shows none. |
| Instrument | Drift, costs and gap risk differ by market. |
| Definition of "touch" | Wick vs close; changes trade count materially. |
| Pyramiding (3 buys in one trend?) | Changes exposure and drawdown. |
| Short side | Unknown whether a mirrored short rule is implied. |

The chart itself is a stylised, hindsight-selected uptrend: every annotated buy is
followed by a rally by construction. It is not evidence of anything.

## 3. Operationalisation (my choices, fixed now)
All quantities computed at the **close of signal bar t**; orders execute at the
**open of bar t+1**. EMAs: `ewm(span, adjust=False)` on close (causal). ATR: Wilder 14.
First 300 bars of each series are warm-up (no signals).

**Trend filter** `STACK_t`: EMA20 > EMA50 > EMA100.

**Touch-and-hold of level L** (L ∈ {20, 50, 100}): `low_t <= EMA_L,t` and `close_t > EMA_L,t`, with `STACK_t`.

**Entry variants**: `T20`, `T50`, `T100`, and `ANY` (union of the three = the image's full rule, **primary**).

**Exit variants** (the image gives none; two standard families chosen a priori):
- `X1 trend`: hard stop at entry − 2·ATR (intrabar, gap-aware: fill at min(open, stop));
  otherwise exit at next open after EMA20 closes below EMA50 (the trend definition fails). **Primary.**
- `X2 bracket`: stop entry − 2·ATR, target entry + 4·ATR (2R), time stop 35 bars (1H) / 20 bars (1D).
  If stop and target are both inside one bar, **stop is assumed first**.

Long only, one position per instrument, no pyramiding, 100 % of sleeve notional per trade, no leverage.

## 4. Universe and data (Upstox, read-only)
- Indices: NIFTY 50, NIFTY BANK (tradeable via index futures; spot index used as proxy).
- Stocks: 40 long-standing large caps chosen up-front (list in code), **not** chosen on performance.
  Survivorship bias is acknowledged; conclusions rely on comparisons against baselines on the same names.
- Timeframes: **1H** (2022-01 → 2026-12; 1-min/hour history starts Jan-2022) and **1D** (longest available).
- Corporate actions: if candles are unadjusted, split/bonus gaps are detected and back-adjusted.

## 5. Costs (round trip, deducted per trade)
- Indices (futures): base **0.05 %** (STT 0.02 % sell, stamp, exchange, SEBI, GST, ₹40 brokerage, ~1 bp/side slippage); stress **0.10 %**.
- Stocks (stock futures): base **0.10 %**; stress **0.25 %** (≈ delivery STT 0.1 % each side + slippage).
- Futures carry vs spot and interest on idle cash are **not** modelled; discussed qualitatively.

## 6. Baselines
- `B&H`: buy and hold.
- `TrendOnly`: long whenever STACK holds (enter next open after it forms, exit next open after it fails).
- `Random-in-trend` (the key null): while flat and STACK holds, enter with probability p each bar
  (p calibrated so the expected trade count matches the strategy), **same exits, same costs**; 1,000 runs.
  This isolates whether "touching the EMA" adds timing value beyond being long in an uptrend.
- `Mirror short` (diagnostic): the same rule inverted for downtrends. If longs win and mirrored shorts lose,
  the long result is likely market drift, not the pattern.

## 7. Pass criteria for "validated" (primary spec: ANY × X1)
1. Net expectancy per trade > 0, with the date-clustered bootstrap 95 % CI excluding 0.
2. Beats the random-in-trend null at ≥ 95th percentile (true timing edge).
3. Sharpe ≥ B&H, or similar Sharpe with materially lower max drawdown.
4. Positive in the majority of calendar years and still positive at stress costs.
All other grid cells are reported in full; the count of cells passing is compared with the ~5 % expected by chance.
