# Oversold reversal system: can the Triple RSI tips make something profitable?

Pre-registration: [`PREREGISTRATION.md`](PREREGISTRATION.md), committed (6d304f9) before any result on the new stocks.
Everything in sections 2–5 follows it exactly. Section 6 is **post-hoc**: it was run after I had seen the results, and
it is labelled that way wherever it is used.

## 1. Answer
**Pre-registered verdict: a real but weak effect, not a stand-alone system.**

The selected version was tested on 178 F&O stocks never used before, 2019–2026. It passed three of the four criteria
and failed the portfolio test:

| # | Criterion | Result | |
|---|---|---|---|
| C1 | Net excess return per trade > 0, CI excluding 0 | +1.05 % (95 % CI +0.49 % to +1.56 %), 2,176 trades | Pass |
| C2 | Beats random timing (95th percentile) | +1.30 % gross vs +0.66 % for random timing; above all 1,000 runs | Pass |
| C3 | Still positive at double the cost (0.20 %) | +0.95 % | Pass |
| C4 | 10-slot portfolio excess Sharpe ≥ 0.5 | 0.45; maximum drawdown −37 %; −34 % from January to March 2020 | **Fail** |

**What the post-hoc checks add (section 6):**
- **The portfolio has no skill beyond being invested.** Its returns are fully explained by its exposure to the same
  stocks: alpha −1.2 % a year, t = −0.3. The trades it actually took averaged +0.68 % gross, the same as random timing.
- **Where the edge lives.** It sits almost entirely in market-wide sell-offs: days when more than 10 stocks were
  oversold at once returned +3.4 % per trade, against +0.4 % for isolated signals. A 10-slot portfolio is usually full
  by then, so it skipped the best trades.
- **Taking every signal at small size works better on paper.** With 40 positions of 2.5 %, the same signals gave an
  excess Sharpe of 0.99 (1.37 with a market filter) and drawdowns of −11 % (−3.5 %).
  - It was found after looking at this data, in a stock list with survivorship bias.
  - In 2005–2018 it earned only about 1 % a year over cash.
  - It is a candidate for a forward paper test, not a result.

## 2. What was tested
The full design is in the pre-registration.

**The tips from the Triple RSI report, as tested:**
- RSI5 < 20 instead of < 30.
- A market filter: stay out while Nifty is below its 200-day average.
- A cap on positions: 10 slots, at most 3 new entries a day.
- A 10-day time stop.
- Stock futures as the trading route: 0.10 % round-trip cost, 0.20 % in the stress case.

**The rules:**
- **Signal:** RSI5 < 20 and the stock above its 200-day average.
- **Liquidity:** at least ₹20 crore median daily traded value.
- **Fills:** at the next open, for entries and exits.
- **Exit:** at the next open after RSI5 closes above 50.
- **Cash:** idle cash earns 6 %, and returns are measured in excess of it.
- **Versions:** 8, from E1/E2 × M0/M1 × X1/X2. E2 adds the Triple RSI conditions; M1 is the market filter; X2 is the
  time stop.

**Universes:**
- **Selection:** one version chosen on the 40 large caps of the earlier studies, 2005–2018.
- **Verdict:** the 178 F&O stocks not among the 40, 2019-01-01 to 2026-12-04.

**Data hygiene (fixed before testing):**
- Pre-listing fragments dropped.
- 13 unadjusted demergers or price artefacts handled by splitting the series.
- A look-ahead-free quality filter.

All implementation checks passed before results were read:
- **K1:** portfolio trades equal the per-stock trades, 100 %.
- **K2:** the accounting identity holds to within 1e-15.
- **K3:** a truncation test shows no look-ahead.

K1 also found a one-day mismatch in the time stop at data holes. Before any result was read, it was fixed so that the
time stop counts the stock's own sessions.

## 3. Choosing the version (40 large caps, 2005–2018)

