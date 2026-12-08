# EMA 20/50/100 Pullback ("buy the touch in a stacked uptrend") — Validation Report

*Research date: 2026-12-08 · Data: Upstox Plus (read-only Analytics token) · Spec frozen before testing: [PREREGISTRATION.md](PREREGISTRATION.md)*

> **Follow-up:** 15-minute, intraday-only re-test (2022–2026) → [REPORT_15M_INTRADAY.md](REPORT_15M_INTRADAY.md). Result: fails all criteria, loses in every variant and year.

## Verdict

**Not validated. Do not trade it as drawn.** The pre-registered primary version (buy a touch of any of the three EMAs
while EMA20 > EMA50 > EMA100, exit on a 2×ATR stop or when EMA20 crosses below EMA50) fails the pass criteria in all
four universe × timeframe combinations.

1. **On 1-hour bars there is no edge after costs.**
   - NIFTY: +1.5 %/yr against +10.4 % for buy-and-hold over Mar-2022 to Dec-2026, with a similar drawdown.
   - Lost money in 2024, 2025 and 2026.
   - Per-trade expectancy confidence intervals include zero, for indices and for 40 large caps.
2. **On daily bars it makes money, but not because of the pullback.** Random entries taken in the same stacked uptrend,
   with the same exits and costs, do as well:
   - Nifty+BankNifty: the rule beats only 8 % of 1,000 random runs.
   - 40 stocks: 84 % (not significant).
   - The mirrored short rule loses 2.5–2.7 % per trade, so the long-side profit is Indian equity drift captured
     during uptrends, not a pattern edge.
3. **The pullback condition destroys value relative to the trend filter it is built on.** On NIFTY daily since 1996,
   simply being long while the EMAs are stacked returned 10.3 %/yr (Sharpe 0.75, max DD −24 %).
   Adding the pullback rule cut that to 5.1 %/yr (Sharpe 0.45, max DD −34 %).
4. **The deepest "buy" in the screenshot, at the 100 EMA, is the most dangerous entry.**
   - It is significantly worse than random entry in every daily test.
   - It held in both halves of the sample and in 30 of 40 stocks.
   - A touch of the 100 EMA is more often the start of a trend failure than a buying opportunity.

The one encouraging signal is that shallow (20-EMA) pullbacks on daily stocks beat random by about 0.3–0.5 % per trade.
It is exploratory only: significant in 2019–2026, not in 2011–2018, and it was one of 32 cells tested. Even there the Sharpe
(0.88–0.97) stays below buy-and-hold of the same stocks (1.10).

![NIFTY equity curves](results/equity_nifty.png)

---

## 1. The strategy, decomposed

| # | Rule in the screenshot | What it really is | A-priori assessment |
|---|---|---|---|
| 1 | EMA20 > EMA50 > EMA100 | Trend / regime filter | Trend persistence (time-series momentum) is documented, mostly at multi-week to multi-month horizons. On 1H bars the filter flips far more often. |
| 2 | Buy when price pulls back to the 20 / 50 / 100 EMA | Entry-timing rule ("buy the dip inside the trend") | This is the claimed edge. Testable by comparing with random entries in the same regime. |
| 3 | "1H and higher" | Timeframe | Tested on 1H and 1D. |
| – | Exit, stop, size, instrument | **Missing** | Exits decide expectancy. Only completions of the rule can be tested, so two standard exit families were fixed in advance. |

The screenshot is a stylised, hindsight-selected uptrend and cannot show the trades that failed. In real time, a pullback
to the EMA can't be told apart from the first leg of a reversal. There is also a mechanical cost: a pullback drags EMA20
toward EMA50, so pullback entries start closer to the trend-failure exit than an average in-trend entry.

## 2. Method (summary — full spec in PREREGISTRATION.md)

- **No look-ahead.** Signals use only data up to the close of the signal bar; fills are at the next bar's open.
  A truncation test confirmed it: rerunning on data cut at bar k gives identical closed trades.
- **Stops are gap-aware and conservative.** They fill at min(open, stop), and a stop is assumed to hit before a target inside one bar.
- **Universe:**
  - NIFTY 50 and NIFTY BANK (spot as a futures proxy).
  - 40 long-standing large caps, chosen up-front.
  - 1H from 2022-01 (earliest Upstox intraday history); 1D from 1995 (Nifty), 2000 (Bank Nifty), 2010 (stocks).
