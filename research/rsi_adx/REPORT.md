# RSI & ADX short setup: two-year backtest

*Research date: 10 December 2026.*
- **Data:** Upstox, 10 December 2024 to 9 December 2026.
  - Daily candles: 210 F&O stocks, Nifty 50 and Nifty Bank.
  - Hourly candles, built from 5-minute bars: 40 large caps, Nifty 50 and Nifty Bank.
- **Pre-registration:** the rules and pass criteria were fixed before any test, in
  [PREREGISTRATION.md](PREREGISTRATION.md) (commit 9451fa2).

## Verdict
**Not validated. Do not trade it.** Both pre-registered cells fail: the image's short setup on daily candles and on
hourly candles. The long mirror fails too.

1. **Before costs, the short setup earns about zero, and random entries do just as well.**

   | | Before costs | After costs | Random entries, median after costs | p |
   |---|---|---|---|---|
   | Daily, 210 stocks (1,598 trades) | +0.03 % | −0.07 % | −0.07 % | 0.50 |
   | Hourly, 40 stocks (1,785 trades) | −0.01 % | −0.11 % | −0.10 % | 0.74 |

   - The random entries are 1,000 runs that keep the same stop and target distances.
   - p is the share of runs that did at least as well as the setup.
2. **The image's RSI condition does nothing, so the setup is just "ADX crosses below 25".**
   - **Daily:** RSI was below 70 at all 1,833 moments when ADX crossed below 25. The highest reading was 69.99.
   - **Hourly:** it was below 70 at all but 2 of 1,808.
3. **The chart's own context does not help.**
   - **The variant:** RSI must have been above 70 within the previous 10 candles, as the chart shows.
   - **Trades:** 86 % fewer on daily candles and 92 % fewer on hourly.
   - **Results after costs:** slightly worse, −0.19 % daily and −0.12 % hourly.
4. **The stop is close, so most trades end fast.**
   - **Where the stop sits:** at the entry candle's high, 1.26 % away on daily candles and 0.30 % on hourly (medians).
   - **How trades end:** about half end on the entry candle itself; 40 % are stopped there.
   - **The arithmetic:**
     - A 2R target needs 33 % winners before costs; the setup had 33 % daily and 36 % hourly.
     - On hourly candles the 0.10 % cost is a third of the typical stop. That raises the break-even win rate to about
       45 %.
5. **In money:** the losses are small only because the money was in a trade 3–5 % of the time. Buying and holding the
   same stocks did far better:

   | | Short (the image) | Long mirror | Buy and hold |
   |---|---|---|---|
   | Daily, 210 stocks | −0.6 % | −1.6 % | +17.9 % |
   | Hourly, 40 stocks | −4.8 % | −5.3 % | +9.3 % |

![Return per trade, every arm](results/per_trade.png)

## 1. What was tested
**The image:** Spider Software, "Trading with RSI & ADX indicator: Short position".

| Image | Rule |
|---|---|
| "RSI is below the 70 level" | RSI(14), Wilder's, below 70 on the signal candle |
| "ADX crosses below the 25 level" | ADX(14), Wilder's: below 25 on the signal candle and at or above 25 on the one before |
| Entry | the next candle's open; skipped if that open is at or above the stop |
| "Stoploss: Low of the Entry candle" | **the high of the signal candle.** A short's stop must sit above the entry, and the chart draws it there. |
| Exit (not given) | **X1 (primary):** a target at 2 × the risk. **X2:** cover at the next open after a close with RSI below 30. |

- **Both exits** keep the stop.
- **Time limit:** 20 trading days on daily candles; 15:15 the same day on hourly candles.

**Two problems in the image itself:**
- **The text puts the stop on the wrong side.** For a short, the entry candle's low is below the entry, so it cannot
  work as a stop.
- **The chart's ADX line is not how ADX behaves.** It slides to about 15 while price keeps falling. Real ADX rises in
  strong declines (section 4).

Your message mentions "EMA systems"; this image has none.

**Timeframes:** the image gives none, so both daily (T1) and hourly (T2) were tested.

**Instruments and costs (round trip):**

| | Stocks | Nifty 50 and Nifty Bank (descriptive only) |
|---|---|---|
| **Daily** | 210 F&O stocks, 0.10 % (0.20 % stress), through stock futures because an overnight short needs them | 0.05 % (0.10 % stress) |
| **Hourly** | 40 large caps, 0.10 % (0.20 % stress) | 0.05 % (0.10 % stress) |

