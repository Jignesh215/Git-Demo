# VWAP + Relative Volume (RVOL) retest — backtest and enhancement report

**Verdict: FAIL.** The rule as drawn fails all four pre-registered criteria. It earns +0.009 % per trade before costs and
−0.091 % after, and loses money in every year 2022–2026. The volume condition makes no difference: high volume
(RVOL > 1.5, this image), low volume (RVOL < 1, the previous image) and no volume rule at all give the same result to
within about half a basis point. The "enhanced" versions were chosen on 2022–2024 and tested once on 2025–2026; both lose out of
sample. **None of the 192 configurations tried is profitable after costs in 2025–2026.**

Spec: [`PREREGISTRATION.md`](PREREGISTRATION.md), committed (5d258cb) before any result was computed.
Code: `engine_rvol.py`, `check_rvol.py`, `study_rvol.py`, `enhance_rvol.py`, `analyze_rvol.py`.
Output: [`results/analysis_rvol.txt`](results/analysis_rvol.txt), [`results/enhance_output.txt`](results/enhance_output.txt), CSVs in `results/`.

---

## 1. What was tested
The image ("Day 253") gives three setup lines: price above VWAP, RVOL > 1.5, and a pullback/retest near VWAP before entry.
It gives no timeframe, no RVOL formula, no tolerance for "near", and no stop, target or exit. Tested as:

| Image | Rule |
|---|---|
| Price above VWAP | the 3 previous 5-minute closes are above session VWAP |
| Pullback / retest near VWAP | bar low ≤ VWAP + 0.25 × ATR(14) |
| Price takes support at VWAP | that bar closes above VWAP |
| RVOL > 1.5 | that bar's volume > 1.5 × the median of the same time slot over the previous 20 sessions |
| Entry | next bar's open, 09:30–14:45 |
| Exit (not in the image) | **X1** first close back below VWAP (primary) · X2 stop at the retest low, else hold · X3 same stop + 2R target. All flat by 15:15 |

Shorts are the exact mirror. Data: 5-minute bars of 40 large-cap NSE stocks, Feb 2022 → Dec 2026, from Upstox; Nifty 50
for the market filter. Costs: 0.10 % round trip (0.20 % stress).
Engine checks (`check_rvol.py`, 3 stocks): no look-ahead in any indicator, filter or signal. Every trade is intraday and
inside the entry window. Stops, targets, VWAP exits and the 15:15 square-off all fire where they should. P&L matches raw
prices, and positions never overlap.

**The two infographics contradict each other.** Day 251 (VWAP + Keltner) wanted the pullback on *low* volume; Day 253
wants it on *high* volume. Both readings were tested on the same retests (section 3).

## 2. Pre-registered verdict (long, RVOL > 1.5, exit on close below VWAP)

| Criterion | Result | Pass? |
|---|---|---|
| Net expectancy > 0, 95 % CI above 0 (clustered by month) | **−0.091 %** per trade, CI (−0.101 %, −0.081 %) | ✗ |
| ≥ 95th percentile vs random entries above VWAP | **0th percentile**: worse than all 1,000 runs (random mean −0.082 %) | ✗ |
| Positive at 0.20 % cost | −0.191 % | ✗ |
| Positive in ≥ 3 of 5 years | **0 of 5** (−0.081 %, −0.091 %, −0.090 %, −0.101 %, −0.088 %) | ✗ |

Trade profile:
- **Volume and holding:** 28,744 trades, about 24 a day across the 40 stocks. Median hold 35 minutes; 82 % end on the
  VWAP exit.
- **Payoff:** a trend-following shape. Win rate 19.9 %, average win +0.68 %, average loss −0.28 % (2.4 : 1), profit
  factor 0.60.
- **Costs:** the 0.10 % cost is 33 % of the average absolute move per trade.
- **By stock:** 27 of 40 stocks are slightly positive before costs (sign test p = 0.04). That is a faint real tilt of about
  1 basis point. **0 of 40** clear the cost.

![equity](results/equity_rvol.png)

Before costs: +7 % in total over almost five years. After costs the equal-capital portfolio halves (0.52×) because the
rule trades so often.

## 3. Does volume matter? (exit X1)

| Side | Retest with… | Trades | Before costs | After costs | 95 % CI | vs random |
|---|---|---:|---:|---:|---|---:|
| Long | no volume rule | 60,220 | +0.008 % | −0.092 % | (−0.099, −0.086) | 0th pct |
| Long | **RVOL > 1.5 (this image)** | 28,744 | +0.009 % | −0.091 % | (−0.101, −0.081) | 0th pct |
| Long | RVOL < 1 (Day-251 image) | 40,565 | +0.006 % | −0.094 % | (−0.100, −0.088) | 0th pct |
| Short | no volume rule | 61,766 | +0.010 % | −0.090 % | (−0.097, −0.084) | 0th pct |
| Short | **RVOL > 1.5** | 27,862 | +0.013 % | −0.087 % | (−0.095, −0.079) | 3rd pct |
| Short | RVOL < 1 | 42,451 | +0.007 % | −0.093 % | (−0.100, −0.087) | 0th pct |

![volume](results/volume_rvol.png)

High-volume retests, low-volume retests and retests with no volume check give the same result to within 0.6 bp. Neither
infographic's volume claim shows up in the data. All of them do slightly worse than random entries while price is above
VWAP. A likely reason, not separately tested: buying right at VWAP with a "close below VWAP" exit gets shaken out more often.

## 4. Exit variants (RVOL > 1.5)

