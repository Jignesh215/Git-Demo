# Tuning Oversold-40F: test plan for the parameter search

*Written 12 December 2026, before any parameter combination other than the frozen one was run. Nothing below changes
after results are seen; any deviation is logged in the report.*

## 1. The request, and the problem with it
- **The request:** "Fine tune the above strategy with its best inputs and settings. Try different settings to get
  maximum profit."
- **The problem:**
  - Searching thousands of settings and keeping the most profitable one always finds something that looked great.
  - Much of that is luck: the same settings usually do worse on data they were not chosen on.
- **How this plan deals with it:** every setting is chosen on one period and judged on a later period it never saw,
  in eight successive steps (walk-forward). The last step is exactly your window: tuned on data up to 11 December 2024,
  judged on 12 December 2024 to 11 December 2026.
- **What is still reported:** the settings that made the most money with hindsight, clearly labelled as hindsight.
- **What does not change:** the running paper test and every file in `research/oversold40/`. A tuned version, if any
  survives, would be a new candidate that needs its own paper test (DESIGN.md section 11: a rule change restarts the
  clock).

## 2. Data
- **Stored panel:** the stored daily research panel for the 218 frozen-universe stocks and Nifty 50, to 4 December
  2026.
- **Fresh pull:** the Upstox pull of 12 December 2026 for the sessions from 5 to 11 December 2026. It was identical
  to the panel on all 259,882 overlapping rows (`../oversold40_2y/results/data_check.txt`).
- **Trading period:** 1 January 2005 to 11 December 2026. Earlier rows serve only to warm up the indicators, as in the
  frozen backtests.
- **Known bias:** the stock list is today's F&O list, so survivorship bias is present in every setting alike.

## 3. Settings searched (5,760 combinations)

| Input | Values | Frozen value |
|---|---|---|
| RSI length (L) | 2, 3, 5 | 5 |
| Entry: RSI below (E) | 10, 15, 20, 25, 30 | 20 |
| Exit: RSI above (X) | 40, 50, 60, 70 | 50 |
| Time stop, sessions (T) | 5, 10, 15, 20 | 10 |
| Stock trend filter: close above its SMA (M) | 100, 200 | 200 |
| Market filter: Nifty above its 200-day SMA (F) | on, off | on |
| Positions × size (P) | 40 × 2.5 %, 20 × 5 %, 10 × 10 % | 40 × 2.5 % |
| Price stop (K) | none; exit at the next open after a close 10 % or more below the entry price | none |

**Kept fixed:**
- liquidity floor (₹20 crore median daily value) and the data-hygiene rules;
- entry at the next open, lowest RSI first, no daily cap on new entries;
- 0.30 % round-trip cost; idle cash at 6 %.

**Search mode:** research mode (fractional units), as in the earlier backtests. The final candidates are re-run with
whole shares from ₹10,00,000.

## 4. How a setting is chosen and judged
- **Selection rule (primary).** In each training window, pick the combination with the highest return over cash a
  year (CAGR in excess of 6 %), among combinations whose training drawdown is better than −20 %.
  - This is "maximum profit" with a safety cap.
  - A secondary rule (highest Sharpe over cash) is reported for comparison only.
- **Walk-forward.**
  - Training always starts on 1 January 2005 and ends where the test starts.
  - Two-year tests: 2011–12, 2013–14, 2015–16, 2017–18, 2019–20, 2021–22, 2023 to 11 December 2024, and 12 December
    2024 to 11 December 2026.
  - Each step's pick is measured on its test window. All windows are slices of one continuous run of each combination.
- **Benchmarks in each test window:**
  - the frozen settings;
  - the median combination;
  - cash.
- **Overfitting check.** Probability of backtest overfitting (PBO) by combinatorially symmetric cross-validation:
  - daily returns over cash, 2006 to 2026, cut into 16 blocks;
  - all 12,870 ways to use half the blocks for choosing and half for judging;
  - metric: mean return over cash.
  - PBO is the share of splits in which the chosen combination lands in the bottom half when judged. Pure luck gives
    about 0.5.
- **Hindsight table.** The 10 combinations with the most profit on the last two years (whole shares, ₹10 lakh, flat
  start), with what each did in 2005–2024.
- **Robustness.** Average result by the value of each input, in training and in the last two years, to see which
  inputs matter.

## 5. Decision rule (fixed now)
Tuning is judged **useful** only if both hold:
1. The walk-forward picks beat the frozen settings in total out-of-sample return over cash, and in at least 5 of the
   8 test windows.
2. The PBO is below 0.5.

**If useful:** the setting chosen on all data to 11 December 2026 is proposed as a new paper-test candidate, alongside
the running test. It is not proposed as a replacement and not for real money.

**If not useful:** the frozen settings stay, and the best-looking combinations are reported as hindsight only.

## 6. Checks before results are read
- **C1:** the search runner with the frozen settings reproduces `research/oversold40/replay.py` exactly on the stored
  panel: same trades, equity difference ≤ 1e-12.
- **C2:** with no price stop, the stop-capable book gives the same trades as the production `Book`.
- **C3:** every stop exit had a close at least 10 % below its entry on the flag day, and no earlier close in that trade
  did.
- **C4:** no look-ahead. For non-frozen lengths (RSI 2, SMA 100), signals computed on data cut at a date equal the
  full-data signals on that date, for 10 random dates.