**Arms:**
- **R0:** ADX crosses below 25, with no RSI condition.
- **R1:** plus RSI below 70. This is the image's rule and the primary arm.
- **R2:** plus RSI above 70 at least once in the previous 10 candles. This is the chart's context.

**Long mirror (secondary):**
- RSI above 30 (R2: below 30 in the previous 10 candles).
- The stop at the signal candle's low and a target 2R above the entry.
- X2 sells after a close with RSI above 70.

**Checks passed before results** (`results/checks_output.txt`):
- **K1, indicators:** RSI and ADX match step-by-step loops (largest difference 6 × 10⁻¹⁴). They also match Wilder's
  original seeding inside the window, with no signal changed.
- **K2, signals:** correct on hand-built series and on 300 random series. The hand-built cases include:
  - ADX at exactly 25 and RSI at its thresholds;
  - the 10-candle window;
  - missing values;
  - incomplete hourly candles.
- **K3, no look-ahead:** the data were cut at 34 random times (18 daily, 16 hourly, of which 8 were mid-session). All
  3,032 trades that had finished by the cut were identical.
- **K4, exits:** 3,912 trades matched a candle-by-candle loop. The loop covers:
  - stops, targets and gaps;
  - RSI and time exits;
  - one position at a time.

  The random-entry code also reproduces every trade's own return when started at that trade's entry.
- **K5, trades by hand:** listed RELIANCE trades were checked against the candles.

## 2. Results (exit X1, stocks)
| | Trades | Per stock a year | Winners | Before costs | After costs [95 % interval] | Avg win / loss | First year | Second year |
|---|---|---|---|---|---|---|---|---|
| **Daily, short (the image)** | **1,598** | 3.8 | 33 % | **+0.032 %** | **−0.068 % [−0.315, +0.209]** | +3.21 % / −1.70 % | +0.041 % | −0.180 % |
| Daily, short, RSI was above 70 (R2) | 225 | 0.5 | 33 % | −0.092 % | −0.192 % [−0.617, +0.204] | +3.20 % / −1.86 % | −0.379 % | +0.033 % |
| Daily, long mirror | 1,651 | 3.9 | 28 % | −0.089 % | −0.189 % [−0.453, +0.092] | +3.58 % / −1.65 % | −0.288 % | −0.088 % |
| **Hourly, short (the image)** | **1,785** | 22.3 | 31 % | **−0.010 %** | **−0.110 % [−0.132, −0.089]** | +0.42 % / −0.36 % | −0.106 % | −0.114 % |
| Hourly, short, RSI was above 70 (R2) | 146 | 1.8 | 31 % | −0.019 % | −0.119 % [−0.187, −0.057] | +0.40 % / −0.35 % | −0.151 % | −0.086 % |
| Hourly, long mirror | 1,787 | 22.3 | 29 % | −0.023 % | −0.123 % [−0.145, −0.099] | +0.44 % / −0.35 % | −0.133 % | −0.112 % |

**Notes on the table:**
- **The ADX cross alone (R0)** gave the same 1,598 daily short trades as R1. On hourly candles it differed by one trade.
- **Winners** are counted after costs.
- **The intervals** resample calendar months.

**Other results:**
- **The RSI exit (X2) did no better.**
  - **Daily short:** −0.036 % before costs and −0.136 % after. 83 % of trades were stopped; only 7 % reached RSI
    below 30.
  - **Hourly short:** +0.005 % before costs and −0.095 % after.
- **One stock cell in 24 was positive after costs** (2 timeframes × 2 sides × 3 arms × 2 exits).
  - **The cell:** daily long R2 with the RSI exit, +0.17 % per trade on 206 trades.
  - **Its interval,** −0.76 % to +1.20 %, includes zero; one positive cell in 24 is within what chance produces.
- **Cost stress (0.20 %):** daily short −0.168 % per trade; hourly short −0.210 %.
- **Skipped entries:** 222 daily short signals (12 %) opened at or above the stop and were skipped. On hourly candles,
  20 were.
- **Indices (descriptive; few trades):**

  | Nifty 50 and Nifty Bank | Short | Long |
  |---|---|---|
  | Daily | 15 trades, −0.20 % after costs | 17 trades, +0.54 % after costs (interval −0.32 % to +1.46 %) |
  | Hourly | 89 trades, +0.039 % before and −0.011 % after costs | 90 trades, −0.053 % before and −0.103 % after costs |

**Pre-registered tests (R1, exit X1, stocks):**

