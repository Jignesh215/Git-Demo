# "Nifty Alpha Edge" (hedged131): pre-registered backtest of its trade, with direction rules that need no order book

*Written 11 December 2026, before any profit or loss of this trade was computed. The data was fetched and checked
first (section 3). Nothing below changes after results are seen; any deviation is logged in the report.*

## 1. What is being tested, and what cannot be
The source is the provider's "Strategy Details Document", version 3.0 of 28 September 2026 (57 pages, owner Optibase
Financial Technologies). It specifies a weekly Nifty bear-call or bull-put credit spread, 200 points wide, sold at the
money on Wednesday and closed when a one-lot Nifty futures "monitor" moves 300 points in the trade's favour (400 on
Monday and Tuesday), or else on the following Tuesday at 15:10.

**The direction cannot be reproduced.** It comes from two summaries of the live Nifty order book (large resting
orders and bid–ask imbalance). Upstox's history holds trade candles only, with no order-book depth and no bid or ask.
So this study tests everything else in the document: the trade, its timing, its sizing, its exits and its costs. The
directions come from rules that need no order book. The results show what the structure earns **without** the
provider's signal, and how accurate a signal must be to make it pay. They are not the provider's results.

The user asked for two windows, the last 6 months and the last 2 years, starting with ₹10,00,000.

**Already seen before this plan** (in conversation, from futures data only, no option prices):
- Over 102 weeks, a 300/400-point futures move in the trade's favour was reached in 24–29 % of weeks for longs and
  37–40 % for shorts.
- The median move from Wednesday to the following Tuesday 15:10 was 227–240 points.

## 2. A-priori assessment
- **The trade's payoff is close to fair.** Selling the at-the-money option and buying the one 200 points away pays a
  credit near the market's own estimate of the expected loss. Without a directional edge, the expected profit is about
  zero minus costs, plus whatever premium option sellers earn for bearing risk.
- **Most weeks end near full profit or full loss.** The median weekly move (about 230 points) is wider than the spread
  (200 points), so the result depends almost entirely on the direction.
- **The document's own example** collects 81.5 points and risks 118.5. At that ratio the direction must be right about
  59 % of the time to break even before costs.
- **Hypotheses:**
  - H1: no direction rule tested here (always bearish, always bullish, the VIX rule) earns a mean net profit per trade
    whose month-clustered 95 % interval excludes zero over 2 years.
  - H2: random directions lose money after costs on average.
  - H3: to beat cash after costs, a signal must pick the better side in clearly more than 55 % of weeks.

## 3. Data (fetched and checked before this pre-registration)
- **Source:** Upstox, read-only, 869 requests on 11 December 2026 (`data_nae.py`).
  - 1-minute Nifty 50 spot and India VIX, 1 December 2024 to 9 December 2026, plus official daily Nifty 50 closes (for
    expiry settlement).
  - For each signal week: 1-minute candles of the four legs at the ATM for both decision times (up to 8 contracts),
    from the signal day to the last day of the hold.
  - 1-minute candles of the nearest Nifty future still listed on the last day of the hold. The December 2026 contract
    was still live and was read through its live key.
- **Bars kept:** those stamped 09:15–15:29 on whole minutes. This drops post-close prints on expiry days.
- **Checks:** section 10 (`check_nae.py data`, `results/data_check.csv`). They count bars and contracts only; no trade
  was simulated.

## 4. The rules, as transcribed from the document
All times IST. "LTP at instant T" means the close of the latest 1-minute bar stamped before T on the same session.
Bars are stamped at their start, so the bar stamped 14:30 ends at 14:31:00.

1. **Signal day *d*:** Wednesday; Thursday if Wednesday is not a trading day (Gate 5.2). At most one trade per week.
2. **Decision time:** the document's signal fires at the first imbalance crossing (09:42 at the earliest) or at the
   14:30 cutoff.
   - **Primary:** decision at 14:30, orders at 14:31:00.
   - **Sensitivity S1:** decision at 10:15, orders at 10:16:00.
3. **Expiry (Definition 3.1):** the first listed expiry after *d*; the second if the first is at most one calendar day
   away.
