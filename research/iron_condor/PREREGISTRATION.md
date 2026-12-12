# VIX-sized weekly Nifty iron condor: pre-registered 2-year backtest on real option prices

*Written 12 December 2026, before any profit or loss of this trade was computed. The data was fetched and checked
first (section 9). Nothing below changes after results are seen; any deviation is logged in the report.*

## 1. Why this test, and what is already known
- In the top-3 review, the one structural edge the data supported was this: India VIX overstated realised weekly
  Nifty moves by about 12 % over 883 weeks (2010–2026). 76.7 % of weeks closed inside ±1 implied standard deviation
  and 97.4 % inside ±2.
- An iron condor sells that overstatement with a capped loss. It had not been tested on real option prices.
- **Already seen before this plan:**
  - the VIX calibration above;
  - from the Nifty Alpha Edge study, on the same weeks: the VIX-direction ATM credit spread made +56.3 % on real
    prices, always-bearish +57.1 %, and random directions lost money in 64 % of runs;
  - the median Wednesday-to-Tuesday Nifty move of 227–240 points.
- **Hypotheses:**
  - H1: the average trade is profitable before charges and slippage (the volatility premium exists in these prices).
  - H2: after charges and 0.25 point of slippage per leg per fill, the 95 % interval of the mean profit per trade
    includes zero over about 100 weeks.
  - H3: losses are concentrated: the five worst weeks cost more than half of what all winning weeks earn.

## 2. Data (fetched before this plan; `data_ic.py`)
- **Schedule:** the same signal weeks, expiries and exit days as the Nifty Alpha Edge study
  (`research/data_cache/nae/weeks.csv`).
- **Options:** for each week, 1-minute Upstox candles of the short strikes at 0.75, 1.0 and 1.25 standard
  deviations, and of the wings 200 points beyond them, from the signal day to the last day of the hold.
- **Spot, VIX and daily closes:** the stored copies used before. The VIX copy matched a fresh pull bar for bar on
  11 December 2026.
- **Checks:** section 9.

## 3. The trade (primary)
1. **Signal day *d*:** Wednesday; Thursday if Wednesday is not a trading day.
2. **At 14:31:** S = Nifty spot LTP and V = India VIX LTP (the close of the bar stamped 14:30).
3. **Implied move:** σ = S × V/100 × √(D/365), where D is the calendar days from *d* to the exit day (the Tuesday
   after *d*, or the expiry day if it comes first).
4. **Strikes (nearest 50-point strike):**
   - short call at S + 1.0σ, short put at S − 1.0σ;
   - long call 200 points above the short call, long put 200 points below the short put;
   - expiry: the next weekly expiry at least two days away, as in the earlier studies.
5. **Size:** 8 units, one lot per leg per ₹1,25,000 of ₹10,00,000. Lot size from each contract's record: 25 in two
   early weeks, 75 in 2025, 65 in 2026.
6. **Fills:** at the actual traded price of that minute (LTP). No slippage in the primary run.
7. **Exit:**
   - close all four legs at the Tuesday 15:10 LTPs;
   - if the expiry falls before that Tuesday, or Tuesday is a holiday, the legs settle at intrinsic value at the
     official Nifty close of the expiry day;
   - no stop and no target in the primary run.
8. **One condor at a time:** a week is skipped if the previous condor is still open at its order time.
9. **Charges:**
   - ₹20 per order: 8 orders a week, or 4 when the legs settle;
   - STT on option sales: 0.10 % until 31 March 2026, 0.15 % from 1 April 2026;
   - STT on exercised options at settlement: 0.125 %, then 0.15 %;
   - NSE 0.03503 %, SEBI ₹10 per crore, stamp duty 0.003 % on purchases, GST 18 %.

## 4. Sensitivities (descriptive, fixed now)
| Variant | Change from the primary |
|---|---|
| S1, slippage | 0.25 point per leg per fill. Every run below is also shown with it. |
| S2, closer | short strikes at 0.75σ |
| S3, further | short strikes at 1.25σ |
| S4, stop | primary strikes; close all legs when the condor's loss reaches 2 × the entry credit, checked every 5 minutes on the four LTPs; exit at the next minute's LTPs |