- **Costs, round trip:**
  - Indices: 0.05 % base, 0.10 % stress.
  - Stocks: 0.10 % base, 0.25 % stress.
- **Grid:**
  - Entry: 4 variants (ANY, T20, T50, T100).
  - Exit: X1 (2×ATR stop + EMA20<EMA50 trend exit) and X2 (2×ATR stop, 4×ATR target, time stop).
  - Run on 2 timeframes × 2 universes = **32 cells, all reported** (Appendix).
- **Baselines:**
  - Buy-and-hold.
  - Trend-filter-only.
  - **Random-in-trend null:** 1,000 runs per cell, random entries only while the EMAs are stacked, trade count matched, same exits and costs.
  - Mirrored short.

## 3. Results

### 3.1 NIFTY 50 alone

| Timeframe / period | Strategy | CAGR | Vol | Sharpe | Max DD | Time in market | Trades |
|---|---|---:|---:|---:|---:|---:|---:|
| 1D, 1996-04 → 2026-12 | Buy & hold | 11.3 % | 22.3 % | 0.59 | −59.9 % | 100 % | – |
| | Trend filter only (long while stacked) | 10.3 % | 14.5 % | **0.75** | **−24.3 %** | 57 % | 47 |
| | **EMA pullback (ANY × X1)** | 5.1 % | 12.9 % | 0.45 | −33.5 % | 46 % | 69 |
| 1H, 2022-03 → 2026-12 | Buy & hold | 10.4 % | 13.2 % | **0.81** | −15.7 % | 100 % | – |
| | Trend filter only | 5.2 % | 8.2 % | 0.66 | −13.8 % | 48 % | 60 |
| | **EMA pullback (ANY × X1)** | 1.5 % | 6.4 % | 0.26 | −15.0 % | 36 % | 72 |

Price index, so dividends are excluded. No interest is credited on idle cash: at ~6.5 %/yr that would add about
0.7 %/yr more to the pullback rule than to the trend filter, because the pullback rule is flat more often. That is far
short of the 5.2 %/yr gap between them.

### 3.2 Pre-registered pass criteria, primary spec (ANY × X1)

| Universe · TF | C1: expectancy CI > 0 | C2: beats random ≥ 95th pct | C3: Sharpe ≥ B&H (or ≈ with much lower DD) | Positive at stress cost | Verdict |
|---|---|---|---|---|---|
| Indices · 1H | ✗ (−0.24 % to +0.52 %) | ✗ (5th pct) | ✗ (0.26 vs 0.89) | barely (+0.06 %) | **Fail** |
| Stocks · 1H | ✗ (−0.12 % to +0.50 %) | ✗ (84th pct) | ✗ (0.53 vs 1.08) | barely (+0.02 %) | **Fail** |
| Indices · 1D | ✓ (+0.71 % to +4.38 %) | ✗ (8th pct) | ✗ (0.43 vs 0.68) | ✓ | **Fail** |
| Stocks · 1D | ✓ (+1.61 % to +4.76 %) | ✗ (84th pct) | ✗ (0.86 vs 1.10) | ✓ | **Fail** |

Across all 32 cells:
- 11 have a positive expectancy CI, all on daily bars, where equity drift alone makes a long-only rule look good.
- 4 beat the random null at the 95th percentile, against ~1.6 expected by chance.
- 4 are significantly **worse** than random (at or below the 5th percentile), all of them T50/T100 entries. The primary ANY×X1 on 1H indices sits just above that cutoff, at the 5.3th percentile.
- The 4 that beat the null are all stock cells, 3 of them shallow T20 entries (see §3.4).

### 3.3 Is the pullback timing worth anything? (random-entry test)

![Random-entry null](results/null_test.png)

The pullback entry does not reliably beat random entries taken in the same trend regime. The profit on daily bars
comes from being long in uptrends, and the mirror test supports this:

| Mirrored short (sell rallies to the EMAs in stacked downtrends) | Indices 1H | Stocks 1H | Indices 1D | Stocks 1D |
|---|---:|---:|---:|---:|
| Net expectancy per trade | −0.28 % | −0.36 % | −2.46 % | −2.68 % |

### 3.4 Pullback depth: the 100-EMA buy is the worst entry

Daily stocks, trend exit (X1); percentile vs. random entries in the same uptrend:

| Entry | Pooled net / trade | Random median | Pctile 2011–18 | Pctile 2019–26 | Stocks above own null median |
|---|---:|---:|---:|---:|---:|
| Touch EMA20 (shallow) | 3.39 % | 2.86 % | 93 % | 100 % | 27 / 40 (sign-test p = 0.02) |
| Touch EMA100 (deep) | 1.27 % | 2.86 % | **0 %** | **1 %** | **10 / 40** |

Monotone in depth, and consistent with momentum: the further price falls into the trend structure, the more likely the trend is ending.
The same pattern holds on indices (T100: 0th percentile on 1D, 7th on 1H).

Caution on the T20 result:
- **Partly exploratory.** It was not the primary spec.
- **Not significant per stock in 2011–18** (23/40 above median, p = 0.22).
- **The pooled percentile is optimistic.** Pullback entries cluster on market-wide dip days, while the null spreads random entries independently across stocks.

### 3.5 What the trades look like (primary spec)

| | Indices 1H | Stocks 1H | Indices 1D | Stocks 1D |
|---|---:|---:|---:|---:|
| Win rate | 29 % | 26 % | 36 % | 31 % |
| Avg win / avg loss | +2.3 % / −0.8 % | +4.7 % / −1.4 % | +12.1 % / −3.0 % | +19.5 % / −4.3 % |
| Stopped out | 55 % | 54 % | 50 % | 46 % |
| Share of total P&L from the best 10 % of trades | 429 % | 556 % | 105 % | 156 % |
| Worst single trade | −3.5 % | −6.8 % | −7.7 % | −13.9 % |

This is a classic low-win-rate, right-skewed trend profile. Profit depends entirely on a few large winners, and the
remaining 90 % of trades lose money in aggregate. How the worst losses happen depends on the timeframe:
- **1H: overnight gaps through the stop.** This covers 10 of the 10 worst stock trades (e.g. KOTAKBANK, 25-Apr-2024)
  and 5 of the 10 worst index trades (e.g. BANKNIFTY, 7-Apr-2025). A stop order cannot remove that tail.
- **Daily: mostly ordinary 2×ATR stops** (only 0–2 of the 10 worst were gaps). At daily volatility that already means losses of 5–14 %.

### 3.6 Year by year (NIFTY+BANKNIFTY, 1H, primary spec)

| Year | Strategy | Trend filter only | Buy & hold |
|---|---:|---:|---:|
| 2022* | +10.2 % | +13.4 % | +18.3 % |
| 2023 | +8.6 % | +13.6 % | +16.0 % |
| 2024 | −2.0 % | −4.6 % | +7.3 % |
| 2025 | −5.1 % | +2.5 % | +13.8 % |
| 2026 | −3.5 % | +2.5 % | +2.9 % |

\*from March 2022 (EMA warm-up). The daily version was positive in 19 of 31 years but beat buy-and-hold in only 9.

## 4. Facts, evidence, hypotheses, recommendations

| Type | Statement |
|---|---|
| **Fact** | Upstox intraday history starts Jan-2022. Daily: Nifty from 1995, stocks from 2000–2010. Candles are split/bonus-adjusted. |
| **Evidence** | The primary spec fails all pre-registered criteria in every tested universe and timeframe. |
| **Evidence** | The pullback condition underperforms the plain EMA-stack trend filter on CAGR and Sharpe everywhere tested. |
| **Evidence** | 100-EMA "buys" are significantly worse than random entries in the same trend (robust across halves and stocks). |
| **Evidence** | Daily EMA stacking as a regime filter on NIFTY cut max drawdown from −60 % to −24 % at similar CAGR (1996–2026). On the Nifty+BankNifty pair, most of the Sharpe gain came pre-2011 (0.92 vs 0.72). In 2011–2026 Sharpe was about equal to buy-and-hold (0.61 vs 0.63), but max drawdown stayed lower (−18 % vs −43 %). |
| **Hypothesis** | Shallow 20-EMA pullbacks on daily large caps carry a small timing edge (+0.3–0.5 %/trade vs random). Not confirmed out-of-sample. |
| **Recommendation** | See §6. |

## 5. Assumptions and limitations

- **Survivorship bias:** the 40 stocks are names that are large today. This inflates absolute returns of every long-only
  rule, including buy-and-hold. The *relative* conclusions (vs random entry and the trend filter) are less affected, because all use the same names.
- **Index spot as futures proxy:** basis, roll and carry are not modelled. Idle-cash interest is not credited. Neither changes the ranking (§3.1).
- **No historical bid/ask:** slippage is assumed. Results were rerun at stress costs (Appendix); the conclusions don't change.
- **Exits are my completion of the screenshot:** a different exit family could change absolute numbers. It cannot rescue
  the timing test, because the random null uses the same exits.