| | After costs | Random entries, same stop and target: median (middle 90 %) | p (needs < 0.025) | P1 | P2 | P3 | Verdict |
|---|---|---|---|---|---|---|---|
| **Daily, short (primary)** | −0.068 % | −0.068 % (−0.177 to +0.059) | 0.50 | fail | fail | fail | **not validated** |
| **Hourly, short (primary)** | −0.110 % | −0.104 % (−0.121 to −0.088) | 0.74 | fail | fail | fail | **not validated** |
| Daily, long (mirror) | −0.189 % | −0.234 % (−0.349 to −0.118) | 0.25 | | | | |
| Hourly, long (mirror) | −0.123 % | −0.121 % (−0.136 to −0.105) | 0.57 | | | | |

- **P1 (positive after costs, interval above zero) fails** in both cells.
- **P2 (beats random entries) fails:**
  - The ADX signal did no better than entries at random candles with the same stop and target distances.
  - Random entries do differ by side, so each side is compared only with its own runs.
  - Part of that difference is likely the window's daily pattern. These stocks fell on average from open to close
    (−0.05 % a day) and rose overnight, as measured in the CRT study. An entry at the open that often closes the same
    day therefore favours shorts slightly.
- **P3 (positive in both years) fails:**
  - Daily shorts were positive in the first year only (+0.041 %).
  - Hourly shorts were negative in both years.
- **Arm comparisons** (difference in mean return per trade, month-resampled interval):

  | | Daily short | Hourly short |
  |---|---|---|
  | R1 − R0 | 0.000 % (identical trades) | −0.000 % |
  | R2 − R1 | −0.124 % [−0.538, +0.268] | −0.008 % [−0.075, +0.053] |

  None of these intervals excludes zero. The long side, and both comparisons with exit X2, are in
  `results/info_tests.csv`.

## 3. Money over two years
![Growth of the setups](results/growth_2y.png)

| | Two years | Worst drawdown | Money in a trade |
|---|---|---|---|
| **Daily, 210 stocks: short (the image)** | −0.6 % | −1.9 % | 4.6 % of the time |
| Daily: long mirror | −1.6 % | −1.7 % | 4.7 % |
| Daily: buy and hold of the 210 (0.30 % cost) | +17.9 % | −17.3 % | all the time |
| **Hourly, 40 stocks: short (the image)** | −4.8 % | −4.8 % | 2.9 % of trading hours |
| Hourly: long mirror | −5.3 % | −5.4 % | 2.7 % |
| Hourly: buy and hold of the 40 | +9.3 % | −12.7 % | all the time |

- **How the portfolios work:**
  - each stock gets an equal slice that is never rebalanced;
  - idle money earns nothing;
  - daily trades are marked at each close.
- **The small losses do not mean low risk.** The money sat idle 95 % of the time or more. Each trade, on average, lost.

## 4. Post-hoc checks (not pre-registered; for understanding only)
![ADX by the size of the move](results/adx_by_move.png)

**ADX rises in strong declines, unlike the image's chart.**
- **Across all 210 stocks and every day of the window,** median ADX was:
  - 33 after a fall of more than 15 % over 20 trading days;
  - 19 after a move of 0–5 % either way;
  - 32 after a rise of more than 15 %.
- **After the daily short signals:**
  - 168 had fallen 10 % or more 20 trading days later.
  - In 66 % of these, ADX was higher 20 days later.
  - In 65 %, it went back above 25 along the way.
- **So the image's picture is the less common case:** ADX sliding to 15 while price keeps falling. Its smooth lines
  look drawn rather than taken from a real chart.

**Which trend had weakened:** daily short trades split by +DI against −DI on the signal candle.

| | Trades | Before costs | After costs [95 % interval] |
|---|---|---|---|
| Uptrend fading (+DI above −DI), the image's idea | 833 | +0.126 % | +0.026 % [−0.278, +0.386] |
| Downtrend fading (−DI above +DI) | 765 | −0.072 % | −0.172 % [−0.425, +0.075] |

- **The difference** is +0.20 % [−0.05 %, +0.47 %]. It includes zero, and it was found after looking, so it is a
  hypothesis at most.
- **On hourly candles** the split shows nothing: +0.02 % [−0.02 %, +0.06 %].

**Break-even arithmetic (approximate):**
- A trade that ends at +2R or −1R needs 33 % winners before costs. Time exits, which end in between, make this rough.
- **Daily:** the cost is 0.08 R at the median stop, so the setup needs about 36 % winners. It had 33 %.
- **Hourly:** the cost is 0.34 R, so it needs about 45 %. It had 36 % before costs.

