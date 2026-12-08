# EMA 20/50/100 Pullback — 15-minute, intraday-only re-test (Jan-2022 → Dec-2026)

*Research date: 2026-12-08 · Data: Upstox Plus (read-only) · Rules frozen before testing:
[PREREGISTRATION_15M_INTRADAY.md](PREREGISTRATION_15M_INTRADAY.md) · Earlier 1H/daily study: [REPORT.md](REPORT.md)*

## Verdict

**Rejected decisively.** On 15-minute bars, trading intraday only (no position after 15:15), the rule loses money in
every variant, every year and both universes. It also loses as a mirrored short.

| Primary spec (ANY touch × trend exit) | Nifty + Bank Nifty | 40 large caps |
|---|---:|---:|
| Trades (≈ per instrument per day) | 1,233 (0.51) | 24,608 (0.51) |
| Win rate | 36.5 % | 36.7 % |
| **Net expectancy per trade** | **−0.054 %** | **−0.124 %** |
| 95 % CI (month-clustered) | −0.083 % to −0.024 % | −0.143 % to −0.103 % |
| Gross expectancy (before any cost) | −0.004 % | −0.024 % |
| Beats random entries in the same trend | 9 % of runs | 0 % of runs |
| Net at stress cost | −0.104 % | −0.224 % |
| Positive calendar years | 0 / 5 | 0 / 5 |
| CAGR / Sharpe / max drawdown | −6.8 % / −1.65 / −32 % | −14.7 % / −5.40 / −54 % |
| **Pre-registered verdict** | **FAIL (0 of 4 criteria)** | **FAIL (0 of 4 criteria)** |

The confidence intervals are entirely below zero, so this is not "no evidence of an edge" but evidence of a reliable loss.

- **The loss is not mainly a cost problem.** Before costs the rule earns roughly zero on indices (−0.004 %/trade) and
  slightly less than zero on stocks (−0.024 %/trade). With zero costs it would still not make money. Real costs then
  turn roughly zero into a steady decline.
- **The signal has no directional information at this horizon.** Long pullbacks, mirrored short pullbacks, random entries
  in the same trend and simply buying every morning all lose about the cost of trading. The entry rule adds nothing.
- **None of the 16 long grid cells is positive, even at base cost.** 9 of 16 are significantly worse than random entry
  (≤ 5th percentile), and none is better.

![15-minute intraday equity](results_15m/equity_15m.png)

---

## 1. What changed vs. the 1H/daily test

| | 1H / daily study | This study |
|---|---|---|
| Bars | 1-hour, daily | **15-minute** (25 per session) |
| Holding | overnight allowed | **intraday only**: entries 09:30–14:45, forced exit at the 15:15 open |
| Period | 2022–2026 (1H), 1996–2026 (1D) | **2022-01-03 → 2026-12-04** (1,214 sessions) |
| Costs (round trip) | idx 0.05 % / stocks 0.10 % | idx 0.05 % / stocks 0.10 % (MIS intraday, lower STT); stress 0.10 % / 0.20 % |
| Rule definitions, exits, universe | — | identical |

Engine checks:
- **No overnight positions:** every trade's entry date equals its exit date.
- **Entry window respected:** all entries fall within 09:30–14:45.
- **Square-off is exact:** all forced exits fill at the 15:15 bar's open.
- **No look-ahead:** truncated data gives identical closed trades.
- **P&L is consistent:** bar-level equity matches compounded trade returns.

## 2. Why intraday is worse than the daily version

1. **There is no drift to ride.** The daily version made money mainly by being long Indian equities while they rose.
   Over 2022–2026 that rise did not happen between 09:30 and 15:15. "Buy at 09:30, sell at 15:15, every day" earned
   about 0.00 % gross per day on indices and about −0.01 % on stocks. The equity return of this period was earned
   overnight and in the opening gap, which an intraday rule cannot hold by construction.
2. **The trend filter means little on 15-minute bars.** EMA100 on 15-minute bars covers about 4 sessions. "Stacked" therefore
   describes a few days of price action, and it flips often.
3. **Costs are large relative to the move.** Average trade length is about 3 hours. Round-trip cost is about 16–17 % of
   the average absolute gross move per trade, enough to turn roughly zero into a reliable loss.

## 3. Trade anatomy (primary long, ANY × X1)

