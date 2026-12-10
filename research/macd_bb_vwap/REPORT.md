# MACD + Bollinger + VWAP (intraday trend setup): two-year backtest

*Research date: 10 December 2026. Data: Upstox 5-minute bars, 10 December 2024 to 9 December 2026 (494 regular
sessions): 40 large caps, and front-month Nifty and Bank Nifty futures, which carry the volume that VWAP needs. The
rules and pass criteria were fixed before any test: [PREREGISTRATION.md](PREREGISTRATION.md) (commit cb2930d).*

> **Correction, 10 December 2026 (later the same day).** The index-futures numbers below were recomputed after a data
> defect was found.
> - **The defect:** for the April 2025 contracts, Upstox's expired-instruments API returns a second 5-minute series
>   shifted by one minute (09:16, 09:21, ...) and a bar stamped 03:30, mixed in with the normal bars.
> - **Sessions affected:** 16 Nifty sessions (27 March – 23 April 2025) and 35 Bank Nifty sessions (27 February – 23
>   April 2025) had interleaved bars.
> - **The fix:** only the 09:15-aligned bars are kept. These match Upstox's 1-minute data aggregated to 5 minutes
>   exactly.
> - **What changed:** the futures results moved slightly towards zero. The stock results and every verdict are
>   unchanged.

## Verdict
**Not validated. Do not trade it.** Both pre-registered cells fail (the image's long setup on stocks and on index
futures), and so does the short mirror.

1. **Before costs, the setup earns about zero.**
   - Stocks: +0.001 % per trade (17,755 long trades) and +0.002 % (19,396 short).
   - Index futures: +0.000 % (949 long) and +0.004 % (851 short), under half a basis point.
   - After costs, stocks lose −0.10 % per trade (0.10 % cost) and index futures −0.05 % (0.05 % cost).
2. **The three tools add nothing to each other.**
   - MACD crossovers alone, MACD + VWAP, MACD + middle band and the full setup all land within 0.01 % of each other per
     trade.
   - The full setup did no better than random entries made when price was already above VWAP and the middle band
     (p = 0.92 stocks, 0.61 futures, long).
3. **Trades are short and mostly lose.**
   - The median trade lasts 25–30 minutes, and only 21–25 % of trades win.
   - The average win (+0.43 % stocks, +0.24 % futures) is about twice the average loss, which is not enough to beat
     costs.
4. **In money:** about one trade per instrument per day turned zero edge into steady losses. Over two years:

   | | Long | Short |
   |---|---|---|
   | Stocks | −35.6 % | −37.9 % |
   | Index futures | −21.0 % | −17.8 % |

   Nifty futures bought and held made +4.8 %.

![Return per trade, every arm](results/per_trade.png)

## 1. What was tested
| Image | Rule |
|---|---|
| "Bullish candle closes above middle band (20)" | close > open and close > the 20-bar middle band (simple average, TradingView's Bollinger default; the image's "20 EMA" label tested as a sensitivity) |
| "MACD bullish crossover (above zero or rising)" | MACD(12, 26, 9) crosses above its signal line on that bar, with MACD above zero or rising |
| "Price is above VWAP" | close above session VWAP (from 09:15) |
| Entry | the next 5-minute open, signals 09:30–14:30; one position per instrument at a time |
| Exit | **the image's rule (X1):** the next open after the first close below the middle band or VWAP, or a MACD bearish crossover; otherwise 15:15. X2: VWAP or MACD only. |

- **Short side:** the exact mirror, reported as secondary; the image shows only longs.
- **No stop-loss,** because the image gives none.

**Instruments and costs:**
- Stocks: the 40 large caps with 5-minute history, at 0.10 % per round trip (0.20 % stress).
- Index futures: front-month Nifty and Bank Nifty futures, at 0.05 % (0.10 % stress).
  - Contracts come from Upstox's expired-instruments API, plus the live December 2026 contracts.
  - Two expired contracts have no vendor data, so their sessions used the next month: NIFTY December 2024 (10–24
    December 2024) and BANKNIFTY March 2025 (27 February – 26 March 2025).
  - The April 2025 contracts come with a duplicate, one-minute-shifted series; only the 09:15-aligned bars are used
    (see the correction above).

