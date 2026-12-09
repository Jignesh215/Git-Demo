# VWAP + Keltner Channel low-volume pullback — backtest report

**Verdict: FAIL on all four pre-registered criteria. Do not trade it.** Before costs the setup makes almost nothing
(+0.007 % per trade, i.e. 0.7 basis points). The 0.10 % round-trip cost then turns it into a steady loss of −0.093 % per
trade, negative in every year from 2022 to 2026. Each part of the checklist was added one at a time; none of them
produced an edge, and the full rule did worse than 96 % of random entries in the same trend.

Spec: [`PREREGISTRATION.md`](PREREGISTRATION.md), committed (2a8c3d6) before any result was computed.
Code: `engine_vwap.py`, `study_vwap.py`, `analyze_vwap.py`, `check_vwap.py`, `sensitivity_vwap.py`.
Full output: [`results/analysis_vwap.txt`](results/analysis_vwap.txt), [`results/grid_vwap.csv`](results/grid_vwap.csv).

---

## 1. What was tested
The image (an educational infographic, "Day 251") gives a checklist, not a rule. It has no timeframe, no settings, no
definition of "uptrend", "low volume" or "reversal candle", no stop and no target. The gaps were filled with the
definitions below. I proposed them and the user approved them before the test.

| Image says | Tested as |
|---|---|
| Uptrend | EMA20 above session VWAP **and** EMA20 higher than 5 bars ago |
| Pullback to VWAP or lower Keltner Channel | bar low ≤ VWAP or ≤ lower band (Keltner = EMA20 ± 2 × ATR10) |
| …on low volume | bar volume below the median of the same 5-minute slot over the previous 20 sessions |
| Bullish reversal candle, resumes uptrend | within 3 bars of the touch: a green candle closing above the previous bar's high |
| Volume increases on breakout | reversal candle's relative volume > the pullback bar's |
| Entry | next bar's open, 09:30–14:45 only |
| Exit: close below VWAP or lower Keltner Channel | next open after a close below the **lower** of the two lines; forced square-off at 15:15 |

Data: 5-minute bars, **40 large-cap NSE stocks**, 3 Jan 2022 → 4 Dec 2026, 1,218 sessions per stock, from Upstox
(read-only). Validation: no duplicate bars; 3 bars with inconsistent high/low, repaired by the loader
(`results/validation_5m.txt`). Index spot has no volume, so VWAP can't be built for Nifty or Bank Nifty; they were excluded.
Costs: 0.10 % round trip (base) and 0.20 % (stress).

Engine checks (`check_vwap.py`, 4 stocks): cutting the data short leaves every earlier indicator and signal unchanged, so
there is no look-ahead. Every trade opens and closes on the same day, every entry is between 09:30 and 14:45, and every
square-off is at 15:15. Each entry follows the previous bar's signal, positions never overlap, and P&L recomputed from raw
prices matches. One signal was also checked by hand, bar by bar, against the definitions.

## 2. Pre-registered verdict (long, full rule, line exit)

| Criterion | Result | Pass? |
|---|---|---|
| 1. Net expectancy > 0 with the 95 % CI above 0 (clustered by month) | **−0.093 %** per trade, CI (−0.120 %, −0.067 %) | ✗ |
| 2. Beats random entries in the same uptrend at ≥ 95th percentile | **3.9th percentile** (random-entry mean −0.080 %) | ✗ |
| 3. Positive at stress cost (0.20 %) | −0.193 % | ✗ |
| 4. Positive in ≥ 3 of 5 years | **0 of 5** (2022 −0.044 %, 2023 −0.089 %, 2024 −0.079 %, 2025 −0.105 %, 2026 −0.144 %) | ✗ |

Trade profile: 6,854 trades, about 6 per day across the 40 stocks. Win rate 38.6 %, average win +0.59 %, average loss
−0.52 %, profit factor 0.71. Median holding time 2 h 55 min. Worst trade −4.31 %; the average of the worst 5 % of trades
is −1.31 %. Equal-capital portfolio: Sharpe −3.2, max drawdown −14.8 %. Only **1 of 40** stocks had a positive net
expectancy (BRITANNIA, +0.056 %).

![equity](results/equity_vwap.png)

The green line is the same long trades before costs. It peaked at +4 % in mid-2025 and has since given most of that back,
ending at +1 % over almost five years. There is no edge for costs to eat into. The costs are simply the loss.

## 3. Which part of the checklist matters? (ablation, base cost, line exit)
Each condition was added in turn. If a condition carried information, net return would rise and the percentile against
random entries would climb toward 95 %.

| Side | Step | Trades | Before costs | After costs | 95 % CI | vs random (pct) |
|---|---|---:|---:|---:|---|---:|
| Long | touch of VWAP/lower band in uptrend | 22,038 | −0.003 % | −0.103 % | (−0.123, −0.083) | 0.0 % |
| Long | + low volume | 14,016 | +0.007 % | −0.093 % | (−0.114, −0.072) | 0.4 % |
| Long | + reversal candle | 9,342 | +0.004 % | −0.096 % | (−0.120, −0.073) | 0.3 % |
| Long | + breakout volume = **full rule** | 6,854 | +0.007 % | −0.093 % | (−0.120, −0.067) | 3.9 % |
| Short | touch of VWAP/upper band in downtrend | 23,152 | +0.007 % | −0.093 % | (−0.109, −0.076) | 0.1 % |
| Short | + low volume | 14,398 | +0.006 % | −0.094 % | (−0.114, −0.074) | 1.3 % |
| Short | + reversal candle | 9,954 | +0.005 % | −0.095 % | (−0.120, −0.070) | 1.9 % |
| Short | + breakout volume = **full rule** | 7,194 | +0.013 % | −0.087 % | (−0.113, −0.060) | 34 % |

