# Next week's Nifty (14–18 December 2026): what 29 years of data can and cannot predict

*Pre-registered in [`PREREGISTRATION.md`](PREREGISTRATION.md) (commit 154a61a) before any signal was compared with a
following week's return. Data: Upstox, read-only. Written 11 December 2026 after the close. Friday's official daily
candle is published overnight, so the inputs use a provisional close: Nifty **25,921.80** (post-close bar) and VIX
**14.85**. They will be replaced when published.*

## 1. The forecast
**Direction: no reliable edge.**
- The honest probability of an up week is about **57 %**, the base rate. Nifty closed higher in 56.5 % of the 1,510
  weeks since 1998, and in 57.0 % of weeks over 2019–2026.
- The average week gained 0.25 %, about +65 points at today's level.
- Under the pre-registered rule, no up or down call can be made:
  - none of the 37 signals was confirmed on 2019–2026;
  - neither model beat the base rate.

**Range: known well.**

| Next Friday's close (18 Dec) | Range | Historical share of weeks inside, 2010–2026 |
|---|---|---|
| ±1 standard deviation implied by VIX | **25,380 – 26,464** (±542 points) | 77 % |
| ±1 SD, VIX scaled to the moves that actually happened (× 0.88) | 25,443 – 26,400 (±478) | — |
| ±2 standard deviations | 24,837 – 27,006 (±1,084) | 97 % |
| Tuesday 15 Dec expiry, at-the-money straddle | 25,623 – 26,177 (±277) | — |

**What this week's readings lean towards.** These are unconfirmed signals; none is validated.

| Reading at Friday's close | Its historical up-week share | Status |
|---|---|---|
| Friday rose **+0.79 %** (top third of last-day moves) | 61.8 % (477 weeks) | Passed 1998–2018; same direction after 2018, not confirmed |
| Friday rose **1.05 ATR** from open to close, a strong close | 64.7 % (85 weeks, 2022–2026) | Exploratory |
| Next week is **not** a month-start week | 53.7 % (1,163 weeks) | Passed 1998–2018; same direction after 2018, not confirmed |
| Daily RSI(2) 64.5 and Bollinger %B 0.72 (middle thirds) | 57.5 % and 55.7 % | Neutral |
| December | 61.9 % (126 weeks) | No month effect (p = 0.64) |
| India VIX 14.85 (35th percentile since 2009) | 56.0 % | Not confirmed |
| Trend: 7 % above the 50-day SMA, MACD and Supertrend up, ADX +25 | about 57–60 % | No predictive value in any test |
| **Composite models (not validated)** | M1 **51.6 %**, M2 **46.9 %** | Neither beat the base rate after 2018 |

