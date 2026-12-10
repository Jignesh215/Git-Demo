# Volume Profile + Fair Value Gap (FVG): two-year backtest

*Research date: 10 December 2026. Data: Upstox 5-minute and daily candles, 10 December 2024 to 9 December 2026. The
rules and pass criteria were fixed before any test: [PREREGISTRATION.md](PREREGISTRATION.md) (commit 6c768cd).*

## Verdict
**Not validated. Do not trade it, intraday or swing.** All four pre-registered cells fail: intraday and swing, long and
short.

1. **Intraday (15-minute bars):** the image's setup makes about +0.01 % to +0.02 % per trade before costs.
   - Long +0.013 % and short +0.019 %, over 1,424 and 1,552 trades.
   - After the 0.10 % round-trip cost it loses −0.087 % and −0.081 % per trade, in both years. The 95 % intervals lie
     wholly below zero.
2. **The volume profile adds nothing intraday.**
   - The profile filter changed the result per trade by −0.01 % long and −0.003 % short against plain FVG retests.
   - The profile target changed it by +0.02 % and +0.01 %.
   - Every interval includes zero.
3. **Swing (daily bars):**
   - Long lost −0.60 % per trade over 154 trades, worse than 92 % of random-entry runs with the same stop and target.
   - Short broke even (+0.01 %, 126 trades) with a very wide interval: −0.8 % in the first year, +0.8 % in the second.
4. **Trading every intraday FVG retest is expensive.** About 16,000 trades per side lost roughly a third of the money in
   two years (−32 % long, −29 % short), almost all of it costs.

This matches every intraday entry rule tested earlier on these 40 stocks: VWAP + Keltner, VWAP + RVOL, VWAP + CVD and
Volume Profile + VWAP. Each found about 0.01 % per trade before costs, against a 0.10 % cost.

![Return per trade, every arm](results/per_trade.png)

## 1. What was tested
The image gives four steps but no timeframe, stop, size or exact levels. I turned each step into a fixed rule:

| Image | Rule |
|---|---|
| Volume profile, "HVN (Value Area)" | Built from 5-minute candles over a rolling window ending at FVG candle 1 (intraday: 375 bars, about 5 sessions; swing: 60 sessions). 24 rows over the window's range; value area 70 %; HVN = a row with at least 0.7 × the busiest row's volume. |
| Key VP level | Candle 1 closes inside the value area. |
| FVG confirmation | A three-candle gap (candle 3's low above candle 1's high, candle 2 up), with candle 3 closing above the value area. |
| Entry on FVG retest | A buy limit at the top of the gap, when price comes back to it. |
| Stop | Below candle 1's low. |
| Trade with trend, "next VP/LVN" | Target: the next high-volume row above, or the top of the profile. There must be at least 1:1 reward to risk; with no level above, the target is 2 × the risk. |
| Time limit | Intraday: flat at 15:15. Swing: at most 20 sessions. |

**Short side:** the exact mirror.

**Comparisons that isolate the profile:**
- **A0:** every FVG retest, no profile, 2 × risk target.
- **A1b:** the profile filter with a 2 × risk target.
- **A1:** the full setup from the image.

**Data and costs:**
- 40 large-cap NSE stocks, the only ones with 5-minute history to build a profile. Index candles carry no volume.
- Costs, round trip: intraday 0.10 % (0.20 % stress); swing 0.30 % for delivery (0.10 % futures sensitivity).

**Checks passed before results** (`results/checks_output.txt`):
- profiles add up to their volume, and a hand-built profile gives the right value area;
- no look-ahead: 3,841 trades were identical when the data were cut at random times;
- fill and exit logic correct on 8 hand-built bar sequences;
- the vectorised exits match a step-by-step version on 2,000 random cases;
- the RELIANCE trades were checked by hand.