## 5. Facts, evidence, hypotheses, recommendations
**Facts** (this test):
- **Before and after costs:** over the last two years, the image's short setup earned about zero per trade before
  costs. That was +0.03 % on 210 stocks (daily) and −0.01 % on 40 large caps (hourly). It lost after costs.
- **Against random entries:** it did no better than random entries with the same stop and target.
- **The RSI condition:** "RSI below 70" removed no daily signal and two hourly ones.

**Evidence** (this and earlier studies in this repository):
- **Hourly:** this is the eleventh intraday test. Like the ten before it, it earned about zero per trade before costs.
- **Daily:** chart setups on daily candles have also failed: the EMA 9/21/50/200 system and CRT + TBS. The one daily
  idea with some evidence is the oversold reversal system (buying weakness), now in its paper test.

**Hypothesis:**
- **What the cross says:** ADX crossing below 25 says a trend has lost strength, but not which way price goes next. In
  this data it carried no information about direction.
- **The +DI/−DI split** (section 4) hints that fading uptrends could differ from fading downtrends. The evidence is
  weak and post-hoc.

**Recommendations:**
- **Do not trade this setup, on any timeframe.** The image's text and chart do not agree on the stop, and its ADX line
  does not behave like ADX.
- **Do not add filters to rescue it.**
  - The chart's own context (R2) and the RSI exit (X2) did no better.
  - More filters on a signal with no information only reduce the number of trades.
- **If you want to pursue "an uptrend losing strength", treat it as a new idea:**
  - pre-register it;
  - test it on daily candles from before December 2024, which this study did not use for results.
  
  I would rate it low priority.
- **Keep the focus on the oversold paper test,** the one candidate here with evidence behind it.

## 6. Assumptions and limits
- **Timeframes:** the image gives none.
  - Daily and hourly candles were tested.
  - Hourly candles run 09:15–15:15, six a session, built from 5-minute bars. The closing-auction period is not used.
- **Stop:** the entry candle's high, as the chart draws it, not its low as the text says. The text's version cannot
  work for a short.
- **Exits:** the image gives none. The 2R target, the RSI exit and the time limits were fixed in advance.
- **Execution:**
  - entries at the next open;
  - stops and targets fill at their level, or at the open on a gap;
  - a stop and a target in one candle count as the stop.
- **Daily shorts:**
  - They assume stock futures, since an overnight short in cash is not allowed.
  - Prices are the cash prices. Futures basis and rollover beyond the 0.10 % cost are ignored.
- **Indicators** run continuously over each instrument's history: hourly candles run across sessions, as on a chart.
  Years of data before the window serve as warm-up.
- **Universes:** today's F&O list and today's 40 large caps, so survivorship is possible.
- **Costs:** stocks 0.10 % and indices 0.05 % per round trip; no taxes.
- **Two years is one market path.** You asked for this window only.

## 7. Reproduce
Run from the repository root. Everything reads data already downloaded by earlier studies:
- **Daily candles:** `research/ema_system/data_prep.py`.
- **5-minute bars:**
  - stocks: `research/vp_fvg/data_prep.py`;
  - Nifty: `research/oi_cpr/data_prep.py`;
  - Bank Nifty: `research/crt_tbs/data_prep.py`.

No new data was fetched for this study.

1. Run the checks:

```bash
python research/rsi_adx/check_ra.py > research/rsi_adx/results/checks_output.txt
```

2. Run the study:

```bash
python research/rsi_adx/study_ra.py > research/rsi_adx/results/study_output.txt
```

3. Run the post-hoc checks:

```bash
python research/rsi_adx/posthoc_ra.py > research/rsi_adx/results/posthoc_output.txt
```

4. Draw the charts:

```bash
python research/rsi_adx/charts_ra.py
```

**Outputs** in `results/`:
- `summary.csv`, `info_tests.csv` and `null_means.csv`;
- `portfolio.csv` and `paths.csv`;
- `trades_R1_X1_stocks.csv.gz`;
- the `posthoc_*.csv` files;
- the three charts.

`trades_all.parquet` holds every arm's trades and is gitignored.

## Deviations from the pre-registration
- **None in the rules or tests.**
- **Added after the results, labelled as such:**
  - **The random-entry null for the long mirror.** Only the short cells carry a verdict.
  - **Buy-and-hold lines** for context.
  - **Section 4:**
    - RSI at the ADX cross;
    - ADX by the size of the move;
    - the +DI/−DI split;
    - time in the market;
    - break-even win rates.