| Exit type | Indices: share / avg net | Stocks: share / avg net |
|---|---:|---:|
| Forced square-off at 15:15 | 58 % / +0.17 % | 59 % / +0.30 % |
| 2×ATR stop | 31 % / −0.43 % | 28 % / −0.88 % |
| Trend exit (EMA20 < EMA50) | 11 % / −0.19 % | 13 % / −0.39 % |

| Entry time | Indices: trades / avg net (t-stat) | Stocks: trades / avg net (t-stat) |
|---|---:|---:|
| 09:30–11:00 | 653 / −0.04 % (−2.1) | 14,686 / −0.12 % (−16.3) |
| 11:00–13:00 | 251 / −0.10 % (−4.3) | 4,995 / −0.14 % (−14.2) |
| 13:00–14:45 | 329 / −0.04 % (−2.7) | 4,927 / −0.12 % (−16.5) |

No time of day rescues the rule. Every bucket is negative and statistically so. Picking the "least bad" window after
the fact would be curve-fitting.

## 4. Year by year (compounded, equal-weight sleeves)

| Year | Idx long | Idx mirrored short | Idx always-long 09:30→15:15 | Stocks long | Stocks mirrored short | Stocks always-long |
|---|---:|---:|---:|---:|---:|---:|
| 2022 | −9.2 % | −0.7 % | −11.6 % | −15.9 % | −9.4 % | −25.2 % |
| 2023 | −6.2 % | −4.8 % | −12.0 % | −13.9 % | −8.7 % | −18.7 % |
| 2024 | −6.5 % | +0.3 % | −16.4 % | −15.5 % | −8.8 % | −27.2 % |
| 2025 | −8.9 % | −12.0 % | −7.4 % | −13.6 % | −14.8 % | −17.1 % |
| 2026 | −1.5 % | −8.4 % | −11.4 % | −11.6 % | −13.1 % | −25.8 % |

## 5. Random-entry test

![15-minute null test](results_15m/null_15m.png)

How to read the stock panels: with ~25,000 trades the random-entry band is very narrow, so even a 0.015 % difference
shows up as the 0th percentile. Two further cautions:
- **The pooled stock percentile is optimistic.** Entries cluster on the same days across stocks, which the null ignores.
- **What matters is the size of the result,** not the percentile: before costs, the rule is at or slightly below zero, like random entry.

## 6. Data quality and limitations

- **Data checks:** 42 instruments × 1,218 sessions, no duplicate bars and no zero or negative prices.
- **Repairs and removals (decided before any result):**
  - 2 rows had open or close outside the high–low range and were repaired.
  - 4 short special sessions were dropped.
  - Post-close 15:30/15:45 prints were removed. These are mainly an index-series artefact (~90 days, mostly 2022); most stocks have 4 such days.
- **Index spot as futures proxy.** Intraday futures track spot closely, but futures have their own bid/ask and occasional
  basis moves. No historical quotes exist, so slippage is assumed (≈ 1 bp/side) and stress-tested at 2×.
- **Survivorship bias.** The 40 stocks are today's large caps. That biases long results upward, which makes the negative result more conclusive.
- **One market environment.** Five years is one environment for intraday behaviour. A different regime could change
  absolute numbers, but there is no evidence of an edge to preserve.

## 7. Recommendation

- **Do not trade this rule intraday on 15-minute bars, long or short.** It fails every pre-registered criterion with
  confidence intervals entirely below zero, and the failure doesn't depend on cost assumptions.
- **Do not search for a "working" parameter set** (other EMA lengths, time windows or stop multiples). With no gross edge in any of the
  16 cells or the mirror, such a search would only find noise and would not survive live trading.
- **For your broader goal of identifying poor trading conditions:**
  - **One condition worth recording:** in 2022–2026, the 09:30–15:15 window has had no directional drift for long-biased
    intraday rules on Indian large caps. Any intraday strategy you run should be judged against that "flat drift plus
    costs" baseline, not against buy-and-hold.
  - **The daily-bar EMA stack** (from the main report) remains the only part of this idea with evidence behind it, as a
    regime feature for your existing strategy. It should be judged on your trade log.

## Reproduce

```bash
export UPSTOX_ACCESS_TOKEN=...      # read-only Analytics token; never commit
cd research/ema_pullback
python fetch_15m.py                  # ~2,650 requests, ~35 min (rate-limited to Upstox's 2,000 / 30 min)
python validate_15m.py
python study_15m.py                  # grid + baselines + 1,000-run nulls, ~1.5 min
python analyze_15m.py
```

## Deviations from the pre-registration

1. Post-close 15:30/15:45 bars were dropped (data hygiene, decided after inspecting bar counts, before any result).