## 2. Intraday results (15-minute bars, 0.10 % cost)
| | Trades | Winners | Before costs | After costs [95 % interval] | Profit factor | Exits: stop / target / 15:15 | First year | Second year |
|---|---|---|---|---|---|---|---|---|
| Every FVG retest, long | 16,003 | 38 % | +0.005 % | −0.095 % [−0.112, −0.078] | 0.66 | 43 / 15 / 42 % | −0.095 % | −0.095 % |
| VP filter, 2R target, long | 1,987 | 38 % | −0.005 % | −0.105 % [−0.138, −0.077] | 0.64 | 38 / 12 / 50 % | −0.096 % | −0.114 % |
| **VP + FVG (image), long** | **1,424** | 38 % | **+0.013 %** | **−0.087 % [−0.132, −0.046]** | 0.67 | 39 / 10 / 51 % | −0.056 % | −0.119 % |
| Every FVG retest, short | 16,520 | 40 % | +0.015 % | −0.085 % [−0.102, −0.067] | 0.68 | 42 / 17 / 41 % | −0.090 % | −0.079 % |
| VP filter, 2R target, short | 2,099 | 40 % | +0.013 % | −0.087 % [−0.122, −0.053] | 0.68 | 40 / 13 / 47 % | −0.108 % | −0.067 % |
| **VP + FVG (image), short** | **1,552** | 38 % | **+0.019 %** | **−0.081 % [−0.116, −0.048]** | 0.69 | 43 / 11 / 45 % | −0.118 % | −0.048 % |

**What the trades look like:**
- The image's long setup risked 0.55 % on average to aim for a profile target 1.43 % away.
- Only 10 % of trades reached the target. Half were still open at 15:15 and closed there; 39 % were stopped out.
- The setups are frequent: about one valid long or short setup per stock every four sessions. About 60 % got the
  retest fill.

**Against random entries (P2).** Random entries in the same stocks, with the same stop and target distances:
- Long: random entries averaged −0.111 % after costs (middle 90 %: −0.131 % to −0.088 %); the setup made −0.087 %.
  That is p = 0.046, short of the pre-set p < 0.025.
- Short: p = 0.27.
- Even taken at face value, the edge over random entry is about 0.02 % per trade, a quarter of the cost.

## 3. Swing results (daily bars, 0.30 % cost)
| | Trades | Winners | Before costs | After costs [95 % interval] | Profit factor | First year | Second year | At 0.10 % cost |
|---|---|---|---|---|---|---|---|---|
| Every FVG retest, long | 969 | 35 % | −0.01 % | −0.31 % [−0.86, +0.21] | 0.85 | −0.34 % | −0.27 % | −0.11 % |
| VP filter, 2R target, long | 264 | 36 % | +0.12 % | −0.18 % [−0.86, +0.41] | 0.91 | −0.18 % | −0.17 % | +0.02 % |
| **VP + FVG (image), long** | **154** | 34 % | **−0.30 %** | **−0.60 % [−1.32, +0.04]** | 0.73 | −0.43 % | −0.82 % | −0.40 % |
| Every FVG retest, short | 951 | 33 % | −0.22 % | −0.52 % [−1.09, +0.01] | 0.75 | −0.92 % | −0.11 % | −0.32 % |
| VP filter, 2R target, short | 227 | 36 % | −0.23 % | −0.53 % [−1.62, +0.41] | 0.77 | −1.50 % | +0.45 % | −0.33 % |
| **VP + FVG (image), short** | **126** | 41 % | **+0.31 %** | **+0.01 % [−1.15, +1.09]** | 1.00 | −0.81 % | +0.80 % | +0.21 % |

**Notes:**
- **Trade size:** swing trades risk about 3.4 % to aim for about 7 %. Most end at the stop (52–61 %).
- **Few trades:** the daily setup is rare (126–154 trades across 40 stocks in two years), so the intervals are wide.
- **Against random entries:**
  - The long setup was worse than 92 % of random-entry runs (p = 0.92).
  - The short setup's break-even beat the random median (−0.23 %), but p = 0.26 is far from significant, and the two
    years point in opposite directions.
- **Profile components:** one comparison came out significant. On the long side the profile target did worse than a
  plain 2 × risk target: −0.42 % per trade [−0.80, −0.05]. On the short side it did better: +0.54 % [−0.06, +1.11].
  Eight such comparisons were made, so one interval excluding zero is what chance alone would often produce.

## 4. Money over two years (equal slices across the 40 stocks; idle money earns nothing)
![Growth of the portfolios](results/growth_2y.png)