4. **Strikes (Definition 3.3):** ATM = the 50-point strike nearest the Nifty spot LTP at order time (a tie goes to the
   lower strike).
   - Bearish: buy the call at ATM + 200, then sell the call at ATM.
   - Bullish: buy the put at ATM − 200, then sell the put at ATM.
5. **Size (Definition 6.1, unit mode):** one unit is one lot per leg per ₹1,25,000 allocated. ₹10,00,000 gives
   **8 units**, held constant: in unit mode the unit count does not change with profit or loss. The lot size comes
   from each contract's record (75 in 2025, 65 from January 2026).
6. **Monitor and target exit (Definitions 8.1–8.2):**
   - F₀ = LTP of the Nifty future at order time. The target is F₀ ± 300 on Wednesday, Thursday and Friday bars, and
     F₀ ± 400 on Monday and Tuesday bars.
   - It is checked on every 1-minute bar after order time, 09:15–15:29 only. A long trade triggers when a bar's high
     reaches its target; a short trade when a bar's low does.
   - On a trigger in the bar stamped *m*, the spread is closed at the LTPs at *m* + 1 minute.
   - **My reading:** the "nearest future" is the nearest one still listed on the last day of the hold. In the
     Thursday-expiry era this avoids a monitor that expires mid-week; in the Tuesday era the two readings coincide.
   - The futures position itself is a separate product and is not part of this P&L.
7. **Scheduled exit (Definitions 9.1–9.2):** if no target is hit, the spread is closed at 15:10:00 on the Tuesday
   following *d*, using LTPs.
   - If that Tuesday is not a trading day, or the expiry falls before it, the scheduled exit does not run. The legs
     then settle at expiry at their intrinsic value, using the official Nifty close of the expiry day.
8. **Gate 5.12:** if the previous spread is still open at the next signal's order time, that week is skipped.
9. **Expiry eras:** from 2 September 2025 the weekly expiry is Tuesday, and the rules give exactly the documented
   trade: Wednesday entry, exit on expiry day. Before that, expiries were on Thursdays. The same rules then pick the
   next week's Thursday expiry and exit on Tuesday, two days before it. Results are also reported by era.

## 5. Fills and costs
- **Fills:** at the LTP plus slippage, against the trade: buys at LTP + *s*, sells at max(₹0.05, LTP − *s*).
  - **Primary:** *s* = 0.25 points per leg per fill.
  - **Sensitivity S2:** *s* = 1.0 point.
  - There are no historical quotes, so slippage is an assumption tested under stress, not a measurement.
  - A fill whose latest bar is more than 5 minutes old is counted as stale and reported.
- **Charges** (rates in force from October 2024):
  - brokerage ₹20 per executed order;
  - STT 0.1 % of premium on option sales;
  - NSE transaction charge 0.03503 % of premium;
  - SEBI fee ₹10 per crore;
  - stamp duty 0.003 % of premium on purchases;
  - GST 18 % on brokerage, exchange and SEBI charges;
  - at expiry settlement, STT of 0.125 % of the intrinsic value of an exercised long option, and no exit orders.
- Each scheduled or target exit has 4 orders (2 in, 2 out). Each order goes in one piece (8 lots is below the freeze
  quantity).

## 6. Direction rules (arms)
| Arm | Direction each week |
|---|---|
| **B** | Always bearish (bear call spread) |
| **L** | Always bullish (bull put spread) |
| **V** | Bearish if India VIX LTP at order time is below 12.5, otherwise bullish (bullish if VIX is unavailable). My construction, to test the document's calm-market rule on its own. |
| **R** | Random: a fair coin each week; 1,000 runs, seed 20261211. The no-skill benchmark. |
| **S(p)** | "Skill curve": each week the side with the higher net P&L is chosen with probability *p* = 50, 55, 60, 65, 70 %; 1,000 runs each. It uses realised outcomes on purpose. It is not a strategy: it measures how accurate a signal must be. |

## 7. Windows and metrics
- **W2, 2 years:** signal days 11 December 2024 to 2 December 2026. Year 1 = signals up to 9 December 2025.
- **W6, 6 months:** signal days 10 June 2026 to 2 December 2026, about 26 trades. Descriptive only: no test has the
  power to detect an edge from 26 trades.
