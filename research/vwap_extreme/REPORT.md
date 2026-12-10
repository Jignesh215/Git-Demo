# Extreme distance from VWAP (mean reversion): two-year backtest

*Research date: 10 December 2026. Data: Upstox 5-minute and daily candles, 10 December 2024 to 9 December 2026. The
rules and pass criteria were fixed before any test: [PREREGISTRATION.md](PREREGISTRATION.md) (commit f7ff78e).*

## Verdict
**Not validated. Do not trade it, intraday or positional.** All four pre-registered cells fail: intraday and
positional, long and short.

1. **Intraday (5-minute bars, session VWAP):** the image's setup makes −0.011 % (long) and −0.006 % (short) per trade
   before costs.
   - That is over 4,915 and 4,198 trades.
   - After the 0.10 % cost it loses −0.111 % and −0.106 % per trade, in both years. The 95 % intervals lie wholly
     below zero.
2. **Positional (daily bars, 20-day VWAP):** most trades win, but the setup still loses.
   - Long: 57 % of trades win, yet the average trade loses −0.52 % after costs. The average win is +1.9 %; the average
     loss is −3.7 %.
   - Short: 62 % win, average −0.09 %.
3. **The confirmations add nothing.** Waiting for a reversal candle, and requiring high volume, changed the result per
   trade by −0.13 % to +0.15 %; every interval includes zero.
4. **The timing is no better than random.**
   - Random entries with the same stop and target distances did as well. For intraday shorts they did better: the
     setup was worse than 99.7 % of random runs.
5. **Fading every 2σ stretch intraday destroys capital.** About 72,000 long and 58,000 short trades lost 86 % and 77 %
   of the money in two years, mostly to costs.

The four earlier VWAP studies on these stocks bought pullbacks or breakouts in the direction of the trend: VWAP +
Keltner, VWAP + RVOL, VWAP + CVD and Volume Profile + VWAP. Each made about 0.01 % per trade before costs. Fading the
extremes makes about the same. **On these large caps VWAP carries no edge in either direction.**

![Return per trade, every arm](results/per_trade.png)

## 1. What was tested
The image gives four setup lines and a bullish and a bearish checklist, but no distance, candle, volume rule, stop or
target. Each became a fixed rule:

| Image | Rule |
|---|---|
| Price far from VWAP, overextension | The low of the signal bar or the bar before reached the 2σ band below VWAP. The bands are TradingView's VWAP with standard-deviation bands: σ is the volume-weighted standard deviation of price around VWAP. |
| Intraday VWAP | Session VWAP from 09:15. Signals 10:00–14:40, flat by 15:15. |
| Positional VWAP | A rolling 20-session VWAP with the same bands, on daily bars. |
| Reversal candlestick | An up candle closing above the previous bar's high. |
| High volume | Volume over 1.5 × the median of the same time slot over the last 20 sessions (daily: of the last 20 days). |
| Entry | The next bar's open, if it is still below VWAP. |
| Stop | Below the extreme low, the lower of the two bars' lows. |
| Target | VWAP, the "mean" of mean reversion. It moves bar by bar. |
| Time limit | Intraday: 15:15. Positional: 20 sessions. |

**Short side:** the exact mirror ("rejection or exhaustion" above the upper band).

**Comparisons:**
- **B0:** fade every 2σ stretch.
- **B1:** B0 plus the reversal candle.
- **B2:** B1 plus high volume. This is the image's full setup.

**Universes and costs:**
- Intraday: the 40 large caps with 5-minute history, at 0.10 % cost (0.20 % stress).
- Positional: 210 F&O stocks, at 0.30 % cost for delivery (0.10 % futures sensitivity).

**Checks passed before results** (`results/checks_output.txt`):
- VWAP and σ match independent loops.
- No look-ahead: 19,789 trades were identical when the data were cut at random times.
- RVOL uses only earlier sessions.
- The exit logic is right on 8 hand-built bar sequences.
- The RELIANCE trades were checked by hand.