| | Two years | Worst drawdown |
|---|---|---|
| Buy and hold, same 40 stocks | +9.3 % | −12.7 % |
| Intraday VP + FVG, long / short | −3.0 % / −3.1 % | −3.1 % / −3.1 % |
| Intraday, every FVG retest, long / short | −31.7 % / −29.4 % | −32.1 % / −30.2 % |
| Swing VP + FVG, long / short | −2.3 % / +0.1 % | −2.7 % / −2.1 % |
| Swing, every FVG retest, long / short | −7.8 % / −12.2 % | −10.2 % / −14.3 % |

## 5. Facts, evidence, hypotheses, recommendations
**Facts** (this test):
- Over the last two years, on 40 large caps, the image's setup lost money after costs in every version.
- The volume profile did not improve FVG retests.

**Evidence** (this study and four earlier ones in this repository: VWAP + Keltner, VWAP + RVOL, VWAP + CVD and Volume
Profile + VWAP):
- Intraday entry rules on these stocks earn about 0.01–0.02 % per trade before costs.
- That is close to zero and a tenth of a realistic round-trip cost.
- No rule tested so far has changed that.

**Hypotheses:**
- **Why it fails.** FVG retests are too common to carry information. In these two years there were about 2.8
  intraday FVG setups per stock per session, counting long and short, and 1.6 retests filled. Even with the profile
  conditions there were about 0.25.
- **Why the image looks convincing.** It shows one hand-picked case drawn after the fact.
- **The swing short result is not evidence.** It would need many more trades before it could be taken seriously.

**Recommendations:**
- **Do not trade this setup** on these timeframes.
- **Stop testing intraday entry patterns on 15- and 5-minute bars of large caps.** Five studies agree that, at 0.10 %
  per round trip, the cost is the problem, not the entry.
- **If you trade intraday at all, the cost itself is the lever.** Smaller order counts, futures instead of cash and
  fewer, larger moves matter more than any entry pattern.
- **Keep effort on the daily oversold system now in its paper test.** Its forward record will decide whether it
  is worth real money.

## 6. Assumptions and limits
- **The profile is an approximation from 5-minute candles,** not trade-by-trade data. The row count, value-area share
  and HVN threshold are the common charting defaults, fixed in advance. A tick-built profile could put levels in
  slightly different places.
- **Limit fills are assumed whenever price touches the level.** Real limit orders sometimes miss, so this flatters the
  setup. Stops and targets inside one bar are resolved conservatively (stop first).
- **Universe:** 40 large caps only, today's names, so survivorship is possible.
- **Indices could not be tested,** because their candles carry no volume.
- **Session end:**
  - From 3 August to 4 December 2026, continuous trading ended at 15:15, with a closing print at about 15:29.
  - From 7 December, trading ran to 15:30, with the print at about 15:38.
  - Intraday trades here close by 15:15 on every day.
- **Costs:**
  - intraday 0.10 % (sell-side STT, exchange and other charges, brokerage at ₹1 lakh an order, about 0.01 % slippage
    a side);
  - swing 0.30 % (delivery);
  - no taxes.
- **Two years is one market path.** You asked for this window only.

## 7. Reproduce
Run from the repository root.

1. Get the data. This needs the token; it is a read-only fetch:

```bash
python research/vp_fvg/data_prep.py
```

2. Run the checks:

```bash
python research/vp_fvg/check_vpfvg.py > research/vp_fvg/results/checks_output.txt
```

3. Run the study:

```bash
python research/vp_fvg/study_vpfvg.py > research/vp_fvg/results/study_output.txt
```

4. Draw the charts:

```bash
python research/vp_fvg/charts_vpfvg.py
```

**Outputs** in `results/`:
- `summary.csv`, `info_tests.csv` and `null_means.csv`;
- `portfolio.csv` and `paths.csv`;
- `trades_A1.csv` (the image's setup);
- the two charts.

`trades_all.parquet` holds every arm's trades and is gitignored.

## Deviations from the pre-registration
- **No changes to rules or tests.**
- **Two check expectations were corrected before any result was read.** The engine was right in both cases:
  - a hand-built value area: rows 9–11, not 10–12;
  - a case where one bar both reaches the target and touches the limit. The pre-registered rule says such an order is
    cancelled.