*Note (not a deviation):* the stock stress cost is 0.20 % here vs 0.25 % in the overnight study, because intraday equity
pays no delivery STT. This was fixed in the addendum before testing.

## Appendix — all intraday cells (base cost unless noted)

| Universe | Entry | Exit | Trades | Trades/day/instr. | Win % | Net exp./trade | 95% CI (month-clustered) | Pctile vs random | Exp. @ stress cost | Sharpe | Max DD |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| Nifty+BankNifty | TrendOnly-intraday | - | 1433 | 0.60 | 43% | -0.046% | -0.083% to -0.009% | – | – | -1.19 | -33% |
| Nifty+BankNifty | AlwaysLong-intraday | - | 2404 | 1.00 | 47% | -0.050% | -0.082% to -0.016% | – | – | -1.18 | -52% |
| Nifty+BankNifty | ANY | X1 | 1233 | 0.51 | 36% | -0.054% | -0.083% to -0.024% | 9% | -0.104% | -1.65 | -32% |
| Nifty+BankNifty | ANY | X2 | 1239 | 0.52 | 39% | -0.065% | -0.092% to -0.038% | 2% | -0.115% | -2.09 | -34% |
| Nifty+BankNifty | T20 | X1 | 995 | 0.41 | 38% | -0.051% | -0.082% to -0.020% | 25% | -0.101% | -1.42 | -26% |
| Nifty+BankNifty | T20 | X2 | 1005 | 0.42 | 39% | -0.063% | -0.092% to -0.036% | 6% | -0.113% | -1.93 | -29% |
| Nifty+BankNifty | T50 | X1 | 616 | 0.26 | 38% | -0.065% | -0.102% to -0.029% | 5% | -0.115% | -1.52 | -19% |
| Nifty+BankNifty | T50 | X2 | 611 | 0.25 | 39% | -0.075% | -0.111% to -0.040% | 2% | -0.125% | -1.83 | -21% |
| Nifty+BankNifty | T100 | X1 | 350 | 0.15 | 34% | -0.061% | -0.104% to -0.017% | 18% | -0.111% | -1.18 | -11% |
| Nifty+BankNifty | T100 | X2 | 349 | 0.15 | 40% | -0.082% | -0.126% to -0.038% | 3% | -0.132% | -1.47 | -14% |
| Nifty+BankNifty | ANY-MirrorShort | X1 | 938 | 0.39 | 37% | -0.056% | -0.094% to -0.018% | 30% | -0.106% | -1.12 | -25% |
| 40 large caps | TrendOnly-intraday | - | 27539 | 0.57 | 40% | -0.109% | -0.136% to -0.082% | – | – | -3.62 | -54% |
| 40 large caps | AlwaysLong-intraday | - | 48077 | 1.00 | 45% | -0.106% | -0.137% to -0.074% | – | – | -2.66 | -73% |
| 40 large caps | ANY | X1 | 24608 | 0.51 | 37% | -0.124% | -0.143% to -0.103% | 0% | -0.224% | -5.40 | -54% |
| 40 large caps | ANY | X2 | 24732 | 0.51 | 39% | -0.130% | -0.149% to -0.111% | 0% | -0.230% | -5.83 | -55% |
| 40 large caps | T20 | X1 | 20473 | 0.43 | 38% | -0.125% | -0.147% to -0.103% | 0% | -0.225% | -5.37 | -48% |
| 40 large caps | T20 | X2 | 20619 | 0.43 | 39% | -0.133% | -0.153% to -0.113% | 0% | -0.233% | -6.17 | -50% |
| 40 large caps | T50 | X1 | 13710 | 0.29 | 38% | -0.115% | -0.138% to -0.092% | 6% | -0.215% | -4.49 | -33% |
| 40 large caps | T50 | X2 | 13591 | 0.28 | 39% | -0.123% | -0.145% to -0.102% | 1% | -0.223% | -5.00 | -35% |
| 40 large caps | T100 | X1 | 8263 | 0.17 | 33% | -0.108% | -0.130% to -0.086% | 39% | -0.208% | -4.02 | -20% |
| 40 large caps | T100 | X2 | 8171 | 0.17 | 40% | -0.119% | -0.142% to -0.094% | 15% | -0.219% | -3.99 | -22% |
| 40 large caps | ANY-MirrorShort | X1 | 21534 | 0.45 | 39% | -0.108% | -0.133% to -0.081% | 34% | -0.208% | -3.21 | -45% |
