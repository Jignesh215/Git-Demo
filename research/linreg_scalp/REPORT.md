# "Master Scalping Strategy" (EMA 9/20 + LinReg candles + ADX, 3-minute Nifty): two-year backtest

*Research date: 10 December 2026.*
- **Data:** Upstox 3-minute Nifty 50 candles, 10 December 2024 to 9 December 2026 (494 sessions). They were checked
  against the 5-minute data: 12,954 fifteen-minute candles, all identical.
- **Pre-registration:** the rules and pass criteria were fixed before any test, in
  [PREREGISTRATION.md](PREREGISTRATION.md) (commit 1b3dd0d).

## Verdict
**Not validated. Do not trade it.**
- **What it has:** a small, real edge over random entries.
- **Why it still fails:** the edge is about one-sixth of the cost of a trade.

| The image's setup (A2), both sides, exit at 2 × risk | Trades | Before costs | After costs [95 % interval] | Random entries, median | p |
|---|---|---|---|---|---|
| Nifty, 3-minute | 1,620 | +0.009 % | −0.041 % [−0.050, −0.031] | −0.049 % | 0.021 |

1. **It beats random entries, but by about 2 Nifty points a trade.**
   - **Against random entries:** the setup did 0.008 % per trade better than entries at random candles with the same
     stop and target distances (p = 0.021). That passes the pre-registered random-entry test.
   - **Against costs:** 2 points against a round-trip cost of about 12 points (0.05 %). After costs it lost in both
     years, so the other two tests fail.
2. **The image's tools add nothing to a plain EMA 9/20 crossover.**
   - **The plain crossover:** +0.010 % per trade before costs.
   - **With the LinReg candle trigger:** +0.007 %.
   - **Adding ADX > 20:** +0.009 %.
   - **ADX > 25:** +0.010 %.
   - **No difference** between these has an interval that excludes zero.
3. **Costs eat the stop.**
   - **The stop:** at the last five candles' low or high, a median 0.10 % away. The 0.05 % cost is half of that.
   - **Break-even:** a target at 2 × the risk then needs about 50 % winners to break even. The setup had 37 % before
     costs.
4. **In money, about three trades a day lost steadily.**
   - **Futures at full size:** longs lost 29 % over two years and shorts 27 %, while the Nifty rose 5 %.
   - **Options:** buying at-the-money weekly options needs about +0.019 % per trade on the underlying (previous
     study). This setup's +0.009 % falls short of that too.

![Return per trade, every arm](results/per_trade.png)

## 1. What was tested
**The image:** a frame (0:28 of 2:57) from Investalogy's video "Master Scalping Strategy".
- **The chart:** the Nifty 50 index on 3-minute candles, dated 30 October 2026.
- **Indicators:** EMA 9, EMA 20, "Humble LinReg Candles (11, 11)" and ADX(14).
- **Trades drawn:** two long and two short position boxes, each with a target about twice the stop.

**No written rule is visible,** so the rules below are a reading of the chart, fixed before testing:

| Tool | Role in the test |
|---|---|
| EMA 9 / EMA 20 | direction: long only when EMA 9 > EMA 20, short only when below |
| LinReg candle (each of open, high, low, close as the 11-candle least-squares line, TradingView's linreg) | the trigger: its colour turns green (long) or red (short) |
| ADX(14, 14) | the filter: trade only when ADX > 20 |
| Entry | the next candle's open, for signal candles from 09:30 to 14:45 |
| Stop | the last 5 candles' low (long) or high (short) |
| Exit | **X1 (primary):** target 2 × risk. **X2:** out after the LinReg candle turns against the trade. Both close by 15:15. |

- **Cost:** 0.05 % per round trip (Nifty futures; the index stands in for the future within the day), with 0.10 %
  stress.
- **"EMA systems":** your message mentions several; this image has one pair, EMA 9 and EMA 20.

**Arms:**

| Arm | Rule |
|---|---|
| A0 | EMA 9/20 crossover only |
| A1 | LinReg turn in the EMA direction |
| **A2** | A1 + ADX > 20: **the image** |
| A2b | A1 + ADX > 25 |

**Checks passed before results** (`results/checks_output.txt`):
- **K1, indicators:**
  - EMAs match a loop.
  - LinReg candles match a least-squares fit at 3,000 random candles.
  - ADX matches the step-by-step loop of the RSI & ADX study.
- **K2, signals:** correct on hand-built cases (each condition in turn, the 14:45 cut-off), on 30 random series and on
  all of the real data.
- **K3, no look-ahead:** the data were cut at 8 random times. 96,107 finished trades were unchanged.
- **K4, exits:** 19,041 trades (stops, targets, gaps, LinReg and time exits) matched a candle-by-candle loop.
- **K5, trades by hand:** listed trades were checked against the candles.

## 2. Results (exit X1)
| | Trades | A session | Winners (before costs) | Before costs | After costs [95 % interval] | Avg win / loss | Held (candles) | Year 1 | Year 2 |
|---|---|---|---|---|---|---|---|---|---|
| **The image, both sides** | **1,620** | 3.28 | 35 % (37 %) | **+0.009 %** | **−0.041 % [−0.050, −0.031]** | +0.18 % / −0.16 % | 7 | −0.043 % | −0.039 % |
| The image, longs | 778 | 1.57 | 34 % (35 %) | +0.005 % | −0.045 % [−0.063, −0.026] | +0.19 % / −0.16 % | 8 | −0.037 % | −0.053 % |
| The image, shorts | 842 | 1.70 | 36 % (38 %) | +0.013 % | −0.037 % [−0.049, −0.026] | +0.17 % / −0.15 % | 6 | −0.048 % | −0.027 % |
| EMA crossover only, both | 1,631 | 3.30 | 35 % (38 %) | +0.010 % | −0.040 % [−0.052, −0.028] | +0.23 % / −0.18 % | 13 | −0.039 % | −0.042 % |

- **Typical hold:** 7 candles, about 20 minutes. 61 % of trades are stopped, 32 % reach the target and 7 % close at
  15:15.
- **Exit X2** (out when the LinReg candle turns against the trade): worse.
  - −0.048 % per trade after costs (3,089 trades).
  - Only 18 % winners, with a median hold of 3 candles.
- **Cost stress (0.10 %):** −0.091 % per trade.

**Pre-registered tests (the image, X1, both sides):**

| | After costs | Random entries: median (middle 90 %) | p (needs < 0.05) | P1 | P2 | P3 | Verdict |
|---|---|---|---|---|---|---|---|
| **Both sides (primary)** | −0.041 % | −0.049 % (−0.056 to −0.043) | 0.021 | fail | **pass** | fail | **not validated** |
| Longs | −0.045 % | −0.057 % (−0.066 to −0.047) | 0.018 | | | | |
| Shorts | −0.037 % | −0.042 % (−0.051 to −0.033) | 0.20 | | | | |

- **P2 passes:** the entries are slightly better than random.
- **P1 and P3 fail:** the result is negative after costs, in both years.
- **This pattern has appeared once before.** The CRT + TBS study also found a small real edge (0.01–0.06 %) that
  costs erased.

**What each tool adds** (both sides, X1; difference in mean return per trade after costs, month-resampled interval):

| Comparison | Difference |
|---|---|
| LinReg trigger instead of a plain crossover (A1 − A0) | −0.002 % [−0.012, +0.007] |
| Adding ADX > 20 (A2 − A1) | +0.002 % [−0.002, +0.006] |
| ADX > 25 instead of 20 (A2b − A2) | +0.001 % [−0.004, +0.006] |

- **None excludes zero.**
- **By side:** one comparison barely does, ADX 25 against 20 on longs (+0.008 % [+0.000, +0.015]). That is within
  what nine comparisons give by chance, and far below costs.

## 3. The video's own day
![The rules on 30 October 2026](results/chart_day.png)

On 30 October 2026, the chart's day, the rules took three trades:

| Trade | Entry | Exit | Result before costs |
|---|---|---|---|
| Long | 11:30 | target at 12:57 | +0.31 % |
| Short | 10:33 | stopped | −0.14 % |
| Short | 13:57 | stopped | −0.14 % |

- **Before costs** the day was about flat; **after three costs** it lost.
- **The video's boxes sit at the day's best turns.** Its first long, near 10:45, came while ADX was still below 20, so
  this reading of the rules skipped it. The frame's ADX arrow points at that low.
- **Over two years the ADX filter made no difference** (A1 against A2). Reading it differently would not change the
  verdict.
- **Hand-picked boxes on a past chart are not a test.**

## 4. Money over two years
![Growth of the setup](results/growth_2y.png)

| The image's setup, every trade at full size, after costs | Two years | Worst drawdown |
|---|---|---|
| Longs | −29.4 % | −30.6 % |
| Shorts | −27.1 % | −27.4 % |
| Both, half the capital on each side | −28.3 % | −28.5 % |
| Nifty 50, buy and hold | +5.1 % | −15.6 % |

## 5. Facts, evidence, hypotheses, recommendations
**Facts** (this test):
- **Before costs:** on 3-minute Nifty candles over the last two years, the setup earned +0.009 % per trade, about 2
  points, over 1,620 trades.
- **Against random entries:** that is slightly better than random entries (p = 0.021).
- **After costs:** it lost in both years.
- **The tools:** the LinReg candles and the ADX filter changed nothing compared with a plain EMA 9/20 crossover.

**Evidence** (this repository): this is the thirteenth intraday setup tested.
- **Before costs:** all have earned within a few hundredths of a percent per trade.
- **The two with a detectable edge** (CRT + TBS and this one) were still far below costs.

**Hypothesis:** short-term momentum on Nifty after EMA and LinReg signals is real but tiny, worth a point or two. The
cost of a round trip, about 12 points, is several times larger. Scalping it cannot pay.

**Recommendations:**
- **Do not trade this setup,** on futures or by buying options.
  - **Futures:** the edge is a sixth of the cost.
  - **Options:** at-the-money weekly options need about 5 points per trade just to cover time decay and costs.
- **Shorter timeframes make it worse, not better.** At 3 minutes the stop is about 25 points and costs are half the
  risk. Results like the video's come from choosing which trades to show.
- **Keep the effort on the daily oversold system,** where moves are large relative to costs.

## 6. Assumptions and limits
- **The rules are inferred from one frame of a video.** The spoken rules may differ: for example "ADX rising" instead
  of "ADX above 20", or a different stop. The arms show that the main alternatives give the same result.
- **Price and execution:**
  - P&L is measured on the Nifty index as a stand-in for futures within the day; the futures basis changes little
    intraday.
  - Fills are at the next candle's open, with stops and targets at their level or at the open on a gap.
  - Everything is flat by 15:15.
- **Cost:** 0.05 % per round trip is a realistic all-in figure for Nifty futures. A cost below about 0.01 % would be
  needed to break even, which no retail account has.
- **Two years is one market path.** You asked for this window only.

## 7. Reproduce
Run from the repository root.

1. Get the 3-minute data. This needs the token and is a read-only fetch:

```bash
python research/linreg_scalp/data_prep.py
```

2. Run the checks:

```bash
python research/linreg_scalp/check_lrs.py > research/linreg_scalp/results/checks_output.txt
```

3. Run the study:

```bash
python research/linreg_scalp/study_lrs.py > research/linreg_scalp/results/study_output.txt
```

4. Draw the charts:

```bash
python research/linreg_scalp/charts_lrs.py
```

**Outputs** in `results/`:
- `summary.csv`, `info_tests.csv` and `null_means.csv`;
- `money.csv` and `paths.csv`;
- `trades_all.csv.gz`;
- `data_check.csv`;
- the three charts.

## Deviations from the pre-registration
- **None in the rules or tests.**