**Option positioning for the 15 December expiry** (after Friday's close; untested context):
- largest put OI at **25,500** and **25,700**;
- largest call OI at **26,000** and **26,500**;
- put-call OI ratio 1.11.

**Bottom line.**
- Next week's direction is close to a coin weighted 57/43 towards up.
- A strong Friday adds a little to that and a non-month-start week takes a little away. Neither effect is reliable.
- What can be estimated is the range: about 25,400 to 26,450 in three weeks out of four.

![Next week's range](results/next_week_range.png)

## 2. What was tested
- **Data:**
  - 1,510 weeks of Nifty 50 since 1998 (data from 1995 for warm-up);
  - India VIX since 2009;
  - NIFTYBEES volume since 2002, as a volume proxy (the index has none).
- **Samples:** every signal was first tested on 1998–2018 (1,096 weeks). Only the survivors could be confirmed on
  2019–2026 (414 weeks), which played no part in the discovery.
- **37 signals in five families:**
  - **Calendar:** month start, short week, monthly expiry week, month of year.
  - **Trend:** 1–52-week returns, 50/200-day SMA, EMA 20/50, weekly MACD, ADX, Supertrend, 52-week high, streaks.
  - **Oscillators:** RSI 14 and 2, Bollinger %B daily and weekly, return z-score.
  - **Volatility and speed:** ATR, realised volatility and its acceleration, weekly range, close location, last day's
    return, VIX level, VIX change, VIX minus realised volatility, VIX percentile.
  - **Volume:** OBV, MFI, volume ratio, close vs weekly VWAP.
- **Tests:**
  - each signal's rank against next week's return, with Newey–West standard errors;
  - a false-discovery correction across all 37 (at q = 0.10);
  - confirmation required the same sign with p < 0.05 on the unseen years.
- **Models:** two walk-forward logistic models (M1 price only, M2 everything), refitted each January on earlier data
  only, scored against the plain up-week rate.

**Cannot be tested:**
- bid/ask and order-book history (Upstox keeps candles only);
- option OI and PCR exist only from December 2024, about 105 weeks: enough to look at, not to confirm.

## 3. Results: no signal survived
| Hypothesis (set before the test) | Result |
|---|---|
| H1: at most 2 of 37 signals confirmed | **0 confirmed.** 4 passed discovery; none passed holdout. |
| H2: no model beats the base rate | **Supported.** Brier skill +0.5 % (M1, p = 0.38) and −2.0 % (M2). |
| H3: VIX overstates realised weekly moves | **Supported.** Realised moves were 0.88 × implied. |

**The four signals that passed 1998–2018** kept the same direction after 2018, but with roughly half the strength,
which is not enough to confirm in 8 years:

| Signal | 1998–2018: next-week up-share, low vs high third | p, 1998–2018 (passed the correction) | 2019–2026: low vs high third | p one-sided, 2019–2026 |
|---|---|---|---|---|
| Last day's (Friday's) return | 47.7 % → 62.0 % | 0.0006 | 52.4 % → 61.3 % | 0.18 |
| Next week starts a month (no → yes) | 53.3 % → 66.3 % | 0.0005 | 54.9 % → 64.2 % | 0.12 |
| Bollinger %B daily | 50.4 % → 63.7 % | 0.003 | 54.2 % → 58.9 % | 0.32 |
| RSI(2) daily | 49.6 % → 60.4 % | 0.004 | 53.5 % → 64.0 % | 0.22 |

**What this means:**
- **All four point the same way: strength continues into the next week.** A strong Friday, a high %B or a high RSI(2)
  was followed by a stronger week, not a reversal. This is the opposite of the usual "overbought" reading.
- **The month-start effect has an Indian mechanism:** SIP and salary flows arrive in the first days of each month.
  It is the most plausible of the four. Even so, in 2019–2026 the extra up-rate is about 9 points, inside what chance
  produces in 95 month-start weeks.
- **India VIX level came closest to the reverse pattern.** Higher VIX was followed by better weeks in both periods
  (p = 0.054 in discovery, 0.046 one-sided in holdout), but it failed the discovery correction.
- **Everything traders usually rely on for direction had no measurable predictive value for the next week:**
  MACD, ADX, Supertrend, moving averages, 52-week highs, OBV, MFI, VWAP, volume, the calendar month and the expiry
  week.

![Signal scoreboard](results/signal_scoreboard.png)

![The four signals](results/faded_signals.png)

## 4. Results: the models
| On 2019–2026 (414 weeks) | Base rate (always "up") | M1, price signals | M2, all signals | Buy and hold |
|---|---|---|---|---|
| Accuracy | 57.0 % | 57.5 % | 54.8 % | — |
| AUC (0.5 = no skill) | — | 0.557 | 0.527 | — |
| Brier skill vs base rate | 0 | +0.5 % (p = 0.38) | −2.0 % (p = 0.84) | — |
| Weekly long/short on the call, total return | — | +90 % | +57 % | **+142 %** |
| Sharpe ratio | — | 0.57 | 0.43 | **0.75** |

Neither model beat the base rate significantly. Trading their weekly calls long/short lost to simply holding Nifty.

![Models](results/model_holdout.png)

## 5. The range is the forecastable part
| VIX at week end, 2010–2026 | Weeks | Realised ÷ implied move | Inside ±1 SD | Inside ±2 SD | Median weekly move |
|---|---|---|---|---|---|
| All | 883 | 0.88 | 76.7 % | 97.4 % | 1.31 % |
| Low (9.2–14.5) | 295 | 0.92 | 74.9 % | 97.0 % | 1.02 % |
| Mid (14.5–18.4), **now: 14.85** | 296 | 0.90 | 77.4 % | 97.3 % | 1.29 % |
| High (18.4–70.4) | 292 | 0.86 | 77.7 % | 98.0 % | 1.69 % |

- **VIX overstates the typical weekly move by 10–14 %.** This is the premium option sellers collect.
- **It still caught 97 % of weeks inside ±2 SD.** The remaining 3 % are the large losses that a seller must survive.
  This is the same trade-off measured in the Nifty Alpha Edge study.

## 6. Exploratory: intraday speed, option OI, futures OI (too short to confirm)
| Measure (sample) | Low third | Middle | High third | Rank correlation, p |
|---|---|---|---|---|
| Friday open-to-close ÷ ATR (2022–26, 255 weeks) | 48.2 % up | 54.1 % | **64.7 %** (now: 1.05) | 0.10, p = 0.05 |
| Friday last-hour return (2022–26) | 52.4 % | 48.8 % | **64.3 %** (now: +0.12 %) | 0.10, p = 0.07 |
| Overnight gaps over the week (2022–26) | 49.4 % (now) | 51.8 % | 65.9 % | 0.06, p = 0.46 |
| Put-call OI ratio (Dec 2024–Dec 2026, 105 weeks) | 45.7 % | 57.1 % | 45.7 % (now: 1.11) | 0.05, p = 0.42 |
| Weekly PCR change | 62.9 % | 35.3 % | 48.6 % | −0.02, p = 0.94 |
| Distance to largest call OI above spot | 42.9 % | 45.7 % | 60.0 % (now: +2.2 %) | 0.17, p = 0.07 |
| Distance to largest put OI below spot | 54.3 % | 37.1 % | 57.1 % (now: 1.6 %) | 0.03, p = 0.55 |
| Futures OI build-up state (102 weeks) | long build-up 55.6 % · short build-up 43.8 % · short covering 51.6 % · long unwinding 47.6 % | | | |

- The intraday measures repeat the confirmed-in-discovery finding that a strong close leads into a stronger week.
- PCR and OI walls showed nothing usable in two years. Treat "support at the put wall" as folklore until more data
  exists.

## 7. All signals at Friday's close (11 Dec 2026)
`results/forecast_inputs.csv` lists every signal's value, its percentile since 1998 and the historical up-share of
its third. The main readings:
- **Trend up:**
  - 13-week return +10.8 % (79th percentile);
  - 7.0 % above the 50-day SMA (88th) and 8.0 % above the 200-day (66th);
  - weekly MACD histogram 91st percentile; weekly ADX +24.6; Supertrend up;
  - 1.7 % below the 52-week high;
  - two up weeks in a row.
- **Not stretched:** daily RSI(14) 62, weekly RSI(14) 66, RSI(2) 65, %B 0.72.
- **Calm:**
  - ATR 1.30 % (37th percentile);
  - 20-day realised volatility 16.1 %;
  - VIX 14.85 sits below realised volatility, at the 10th percentile of that gap.
- **ETF OBV rising** (88th percentile).

## 8. How a trader should use this
- **Facts:**
  - Weekly direction in Nifty has been close to a 57/43 coin for 29 years.
  - None of the standard indicators, nor 37 of them combined, improved on that out of sample.
- **Evidence, weak:** strength tends to continue into the next week after a strong close and in month-start weeks.
  Both are unconfirmed; next week has the first and not the second.
- **Recommendations:**
  - Do not size positions on a directional view for next week. Plan around the range (±480–540 points for one SD).
  - Use the expiry and VIX levels to price risk.
  - If you want to pursue the continuation effects, test them forward on paper as fixed rules for at least a year.
    Each was confirmed in direction but not in strength.

## 9. Notes
- **Calendar inputs for 14–18 December** come from the exchange holiday list (Upstox `/v2/market/holidays`): a
  5-day week, with Christmas on 25 December the only December holiday. It holds no month start and no monthly expiry;
  the monthly expiry is Tuesday 29 December.
- **Data defects handled before testing:**
  - close-only 1995 data, so tests start in 1998;
  - three duplicated VIX days in 2015 and one NIFTYBEES day; the last row is kept.
- **Option chain** read after Friday's close for the 15 December expiry (`option_chain_2026-12-15_snapshot.csv`). Its
  bid/ask values are current only.

## 10. Reproduce
```bash
python research/nifty_weekly/data_nw.py
```

```bash
python research/nifty_weekly/features_nw.py && python research/nifty_weekly/study_nw.py
```

```bash
python research/nifty_weekly/charts_nw.py
```
`data_nw.py` needs `UPSTOX_ACCESS_TOKEN` (read-only market data). Results are in `results/`: `signal_tests.csv`,
`signal_thirds.csv`, `model_scores.csv`, `holdout_predictions.csv`, `vix_calibration.csv`, `exploratory.csv`,
`forecast.csv`, `forecast_inputs.csv` and `forecast_oi_context.csv`.
