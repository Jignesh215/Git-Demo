# CRT + TBS (Candle Range Theory + Turtle Body Soup): two-year backtest

*Research date: 10 December 2026. Data: Upstox daily candles (210 F&O stocks, Nifty 50, Nifty Bank) and hourly candles
built from 5-minute bars (40 large caps, Nifty 50, Nifty Bank), 10 December 2024 to 9 December 2026. The rules and
pass criteria were fixed before any test: [PREREGISTRATION.md](PREREGISTRATION.md) (commit ecdf482).*

## Verdict
**Not validated. Do not trade it.** All four pre-registered cells fail (daily and hourly, long and short), and every
version loses money after costs.

1. **It is not "high-probability".** Only 33–41 % of trades win, and the target (the far end of the range) is reached
   in 20–27 % of them.
2. **The pattern's timing is slightly better than random, but by far too little.**
   - Entries timed by CRT + TBS did better than random entries with the same stop and target by:
     - +0.03 % (daily long), +0.06 % (daily short) and +0.02 % (hourly short) per trade;
     - statistically clear thanks to 12,000+ trades each.
   - The round-trip cost is 0.30 % for delivery and 0.10 % intraday. After costs:

     | | Long | Short |
     |---|---|---|
     | Daily | −0.40 % | −0.24 % |
     | Hourly | −0.11 % | −0.09 % |

   - Even at a 0.10 % futures cost, the daily short loses −0.04 % per trade.
3. **The "body inside" (TBS) condition adds nothing.**
   - Daily, TBS and plain CRT differ by +0.003 % to +0.014 % per trade, within noise.
   - Hourly they are the same trades: each hourly candle opens where the last one closed, so the body is always inside.
4. **In money:** equal slices across the stocks, one-candle trades, two years:

   | | Long | Short |
   |---|---|---|
   | Daily | −21.5 % | −12.7 % |
   | Hourly | −30.5 % | −23.9 % |

   Buy-and-hold of the same 210 stocks made +17.9 % over the same period.

**About the image:** Facebook labels it "AI content", and its title still contains what reads like an image-generation
prompt ("Handwritten in Black Pen with a Blue Highlight Stroke Below"). It gives no rules at all, so the standard
definitions of CRT and TBS from the trading community were tested.

![Return per trade](results/per_trade.png)

## 1. What was tested
| Concept | Rule |
|---|---|
| CRT range | Candle 1's high and low |
| Sweep, "liquidity grab" | Candle 2 trades below candle 1's low (long setup) without also going above its high |
| CRT confirmation | Candle 2 closes back inside candle 1's range |
| TBS, Turtle Body Soup | Candle 2's open is also inside the range: only the wick pokes out |
| Entry | The open of candle 3 (the "delivery" candle of the three-candle model) |
| Stop | Candle 2's extreme (the sweep low for longs) |
| Target | The far end of candle 1 (its high for longs) |
| Time exit | **X1: the close of candle 3 (primary).** X2: up to 5 days (daily) or 15:15 (hourly). |

- **Short side:** the exact mirror.
- **One position per stock at a time.**
- **Timeframes and universes:**
  - daily candles of 210 F&O stocks, plus Nifty and Bank Nifty;
  - hourly candles of 40 large caps, plus Nifty and Bank Nifty (six per session, 09:15–15:15, all three candles in
    one session).
- **Costs:** 0.30 % daily (delivery), 0.10 % hourly (intraday) and 0.05 % on indices.
- **Not tested:** the image's other labels (BOS, MSS, FVG, supply and demand zones). They have no fixed definition, and
  FVG retests already failed in `research/vp_fvg`.

**Checks passed before results** (`results/checks_output.txt`):
- **K1:** pattern detection on 10 hand-built cases.
- **K2:** hourly candles equal their 5-minute bars (100 random candles).
- **K3:** no look-ahead: 8,546 trades were identical when the data were cut at random times.
- **K4:** exits match a step-by-step version on 1,200 random cases.
- **K5:** listed trades were checked by hand.

