# VWAP + 10 EMA pullback (Upsurge Club video): pre-registered backtest on Upstox data

*Written 12 December 2026, before any trade of this strategy was simulated.*
- **Rules and claims:** taken from the video (`RULES.md`).
- **Data:** fetched and checked first (section 8).
- **Fixed from here:** nothing below changes after results are seen; any deviation is logged in the report.

## 1. Question
Does the strategy taught in the video make money after real costs on real 5-minute prices? Which of its twelve claims
(V1–V12 in `RULES.md`) hold?

## 2. Data
- **Bars:** Upstox 5-minute candles, 3 January 2022 to 11 December 2026.
- **Stocks:** the 17 named in the video.
  - **Core list (as named):** BAJFINANCE, BAJAJFINSV, RELIANCE, TRENT, TITAN, MARUTI, HINDUNILVR, BRITANNIA.
  - **Sector suggestions:** HDFCBANK, HINDPETRO, DIXON, PHOENIXLTD, DLF, GODREJPROP, FORTIS, GLENMARK, GLAND.
- **Sector indices for the heat map:** Nifty Fin Service, Nifty Oil & Gas, Nifty Consumption (Trent), Nifty Consumer
  Durables (Titan, Dixon), Nifty Auto, Nifty FMCG, Nifty Bank, Nifty Realty, Nifty Healthcare. Nifty 50 is also
  fetched for context.
- **Regular session only:** candles stamped 09:15 to 15:25.
- **Trading period:** signals from 24 March 2022, the first session for which all nine sector indices exist (three of
  them start that day; section 8), to 11 December 2026. Earlier candles only warm up the indicators.
- **Special sessions skipped:** sessions with fewer than 60 regular candles (Muhurat and special Saturday sessions).
- **Corporate actions:** an overnight move of 15 % or more is treated as an unadjusted corporate action. The EMA and
  the swing points restart there, and that stock's day is skipped.

## 3. The strategy (primary run)
All values are fixed. Every indicator is computed from bars that have closed.

1. **Indicators:**
   - VWAP of the typical price (high + low + close) / 3, reset each session;
   - 10-period EMA of closes, continuous across days;
   - swing highs and lows on 5-minute pivots with two candles on each side, known two candles later.
2. **Watchlist:** the 17 named stocks are traded every day, as the video says to work a fixed list daily.
   - The video's screen (price above ₹200, daily volume above 3 lakh) describes the list. Section 8 shows several
     named stocks often fail it, so it is not imposed daily in the primary run.
   - Variant N applies it daily.
3. **Long signal at the close of candle *t*** (09:30 to 14:30 close):
   - candle *t* closes above VWAP;
   - candle *t*−1 is red (close below open), its low is at or below the 10 EMA and its high at or above it (the
     touch), and it is in the same session;
   - candle *t* is green and its body engulfs candle *t*−1's body: open(*t*) ≤ close(*t*−1) and close(*t*) ≥
     open(*t*−1);
   - structure: the last two confirmed swing highs are rising and the last two swing lows are rising;
   - the stock's sector index is above its previous day's close at candle *t*.
4. **Short signal:** the mirror image.
   - Close below VWAP; candle *t*−1 green and touching the EMA; a bearish body engulfing.
   - Swing highs and lows falling; the sector index below its previous close.
5. **Entry:** at the open of candle *t*+1.
6. **Stop and quantity:**
   - **VWAP close:** if VWAP at candle *t* is within 0.5 % of the close, the stop is that VWAP level and the
     quantity is full.
   - **VWAP far:** otherwise the stop is beyond the engulfing candle (its low for a long, its high for a short) and the
     quantity is half.
   - **Market breadth:** if more of the nine sector indices disagree with the trade's direction than agree, the
     quantity is half.
   - **Skip:** a trade whose entry opens beyond its stop is skipped.
7. **Target:** 2 × the risk (entry to stop). Target fills at the target price; stop fills at the stop price, or at the
   open if a candle gaps through it.
   - If a candle touches both, the stop is assumed first.
   - Anything still open is squared off at the close of the 15:15 candle (15:20).