## 2. Intraday results (5-minute bars, 0.10 % cost)
| | Trades | Winners | Before costs | After costs [95 % interval] | Profit factor | Exits: stop / VWAP / 15:15 | First year | Second year |
|---|---|---|---|---|---|---|---|---|
| Fade every stretch, long | 72,447 | 16 % | −0.011 % | −0.111 % [−0.113, −0.108] | 0.27 | 80 / 18 / 2 % | −0.108 % | −0.113 % |
| + reversal candle, long | 14,556 | 34 % | −0.013 % | −0.113 % [−0.118, −0.108] | 0.38 | 51 / 43 / 6 % | −0.112 % | −0.114 % |
| **+ volume (image), long** | **4,915** | 37 % | **−0.011 %** | **−0.111 % [−0.120, −0.102]** | 0.44 | 47 / 45 / 8 % | −0.109 % | −0.113 % |
| Fade every stretch, short | 57,909 | 18 % | −0.002 % | −0.102 % [−0.105, −0.098] | 0.32 | 77 / 21 / 2 % | −0.104 % | −0.099 % |
| + reversal candle, short | 11,207 | 37 % | +0.000 % | −0.100 % [−0.109, −0.090] | 0.43 | 47 / 47 / 6 % | −0.099 % | −0.100 % |
| **+ volume (image), short** | **4,198** | 39 % | **−0.006 %** | **−0.106 % [−0.119, −0.092]** | 0.46 | 45 / 47 / 8 % | −0.100 % | −0.111 % |

**Why it fails intraday:**
- **VWAP is close.** At entry, VWAP was on average 0.45 % away and the stop 0.33 % away.
- **Reaching VWAP doesn't pay enough.** Trades that reached VWAP made +0.26 % before costs, but they were fewer than
  half of all trades.
- **Win rate:** the average win is +0.24 % and the average loss −0.32 %, so it would need to win 57 % of the time to
  break even. It wins 37 %.
- **Waiting for a wider stretch does not change this.** With a 3σ band (519 and 403 trades), the setup made −0.009 %
  and +0.015 % per trade before costs.

**Against random entries** with the same stop and target distances:
- Long p = 0.60.
- Short p = 0.997: fading upward stretches did worse than random, so stretches up tend to keep going a little
  further.

## 3. Positional results (daily bars, 20-day VWAP, 0.30 % cost)
| | Trades | Winners | Median trade | Before costs | After costs [95 % interval] | Profit factor | First year | Second year | At 0.10 % cost |
|---|---|---|---|---|---|---|---|---|---|
| Fade every stretch, long | 10,519 | 28 % | −0.88 % | +0.03 % | −0.27 % [−0.51, −0.01] | 0.76 | −0.20 % | −0.34 % | −0.07 % |
| + reversal candle, long | 2,155 | 54 % | +0.22 % | −0.09 % | −0.39 % [−0.95, +0.23] | 0.75 | −0.22 % | −0.52 % | −0.19 % |
| **+ volume (image), long** | **569** | **57 %** | **+0.33 %** | −0.22 % | **−0.52 % [−1.00, +0.09]** | 0.68 | −0.53 % | −0.50 % | −0.32 % |
| Fade every stretch, short | 9,862 | 28 % | −0.79 % | +0.09 % | −0.21 % [−0.39, −0.03] | 0.80 | −0.07 % | −0.35 % | −0.01 % |
| + reversal candle, short | 1,868 | 56 % | +0.31 % | +0.06 % | −0.24 % [−0.51, +0.05] | 0.82 | −0.05 % | −0.44 % | −0.04 % |
| **+ volume (image), short** | **324** | **62 %** | **+0.52 %** | +0.21 % | **−0.09 % [−0.50, +0.34]** | 0.93 | +0.02 % | −0.17 % | +0.11 % |

![Positional longs: most trades win, the average loses](results/win_rate_trap.png)

**The win-rate trap:**
- The stop sits at the extreme low, on average 4.7 % below the entry (longs). VWAP is only 2.9 % above.
- Wins are therefore small and losses large: +1.9 % against −3.7 % for longs, and +1.8 % against −3.1 % for shorts.
- Breaking even would need a 66 % win rate for longs and 64 % for shorts. The setup wins 57 % and 62 %.
- A chart of these trades would look convincing: most of them work.