- **Every window and arm** starts at ₹10,00,000 with 8 units. Reported metrics:
  - final capital, net profit, total return, annualised return (CAGR; for W6 an extrapolation);
  - maximum drawdown in ₹ and % on daily marked-to-market equity, and the longest drawdown;
  - Sharpe and Sortino (weekly returns on ₹10,00,000, ×√52, zero risk-free rate) and Calmar;
  - trades, win rate, average win and loss, payoff ratio, profit factor, expectancy (₹ and points per unit);
  - best and worst week, longest losing streak;
  - exits by type (target, scheduled, settlement) and average days held;
  - charges and slippage paid, monthly P&L.
- **Context:** Nifty 50 over the same dates, and cash at an assumed 6.5 % a year.

## 8. Tests (W2, primary settings)
- **P1:** mean net P&L per trade > 0, with a month-clustered bootstrap 95 % interval (10,000 resamples) excluding 0.
- **P2:** the arm's mean net per trade is above the 95th percentile of the random-direction runs on the same weeks.
- **P3:** net positive in both years.
- An arm shows an edge only if P1, P2 and P3 all pass. Three arms are tested, so even one pass would need
  confirmation out of sample.

## 9. Checks before results are read (K1–K5)
- **K1, no look-ahead:**
  - every decision (spot and ATM, F₀, VIX, side) is recomputed from data truncated at order time and must match;
  - scrambling all bars after order time must not change any entry.
- **K2, payoff bounds:**
  - every spread mark used (short minus long) must lie in [0, 200], allowing for stale prints;
  - each trade's gross points must lie between −(200 − credit) and credit, adjusted for slippage.
- **K3, independent re-implementation:** a separate loop recomputes every trade for both sides and both decision
  times. Zero mismatches are required.
- **K4, hand check:** one target week, one scheduled-exit week and one settlement week are printed from raw bars and
  checked by hand.
- **K5, costs and completeness:**
  - one week's charges are recomputed by hand;
  - every traded week must have all legs, the future, spot and VIX at order time and at exit.

## 10. Data checks (after the fetch, before any trade was simulated)
- **Signal weeks:** 104, from 11 December 2024 to 2 December 2026. Five use the Thursday fallback because Wednesday was
  a holiday: 26 Dec 2024, 27 Feb 2025, 28 Aug 2025, 23 Oct 2025 and 6 Nov 2025.
- **One week excluded:** 18 December 2024. Upstox returns no candles at all (1-minute, 5-minute or daily) for the
  contracts of the 26 December 2024 expiry. The prices are not reconstructed. This leaves **103 weeks in W2** and
  **26 in W6**.
- **Freshness:** no price used at any order instant or scheduled exit is older than 1 minute. That holds for spot,
  VIX, the future and every option leg; no option bar is missing.
- **Exits:**
  - 96 of the 103 weeks reach the scheduled Tuesday 15:10 exit if no target is hit.
  - 7 weeks have a Monday expiry because of a holiday, so their legs settle at expiry: 15 Oct 2025, 25 Feb, 25 Mar,
    8 Apr, 14 Oct, 4 Nov and 18 Nov 2026.
- **Lot sizes (contract records):**
  - 25 in 2 weeks (expiries 19 Dec 2024 and 30 Jan 2025, contracts listed before the lot revision);
  - 75 in 52 weeks;
  - 65 in 49 weeks, from the 6 January 2026 expiry.
- **Expiry eras:** 36 tradable weeks with Thursday expiries (up to 28 August 2025) and 67 with Tuesday expiries.
- **Special sessions:** the 21 October 2025 Muhurat session (60 one-minute bars) falls in no hold. The 8 November 2026
  Sunday session (70 bars) falls in the hold of the 4 November 2026 week, and its bars count for the monitor target, as
  in the document (an exchange session inside market hours).
- **VIX regime:** India VIX at 14:31 was below 12.5 in 37 of the 103 weeks (36 at 10:16), and in 7 of the 26 W6 weeks.
  These are the weeks in which arm V is bearish.