## 5. Window
- **Last 2 years:** signal days 11 December 2024 to 2 December 2026, exits up to 8 December 2026.
- **Excluded weeks:** any week missing candles for a leg, listed in section 9. The 18 December 2024 week is expected
  to drop out, as before. The 11 December 2024 week needs no futures, so it is kept if its options exist.
- **Years:** Year 1 = signals up to 9 December 2025; Year 2 = after.

## 6. Metrics
- **As in the spread studies:**
  - final capital, net profit, total return, CAGR;
  - maximum drawdown on daily marked-to-market equity;
  - Sharpe, Sortino, Calmar;
  - win rate, average win and loss, payoff ratio, profit factor, expectancy in ₹ and points per unit;
  - best and worst week, longest losing streak;
  - exits by type, charges, slippage, average credit, monthly profit and loss.
- **Added for this trade:**
  - share of weeks in which spot ended beyond a short strike;
  - the five worst weeks' loss against the total profit of winning weeks;
  - break-even slippage.
- **Context:**
  - Nifty buy-and-hold over the same dates;
  - the VIX-direction credit spread on the same weeks and prices (₹15,62,783 from the 2-year real-data report);
  - cash at 6.5 % a year.

## 7. Tests (primary run)
- **P1:** mean net profit per trade above zero, with a month-clustered bootstrap 95 % interval (10,000 resamples)
  that excludes zero.
- **P3:** net profit in both years.
- **Verdict:** "an edge on this sample" only if both pass. Even then, two years is one market regime, and a forward
  paper test would be needed.
- **Also reported:**
  - H1: mean gross profit per trade (before charges, no slippage) with its interval;
  - H3: how concentrated the losses are.

## 8. Checks before results are read (K1–K5)
- **K1, look-ahead:** strikes and entry fills do not change when data after 14:31 is cut off or scrambled.
- **K2, payoff bounds:**
  - each spread's value lies in [0, 200] at entry and exit;
  - each trade's points lie between the credit minus 200 (less slippage) and the credit.
- **K3, independent re-implementation:** zero mismatches.
- **K4, hand checks:** a scheduled week, a settled week and a stop week.
- **K5, charges and completeness:** one week's charges recomputed by hand; no missing prices.

## 9. Data checks
*(Added after the fetch, before any trade was simulated. `python check_ic.py data` → `results/data_check.csv`.)*

| Check | Result |
|---|---|
| Signal weeks in the window | 104, from 11 December 2024 to 2 December 2026 |
| Weeks with every leg at all three strike distances | **103** |
| Excluded | 18 December 2024 (expiry 26 December 2024): Upstox has no candles for any of its 12 contracts, the same gap as in the Alpha Edge study |
| Kept | 11 December 2024 (expiry 19 December 2024), which the Alpha Edge study dropped only for lack of futures data |
| Entry prices | every leg of every week has a 14:30 bar, so the price used at 14:31 is one minute old; none is older than 5 minutes |
| Scheduled exits | 96 weeks; every leg has a 15:09 bar (one minute old at 15:10) |
| Settlement weeks | 7, all Monday expiries in holiday weeks (signal days 15 Oct 2025, 25 Feb, 25 Mar, 8 Apr, 14 Oct, 4 Nov and 18 Nov 2026) |
| Hold | 6 calendar days in 91 weeks, 5 in 12 |
| Implied 1-SD move (σ) | 309 to 725 points, median 410 (1.18 % to 3.19 % of spot, median 1.72 %) |
| Lot size | 25 in 2 weeks (the 19 Dec 2024 and 30 Jan 2025 contracts, listed before the lot change), 75 in 52 weeks, 65 in 49 weeks (from the 6 Jan 2026 expiry) |
| Bars | 2,008,961 one-minute option bars; no duplicate time stamps, no zero or negative prices, no bar with its high below its low |

Consequence for the plan: the primary run has at most 103 trades. With 200-point wings and 8 units, the largest possible
loss in a week is (200 − credit) × lot × 8, about ₹1.2 lakh at lot 75 and ₹1.04 lakh at lot 65, before charges.
