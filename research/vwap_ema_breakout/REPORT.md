# Nifty VWAP + EMA 9/20 breakout ("CALL BUY"): two-year backtest

*Research date: 10 December 2026.*
- **Data:** Upstox 5-minute bars, 10 December 2024 to 9 December 2026 (494 regular sessions).
  - Front-month Nifty futures for the signals and the futures trade.
  - The Nifty 50 index for the at-the-money strike.
  - Nifty weekly options for the option trade.
- **Pre-registration:** the rules and pass criteria were fixed before any test, in
  [PREREGISTRATION.md](PREREGISTRATION.md) (commit 926c7e8).

## Verdict
**Not validated. Do not trade it, on futures or on options.** Both pre-registered cells fail all three tests: the
image's call setup on Nifty futures and as at-the-money call buys. The put mirror fails too.

1. **On futures the setup earns nothing; as a call buy it loses.**

   | The image's setup (exit X1) | Trades | Before costs | After costs [95 % interval] | Random entries, median | p |
   |---|---|---|---|---|---|
   | Nifty futures, long | 552 | +0.003 % | −0.047 % [−0.064, −0.031] | −0.057 % | 0.08 |
   | At-the-money calls (% of premium) | 551 | −0.89 % | −1.39 % [−3.13, +0.22] | −0.84 % | 0.75 |

   - **Before costs,** +0.003 % is about 0.75 Nifty points a trade.
   - **The calls did worse than buying calls at random times** and holding them just as long.
2. **None of the image's rules adds anything.**
   - **VWAP and EMA 9 > 20:** these filters changed the futures result by +0.004 % per trade.
   - **"Volume rising":** −0.003 %.
   - **RSI:** every breakout that passed the other rules already had RSI above 50.
   - **Waiting for the next candle to hold:** +0.010 % on futures [−0.001, +0.019] and −0.23 % on calls
     [−1.23, +0.74]; no interval excludes zero.
3. **The arithmetic of buying calls.** A call moves about 87 times the futures move in percent, and loses about 1.2 %
   of its premium on a typical half-hour hold when the future does not move.
   - **To break even after a 0.5 % cost,** the future has to rise about 0.019 % per trade (roughly 5 Nifty points).
   - **This setup delivers +0.003 %.**
4. **In money, over two years:**

   | | Calls / long | Puts / short |
   |---|---|---|
   | ₹10,000 of premium on every signal | −₹76,718 (551 trades) | −₹1,370 (533 trades) |
   | Futures, every trade at full size | −22.9 % | −16.5 % |

   The Nifty 50 index rose 5.3 % over the same two years.

![Return per trade, every arm](results/per_trade.png)

## 1. What was tested
**The image:** "NIFTY Intraday की बेस्ट रणनीति" (the best Nifty intraday strategy), a "Beginner Friendly Setup" on
5-minute candles with VWAP, EMA 9, EMA 20, volume and RSI 14 on the chart.

| The image's "CALL BUY" rule | Test rule (front-month Nifty futures, 5-minute candles) |
|---|---|
| "NIFTY VWAP के ऊपर हो" (above VWAP) | close above the session VWAP (from 09:15, futures volume) |
| "9 EMA, 20 EMA के ऊपर हो" (9 EMA above 20 EMA) | EMA 9 above EMA 20 |
| "हरी कैंडल पिछले हाई को तोड़े" (a green candle breaks the previous high) | a green candle that closes above the highest high of the 12 candles before it (the last hour) |
| "Volume बढ़ रहा हो" (volume rising) | the candle's volume above the average of the 5 before it |
| "अगली कैंडल में ब्रेकआउट टिके" (the breakout holds on the next candle) | the next candle also closes above that high |
| Entry (not given) | the open of the candle after that, for breakout candles from 09:30 to 14:30 |
| Stop, target, exit (not given) | **X1 (primary):** stop at the breakout candle's low, target 2 × the risk. **X2:** the same stop; exit after a close below VWAP or an EMA 9 cross below EMA 20. Both close by 15:15. |

**Problems in the image itself:**
- **The index has no volume.** VWAP and "volume rising" cannot be computed on the Nifty 50 index, so charts that show
  them use Nifty futures. The signals here come from front-month futures.
- **No stop, target or exit, and no option details.** These were fixed in advance (above and section 6). The result
  depends on them; the verdict held for both exits.
- **RSI 14 is on the chart, but no rule uses it.** A test arm added "RSI above 50": it changed no trade.
- **The put side is cut off.** It was tested as the mirror image.
- **"EMA systems":** your message mentions several; this image has one pair, EMA 9 and EMA 20.