![ablation](results/ablation_vwap.png)

Every step is within ±1.3 bp of zero before costs. The volume conditions, which the image emphasises, change the result by
less than one basis point. Random entries in the same trend do slightly *better* than the setup (−0.080 % against
−0.093 %). A likely reason, not separately tested, is that the setup always buys right after price has visited its own exit
zone.

![null](results/null_vwap.png)

## 4. Variants (pre-registered, reported separately)
| Variant | Trades | Win % | Before costs | After costs | Worst trade | Worst 5 % avg |
|---|---:|---:|---:|---:|---:|---:|
| Long full rule (primary) | 6,854 | 38.6 | +0.007 % | −0.093 % | −4.31 % | −1.31 % |
| Long full rule + stop at pullback low | 7,491 | 26.0 | +0.001 % | −0.099 % | −1.95 % | −0.82 % |
| Short full rule (mirror) | 7,194 | 40.0 | +0.013 % | −0.087 % | −2.48 % | −1.34 % |
| Short full rule + stop | 7,819 | 27.6 | +0.009 % | −0.091 % | −1.60 % | −0.85 % |

The protective stop does what a stop should: it halves the worst-case loss and the tail. It cannot fix the expectancy,
because 63 % of trades are stopped out, mostly by noise. Asymmetric downside risk is better controlled with the stop, but
the strategy still loses money.

## 5. Why it fails (diagnostics)
- **The exit line is far away, so the trade is really "buy and hold until 15:15".** The lower of VWAP and the lower band
  sits a median 2.5 ATR(10) below the signal bar's close. 68 % of trades end at the 15:15 square-off (+0.19 % net on average) and 32 %
  at the line (−0.68 %). The P&L is therefore whatever the stock does from late morning to the close. Over 2022–2026 that
  is about zero: a plain "buy 09:30, sell 15:15 every day" made −0.006 % per day before costs.
- **Entry time doesn't help.** Every entry-time bucket (09:30–10:30, 10:30–12:00, 12:00–13:30, 13:30–14:45) is within
  −0.02 % to +0.02 % before costs and significantly negative after costs (t between −5 and −6).
- **Costs are about 19 % of the average absolute move per trade.** Break-even needs a round-trip cost under 0.007 %, but
  STT on the sell side alone is 0.025 %.
- **Not one stock or year rescues it.** 14 of 40 stocks beat their own random-entry median (fewer than the 20 expected by
  chance; sign test p = 0.08). No year is positive.

## 6. Exploratory checks (not pre-registered; added after a 28-stock dry run)
These answer "what if a different reading of the image is right?". They are not evidence for or against the pre-registered rule.

| Check | Long full rule: before / after costs, vs random | Short full rule: before / after costs, vs random |
|---|---|---|
| Exit on the first close below the **higher** of VWAP and the lower band | +0.008 % / −0.092 %, 3.7th pct | +0.009 % / −0.091 %, 6.7th pct |
| Same rule on **15-minute** bars | +0.008 % / −0.092 %, 10.7th pct | −0.004 % / −0.104 %, 13.7th pct |

(300 random-entry runs each; 0 of 5 years positive in every case.) Neither the exit reading nor the timeframe changes the answer.

**Conditions at entry.** Trades were split into fifths by trend strength (EMA20 minus VWAP, in ATRs), by the reversal
candle's relative volume, and by the distance to the exit line. That is 30 slices. Three have |t| > 2, against about 1.5
expected by chance. None follows a monotonic pattern: long trend strength runs −0.02 %, 0.00 %, −0.01 %, **+0.06 %**,
+0.01 %. The best slice, +0.06 % before costs, still does not cover the 0.10 % cost. **No in-sample filter on these
features makes the setup profitable.** Searching further would be data-mining.

## 7. Facts, evidence, hypotheses, recommendation
- **Facts.** 40 stocks, 1,218 sessions each, 5-minute bars, no look-ahead. 6,854 primary trades, net −0.093 % per trade,
  CI excludes zero. The results are reproducible: the repo scripts reproduce the grid exactly.
- **Evidence.** The setup has no measurable edge before costs on liquid NSE large caps in 2022–2026, on 5- or 15-minute bars,
  long or short, with either exit reading, with or without volume confirmation, and with or without a stop.
- **Hypotheses (untested).**
  - It might behave differently on less liquid stocks, in a strongly trending period, or with real tick-level VWAP.
    5-minute typical-price VWAP is an approximation.
  - Survivorship: these are today's large caps. That normally *flatters* a long test, yet it still failed.
- **Assumptions.**
  - Fills at the next 5-minute open with no extra slippage. Real fills would be worse, which only strengthens the verdict.
  - My definitions are one reasonable reading of an ambiguous checklist. The alternative exit and timeframe were checked
    and gave the same answer.
- **Recommendation.** Do not trade this setup and do not tune its parameters on this data. This is the third price-pattern study in this series: EMA
  pullback on daily and 1-hour bars, EMA pullback on 15-minute intraday bars, and now VWAP + Keltner. In all three, the
  entry timing added nothing over random entries in the same trend. On intraday bars the gross edge on Indian large caps
  is about zero, against a cost hurdle of about 0.10 %. For the original
  goal (a system that spots poor conditions and protects an *existing* strategy), the most useful input now is your own
  live strategy's rules and trade log. A risk filter can be tested against real trades, where a few basis points of
  avoided losses actually matter.
