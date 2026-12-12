# Oversold-40F over the last 2 years on a fresh Upstox pull: test plan

*Written 12 December 2026, after the data pull and its checks and before any trade was simulated. Nothing below
changes after results are seen; any deviation is logged in the report.*

## 1. What this is, and what it is not
- **What it is:**
  - a replay of the **frozen** Oversold-40F rules on daily data pulled fresh from Upstox today;
  - rules: `research/oversold40/config.json`, hash a4ca01704b1f, the hash the paper ledger records;
  - code: commit f6299dd;
  - window: the last two years, **12 December 2024 to 11 December 2026** (496 sessions), starting from ₹10,00,000.
- **What it is not:** an out-of-sample test.
  - Every date up to 4 December 2026 was inside the post-hoc 2019–2026 backtest. That backtest was used to choose the
    40-slot construction and the market filter. Only the five sessions from 5 to 11 December 2026 are new.
  - The forward paper test that started on 9 December 2026 remains the real test. Nothing here changes it.
- **Production files are not touched.** The new code in `research/oversold40_2y/` imports `core.py`, `data.py` and
  `replay.py` from `research/oversold40/` and does not edit them or the paper ledger.

## 2. Data (checked before this plan; `check_2y.py` → `results/data_check.txt`)
- **Source:** Upstox v3 historical daily candles, 219 read-only requests at 13:33 IST on 12 December 2026, using the
  production fetch code.
- **Coverage:**
  - 218 stocks and Nifty 50 from 1 January 2022, giving at least 700 sessions of warm-up before the window for every
    stock listed by then;
  - Nifty: 1,226 sessions to 11 December 2026;
  - the production validation passes on 11 December 2026: 218 of 218 stocks have a candle.
- **Integrity:** no duplicate dates, no zero or negative prices, no bar with its high below its low, no missing values.
- **Against the stored research data:** 259,882 overlapping rows from 1 January 2022 to 4 December 2026. 0 series
  differ in any price or volume.
- **Late listings:** 8 stocks were listed too late to have 200 sessions at the start: VMM, WAAREEENER, SWIGGY,
  PREMIERENE, SAGILITY, HYUNDAI, ENRIN and ATHERENERG. As the rules require, they cannot signal until 200 sessions
  exist.
- **Corporate actions:**
  - recorded breaks inside the window: SIEMENS (7 Apr 2025), TMPV (14 Oct 2025) and VEDL (30 Apr 2026), handled as
    the frozen rules say;
  - the 40 other moves of 15 % or more are listed in `results/data_check_jumps.csv`.
- **Market filter:** Nifty was above its 200-day average on 49.4 % of window sessions.

## 3. Runs
- **Primary (main track, Oversold-40F):**
  - market filter on, whole shares, ₹10,00,000;
  - 0.30 % round-trip cost, half at each fill; idle cash earns 6 % a year;
  - starts flat: first decision at the 12 December 2024 close, first fills at the next open;
  - positions still open at the 11 December 2026 close are sold at that close, as in every earlier backtest.
- **Comparisons (descriptive):**
  - the shadow track (Oversold-40, no market filter) with the same settings;
  - Nifty 50 buy-and-hold (price index, no dividends) from the 12 December 2024 close to the 11 December 2026 close;
  - cash at 6 %.
- **Sensitivities (descriptive):**
  - the primary run with idle cash earning nothing, to separate trading profit from interest;
  - 0.10 % cost in research mode (fractional units), as in the earlier reports.

## 4. Metrics
- **Capital:**
  - final value and net profit, split into trading profit and interest;
  - total return, CAGR, and return over cash.
- **Risk:**
  - maximum drawdown in rupees and per cent, with dates, and the longest time below a previous peak;
  - annualised volatility; Sharpe of daily returns over 6 % cash; Sortino; Calmar;
  - best and worst month, share of positive months;
  - average and highest exposure, most positions held.
- **Trades:**
  - number and trades a year;
  - win rate after costs; average win and loss in rupees and per cent; payoff ratio; profit factor; expectancy;
  - median, best and worst trade; average holding;
  - exits by reason; longest losing streak;
  - costs paid; signals skipped for lack of a slot and signals that could not be afforded.
- **Statistics:**
  - mean net excess return per trade with a month-clustered bootstrap 95 % interval (10,000 resamples);
  - the share of trading profit from the 5 best signal days.
- **The design's own yardsticks, read descriptively on already-seen data (DESIGN.md section 11):**
  - F1: mean net excess return per trade above zero with an interval excluding zero;
  - F3: return over cash above zero and maximum drawdown better than −10 %;
  - kill switches K1 (−10 % drawdown) and K2 (rolling 12-month excess below −3.24 %), as they would have read.