**The two trades** for every signal:
- **Futures:** one front-month Nifty future, cost 0.05 % of notional per round trip (0.10 % stress).
- **Options:** the at-the-money call (put for the mirror), bought at the entry candle's open and sold when the
  futures trade closes.
  - **Strike:** the Nifty 50 index at entry, rounded to 50.
  - **Expiry:** the nearest weekly expiry after the session; on expiry days, next week's.
  - **Cost:** 0.5 % of premium per round trip (1.0 % stress), for brokerage, STT, exchange charges, GST, stamp duty
    and the bid-ask spread.

**Arms:**

| Arm | Rule |
|---|---|
| A0 | a breakout that holds, no filters |
| A1 | + VWAP and EMA 9 > 20 |
| **A2** | + volume rising: **the image** |
| A2n | the image, entering one candle earlier without waiting for the hold |
| A2p | the image with "previous high" = the previous candle's high |
| A3 | the image + RSI above 50 (identical to A2) |

**Checks passed before results** (`results/checks_output.txt`):
- **K1, indicators:** VWAP, EMAs, RSI, the 12-candle high/low and the volume average all match step-by-step loops.
  This includes the corrected April 2025 contract.
- **K2, signals:** correct on hand-built cases (each condition in turn, the time limits), on 40 random series and on
  all of the real data.
- **K3, no look-ahead:** the data were cut at 6 random times. 21,397 finished futures trades and 5,710 option trades
  were identical.
- **K4, exits and option prices:**
  - 14,299 futures trades (stops, targets, gaps, signal and time exits) matched a candle-by-candle loop.
  - 60 random option trades were re-priced from the raw files: expiry, strike, buy and sell all matched.
  - The random-entry tables reproduce the trades' prices.
- **K5, trades by hand:** listed trades were checked against the candles and the option prices.

**A data correction came first.** Preparing this study exposed a vendor quirk in Upstox's expired-instruments data.
- **The quirk:** for the April 2025 contracts, the API also returns a duplicate 5-minute series shifted by one minute.
- **The fix:** checked against 1-minute data, only the 09:15-aligned bars are kept. This was committed on its own as
  81fb349.
- **Effect on the MACD + Bollinger + VWAP study:** its index-futures results moved slightly towards zero (+0.011 % to
  +0.000 % per trade before costs). Its report now carries a dated correction; its verdict is unchanged.
- **Effect on the OI + CPR study:** none.

## 2. Results (exit X1)
| | Trades | A session | Winners | Before costs | After costs [95 % interval] | Avg win / loss | Held (candles) | First year | Second year |
|---|---|---|---|---|---|---|---|---|---|
| **Futures, long (the image)** | **552** | 1.12 | 32 % | **+0.003 %** | **−0.047 % [−0.064, −0.031]** | +0.20 % / −0.17 % | 6 | −0.054 % | −0.039 % |
| Futures, short (mirror) | 534 | 1.08 | 39 % | +0.017 % | −0.033 % [−0.048, −0.020] | +0.19 % / −0.18 % | 6 | −0.034 % | −0.033 % |
| **Calls (the image)** | **551** | 1.12 | 34 % | **−0.89 %** | **−1.39 % [−3.13, +0.22]** | +21.7 % / −13.2 % | 6 | −2.28 % | −0.42 % |
| Puts (mirror) | 533 | 1.08 | 39 % | +0.47 % | −0.03 % [−1.58, +1.43] | +23.1 % / −15.1 % | 6 | −0.74 % | +0.63 % |

- **Units:** option returns are in % of the premium paid (median ₹147 for calls, ₹130 for puts).
- **Intervals** resample calendar months.
- **How trades end:**
  - On futures, 60 % of the image's trades are stopped, 25 % reach the target and 15 % close at 15:15.
  - The stop is close: 0.12 % below the entry at the median.

