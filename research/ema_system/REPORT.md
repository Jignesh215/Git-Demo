# EMA 9/21/50/200 "complete system": two-year backtest

*Research date: 10 December 2026. Data: Upstox daily candles, 10 December 2024 to 9 December 2026. The rules and
pass criteria were fixed before any test: [PREREGISTRATION.md](PREREGISTRATION.md) (commit 8db8788).*

## Verdict
**Not validated. Do not trade any of these systems as they stand.** None passes the pre-registered criteria.

1. **Every system made far less than simply holding the same stocks.**
   - Buy-and-hold of the same 210 F&O stocks: +17.9 % in two years, after 0.30 % costs.
   - The EMA systems: +1.2 % to +5.5 %. The complete system made +2.6 %, or 1.3 % a year.
2. **None beat a liquid fund.** With their idle money in a 6 % fund, every system made less (+6.5 % to +10.3 %)
   than keeping all the money in that fund (+12.2 %).
3. **The timing added nothing.** Copies of each system shifted in time keep the same exposure but have random timing.
   They did better in 82–100 % of cases. The 50/200 crossover did worse than all 457 of them.
4. **"Works in all market conditions" failed in this period.**
   - In the March–October 2026 chop, the systems lost about as much as buy-and-hold: −1.1 % to −2.4 %, against
     −1.4 %.
   - In the 2025 rally they caught a small part of the gain: the complete system made +2.7 % while the stocks rose
     +22.7 %.
5. **The one real benefit is a smaller drawdown,** −4.4 % against −17.3 %. But it comes from holding less stock, not
   from timing. A fixed 34 % in the same stocks and the rest in cash, with no trading, made more: +6.1 % against
   +2.6 %, with a slightly deeper drawdown (−5.9 % against −4.4 %). This comparison was added after the results;
   section 4 has the details.

![Growth since 10 December 2024](results/growth_2y.png)

## 1. What was tested
The post gives four EMA combinations and says to use each for its own job. I turned them into exact rules, plus one
that switches pairs with volatility:

| ID | System | Long when (read at the close; buy or sell at the next open) |
|---|---|---|
| S1 | 9/21 | EMA9 above EMA21 |
| S2 | 21/50 | EMA21 above EMA50 |
| S3 | 50/200 | EMA50 above EMA200 |
| S4 | **Complete system** (the post's "one system") | Buy when the close is above EMA200 and EMA50, on a 9/21 cross up or a pullback that touches the 21 and closes above it. Sell after a close below EMA50. |
| S5 | "Right pair for the condition" | 9/21 when volatility is normal, 21/50 when it is above its one-year median |

**Setup:**
- **Universe:** 210 current F&O stocks, the ones with at least 200 sessions of history before the window.
- **Window:** 496 sessions, 10 December 2024 to 9 December 2026. Earlier data only warms up the EMAs.
- **Money:** equal slices across the 210 stocks. Each slice is fully in its stock while the system is long, in cash
  otherwise.
- **Execution and costs:** long only; fills at the next open; 0.30 % round-trip cost for delivery trades.
- **Indices:** Nifty 50 and Bank Nifty tested alone, at 0.05 % cost.
- **Checks passed before results** (`results/checks_output.txt`):
  - the EMA code matches an independent version;
  - no look-ahead: 971,740 decisions were unchanged when the data were cut at random days;
  - the accounting reconciles;
  - a hand-checked trade list for RELIANCE.

## 2. Results on 210 stocks (0.30 % cost, idle money earns nothing)
| | Two years | A year | Sharpe | Worst drawdown | Average invested | First year | Second year |
|---|---|---|---|---|---|---|---|
| **Buy and hold, same stocks** | **+17.9 %** | +8.6 % | 0.58 | −17.3 % | 99 % | +5.2 % | +12.1 % |
| Nifty 50, buy and hold | +5.3 % | +2.6 % | 0.26 | −15.6 % | 100 % | | |
| Cash at 6 % | +12.2 % | +6.0 % | | 0 % | 0 % | | |
| S1 9/21 | +1.3 % | +0.6 % | 0.12 | −11.1 % | 53 % | −1.0 % | +2.3 % |
| S2 21/50 | +3.9 % | +1.9 % | 0.28 | −7.9 % | 52 % | +1.9 % | +2.0 % |
| S3 50/200 | +5.5 % | +2.7 % | 0.33 | −11.1 % | 61 % | −1.5 % | +7.1 % |
| **S4 Complete system** | **+2.6 %** | +1.3 % | 0.29 | −4.4 % | 34 % | +0.1 % | +2.5 % |
| S5 Pair chosen by volatility | +1.2 % | +0.6 % | 0.11 | −9.8 % | 50 % | −0.6 % | +1.8 % |

**The trades** (net of costs):

| | Trades | Winners | Mean per trade [95 % interval] | Median | Average win | Average loss | Profit factor | Held, sessions |
|---|---|---|---|---|---|---|---|---|
| S1 9/21 | 2,449 | 30 % | +0.22 % [−1.38 %, +1.66 %] | −2.84 % | +11.7 % | −4.7 % | 1.07 | 22 |
| S2 21/50 | 1,108 | 33 % | +0.86 % [−2.21 %, +3.42 %] | −3.52 % | +16.3 % | −6.7 % | 1.19 | 47 |
| S3 50/200 | 475 | 32 % | +2.82 % [−0.97 %, +8.54 %] | −7.13 % | +35.4 % | −12.5 % | 1.33 | 123 |
| S4 Complete | 1,773 | 27 % | +0.37 % [−0.91 %, +1.76 %] | −2.33 % | +11.2 % | −3.7 % | 1.14 | 19 |
| S5 Volatility pair | 2,291 | 32 % | +0.14 % [−1.33 %, +1.48 %] | −2.34 % | +10.5 % | −4.8 % | 1.04 | 22 |

**This is the usual trend-following profile:**
- About 7 in 10 trades lose.
- A few large winners pay for them, so the profit factor is only just above 1.
- Every confidence interval includes zero.

The intervals resample by entry month, because trades cluster in time.

**Pass criteria for the complete system (all three needed):**

| Criterion | Result | |
|---|---|---|
| P1: mean net trade > 0, interval excludes 0 | +0.37 %, interval −0.91 % to +1.76 % | fails |
| P2: beats random timing, p < 0.05 | p = 0.84 | fails |
| P3: higher Sharpe than buy-and-hold and a smaller drawdown | Sharpe 0.29 against 0.58; drawdown −4.4 % against −17.3 % | fails (drawdown is better) |

## 3. Is the timing worth anything?
![Timing against random timing](results/timing_vs_random.png)

**The test:**
- Each system's position history was shifted in time by the same number of sessions for every stock, 457 shifts in
  all.
- That keeps the exposure, trade count, holding periods and the way positions cluster across stocks. Only the
  timing becomes random.
- If the EMA timing helped, the system should beat most shifted copies.

**The result: it beat few of them.**

| | System | Shifted copies: median | Middle 90 % | Share of copies doing at least as well (p) |
|---|---|---|---|---|
| S1 9/21 | +1.3 % | +6.7 % | −3.0 % to +15.9 % | 0.82 |
| S2 21/50 | +3.9 % | +10.0 % | +1.9 % to +49.3 % | 0.87 |
| S3 50/200 | +5.5 % | +16.3 % | +10.3 % to +49.8 % | 1.00 |
| S4 Complete | +2.6 % | +6.5 % | +0.4 % to +33.8 % | 0.84 |
| S5 Volatility pair | +1.2 % | +7.5 % | −1.0 % to +27.7 % | 0.86 |

**Why the timing hurt.** The path was V-shaped: the stocks fell 17 % to February 2025, then rose 23 % by September.
Lagging crossovers do badly on such a path:
- they were still long into the fall;
- they were out at the turn;
- they bought back only after much of the rebound.

The 50/200 is the slowest of them, and its timing was worse than every shifted copy.

## 4. What happened, phase by phase (post-hoc, descriptive)
| Phase | Buy and hold | Nifty | 9/21 | 21/50 | 50/200 | Complete | Volatility pair |
|---|---|---|---|---|---|---|---|
| Fall: 10 Dec 2024 – 28 Feb 2025 | −17.2 % | −10.3 % | −8.0 % | −6.4 % | −10.8 % | −3.6 % | −7.4 % |
| Rally: Mar – Sep 2025 | +22.7 % | +11.2 % | +5.9 % | +6.4 % | +7.1 % | +2.7 % | +5.4 % |
| Grind higher: Oct 2025 – Feb 2026 | +7.0 % | +2.3 % | +1.9 % | +3.7 % | +6.6 % | +1.9 % | +2.7 % |
| Chop, Nifty below its 200-day: Mar – Oct 2026 | −1.4 % | −8.4 % | −1.7 % | −2.4 % | −1.5 % | −1.1 % | −1.8 % |
| Rebound: Nov – 9 Dec 2026 | +10.0 % | +12.6 % | +3.7 % | +3.0 % | +5.2 % | +2.8 % | +2.8 % |

**What the phases show:**
- **The fall is the only phase where the systems clearly helped.**
  - The complete system lost only 3.6 %, mainly because it started the window with no positions. Its rules take no
    inherited positions; it had 6 entries on the first day against 86–151 for the others.
  - The crossover systems that started invested lost 6–11 %.
- **In the 2026 chop they lost as much as buy-and-hold.** Whipsaws ate what the exits saved.
- **In every rising phase they caught a fraction of the move.**

**Same exposure, no timing (post-hoc).** A fixed 34 % in the same stocks and the rest in cash, never traded:

| | Fixed 34 % in stocks, no trading | Complete system |
|---|---|---|
| Idle money earns 0 % | +6.1 %, drawdown −5.9 % | +2.6 %, drawdown −4.4 % |
| Idle money earns 6 % | +14.1 %, drawdown −5.1 % | +10.3 % |

## 5. Nifty 50 and Bank Nifty (descriptive: 3–13 trades each)
| | Nifty: two years | Drawdown | Trades | Bank Nifty: two years | Drawdown | Trades |
|---|---|---|---|---|---|---|
| Buy and hold | +5.3 % | −15.6 % | | +20.2 % | −18.3 % | |
| S1 9/21 | −3.7 % | −13.4 % | 13 | +11.2 % | −11.6 % | 13 |
| S2 21/50 | +1.2 % | −8.1 % | 5 | +10.9 % | −9.9 % | 5 |
| S3 50/200 | −10.1 % | −12.1 % | 3 | −12.2 % | −23.0 % | 4 |
| S4 Complete | +2.8 % | −5.6 % | 7 | +14.1 % | −10.6 % | 11 |
| S5 Volatility pair | +2.3 % | −7.8 % | 8 | +16.8 % | −9.4 % | 9 |

Costs: 0.05 % round trip; at 0.10 % each result falls by 0.1–0.7 points.

**What the indices show:**
- **50/200 lost money on both indices while they rose.** On Bank Nifty it also had a deeper drawdown than holding.
- **Bank Nifty's better Sharpe is not evidence.** The complete system and the volatility pair had a better Sharpe
  there than buy-and-hold (0.73 and 0.78 against 0.66), but that rests on 9–11 trades.

## 6. The post's claims against the data
| Claim in the post | Last two years, 210 F&O stocks |
|---|---|
| 9+21: fastest signals, works in trending markets | 2,449 trades, 30 % winners, +1.3 % in two years. It caught +5.9 % of a +22.7 % rally. |
| 21+50: filters noise, keeps you in trades longer | Fewer trades and longer holds, but +3.9 %, far below holding the stocks. |
| 50+200: identifies the major trend, avoids false breakouts | +5.5 %, with timing worse than every random shift. Lost 10–12 % on Nifty and Bank Nifty while both rose. |
| Complete system: "works in all market conditions" | +2.6 % in two years. It lost in the chop like buy-and-hold and caught 2.7 % of a 22.7 % rally. |
| "Using them together for the right job, in the right market condition" | Switching pairs by volatility made +1.2 %, worse than either fixed pair. |

## 7. Pre-registered diagnostics
- **Starting point matters a lot.** Counting only fresh crossovers, with no positions inherited at the start:
  - 9/21: +5.8 %; 21/50: +9.4 %; 50/200: +8.6 %.
  - The whole gain over the standard versions comes from skipping positions held into the early-2025 fall.
  - None beat random timing (p 0.44–0.55) or buy-and-hold.
  - The 21/50 version had a Sharpe of 0.62 against 0.58, but made +9.4 % against +17.9 %.
- **The complete system's parts barely matter.** Its total return was:
  - +3.1 % without the 200 filter;
  - +1.7 % with crossover entries only;
  - +2.9 % when exiting on the 9/21 cross instead of below the 50.
- **Costs.** At 0.10 % (futures), the complete system made +4.3 % and buy-and-hold +18.2 %.
- **Cash.** With 6 % on idle money, the systems made:
  - 9/21: +6.5 %; 21/50: +9.4 %; 50/200: +10.0 %; complete: +10.3 %; volatility pair: +6.7 %.
  - All are below +12.2 % for cash alone.
  - Their Sharpe ratios look better in this setting only because idle cash smooths the curve; the pre-registered
    Sharpe deducts no risk-free rate.

## 8. Facts, evidence, hypotheses, recommendations
**Facts** (this test):
- Over the last two years, every EMA system tested made less than holding the same stocks.
- With idle money earning 6 %, every system made less than cash.
- None beat random timing with the same exposure.

**Evidence** (this test and `research/ema_pullback/REPORT.md`, since 1996):
- EMA trend rules cut drawdowns mainly by cutting exposure.
- Their entry timing has not beaten random timing in either study.

**Hypotheses** (not tested here, because you asked for two years only):
- In a strongly trending period such as 2020–2021, these systems would look better.
- These two years were close to the worst case for trend following:
  - Nifty made +5.3 % and was above its 200-day EMA on only 55 % of sessions;
  - the path held a sharp V and an eight-month chop.

**Recommendations:**
- **Do not trade any of these EMA systems as a standalone strategy.** Two years of data cannot validate them, and
  in these two years they lost to every simple alternative.
- **If you want smaller drawdowns, hold less in stocks.** A fixed stake gave the same effect here, with no trading
  costs and a better result.
- **Use the 200-day average only as a "danger map"** for your existing strategy: for example, no new longs in a
  stock below its 200-day average, as in Oversold-40F. It is not a profit engine.
- **Do not tune EMA lengths on these two years.** The middle 90 % of the shifted copies spans −3 % to +50 %, so any
  tuned setting would mostly fit this one path.

## 9. Assumptions and limits
- **Two years is one market path.** Results move a lot with the start date (section 7).
- **Survivorship:** the stock list is today's F&O list, which flatters buy-and-hold and every long system about
  equally.
- **Equal slices across 210 stocks with fractional units.** A real account with 10–20 positions would have to
  choose among the signals, and its results would be noisier; whole shares would add small rounding.
- **Execution:**
  - fills at the official open, so overnight gaps are in the price;
  - 0.30 % round-trip cost;
  - no taxes;
  - long only; short sides were not tested;
  - daily bars only.
- **Corporate actions:** three stocks with a corporate-action break in the window (SIEMENS, TMPV, VEDL) left the test
  at the break, in every system and in buy-and-hold.
- **The post itself** shows one hand-picked US stock (Micron) and is labelled "AI content" by Facebook.

## 10. Reproduce
Run from the repository root.

1. Get the data. This needs the token; it is a read-only fetch:

```bash
python research/ema_system/data_prep.py
```

2. Run the checks, the study, the post-hoc comparisons and the charts:

```bash
python research/ema_system/check_ema.py > research/ema_system/results/checks_output.txt
```

```bash
python research/ema_system/study_ema.py > research/ema_system/results/study_output.txt
```

```bash
python research/ema_system/posthoc_ema.py > research/ema_system/results/posthoc_output.txt
```

```bash
python research/ema_system/charts_ema.py
```

**Outputs** in `results/`:
- summary, diagnostics, sensitivity, index and trade tables (CSV);
- equity paths and the shifted-copy totals;
- the printed outputs and the two charts.

## Deviations from the pre-registration
- **None in the rules, data or tests.**
- **Added after the results, and labelled as such:**
  - the phase table;
  - the fixed-stake comparison;
  - the cash-only comparison.