| Version | Portfolio excess Sharpe | Excess return a year | Max drawdown | Net excess per trade |
|---|---|---|---|---|
| E1 M0 X1 | 0.619 | +4.9 % | −14.3 % | +1.05 % |
| **E1 M0 X2 (selected)** | **0.624** | +4.6 % | −14.3 % | +0.89 % |
| E1 M1 X1 | 0.51 | +3.6 % | −14.3 % | +0.98 % |
| E1 M1 X2 | 0.54 | +3.6 % | −14.3 % | +0.87 % |
| E2 M0 X1 | 0.58 | +4.0 % | −12.5 % | +1.04 % |
| E2 M0 X2 | 0.56 | +3.6 % | −12.5 % | +0.91 % |
| E2 M1 X1 | 0.52 | +3.3 % | −12.5 % | +1.05 % |
| E2 M1 X2 | 0.50 | +3.0 % | −12.5 % | +0.91 % |

- The selected version won narrowly: 0.624 against 0.619 for the same rule without the time stop.
- **The market filter lowered the Sharpe in every pairing.** In 2005–2018 it removed good trades and avoided no loss:
  - The worst drawdown (9–22 January 2008) came while Nifty was still above its average, so the filter could not act.
  - For the rest of 2008, the stocks' own 200-day filter had already kept the rule out; it was flat that year.

## 4. Primary validation (178 new stocks, 2019–2026)
![Random timing](results/null_validation.png)

| | Selected version, 10 slots | Nifty buy-and-hold |
|---|---|---|
| Return a year | +12.3 % | +11.4 % |
| Excess return over 6 % cash a year | +5.9 % | +5.1 % |
| Excess Sharpe | 0.45 | 0.38 |
| Maximum drawdown | −36.7 % | −38.4 % |
| Worst month | −30.5 % | −23.2 % |
| 14 Jan → 23 Mar 2020 | −34.1 % | −38.4 % |
| Average invested | 43 % (4.4 positions) | 100 % |

**Per-stock trades (every signal taken):**
- 2,176 trades, 275 a year, of which 69 % made money.
- Median holding period: 6 sessions.
- Worst trade −55.5 % (AU Small Finance Bank, March 2020); 5th percentile −8.9 %.

**The portfolio:**
- It took 1,328 trades and skipped 1,793 signals because its slots were full or the daily limit was reached.
- Its monthly correlation with Nifty is 0.61.
- In Nifty's worst 10 % of months (average −8.2 %), it averaged −4.6 % and was positive a third of the time.

**Robustness and stress (pre-registered):**
- **S7, without the series splits:** the verdict is unchanged (Sharpe 0.45, +1.06 % per trade).
- **S8, survivorship break-even:** the excess return equals 0.6 positions a year (at 10 % weight) going to zero. A
  little more than one wipe-out every two years would remove it.

![Growth of 1](results/equity_validation.png)

## 5. Secondary results and the tips (pre-registered, descriptive)
**The bounce is real in mid-caps in both periods, and faded in the large caps.**

| Set | Trades | Net excess per trade (95 % CI) | vs random timing (percentile) | Portfolio Sharpe | Criteria passed |
|---|---|---|---|---|---|
| 40 large caps, 2005–2018 (development) | 805 | +0.89 % (+0.37 % to +1.44 %) | 100th | 0.62 | all 4 |
| 178 new stocks, 2005–2018 | 948 | +0.70 % (+0.04 % to +1.33 %) | 99.9th | 0.24 | C1–C3 |
| 40 large caps, 2019–2026 | 665 | +0.23 % (−0.38 % to +0.80 %) | 72nd | 0.12 | C3 only |
| **178 new stocks, 2019–2026 (primary)** | 2,176 | +1.05 % (+0.49 % to +1.56 %) | 100th | 0.45 | C1–C3 |

![Per-trade results by set](results/per_trade_sets.png)

**Sub-periods of the validation run (S4):**

| | 2019–2022 | 2023–2026 |
|---|---|---|
| Net excess per trade (95 % CI) | +1.06 % (+0.00 % to +1.94 %) | +1.04 % (+0.36 % to +1.66 %) |
| Portfolio Sharpe | 0.10 (Nifty 0.44) | 0.84 (Nifty 0.30) |