**Pre-registered tests (the image's setup, X1):**

| | After costs | Random entries: median (middle 90 %) | p (needs < 0.025) | P1 | P2 | P3 | Verdict |
|---|---|---|---|---|---|---|---|
| **Futures, long (primary)** | −0.047 % | −0.057 % (−0.070 to −0.045) | 0.08 | fail | fail | fail | **not validated** |
| **Calls (primary)** | −1.39 % | −0.84 % (−2.16 to +0.47) | 0.75 | fail | fail | fail | **not validated** |
| Futures, short (mirror) | −0.033 % | −0.041 % (−0.054 to −0.026) | 0.19 | | | | |
| Puts (mirror) | −0.03 % | −0.51 % (−1.91 to +1.10) | 0.31 | | | | |

- **The random entries:**
  - Futures runs use the same stop and target distances.
  - Option runs buy the at-the-money option at a random candle (09:40–14:40) and hold it as long as the trade.
- **P1 (positive after costs, interval above zero), P2 (beats random entries) and P3 (positive in both years)** fail in
  both primary cells.

**What each rule adds** (X1; difference in mean return per trade after costs, month-resampled interval):

| | Futures, long | Futures, short | Calls | Puts |
|---|---|---|---|---|
| VWAP + EMA filters (A1 − A0) | +0.004 % [−0.003, +0.012] | +0.007 % [−0.000, +0.015] | −0.16 % [−0.99, +0.65] | +0.42 % [−0.25, +1.10] |
| Volume rising (A2 − A1) | −0.003 % [−0.013, +0.006] | +0.002 % [−0.003, +0.007] | −0.50 % [−1.46, +0.33] | +0.09 % [−0.53, +0.67] |
| Waiting for the hold (A2 − A2n) | +0.010 % [−0.001, +0.019] | +0.005 % [−0.009, +0.017] | −0.23 % [−1.23, +0.74] | −0.40 % [−1.76, +0.88] |
| RSI above 50 (A3 − A2) | 0 (same trades) | 0 | 0 | 0 |

No interval excludes zero.

**Other results:**
- **The other arms (futures, long, before costs):**
  - no filters +0.002 %;
  - VWAP + EMA +0.006 %;
  - without waiting −0.007 %;
  - previous candle's high +0.002 %.
- **Exit X2** (out on a close below VWAP or an EMA cross):
  - futures long +0.001 % before costs and −0.049 % after;
  - calls −1.41 % before costs and −1.91 % after.
- **Put cells:** a few were positive after costs. The best was puts with exit X2: +0.56 % per trade, interval
  −1.35 % to +2.45 %. None has an interval that excludes zero, and one positive cell in a few dozen is what chance
  produces.
- **Cost stress (0.10 % futures, 1.0 % of premium options):**
  - futures long −0.097 % per trade;
  - calls −1.89 %;
  - puts −0.53 %.

## 3. Why buying calls loses more than the futures
![Call returns against futures returns](results/option_leverage.png)

- **Leverage and drag:** across the 551 call trades, the call's return ≈ 87 × the futures return − 1.17 %. For puts,
  ≈ 93 × − 1.09 % (puts are cheaper, so the multiple is higher).
  - **The 87×:** leverage. A ₹147 at-the-money call moves about half as many points as a ₹25,000 future.
  - **The −1.2 %:** what a typical half-hour hold loses when the future goes nowhere. That is time decay plus the
    spread inside the candles' prices, before the 0.5 % cost.
- **Break-even:** the future must therefore rise about 0.019 % per trade, roughly 5 Nifty points, before costs on the
  futures. This setup averaged +0.003 %.
- **Leverage cuts both ways:** an average call win was +21.7 % and an average loss −13.2 %. With 34 % winners, that
  nets to a loss.
- **Days to expiry (descriptive, after costs):**

  | Days to expiry | Calls | Puts |
  |---|---|---|
  | 1–2 | −5.6 % per trade (154 trades) | +0.9 % (117) |
  | 3–5 | +0.5 % (182) | −0.4 % (179) |
  | 6 or more | +0.0 % (215) | −0.2 % (237) |

  The two sides do not agree. This looks like noise around a zero edge, amplified near expiry, not a usable pattern.
- **Approximation in the option exits:**
  - When the futures stop or target is hit inside a candle, the option is sold at that candle's close.
  - Measured on futures, the same approximation costs 0.001 % (long) and 0.004 % (short) per trade.
  - That is about 0.1 % and 0.4 % of premium, too small to change any conclusion.

## 4. Money over two years
![Growth of the setups](results/growth_2y.png)

| | Two years | Worst drawdown |
|---|---|---|
| Nifty 50 index (price only) | +5.3 % | |
| Futures, long (the image), every trade at full size | −22.9 % | −23.7 % |
| Futures, short (mirror) | −16.5 % | −17.5 % |
| Calls, ₹10,000 of premium per signal (₹55.1 lakh bought in all) | −₹76,718 | −₹1,02,471 |
| Puts, ₹10,000 per signal (₹53.3 lakh in all) | −₹1,370 | −₹34,795 |

About one trade a session, each giving away its costs, adds up. Even before costs the calls were down, because of
time decay.

## 5. Facts, evidence, hypotheses, recommendations
**Facts** (this test):
- **On futures:** over the last two years, the image's call setup earned +0.003 % per trade before costs on Nifty
  futures (552 trades).
- **On options:** the same signals traded as at-the-money weekly calls lost 0.89 % of premium per trade before costs
  and 1.39 % after. That is worse than buying calls at random times.
- **The rules:** neither the VWAP/EMA filters, the volume condition, waiting for the next candle nor RSI changed the
  result measurably.

**Evidence:**
- **This repository:** this is the twelfth intraday test. All twelve earned about zero per trade before costs, on
  stocks, index futures and now options.
- **Outside it:** SEBI's study of individual traders in equity F&O found that 93 % lost money over FY22–FY24, about ₹2
  lakh each on average including costs
  ([SEBI press release, 23 September 2024](https://www.sebi.gov.in/media-and-notifications/press-releases/sep-2024/updated-sebi-study-reveals-93-of-individual-traders-incurred-losses-in-equity-fando-between-fy22-and-fy24-aggregate-losses-exceed-1-8-lakh-crores-over-three-years_86906.html)).

**Hypothesis:**
- **No signal:** at a 5-minute horizon, public price and volume indicators carry no usable information about Nifty's
  next move.
- **Option buying makes it worse:** it turns that zero edge into a steady loss through time decay and costs, with
  large swings on the way.

**Recommendations:**
- **Do not trade this setup**, as calls, puts or futures, and do not add filters to rescue it. None of the image's
  filters mattered.
- **A rule of thumb for any intraday option-buying idea:** test the signal on futures first.
  - If it cannot beat roughly 0.02 % per trade before costs there, about 5 Nifty points, buying at-the-money weekly
    options on it will lose.
  - No setup tested here came close.
- **Stop testing intraday indicator setups from social media.** Twelve in a row have shown the same thing. Put the
  effort into the daily oversold system in its paper test.

## 6. Assumptions and limits
- **Signals:** they come from front-month Nifty futures, because the index has no volume.
  - **Rolls:** each contract's indicators use its own bars, so a roll never mixes two contracts.
  - **The December 2024 gap:** that contract has no vendor data, so 10–24 December 2024 use January 2025.
- **"Previous high":**
  - The main reading is the highest high of the last 12 candles. The previous candle's high was also tested; the
    result was the same.
  - "Volume rising" means above the average of the previous 5 candles.
- **Option fills:**
  - Buys are at the option candle's open; sells are at its open or close (section 3).
  - Candle prices are traded prices, so the spread is only partly in them. The 0.5 % cost covers the rest for an
    ordinary size; one lot at a time costs nearer 0.6–0.7 %.
- **Expiry:** the nearest weekly expiry after the session, so no same-day (expiry-day) options were bought. The 26
  December 2024 expiry has no vendor data, and its sessions used the next one.
- **Coverage:** one call trade (9 March 2026) and one put trade (25 September 2025) had no downloaded contract at
  their strike and were skipped.
- **Execution:**
  - one position at a time per side;
  - everything flat by 15:15, before the closing session that changed in 2026.
- **Two years is one market path.** You asked for this window only.

## 7. Reproduce
Run from the repository root. The data come from earlier studies, and no new data was fetched:
- futures: `research/macd_bb_vwap/data_prep.py`;
- index and options: `research/oi_cpr/data_prep.py`.

1. Run the checks:

```bash
python research/vwap_ema_breakout/check_veb.py > research/vwap_ema_breakout/results/checks_output.txt
```

2. Run the study:

```bash
python research/vwap_ema_breakout/study_veb.py > research/vwap_ema_breakout/results/study_output.txt
```

3. Draw the charts:

```bash
python research/vwap_ema_breakout/charts_veb.py
```

**Outputs** in `results/`:
- `summary.csv`, `info_tests.csv` and `null_means.csv`;
- `money.csv` and `paths.csv`;
- `option_details.csv` and `exit_approximation.csv`;
- `trades_A2_futures.csv` and `trades_A2_options.csv`;
- the three charts.

`trades_all.parquet` holds every arm's trades and is gitignored.

## Deviations from the pre-registration
- **None in the rules or tests.**
- **Added after the results, descriptive only:**
  - the days-to-expiry split;
  - the break-even arithmetic.
- **A code fix for check K3:** the futures loader now skips contracts with no bars before a truncation cut. It has no
  effect on full-data results.