8. **Account:**
   - **Capital and size:** ₹10,00,000 (and separately ₹20,000, the video's title figure); 5x intraday margin. A
     full position is 2.5 × the day's starting equity (half the buying power, "two stocks at a time"); a half
     position is 1.25 ×.
   - **Limits:** at most 2 positions open and at most 4 entries a day ("three to four trades a day"). No second
     position in a stock already held.
   - **Order:** signals are taken in time order; on the same candle, in the video's list order.
9. **Costs (Upstox intraday equity, per trade):**
   - brokerage ₹20 per order;
   - STT 0.025 % of the sell value;
   - NSE 0.00297 % and SEBI 0.0001 % of turnover;
   - stamp duty 0.003 % of the buy value;
   - GST 18 % on brokerage, exchange and SEBI charges;
   - slippage 0.02 % on every market fill (entry, stop, square-off), none on target fills. Stress test: 0.05 %.

## 4. Variants (each answers a claim; all else as the primary)

| Variant | Change | Claim |
|---|---|---|
| A | primary | V1, V2, V3 |
| B | no structure filter | V4 |
| C | no sector filter and no breadth sizing | V4, V10 |
| D | neither structure nor sector | V4, V10 |
| E | no touch needed: candle *t*−1 only has to be of the opposite colour | V5, V6 |
| F | stop always beyond the engulfing candle, full quantity | V7 |
| G | stop always at VWAP, full quantity | V7 |
| H | trades with VWAP more than 0.5 % away are skipped instead of halved | V7 |
| I | no VWAP side rule: longs and shorts allowed on either side | V8 |
| J | target 3 × risk | — |
| K | half the position out at 2 × risk, the rest at 3 × | — |
| L | signals only from 09:30 to 11:30 | — |
| M | core list of 8 only | V11, V12 |
| N | daily screen: previous day's close at least ₹200 and volume at least 3 lakh shares | V12 |

## 5. Tests
- **P1, effective after costs:** mean net R per trade (net rupees ÷ rupees at risk) above zero for the primary run at
  ₹10 lakh. The 95 % interval comes from a bootstrap that resamples whole trading days (10,000 resamples) and must
  exclude zero.
- **P2, consistent ("bread and butter"):** net profit in at least 4 of the 5 calendar years 2022–2026.
- **P3, better than chance:** the primary run's mean net R above the 95th percentile of a random-entry null.
  - For every primary trade, a random candle is drawn on the same stock, day and direction, within 09:30–14:30 and
    on the same side of VWAP.
  - It gets the same stop, quantity and target rules; 1,000 draws.
- **Verdict:**
  - "Effective" only if P1, P2 and P3 all pass.
  - "Effective with ₹20,000" only if the ₹20,000 account also ends above its start after costs.
- **Claims V3–V12** are answered descriptively, with intervals, from the variants and from these:
  - **V3:** payoff ratio, and the share of profit from the best 10 % of trades.
  - **V4–V8, V10:** each variant's mean net R and interval compared with the primary.
  - **V9:** across the 17 stocks, the open-to-close return after a gap-up above 0.5 % and above 1 %, and the next day's
    close-to-close return after an up-day above 2 %. Each is compared with all days, with a day-clustered interval.
  - **V11:** per-stock results for Bajaj Finance, Bajaj Finserv and Dixon.
  - **V12:** the screen's pass rate and per-stock results.

## 6. Metrics (primary and each variant)
- **Trades:** trades, trades a year, win rate, average win and loss (R and ₹), payoff ratio, profit factor,
  expectancy, exits by type.
- **Account:** final value, CAGR, maximum drawdown (daily), Sharpe, worst day, worst month, longest losing streak.
- **Costs and slippage:** totals, and costs as a share of gross profit.
- **Breakdowns:** by year; long against short; by stock; the last two years (12 Dec 2024 to 11 Dec 2026) shown
  separately.

## 7. Checks before results are read
- **K1, look-ahead:** signals recomputed on data cut at 20 random candles equal the full-data signals at those
  candles.
- **K2, independent re-implementation:** a plain row-by-row version of signal detection and trade exits gives the
  same trades on the primary run.
- **K3, hand checks:** a VWAP-stop long, an engulfing-stop short and a square-off exit printed with their candles.
- **K4, charges:** one trade's charges recomputed by hand.
- **K5, sanity:** VWAP inside each day's range; no entries outside 09:30–14:30 (entry candles open at 09:30 at the
  earliest and 14:30 at the latest); never more than 2 open positions or 4 entries a day.

## 8. Data checks
*(Added after the fetch, before any trade was simulated. `python check_v10.py data` → `results/data_check.txt`.)*

| Check | Result |
|---|---|
| Rows | 2,460,744 five-minute candles for 27 instruments; 2,457,840 inside 09:15–15:25 |
| Sessions | 1,223 from 3 January 2022 to 11 December 2026; no stock misses a Nifty session |
| Duplicates, bad candles | none (no zero or negative price, no high below low) |
| Full sessions | 1,218 of 1,223 have all 75 candles. Four sessions have fewer than 60 and are skipped: 2 Mar 2024 and 18 May 2024 (special Saturday sessions), 21 Oct 2025 and 8 Nov 2026 (Muhurat) |
| Sector indices | Nifty Consumer Durables, Nifty Healthcare and Nifty Oil & Gas start on 24 March 2022; the others on 3 January 2022. Trading therefore starts on 24 March 2022 |
| Corporate actions | prices and volumes are already adjusted for splits and bonuses: no overnight jump at Bajaj Finance (June 2025), HDFC Bank (August 2025), Reliance (October 2024) or Bajaj Finserv (September 2022). One overnight move of 15 % or more: GLAND on 3 April 2025, skipped under the rule |
| Zero-volume candles | about 0.19 % of stock candles |
| The video's screen (claim V12) | share of days whose previous day had a close of at least ₹200 and at least 3 lakh shares traded: Bajaj Finance 99.9 %, Bajaj Finserv 99.4 %, Reliance 99.9 %, Trent 99.1 %, Titan 98.9 %, Maruti 80.2 %, HUL 99.6 %, Britannia 47.4 %, HDFC Bank 99.9 %, HPCL 61.6 % (its adjusted price was below ₹200 for much of 2022–23), Dixon 57.6 %, Phoenix 77.2 %, DLF 99.6 %, Godrej Properties 91.3 %, Fortis 97.0 %, Glenmark 94.2 %, Gland 36.5 % |
| Median daily volume | from 2.1 lakh shares (Gland) and 2.9 lakh (Britannia) to 2.4 crore (HDFC Bank) |