| Variant | Trades | Win % | Avg win / loss | Before costs | After costs | Worst trade |
|---|---:|---:|---|---:|---:|---:|
| Long X1: close below VWAP | 28,744 | 19.9 | +0.68 / −0.28 % | +0.009 % | −0.091 % | −3.27 % |
| Long X2: stop at retest low, hold to 15:15 | 35,679 | 14.4 | +0.78 / −0.25 % | −0.001 % | −0.101 % | −3.46 % |
| Long X3: stop + 2R target | 42,144 | 25.9 | +0.28 / −0.25 % | −0.009 % | −0.109 % | −3.46 % |
| Short X1 | 27,862 | 20.5 | +0.64 / −0.28 % | +0.013 % | −0.087 % | **−11.40 %** |
| Short X2 | 34,471 | 15.1 | +0.72 / −0.24 % | +0.008 % | −0.092 % | −6.35 % |
| Short X3 | 40,578 | 26.8 | +0.26 / −0.23 % | −0.000 % | −0.100 % | −6.35 % |

No exit rescues it, and a tighter exit only adds trades and costs.

**Tail risk is real, and on the short side intraday stops don't cap it.** The −11.4 % short was ADANIPORTS on 2 Feb 2023:
the stock jumped 11 % within one 5-minute bar, on 68× normal volume, during the Adani sell-off. The −6.35 % stopped-out
short was ADANIPORTS on 21 Nov 2024; price jumped past the stop. Both are genuine market moves, not data errors.

## 5. The enhancement attempt (pre-registered in-sample / out-of-sample protocol)
Five filters, each switched on or off, were tried together with all three exits: 2⁵ × 3 = 96 configurations per side.
- **E1 stock in play:** today's cumulative volume above 1.5× normal.
- **E2 market aligned:** Nifty above (below, for shorts) its open.
- **E3 relative strength:** the stock up more than Nifty since the open (down more, for shorts).
- **E4 morning only.**
- **E5 VWAP rising** (falling, for shorts).

One configuration per side was chosen by in-sample (2022–2024) t-statistic, then tested once on 2025–2026.

| | Long pick | Short pick |
|---|---|---|
| Chosen configuration | all five filters, X1 | all five filters, X1 |
| In-sample 2022–24, after costs | −0.069 % (1,233 trades) | **+0.019 %** (1,021 trades, t = 0.57) |
| Out-of-sample 2025–26, before costs | +0.033 % | +0.008 % |
| **Out-of-sample, after costs** | **−0.067 %**, CI (−0.119, −0.013) | **−0.092 %**, CI (−0.136, −0.051) |
| OOS at stress cost | −0.167 % | −0.192 % |
| OOS 2025 / 2026 | −0.058 % / −0.075 % | −0.108 % / −0.076 % |
| OOS vs random entries with the same filters | 74th pct | 12th pct |
| **Verdict** | **FAIL** | **FAIL** |

![IS vs OOS](results/enhance_is_oos.png)

What the search shows:
- **The best in-sample result was luck.** The short pick made +0.12 % per trade before costs in 2022–2024 and +0.008 % in
  2025–2026. That is the usual result of picking the best of 96 configurations.
- **The filters do carry a little real information.** In-sample rank predicts out-of-sample rank well (Spearman ρ = 0.73,
  p < 0.001). Averaged over the X1 configurations, stock in play (E1) and morning only (E4) help in both periods: E1 adds about +2.1 bp in-sample and +1.3 bp
  out-of-sample before costs, E4 about +1.4 bp and +0.9 bp. E2 barely helps; E3 and E5 hurt out of sample.
- **But that information is far too small to pay the costs.** The best of all 192 configurations makes +0.037 % per trade
  before costs out of sample, about a third of the 0.10 % cost. **0 of 192 are positive after costs in 2025–2026.** No
  combination of these filters turns the setup into a profitable strategy.

## 6. Facts, evidence, hypotheses, recommendation
- **Facts.** 40 stocks, 5-minute bars, about 1,200 sessions each, no look-ahead, 1,000-run random baselines. Primary:
  28,744 trades, −0.091 % per trade after costs, CI excludes zero, 0 of 5 years positive, 0 of 40 stocks positive.
- **Evidence.**
  - A VWAP retest has essentially no edge on Indian large caps (about +1 bp before costs), whatever the volume condition,
    exit or side.
  - The two infographics' contradictory volume rules are both uninformative.
  - Sensible, pre-declared filters add 1–2 bp consistently. Even the best combination stays roughly 6–7 bp short of
    breaking even.
- **What would have to be true for this to work.** Round-trip costs below about 0.03 %, which is impossible for retail
  intraday trading (sell-side STT alone is 0.025 %). Or a gross edge about three times larger than anything found here.
- **Hypotheses (untested).**
  - "In-play" filtering is the one idea with some support. It might be stronger on a wider universe, such as mid-caps,
    where unusual-volume days are more frequent and moves larger, but costs and slippage are also higher there.
  - Tick-level VWAP and exchange-reported volume could differ slightly from this 5-minute approximation.
- **Assumptions.**
  - Fills at the next 5-minute open with no extra slippage, which flatters the strategy.
  - Survivorship: these are today's large caps.
  - My definitions of "near VWAP", "price above VWAP" and the exits are one reasonable reading. The variants tried here
    all point the same way.
- **Recommendation.** Do not trade this setup and do not keep tuning it. This is the fourth price/volume pattern tested in
  this series (EMA pullback on daily/1-hour and on 15-minute bars, VWAP + Keltner, VWAP + RVOL). Each time, the entry
  signal adds nothing beyond random entry in the same trend, and on intraday bars the edge is about 0–4 bp against a cost
  of about 10 bp. The most valuable next step for the original goal is your existing strategy's rules and trade log. The
  one consistent finding here, that unusual-volume "in-play" mornings behave slightly better, can then be tested as a
  filter on real trades.