## 2. Results, stocks (exit X1, at the close of candle 3)
| | Trades | Winners | Target reached | Before costs | After costs [95 % interval] | Profit factor | First year | Second year |
|---|---|---|---|---|---|---|---|---|
| Daily CRT, long | 14,850 | 36 % | 26 % | −0.114 % | −0.414 % [−0.471, −0.355] | 0.45 | −0.422 % | −0.406 % |
| **Daily CRT + TBS, long** | **12,658** | 35 % | 25 % | **−0.104 %** | **−0.404 % [−0.455, −0.351]** | 0.45 | −0.406 % | −0.402 % |
| Daily CRT, short | 15,563 | 41 % | 27 % | +0.060 % | −0.240 % [−0.303, −0.166] | 0.63 | −0.192 % | −0.292 % |
| **Daily CRT + TBS, short** | **12,164** | 41 % | 27 % | **+0.063 %** | **−0.237 % [−0.305, −0.161]** | 0.63 | −0.192 % | −0.286 % |
| Hourly CRT, long | 12,939 | 33 % | 20 % | −0.013 % | −0.113 % [−0.121, −0.104] | 0.40 | −0.113 % | −0.113 % |
| **Hourly CRT + TBS, long** | **12,914** | 33 % | 20 % | **−0.013 %** | **−0.113 % [−0.121, −0.104]** | 0.40 | −0.113 % | −0.112 % |
| Hourly CRT, short | 11,888 | 36 % | 20 % | +0.008 % | −0.092 % [−0.101, −0.084] | 0.47 | −0.096 % | −0.088 % |
| **Hourly CRT + TBS, short** | **11,855** | 36 % | 20 % | **+0.008 %** | **−0.092 % [−0.101, −0.084]** | 0.47 | −0.096 % | −0.088 % |

**Other exits and costs:**
- **Holding longer (X2)** changed little:
  - daily CRT + TBS: long −0.418 %, short −0.226 % per trade;
  - hourly to 15:15: long −0.119 %, short −0.091 %.
- **At a 0.10 % futures cost,** daily CRT + TBS made −0.204 % (long) and −0.037 % (short) per trade.

**Pre-registered tests (CRT + TBS, X1):**

| | After costs | Random entries, same stop and target: median (middle 90 %) | p (needs < 0.0125) | P1 | P2 | P3 | Verdict |
|---|---|---|---|---|---|---|---|
| Daily, long | −0.404 % | −0.433 % (−0.449 to −0.414) | 0.003 | no | yes | no | not validated |
| Daily, short | −0.237 % | −0.297 % (−0.316 to −0.277) | < 0.001 | no | yes | no | not validated |
| Hourly, long | −0.113 % | −0.119 % (−0.122 to −0.114) | 0.016 | no | no | no | not validated |
| Hourly, short | −0.092 % | −0.110 % (−0.114 to −0.105) | < 0.001 | no | yes | no | not validated |

**What the tests show:**
- **The timing contains a small, real piece of information.** Stops placed at the swept extreme were hit somewhat less
  often than stops at the same distance on random days.
- **It is worth 0.01–0.06 % per trade.** That is a fraction of any realistic cost, so P1 (positive after costs) and P3
  (positive in both years) fail everywhere.

**Why longs lose even before costs (post-hoc check):**
- These trades run from candle 3's open to its close.
- Across the 210 stocks in these two years, the average open-to-close move was −0.051 % a day, while the overnight move
  was +0.089 %. Indian stocks made their gains overnight in this period.
- So longs that skip the overnight hold start with a headwind and shorts with a tailwind.
- The random-entry comparison already allows for this, because it uses the same days and holding rule.