**Against random entries:**
- Long p = 0.39. Random entries with the same stop and target averaged −0.56 %, and the setup made −0.52 %.
- Short p = 0.17.

## 4. Money over two years (equal slices; idle money earns nothing)
| | Two years | Worst drawdown |
|---|---|---|
| Buy and hold: 210 F&O stocks / 40 large caps | +17.9 % / +9.3 % | −17.3 % / −12.7 % |
| Intraday, image setup: long / short | −12.8 % / −10.5 % | −12.8 % / −10.5 % |
| Intraday, fade every stretch: long / short | −86.2 % / −76.6 % | −86.2 % / −76.6 % |
| Positional, image setup: long / short | −1.4 % / −0.1 % | −1.6 % / −0.4 % |
| Positional, fade every stretch: long / short | −12.9 % / −9.1 % | −14.9 % / −11.3 % |

## 5. Facts, evidence, hypotheses, recommendations
**Facts** (this test):
- Over the last two years, the image's setup lost money after costs in all four versions.
- The reversal-candle and volume confirmations did not improve it.
- Its timing was no better than random entries with the same stop and target distances.

**Evidence** (this and four earlier VWAP studies on the same 40 stocks):
- Trading toward VWAP and trading away from it both earn about 0 % per trade before costs.
- On liquid large caps, distance from VWAP is not useful information for timing an entry.

**Hypotheses:**
- **Positional short and futures cost.** The positional short side broke even after costs (+0.11 % per trade at
  futures cost), but it rests on 324 trades with an interval from −0.50 % to +0.34 % at the base cost. Nothing to act
  on.
- **The stop design.** A stop at the extreme low, with VWAP as the target, guarantees small wins and large losses. Any
  version of this idea would need a different exit to stand a chance. That would be a new hypothesis to test on other
  data, not something to tune on these two years.

**Recommendations:**
- **Do not trade this setup.** Ignore its high win rate in the positional version: the average trade loses.
- **Treat any "high win rate" claim with suspicion until you know the average win and the average loss.** This test
  is a clear example.
- **Stop testing VWAP-based intraday entries on these stocks.** Five setups, both continuation and reversion, have all
  found about zero before costs.
- **Keep effort on the daily oversold system now in its paper test.** It is also a mean-reversion idea, but it exits
  on a bounce or after 10 days, with no stop at the extreme. Its forward record will decide whether it is worth real
  money.

## 6. Assumptions and limits
- **Execution:**
  - entries at the next bar's open after the signal;
  - VWAP targets fill at the level when touched;
  - stops fill at the level, or at the open on a gap;
  - a stop and a target in one bar count as the stop (conservative).
- **The bands follow TradingView's standard formula** on typical price. Other band definitions (fixed percentages,
  ATR) were not tested.
- **The volume rule:** "high volume" uses the same relative-volume definition as `research/vwap_rvol` (above 1.5).
- **Universes:**
  - intraday, 40 large caps; positional, 210 F&O stocks;
  - today's names, so survivorship is possible;
  - indices excluded intraday, because their candles carry no volume.
- **Session end:** continuous trading ended at 15:15 from 3 August to 4 December 2026, so intraday trades close by
  15:15 on every day.
- **Costs:** intraday 0.10 %; positional 0.30 %; no taxes.
- **Two years is one market path.** You asked for this window only.

## 7. Reproduce
Run from the repository root. The data comes from `research/vp_fvg/data_prep.py` and `research/ema_system/data_prep.py`.

1. Run the checks:

```bash
python research/vwap_extreme/check_vwapx.py > research/vwap_extreme/results/checks_output.txt
```

2. Run the study:

```bash
python research/vwap_extreme/study_vwapx.py > research/vwap_extreme/results/study_output.txt
```

3. Draw the charts:

```bash
python research/vwap_extreme/charts_vwapx.py
```

**Outputs** in `results/`:
- `summary.csv`, `info_tests.csv` and `null_means.csv`;
- `portfolio.csv` and `paths.csv`;
- `trades_B2.csv`;
- the two charts.

`trades_all.parquet` holds every arm's trades and is gitignored.

## Deviations from the pre-registration
- **None in the rules or tests.**
- **One check script fix before results:** a check picked a stock without enough history; it now skips such stocks.