The difference between the two halves is the 2020 crash.

**All 8 versions on the validation set (S3):**
- Every version passes C1–C3.
- The four versions with the market filter also pass C4: Sharpe 0.50–0.86, with drawdowns of −11 % to −20% against
  −28 % to −41 % without the filter.
- The development step rejected the market filter, so this does not change the verdict. Section 6 shows why the filter
  is not a safe fix.

**The tips, one at a time, on the validation set:**

| Tip | Result |
|---|---|
| Market filter | Helped here (above), hurt in 2005–2018 (section 6, P4). Regime-dependent. |
| Daily cap of 3 entries | No effect (Sharpe 0.45 vs 0.43 without the cap): the 10 slots bind first. |
| RSI5 < 20 instead of < 30 | Better per trade (+1.05 % vs +0.63 %); about the same portfolio (0.45 vs 0.43). |
| 10-day time stop | Chosen in development; on validation it raised the Sharpe from 0.36 to 0.45. |
| Futures route instead of delivery | Matters: at the 0.30 % delivery cost the Sharpe falls to 0.24 and the excess return to +2.5 % a year. |

**Dangerous entries (T1), for use on your own strategy.** The chart covers every eligible stock-day of the 178 stocks,
2019–2026, measured from the next open to 10 sessions later.
- **Oversold with both the stock and Nifty above their 200-day averages:** +2.1 % on average, and 3.1 % of cases lost
  10 % or more.
- **Oversold in the other three states:** 6.9–11.1 % lost 10 % or more.
- **Oversold with the stock above its average but Nifty below:** −1.4 % on average, the worst group.
- These are overlapping windows, so the table is descriptive.

![Dangerous entries](results/danger_map.png)

## 6. Post-hoc checks (run after seeing the results; none changes the verdict)
**P1, survivorship probe.** The validation stocks are today's F&O list, so stocks that collapsed or left F&O are
missing. I split the set by when each stock first met the liquidity floor:
- **Liquid by the end of 2018 (88 series):** +0.86 % per trade (CI +0.21 % to +1.44 %); portfolio Sharpe 0.31.
- **Liquid only later (103 series):** +1.29 % per trade; portfolio Sharpe 0.92.
- The per-trade edge holds in the older group, which is less exposed to survivorship. The good portfolio numbers come
  from stocks that grew into F&O after 2018, which is where survivorship bias is strongest.

**P2, skill vs exposure.** I regressed the portfolio's daily excess returns on an equal-weight index of the same
eligible stocks:
- **The selected version:** alpha −1.2 % a year (t −0.27), beta 0.53.
- **The index itself:** returned 21.4 % a year, Sharpe 0.78, maximum drawdown −44 %. It is the survivorship-inflated
  universe.
- **Interpretation:** the selected portfolio earned what half-exposure to these stocks would have earned; its timing
  added nothing.
- **The two market-filter versions:** alpha +4.7 % and +5.2 % (t 1.3 and 1.6), positive but not significant.

**P3, consistency.**
- **By year:** the rule beat random timing in 7 of 8 years; 2020 was the exception (−1.7 %).
- **By stock:** no single stock dominates. The top 10 stocks provide 26 % of the total, and 69 % of stocks contributed
  positively.

**P4, the market filter across all sets.**

| | Portfolio Sharpe, no filter → filter | Oversold uptrend entries: Nifty below vs above its average |
|---|---|---|
| 40 large caps, 2005–2018 | 0.62 → 0.54 | +1.1 % vs +1.4 % |
| 178 new stocks, 2005–2018 | 0.24 → 0.12 | +2.8 % vs +0.8 % |
| 40 large caps, 2019–2026 | 0.12 → 0.76 | −2.5 % vs +1.5 % |
| 178 new stocks, 2019–2026 | 0.45 → 0.79 | −1.4 % vs +2.1 % (worse in 7 of 7 years) |