- **1H sample is short:** ~4.75 years and one market regime for 1H; for indices that is only 147 primary trades.
- **IDX daily portfolio before 2001:** the Bank Nifty sleeve is flat because no data exists, the same for strategy and baselines. The NIFTY-alone table (§3.1) avoids this.

## 6. Recommendations

1. **Do not trade this rule on 1H bars, and never take the 100-EMA "third buy".**
2. **What is worth keeping is the regime filter, not the entry.** "EMAs stacked on the daily chart" is a simple,
   explainable, long-history *condition* variable. It belongs in the "identify poor trading conditions" layer you
   described, as one candidate feature. It should be judged only on whether it improves *your existing strategy's* trade
   distribution, with these tests:
   - **Conditional P&L:** your strategy's per-trade P&L when the daily stack is on vs off.
   - **Tail risk:** CVaR and worst-trade comparison between the two groups.
   - **Significance:** a bootstrap of the difference, clustered by month.
   - That needs your trade log.
3. **If you want to pursue the shallow-pullback idea**, pre-register it and test it on names that were *not* used here
   (e.g. Nifty Next 50 / midcaps) and on 2027 data as it arrives. Accept it only if it beats random-in-trend there too.
   Until then it is a hypothesis.
4. **No ML is warranted for this rule.** There is no robust signal to amplify, and per-trade samples (69–147 index trades) are far too small.

## 7. Reproduce

```bash
export UPSTOX_ACCESS_TOKEN=...            # read-only Analytics token; never commit
cd research/ema_pullback
python fetch_all.py                         # ~1,050 GET requests, ~5 min, writes ./panel (gitignored)
python study.py                             # full grid + baselines + 1,000-run nulls, ~6 min
python analyze.py && python robustness.py   # tables, charts, split-half & sign tests
```
Raw outputs: `results/grid.csv`, `results/analysis_output.txt`, `results/robustness_output.txt`.

## Deviations from the pre-registration (logged)

1. **Data hygiene decided after the data check but before any backtest:**
   - Daily stock series start in 2010, and only once the adjusted price stays ≥ ₹10. Older back-adjusted BAJFINANCE prices showed fake ±50–100 % moves from rounding.
   - Sessions with fewer than 4 hourly bars (Muhurat/special sessions) were dropped.
2. **Added after seeing results (exploratory, labelled as such):** NIFTY-alone metrics, split-half and per-stock sign
   tests, exit-composition and depth analysis.
3. **Re-entry timing:** after an intrabar exit, a signal at that bar's close may re-enter at the next open (fixed during
   engine testing, before results).

## Appendix — all 32 grid cells (base cost unless noted)

