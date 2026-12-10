# Oversold-40F: build report

What you asked for: "build the oversold system with 40 slots and filter".

What was built:
- **A daily paper-trading system** for the oversold rules, with 40 positions of 2.5 % and the Nifty 200-day market
  filter. An identical track without the filter runs alongside.
- **No broker orders.** It reads market data and writes an order sheet and a paper ledger.

**Order of work:**
1. The design and the paper-test protocol were committed first (`DESIGN.md`, commit 7c0b382).
2. The code followed and passed every check below before any paper decision.
3. The backtests in section 3 are **post-hoc**: the 40-slot construction and the filter were chosen after seeing the
   2019–2026 results.

## 1. Summary
**Facts:**
- **Checks.** The system reproduces the research engine exactly: same trades and same equity, to the last bit. All
  8 checks pass, 16 runs in all (section 2).
- **Backtest on all 218 current F&O stocks**, whole shares from ₹10 lakh, 0.30 % delivery cost:

  | | 2005–2018 | 2019–2026 |
  |---|---|---|
  | Return a year | 7.3 % | 13.0 % |
  | Over 6 % cash | +1.2 % | +6.6 % |
  | Excess Sharpe | 0.29 | 1.07 |
  | Maximum drawdown | −8.8 % | −3.9 % |
  | Average invested | 6 % | 17 % |
  | Trades a year | 103 | 277 |

- **Fragility.** In 2005–2018, the 20 best signal days produced 96 % of the profit. Without them, the average trade
  lost money after costs.
- **Losing years.** 9 of the 22 years had a negative excess return, including 2026 so far (−1.6 %). Nifty was below
  its 200-day average from March to October 2026, so the filter blocked most entries.

**Hypotheses:**
- The good 2019–2026 numbers are partly selection (survivorship bias and post-hoc choices).
- A realistic expectation is 0–4 % a year over cash. Only the forward paper test can tell.

**Paper test status:**
- **Start:** the ledger started at the 9 December 2026 close.
- **First session:** processed at 08:23 IST on 10 December, before the 09:00 deadline. No signals; both tracks
  hold ₹10 lakh in cash.

## 2. What was built, and the checks

**The daily cycle** (`run_daily.py`):
1. Fetches about three years of daily candles for the 218 stocks and Nifty: read-only, 219 requests, about
   35 seconds.
2. Checks the data.
3. Processes every new session in order.
4. Books paper fills at the official open.
5. Writes the order sheet for the next open.

**Shared engine.** The same `Book` class (`core.py`) runs the historical replay and the paper ledger, so the two cannot
drift apart.

**Files:** see `README.md`, which is also the runbook.

| # | Check | Result |
|---|---|---|
| V1 | Indicators, eligibility, market filter and signals vs the research engine; 231 series, full history | Identical: 8,394 signal days, RSI difference 0 |
| V2 | Replay vs `engine_os.portfolio`; 6 runs (178 stocks 2019–2026, 40 large caps 2005–2018, all 218 2019–2026; with and without the filter) | Identical trades in all 6. Equity difference 0. |
| V3 | Data cut at the decision day vs full data, 10 random days | Same decisions: no look-ahead |
| V4 | The 1,100-day live window vs full history, last 200 sessions | Identical |
| V5 | State saved to JSON and reloaded after every session, 2022–2023 | Identical: 617 trades |
| V6 | Whole-share accounting, cash rebuilt from the fill log, 2019–2026 | Within ₹0.00000001. Cash never negative. |
| V7 | Daily runner in 3 catch-up runs on cut data vs one replay, both tracks, fractional and whole shares | Identical fills |
| V8 | Live Upstox fetch vs the stored research data, December 2023 – 4 December 2026 | Identical prices and decisions |

Outputs: `results/checks_output.txt`.

## 3. Backtest (post-hoc, descriptive)
All 218 current F&O stocks, the frozen rules, whole shares from ₹10 lakh, 0.30 % cost. Excess means excess over 6 %
cash. Full tables: `results/backtest_output.txt` and the CSV files.