**Arms:**
- **A0:** MACD crossover only.
- **A1:** MACD + VWAP.
- **A2:** MACD + middle band.
- **A3:** all three, the image's setup.
- **A3e:** A3 with an EMA-20 middle band.

**Checks passed before results** (`results/checks_output.txt`):
- **K1:** MACD, middle band and VWAP against independent loops.
- **K2:** every one of 988 index-sessions mapped to the right front-month contract.
- **K3:** no look-ahead: 38,278 trades were identical when the data were cut at random times (39,174 before the
  correction).
- **K4:** exits correct on 5 hand-built cases.
- **K5:** listed trades checked by hand.

## 2. Results (the image's exit, X1)
| | Trades | A day per instrument | Winners | Before costs | After costs [95 % interval] | Avg win / loss | Held (5-min bars) | First year | Second year |
|---|---|---|---|---|---|---|---|---|---|
| **Stocks, image's setup, long** | **17,755** | 0.90 | 22 % | **+0.001 %** | **−0.099 % [−0.109, −0.090]** | +0.43 % / −0.25 % | 6 | −0.094 % | −0.105 % |
| Stocks, image's setup, short | 19,396 | 0.98 | 23 % | +0.002 % | −0.098 % [−0.108, −0.089] | +0.39 % / −0.24 % | 6 | −0.104 % | −0.093 % |
| Stocks, MACD only, long | 42,388 | 2.15 | 17 % | −0.000 % | −0.100 % [−0.104, −0.095] | +0.32 % / −0.19 % | 1 | −0.098 % | −0.102 % |
| **Index futures, image's setup, long** | **949** | 0.96 | 21 % | **+0.000 %** | **−0.050 % [−0.062, −0.037]** | +0.24 % / −0.13 % | 5 | −0.060 % | −0.038 % |
| Index futures, image's setup, short | 851 | 0.86 | 25 % | +0.004 % | −0.046 % [−0.062, −0.030] | +0.22 % / −0.14 % | 5 | −0.035 % | −0.060 % |
| Index futures, MACD only, long | 2,110 | 2.14 | 18 % | −0.001 % | −0.051 % [−0.056, −0.045] | +0.17 % / −0.10 % | 1 | −0.059 % | −0.043 % |

**Other arms and variants:**
- **MACD + VWAP and MACD + middle band:** before costs, between −0.002 % and +0.005 % per trade everywhere.
- **EMA-20 middle band (A3e):** stocks +0.000 % (long) and +0.002 % (short); futures −0.000 % and +0.002 %.
- **The looser exit X2:** stocks +0.002 % (both sides); futures +0.001 % (long) and +0.005 % (short).
- **Cost stress (0.20 % stocks, 0.10 % futures):** stocks −0.20 % per trade; futures −0.10 %.