| TF | Universe | Entry | Exit | Trades | Win % | Net exp./trade | 95% CI (month-clustered) | Pctile vs random | Exp. @ stress cost | Sharpe | Max DD | Exposure |
|---|---|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| 1H | Nifty+BankNifty | ANY | X1 | 147 | 29% | 0.11% | -0.24% to 0.52% | 5% | 0.06% | 0.26 | -13% | 36% |
| 1H | Nifty+BankNifty | ANY | X2 | 302 | 36% | -0.03% | -0.16% to 0.10% | 14% | -0.08% | -0.18 | -15% | 26% |
| 1H | Nifty+BankNifty | T20 | X1 | 125 | 31% | 0.16% | -0.23% to 0.63% | 26% | 0.11% | 0.33 | -11% | 34% |
| 1H | Nifty+BankNifty | T20 | X2 | 240 | 38% | 0.00% | -0.15% to 0.15% | 47% | -0.05% | 0.02 | -10% | 21% |
| 1H | Nifty+BankNifty | T50 | X1 | 107 | 26% | -0.14% | -0.38% to 0.10% | 0% | -0.19% | -0.30 | -14% | 23% |
| 1H | Nifty+BankNifty | T50 | X2 | 157 | 36% | -0.04% | -0.22% to 0.15% | 32% | -0.09% | -0.17 | -9% | 13% |
| 1H | Nifty+BankNifty | T100 | X1 | 68 | 24% | -0.09% | -0.42% to 0.33% | 7% | -0.14% | -0.19 | -9% | 11% |
| 1H | Nifty+BankNifty | T100 | X2 | 80 | 32% | -0.09% | -0.34% to 0.16% | 26% | -0.14% | -0.30 | -8% | 6% |
| 1H | 40 large caps | ANY | X1 | 2987 | 26% | 0.17% | -0.12% to 0.50% | 84% | 0.02% | 0.53 | -11% | 38% |
| 1H | 40 large caps | ANY | X2 | 6229 | 39% | -0.01% | -0.14% to 0.10% | 64% | -0.16% | -0.10 | -15% | 30% |
| 1H | 40 large caps | T20 | X1 | 2675 | 26% | 0.19% | -0.12% to 0.54% | 97% | 0.04% | 0.55 | -11% | 36% |
| 1H | 40 large caps | T20 | X2 | 5188 | 39% | -0.00% | -0.13% to 0.11% | 91% | -0.15% | -0.01 | -13% | 26% |
| 1H | 40 large caps | T50 | X1 | 2294 | 26% | 0.13% | -0.19% to 0.49% | 58% | -0.02% | 0.38 | -12% | 28% |
| 1H | 40 large caps | T50 | X2 | 3517 | 38% | -0.01% | -0.15% to 0.12% | 81% | -0.16% | -0.08 | -10% | 17% |
| 1H | 40 large caps | T100 | X1 | 1793 | 26% | 0.13% | -0.14% to 0.43% | 72% | -0.02% | 0.44 | -7% | 18% |
| 1H | 40 large caps | T100 | X2 | 2176 | 39% | -0.00% | -0.15% to 0.14% | 85% | -0.15% | -0.02 | -6% | 10% |
| 1D | Nifty+BankNifty | ANY | X1 | 120 | 36% | 2.41% | 0.71% to 4.38% | 8% | 2.36% | 0.43 | -36% | 44% |
| 1D | Nifty+BankNifty | ANY | X2 | 362 | 47% | 0.58% | 0.04% to 1.13% | 75% | 0.53% | 0.39 | -34% | 30% |
| 1D | Nifty+BankNifty | T20 | X1 | 111 | 39% | 2.40% | 0.65% to 4.35% | 16% | 2.35% | 0.41 | -35% | 42% |
| 1D | Nifty+BankNifty | T20 | X2 | 290 | 47% | 0.55% | -0.04% to 1.14% | 66% | 0.50% | 0.34 | -35% | 25% |
| 1D | Nifty+BankNifty | T50 | X1 | 92 | 35% | 1.67% | 0.07% to 3.52% | 13% | 1.62% | 0.29 | -23% | 30% |
| 1D | Nifty+BankNifty | T50 | X2 | 181 | 46% | 0.63% | -0.18% to 1.47% | 72% | 0.58% | 0.30 | -24% | 16% |
| 1D | Nifty+BankNifty | T100 | X1 | 78 | 31% | -0.36% | -1.47% to 0.97% | 0% | -0.41% | -0.06 | -39% | 16% |
| 1D | Nifty+BankNifty | T100 | X2 | 96 | 41% | -0.27% | -1.18% to 0.70% | 4% | -0.32% | -0.10 | -28% | 8% |
| 1D | 40 large caps | ANY | X1 | 1487 | 31% | 3.08% | 1.61% to 4.76% | 84% | 2.93% | 0.86 | -12% | 45% |
| 1D | 40 large caps | ANY | X2 | 3957 | 47% | 0.65% | 0.22% to 1.08% | 100% | 0.50% | 0.78 | -10% | 35% |
| 1D | 40 large caps | T20 | X1 | 1343 | 31% | 3.39% | 1.84% to 5.21% | 100% | 3.24% | 0.88 | -11% | 43% |
| 1D | 40 large caps | T20 | X2 | 3304 | 47% | 0.81% | 0.39% to 1.26% | 100% | 0.66% | 0.97 | -9% | 29% |
| 1D | 40 large caps | T50 | X1 | 1161 | 30% | 2.68% | 1.38% to 4.06% | 15% | 2.53% | 0.77 | -10% | 34% |
| 1D | 40 large caps | T50 | X2 | 2159 | 46% | 0.50% | 0.05% to 1.00% | 79% | 0.35% | 0.55 | -6% | 19% |
| 1D | 40 large caps | T100 | X1 | 970 | 29% | 1.27% | 0.29% to 2.36% | 0% | 1.12% | 0.52 | -7% | 21% |
| 1D | 40 large caps | T100 | X2 | 1295 | 45% | 0.34% | -0.19% to 0.90% | 39% | 0.19% | 0.32 | -6% | 12% |