| | 2005–2018, filter | 2005–2018, no filter | 2019–2026, filter | 2019–2026, no filter |
|---|---|---|---|---|
| Return a year | 7.3 % | 7.9 % | 13.0 % | 10.5 % |
| Over cash | +1.2 % | +1.8 % | +6.6 % | +4.2 % |
| Excess Sharpe | 0.29 | 0.39 | 1.07 | 0.58 |
| Maximum drawdown | −8.8 % | −8.8 % | −3.9 % | −15.4 % |
| Worst month | −3.8 % | −3.5 % | −2.1 % | −12.2 % |
| Average / highest invested | 6 % / 98 % | 8 % / 98 % | 17 % / 98 % | 21 % / 99 % |
| Trades a year | 103 | 125 | 277 | 343 |
| Net excess per trade | +0.51 % | +0.60 % | +0.97 % | +0.53 % |
| Profit from the best 20 signal days | 96 % | 71 % | 60 % | 80 % |

For comparison, Nifty buy-and-hold over the same periods:

| | 2005–2018 | 2019–2026 |
|---|---|---|
| Excess return over cash | +6.0 % a year | +5.1 % a year |
| Excess Sharpe | 0.38 | 0.38 |
| Maximum drawdown | −60 % | −38 % |

At the 0.10 % futures cost, the filtered version earns +1.8 % a year over cash in 2005–2018 and +8.3 % in 2019–2026.

![Growth relative to cash](results/growth_vs_cash.png)

![Excess return by year](results/excess_by_year.png)

**What the numbers say:**
- **It is a low-exposure overlay, not a market replacement.**
  - On average 6–17 % of the money is invested; the rest sits in cash.
  - Over 2005–2026 it earned less over cash than simply holding Nifty, but with drawdowns of −9 % instead of −60 %.
- **It can be fully invested in a sell-off.** On 8 October 2024 it held 40 positions, 99 % of equity. In 2019–2026:
  - all 40 slots were full on 29 days;
  - 209 signals were skipped for lack of a slot, most of them in October 2023 and October 2024.
- **The edge is lumpy.**
  - Since 2019, 2021 (+21.6 %) and 2024 (+15.2 %) made most of the gain.
  - Before 2019, the excess return hardly beat noise: 1.2 % a year, 96 % of it from 20 days.
- **The filter is regime-dependent.**
  - It cut the 2019–2026 drawdown from −15 % to −4 %, mainly by keeping out of the March 2020 crash. The filter
    switched off on 26 February 2020; March 2020 was +0.5 % with it and −12.2 % without it.
  - Before 2019 it lowered returns: +1.2 % against +1.8 % a year.
- **Capital hardly matters above ₹10 lakh** (2019–2026, with the filter, 0.30 % cost):

  | Capital | Over cash | Signals that could not be afforded | Stocks |
  |---|---|---|---|
  | ₹5 lakh | +6.55 % | 63 | BOSCHLTD, PAGEIND, SHREECEM |
  | ₹10 lakh | +6.64 % | 8 | PAGEIND |
  | ₹25 lakh | +6.70 % | 0 | |

  Positions below about ₹20,000 cost more than 0.30 % in real life, because the DP charge is flat.

![Rolling 12-month excess returns](results/rolling12_distribution.png)

**Rolling 12-month windows** (filter, every trading day 2006–2026):
- Median excess return +1.8 %; 30 % of windows negative.
- Windows ending 2006–2018: median +1.0 %, 36 % negative.
- Windows ending 2019–2026: median +6.1 %, 8 % negative.
- The 5th percentile, −3.24 %, is now kill switch K2 in `config.json`.

**The worst stretch** was 9–22 January 2008: −8.8 %. Nifty was still above its 200-day average then, so the filter
could not act.

**K1 calibration.** The pre-registered K1 kill switch is −10 %, only slightly beyond that historical worst. It stays as
registered; see the note in `DESIGN.md` section 11.

## 4. What to expect from the paper test
**Facts:**
- The same rules earned about 1 % a year over cash in 2005–2018 and 6–8 % in 2019–2026.
- The rules were picked with knowledge of 2019–2026.
- The stock list carries survivorship bias, worth about 2.5 points a year in the earlier estimate for the 178-stock
  list.

**Hypothesis (my planning range):**
- 0–4 % a year over cash at 0.30 % cost, with long flat spells and a few strong sell-off-and-rebound episodes.
- In 24 months, expect 4–6 such episodes. That is why the protocol needs 24–36 months before a verdict.