- **Before 2019:** buying oversold dips while the market was below its average worked as well as at other times, or
  better.
- **Since 2019:** it was consistently bad.
- **Conclusion:** the filter is a bet that the post-2019 pattern continues. It is not a proven fix.

**P5, why the 10-slot portfolio misses the edge.**
- **Trades taken vs skipped:** the trades the portfolio took averaged +0.51 % gross; the ones it skipped averaged
  +2.01 %.
- **By crowding**, the number of stocks giving a signal the same day:

  | Signals that day | Gross per trade |
  |---|---|
  | 1 | +0.39 % |
  | 2–3 | +0.38 % |
  | 4–10 | +1.39 % |
  | More than 10 | +3.43 % |

- **Interpretation:** isolated oversold stocks (probably stock-specific news) do not bounce more than random days.
  Market-wide sell-offs do. That fits the idea that short-term reversal is a reward for providing liquidity when many
  sellers need it (Nagel 2012, *Evaporating Liquidity*, Review of Financial Studies).
- **Construction variants, exploratory:**

  | Variant | Sharpe | Max drawdown | Worst month | Average invested |
  |---|---|---|---|---|
  | 10 slots × 10 %, random order | 0.43 | | | |
  | 20 × 5 % | 0.64 | −22 % | | |
  | 40 × 2.5 % | 0.99 | −10.9 % | −8.6 % | 17 % |
  | 40 × 2.5 % with the market filter | 1.37 | −3.5 % | −1.4 % | |

  At the 0.30 % delivery cost, the two 40-slot versions give 0.80 and 1.18.
- **Other sets (P7):**
  - **Sharpe:** across the four sets, with and without the market filter, 40 × 2.5 % gave a higher Sharpe than 10 slots
    in 6 of 8 comparisons. It was about equal once (0.62 both) and slightly lower once (0.52 vs 0.54).
  - **Drawdowns:** much smaller everywhere (−1 % to −11 %).
  - **Return in 2005–2018:** only about 1–1.3 % a year over cash, because there were few signals then.

**P6, concentration in time.** The validation trades fall on 823 signal days.
- **How concentrated:** the best 10 days provide 45 % of the total profit, and the best 20 days 69 %. Without the best
  20 days the mean is +0.37 % per trade.
- **The best days** were sharp, short, market-wide drops that reversed: 13 Mar 2024, 23 Dec 2022, 7 Oct 2024,
  21 Dec 2020.
- **The worst days** were 28 Feb – 9 Mar 2020 and 9–13 Jan 2025.
- **What this means:** the effective sample is a few dozen sell-off episodes, not 2,176 independent trades. The
  month-clustered confidence intervals account for part of this.

## 7. Can this become a profitable system?
**Facts.**
- **Real, but not new money.** A deep-oversold bounce in liquid mid-caps is real: it beat random timing by about 0.6 %
  per trade in both 2005–2018 and 2019–2026, on stocks never used to design the rule. In the 40 large caps it faded to
  nothing after 2018.
- **The pre-registered portfolio fails.**
  - It misses the risk-adjusted bar (excess Sharpe 0.45 against the 0.5 required).
  - It fell 34 % in early 2020.
  - Its returns are explained by plain exposure to the same stocks.
- **The edge is episodic.** It comes in a few market-wide sell-offs a year, and the same behaviour caused the 2020
  losses.

**Research evidence.** Short-term reversal is a documented effect. It is usually explained as payment for providing
liquidity to forced sellers, and it is strongest when liquidity is scarce. The crowding pattern in P5 fits that
explanation. It also explains the risk: the system is short volatility. It does well when sell-offs reverse and badly
when they turn into crashes.

**Hypotheses (from post-hoc analysis; need fresh data):**
- **H1:** taking every signal at small size (40 positions of 2.5 %) captures the per-trade edge with far smaller
  drawdowns than a 10-slot portfolio. Support: a higher Sharpe in 6 of 8 comparisons and smaller drawdowns in all.