**Pre-registered tests (image's setup, X1):**

| | After costs | Random entries in the same state: median (middle 90 %) | p (needs < 0.025) | Verdict |
|---|---|---|---|---|
| Stocks, long (primary) | −0.099 % | −0.096 % (−0.100 to −0.091) | 0.92 | not validated |
| Index futures, long (primary) | −0.050 % | −0.048 % (−0.058 to −0.038) | 0.61 | not validated |
| Stocks, short | −0.098 % | −0.096 % (−0.100 to −0.092) | 0.85 | not validated |
| Index futures, short | −0.046 % | −0.050 % (−0.061 to −0.040) | 0.24 | not validated |

- **P1 (positive after costs) and P3 (positive in both years) fail in every cell.**
- **The image's conditions add almost nothing.** Against MACD crossovers alone, the full setup improved results by
  0.000–0.004 % per trade.
- **One comparison out of twelve has an interval that excludes zero:** on index-futures shorts, adding the middle-band
  condition to MACD + VWAP added 0.004 % (interval +0.000 % to +0.009 %). That is far below costs and well within what
  one test in twelve can produce by chance.

## 3. Money over two years
![Growth of the setups](results/growth_2y.png)

| | Two years | Worst drawdown |
|---|---|---|
| Nifty futures, buy and hold (front month, rolls ignored) | +4.8 % | |
| Index futures, image's setup: long / short | −21.0 % / −17.8 % | −21.8 % / −17.9 % |
| Stocks, image's setup: long / short | −35.6 % / −37.9 % | −35.6 % / −37.9 % |

## 4. Facts, evidence, hypotheses, recommendations
**Facts** (this test):
- Over the last two years, the image's setup earned about zero per trade before costs on 40 large caps (+0.001 %) and
  on Nifty and Bank Nifty futures (+0.000 %).
- After realistic costs it lost on every instrument, side and year.

**Evidence** (this and nine earlier intraday studies in this repository: EMA pullback on 15-minute bars, VWAP +
Keltner, VWAP + RVOL, VWAP + CVD, Volume Profile + VWAP, Volume Profile + FVG, extreme VWAP distance, OI + CPR + EMA
20, CRT + TBS on hourly candles):
- Intraday indicator rules on liquid Indian stocks and index futures have earned about zero per trade before costs,
  typically within ±0.02 %.
- Combining more indicators reduces the number of trades but does not create an edge. MACD, a 20-bar average and VWAP
  all summarise the same recent prices.

**Hypothesis:** at a 5-minute horizon these markets are close to efficient for public price and volume indicators. An
edge, if one exists, would have to come from information or costs that these rules do not use.

**Recommendations:**
- **Do not trade this setup**, and do not add a fourth indicator to "fix" it. The additions tested here changed nothing.
- **Stop backtesting intraday indicator combinations from social-media posts.** Ten in a row have shown the same
  result.
- **Put effort where there is some evidence:** the daily oversold system in its paper test. Any further research
  should look at daily or longer horizons, where costs are small relative to moves.

## 5. Assumptions and limits
- **Execution:**
  - entries and exits at the next 5-minute open after the signal bar;
  - no stop-loss, as in the image;
  - everything flat by 15:15, before the closing session that changed in 2026.
- **Futures:**
  - front month: the nearest expiry after each session;
  - two blocks of sessions used the next month because of missing vendor data;
  - indicators were computed on each contract's own bars, with at least 10 days of warm-up.
- **Universes:**
  - 40 large caps, today's names, so survivorship is possible;
  - Nifty and Bank Nifty futures.
- **Costs:** stocks 0.10 % and futures 0.05 % per round trip; no taxes.
- **Two years is one market path.** You asked for this window only.

## 6. Reproduce
Run from the repository root.

1. Get the futures data. This needs the token and is a read-only fetch; the stock data comes from `research/vp_fvg`:

```bash
python research/macd_bb_vwap/data_prep.py
```

2. Run the checks:

```bash
python research/macd_bb_vwap/check_mbv.py > research/macd_bb_vwap/results/checks_output.txt
```

3. Run the study:

```bash
python research/macd_bb_vwap/study_mbv.py > research/macd_bb_vwap/results/study_output.txt
```

4. Draw the charts:

```bash
python research/macd_bb_vwap/charts_mbv.py
```

**Outputs** in `results/`:
- `summary.csv`, `info_tests.csv` and `null_means.csv`;
- `portfolio.csv` and `paths.csv`;
- `futures_plan.csv`;
- `trades_A3_X1.csv.gz`;
- the two charts.

`trades_all.parquet` holds every arm's trades and is gitignored.

## Deviations from the pre-registration
- **None in the rules or tests.**
- **Data correction (10 December 2026):**
  - The futures loader now drops the duplicate, one-minute-shifted bars that Upstox returns for the April 2025
    contracts.
  - The checks, study and charts were rerun.
  - Index-futures numbers changed as shown above; the stock results and verdicts did not.