## 3. Indices (descriptive; 0.05 % cost)
| | Daily long | Daily short | Hourly long | Hourly short |
|---|---|---|---|---|
| CRT + TBS trades | 88 | 76 | 646 | 630 |
| Before costs | +0.025 % | −0.003 % | +0.000 % | +0.005 % |
| After costs | −0.025 % | −0.053 % | −0.050 % | −0.045 % |

Nifty and Bank Nifty behave like the stocks: about zero before costs.

## 4. Money over two years
![Growth of the portfolios](results/growth_2y.png)

| | Two years | Worst drawdown |
|---|---|---|
| Buy and hold, same 210 stocks / 40 large caps | +17.9 % / +9.3 % | −17.3 % / −12.7 % |
| Daily CRT + TBS: long / short | −21.5 % / −12.7 % | −21.6 % / −13.5 % |
| Hourly CRT + TBS: long / short | −30.5 % / −23.9 % | −30.5 % / −23.9 % |

## 5. Facts, evidence, hypotheses, recommendations
**Facts** (this test):
- Over the last two years, CRT + TBS lost money after costs on daily and hourly candles, long and short, on stocks and
  indices.
- Its win rate was 33–41 %.
- Its timing beat random entries with the same stop and target by only 0.01–0.06 % per trade.

**Evidence** (this and the earlier studies in this repository):
- Sweep-and-reclaim levels carry a little real information.
- So did the VWAP, volume-profile, FVG and EMA patterns tested before.
- In each case the information is worth a few hundredths of a percent per trade, far less than the cost of trading it.

**Hypotheses** (not tested here):
- Instruments with much lower costs could keep part of the small edge, for example index futures traded at a very low
  per-order cost.
- The daily short side is the one closest to break-even at a futures cost (−0.04 %).
- Any such test would need its own pre-registration.

**Recommendations:**
- **Do not trade CRT + TBS.** Be wary of the Telegram channel promoting it: the image is AI-generated and shows no
  rules or results.
- **Treat "high-probability" claims as unproven until you see the win rate, the average win and loss, and the costs.**
  Here the win rate was 33–41 %.
- **Keep effort on the daily oversold system now in its paper test.**

## 6. Assumptions and limits
- **Definitions:** the image gives no rules. CRT and TBS follow the common definitions, which were fixed before any
  test. Discretionary refinements (BOS, MSS, FVG entries, supply and demand zones) were not tested.
- **Execution:**
  - entries at the open of candle 3; stops and targets at their levels, or at the open on a gap;
  - a stop and a target in one candle count as the stop.
- **Universes:**
  - daily: 210 current F&O stocks;
  - hourly: 40 large caps (the ones with 5-minute history);
  - today's names, so survivorship is possible.
- **Hourly candles:** built from 5-minute bars, 09:15–15:15. The closing-auction period is not used.
- **Costs:** delivery 0.30 %, intraday 0.10 %, index futures 0.05 %; no taxes.
- **Two years is one market path.** You asked for this window only.

## 7. Reproduce
Run from the repository root.

1. Get the data. Only Bank Nifty's 5-minute bars are fetched; this needs the token and is a read-only fetch:

```bash
python research/crt_tbs/data_prep.py
```

2. Run the checks:

```bash
python research/crt_tbs/check_crt.py > research/crt_tbs/results/checks_output.txt
```

3. Run the study:

```bash
python research/crt_tbs/study_crt.py > research/crt_tbs/results/study_output.txt
```

4. Draw the charts:

```bash
python research/crt_tbs/charts_crt.py
```

**Outputs** in `results/`:
- `summary.csv`, `info_tests.csv` and `null_means.csv`;
- `portfolio.csv` and `paths.csv`;
- `trades_TBS_X1_stocks.csv`;
- the two charts.

`trades_all.parquet` holds every trade and is gitignored.

## Deviations from the pre-registration
- **None in the rules or tests.**
- **One check fixed before any result was read:** a hand-built test candle reached the target, so its expected exit was
  wrong. The engine was right.
- **One post-hoc check, labelled as such:** the open-to-close and overnight drift.