- **H2:** the market filter keeps helping. Support: 2019–2026 only; the opposite held in 2005–2018.
- **H3:** signals on crowded days carry the edge, and isolated signals carry none.

**Recommendations.**
1. **Do not trade the pre-registered version.** It fails its own bar and adds no skill beyond exposure.
2. **If you want to pursue it, paper-trade H1 forward, with no orders.**
   - **Rules to fix before starting:**
     - RSI5 < 20 above the 200-day average, liquid F&O stocks.
     - Next-open entry; exit after RSI5 > 50 or 10 sessions.
     - 2.5 % per position, up to 40 positions.
     - Track the version with and without the market filter side by side.
   - **Data:** judge it only on prices after 4 December 2026.
   - **Expectations:**
     - **Shrink the backtest.** Survivorship bias and post-hoc choice both inflate it. Replacing the surviving stocks'
       drift with Nifty's alone would remove about 2.5 points of the 6.7 % excess return a year.
     - **Allow time.** About 20 key sell-off days in 8 years means 2–3 a year, so 6–12 months of paper trading cannot
       settle it. Plan on 2–3 years.
   - **Capital:**
     - Stock futures have a minimum contract value of about ₹15 lakh, so 40 futures positions need about ₹6 crore.
     - Smaller accounts must use delivery at about 0.30 % cost.
3. **For your existing strategy (the original goal), two checks to run on your own trade log:**
   - **Dangerous entries:** do not open longs when the 5-day RSI is below 20 and the stock or Nifty is below its
     200-day average. Since 2019, 7–11 % of such entries lost 10 % or more within 10 sessions, against 3 % when both
     were above. Before 2019 the market part did not hold, so test it on your own history first.
   - **Isolated vs market-wide dips:** if your strategy buys dips, check whether its dips that coincide with many other
     stocks falling do better than single-stock drops. Here, isolated drops did not bounce.

## 8. Assumptions and limits
- **Survivorship (the largest bias):**
  - The 178 stocks are today's F&O list.
  - Stocks that were liquid in 2019 and later collapsed, were delisted or left F&O are missing, and those are exactly
    what a dip-buyer buys.
  - The excess return of the pre-registered portfolio is worth only 0.6 wiped-out positions a year (S8).
- **F&O membership history:** not available. The ₹20 crore liquidity floor stands in for it, so the 0.10 % futures cost
  is optimistic for stocks that joined F&O late.
- **Prices:** price returns only, no dividends. Fills at the official open, no slippage beyond the stated costs.
  Circuit-locked days, when a stock cannot be sold, are not modelled.
- **Cash rate:** fixed at 6 % a year; Indian T-bill yields ranged from about 3.3 % to 7 % over the period.
- **Data:** vendor adjustments.
  - 13 artefacts were found and handled. Demergers smaller than about an 8 % gap at the open may remain.
  - Pre-listing fragments of 6 stocks were removed.
- **Contamination:**
  - The rule's ingredients came from the 40 large caps over 2005–2026.
  - The verdict rests on the 178 new stocks over 2019–2026, which were not used to design anything before section 6.
  - Section 6 used them, so its findings are hypotheses.

## 9. Reproduce
Run from the repository root. The token is read from the environment and is only needed for the download step.

```bash
python research/oversold_system/fetch_fno.py
```

```bash
python research/oversold_system/check_os.py
```

```bash
python research/oversold_system/study_os.py > research/oversold_system/results/study_output.txt
```

```bash
python research/oversold_system/posthoc_os.py > research/oversold_system/results/posthoc_output.txt
```

```bash
python research/oversold_system/analyze_os.py
```

The outputs go to `results/`:
- `study_output.txt` and `posthoc_output.txt`: the printed results.
- CSV tables:
  - `dev_*`, `sets_*`, `val_*`, `tips_*`;
  - `danger_map.csv`;
  - `posthoc_p1`–`p7`.
- Charts: `*.png`.
- Trade and equity series: `*.parquet`, gitignored.