**Recommendation:**
- Run the paper test exactly as designed.
- Do not change rules mid-test, and do not trade it with real money before the verdict.
- Your original goal was to improve your existing strategy. The rule that transfers directly is the danger-map rule:
  avoid new longs when RSI5 < 20 and the stock or Nifty is below its 200-day average.

## 5. First paper run
**Paper ledger:**
- It starts flat, with ₹10 lakh per track, at the 9 December 2026 close (`config.json`, `paper.start`).
- Upstox published the 9 December candle overnight: it was missing at 01:24 IST and present at 08:21 IST on
  10 December. Until then the runner wrote nothing; it does not use provisional data.
- The first session was processed at 08:23 IST on 10 December, before the 09:00 deadline:
  - all 218 stocks had a candle; no revisions and no moves beyond ±15 %;
  - Nifty closed at 25,963, above its 200-day average of 24,004, so the filter is on;
  - no signals on either track, so no orders for the 10 December open.
- Order sheet: `paper/orders/after_2026-12-09.md`.

**Pipeline test with live data to 8 December** (not part of the paper record):
- Written to a scratch folder.
- All 218 stocks had a candle. Nifty was at 25,935, above its 200-day average of 24,002, so the filter was on.
- No signals for either track.
- Five stocks had RSI5 below 20, but all were below their own 200-day average: ADANIPOWER 13.4, ADANIENT 17.0,
  INOXWIND 18.8, SUZLON 18.9 and UJJIVANSFB 19.3.

## 6. Operational findings about the data
- **The official close is what counts.** Upstox's historical daily candle carries the official exchange close.
  - In RELIANCE's 1-minute data it equals a closing-session print at 15:38 IST on 7 and 9 December (1339.0 and
    1324.9), not the last regular trade (1333.3 and 1320.4).
  - On 8 December the official close (1327.1) appears nowhere in the closing minutes, which end at the last trade,
    1322.1.
- **The intraday endpoint is not used.** Its same-day close can equal the official close: on 9 December it showed
  1324.9 for RELIANCE, because the closing print had arrived. On a day like 8 December, with no closing print, a
  same-evening close from the intraday data would most likely have been 1322.1 instead of 1327.1.
  - *Correction:* an earlier version of this report said 1324.9 was the last trade and not the official close. That
    was wrong.
- **Timing is not yet known.** The 9 December candle was missing at 16:49, 17:12, 18:36 and 23:23 IST that day and
  at 01:24 IST on 10 December, and present at 08:21 IST. The 8 December candle was there by the afternoon of
  9 December. If it regularly arrives after 09:00 the next day, a real trader could not act at that open. The paper ledger would be unaffected, because its decisions are mechanical, but live use would need another
  close source. Each run that processes a session is logged in `runs.csv` with its time and a late flag, so the
  paper record will show whether the data was ready before 09:00. A run that finds no new candle writes nothing.
- **Stored history matches live data.** The live data equal the stored research data exactly over three years (V8).

## 7. Assumptions and limits
- **Assumptions** (`DESIGN.md` section 13):
  - fills at the official open;
  - 0.30 % delivery cost;
  - cash at 6 %;
  - no dividends or taxes;
  - ₹10 lakh notional.
- **Taxes.** All gains would be short-term, taxed at 20 % plus surcharge and cess, or as business income. That matters
  for a live decision, not for the paper verdict.
- **Corporate actions.** Demergers must be recorded by hand before the ex-date (weekly check in `README.md`).
- **The backtest is not evidence of an edge.** It reuses data that shaped the rules and today's F&O list.

## 8. Reproduce
Run from the repository root.

The checks: V1–V7 use stored data only; `--live` adds V8, which needs the token.

```bash
python research/oversold40/checks.py --live > research/oversold40/results/checks_output.txt
```

The backtests:

```bash
python research/oversold40/backtest.py > research/oversold40/results/backtest_output.txt
```

The daily paper cycle:

```bash
python research/oversold40/run_daily.py
```

**Where the data comes from:**
- `checks.py` and `backtest.py` read the daily panel in `research/ema_pullback/panel`, which is gitignored. Rebuild it
  with the earlier fetch scripts (`research/ema_pullback/fetch_all.py` and `research/oversold_system/fetch_fno.py`).
- `run_daily.py` needs only the token.
