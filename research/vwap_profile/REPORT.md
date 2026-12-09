# Volume Profile + VWAP "trend confirmation" — backtest report

**Verdict: FAIL on all four pre-registered criteria, long and short. The volume profile adds nothing.**
- **Before costs.** The image's setup (a rejection at a high-volume node that coincides with VWAP) makes +0.0075 % per
  trade long and +0.010 % short.
- **After the 0.10 % round-trip cost.** It loses −0.092 % and −0.090 % per trade, in every year from 2022 to 2026 and in
  all 40 stocks.
- **Against random entries.** Random entries in the same trend did *better*: the long setup was worse than all 1,000
  random runs.
- **HVN or not.** VWAP rejections at a high-volume node and those away from one have the same average outcome (difference
  +0.06 bp long, +0.56 bp short; both CIs include zero).
- **Search.** None of the 24 variants searched on 2022–2024 was profitable, in-sample or out of sample.

Spec: [`PREREGISTRATION.md`](PREREGISTRATION.md), committed (faff576) before any result was computed.
Code: `engine_vp.py`, `check_vp.py`, `study_vp.py`, `posthoc_vp.py`, `analyze_vp.py`.
Output: [`results/study_output.txt`](results/study_output.txt), [`results/posthoc_output.txt`](results/posthoc_output.txt),
[`results/check_output.txt`](results/check_output.txt), CSVs in `results/`.

1 bp (basis point) = 0.01 %. The round-trip cost is 10 bp, so a setup needs more than +10 bp per trade before costs
just to break even.

---

## 1. What was tested
The image ("Day 370") says: *buy on rejection at HVN and VWAP; exit on weakness or close below VWAP.* It gives no
timeframe, no profile range, no definition of an HVN or a rejection, and no stop. Tested as (full detail in the
pre-registration):

| Image | Rule |
|---|---|
| Uptrend above a rising VWAP | the 3 previous 5-minute closes above session VWAP, and VWAP higher than 30 minutes earlier |
| Volume profile | built from the session's own 5-minute bars up to the bar before the signal. Each bar's volume is spread evenly over its high–low range into 0.10 % price bins |
| HVN (high-volume node) | a price bin with at least 0.7 × the volume of the busiest bin (the point of control, POC) |
| Rejection at HVN + VWAP | the bar's low reaches VWAP (within 0.25 × ATR), it closes above VWAP and in the upper half of its range, and VWAP's own price bin is a high-volume bin |
| Entry | next bar's open; signals from 10:15 (the profile holds at least the first hour), fills by 14:45 |
| Exit | **X1 (primary): first close below VWAP**, exit at the next open. X2: stop at the signal bar's low. Flat by 15:15 |

The short side is the exact mirror. Data: 5-minute bars of 40 large-cap NSE stocks, Feb 2022 → Dec 2026, from Upstox
(read-only). Costs: 0.10 % per round trip (0.20 % stress).

![How the test reads the image](results/example_setup.png)

**Engine checks** (`check_vp.py`, 3 stocks, all pass):
- No look-ahead: profiles and signals rebuilt on truncated data are identical before the cut.
- Every session's profile adds up to its volume.
- An independent slow recount of the profiles at 900 sampled bars matches exactly.
- Every trade is intraday and inside the window, and its P&L matches raw prices.
- VWAP and stop exits fire where they should.

## 2. Pre-registered verdict

| Criterion | Long (primary) | Short (mirror) | Pass? |
|---|---|---|---|
| Net per trade > 0, CI excluding 0 | −0.092 % (CI −0.101 % to −0.084 %) | −0.090 % (CI −0.098 % to −0.082 %) | **Fail** |
| ≥ 95th percentile of random entries | worse than all 1,000 runs (null mean −0.080 %) | worse than 999 of 1,000 (null mean −0.081 %) | **Fail** |
| Positive at 0.20 % stress cost | −0.192 % | −0.190 % | **Fail** |
| Positive in ≥ 3 of 5 years | 0 of 5 | 0 of 5 | **Fail** |

| Trade profile (long) | Value |
|---|---|
| Trades | 24,937 (about 0.5 per stock per day) |
| Win rate | 19 %: average win +0.60 %, average loss −0.26 % (after costs) |
| Holding time | about 66 minutes on average |
| Exits | 80 % on a close below VWAP (average −0.15 % gross); 20 % reach 15:15 (average +0.65 % gross) |
| Daily portfolio (equal weight across the 40 stocks) | −11 % a year, maximum drawdown −44 % |

This is the classic shape of a trend-following entry: many small losses and a few trend days. Here the trend days
only pay for the losses before costs.

## 3. Does the volume profile add anything?
**Ablation ladder.** Each condition was added one at a time (exit X1, both sides):

![Ablation ladder](results/ladder.png)

| Arm | Long gross | Short gross | Long net |
|---|---|---|---|
| A0 VWAP retest | +0.8 bp | +1.0 bp | −0.092 % |
| A1 + rejection candle | +0.7 bp | +0.9 bp | −0.093 % |
| **A2 + HVN at VWAP (image)** | **+0.8 bp** | **+1.0 bp** | **−0.092 %** |
| A2c rejection, VWAP not on an HVN | +0.7 bp | +0.5 bp | −0.093 % |
| B1 rejection at an HVN above VWAP (no VWAP touch) | +2.1 bp | +2.3 bp | −0.079 % |
| A2 with exit X2 (stop at the signal low) | −0.5 bp | +0.2 bp | −0.105 % |

None of the steps moves the result by more than a basis point or two, against a 10 bp hurdle.

**Information test (pre-registered).** This test does not depend on position overlap. Every VWAP rejection in a trend
(A1) was treated as an event: 82,710 long and 76,901 short. Events where VWAP sat on a high-volume node were compared
with the rest:

| | Long | Short |
|---|---|---|
| Share of rejections with VWAP on an HVN | 64 % | 64 % |
| …with VWAP in the POC bin itself | 28 % | 28 % |
| HVN − non-HVN, to the X1 exit (primary) | +0.06 bp (CI −1.0 to +1.1) | +0.56 bp (CI −0.4 to +1.5) |
| HVN − non-HVN, held to 15:15 | −0.02 bp (CI −1.7 to +1.7) | +1.4 bp (CI −0.6 to +3.2) |
| Rank correlation, HVN strength vs outcome | +0.007 | +0.011 |

![Information test](results/information.png)

**The HVN condition carries no usable information.** This matches the a-priori critique:
- **VWAP and the POC mostly coincide.** VWAP is the volume-weighted *mean* of the session's trades and the POC is their
  *mode*. On most days they sit together: in 64 % of rejections VWAP was on an HVN, in 28 % in the POC bin itself. So the
  condition mainly removes the days when they differ.
- **Neither prediction showed up.** HVN setups had a slightly lower hit rate (19.3 % vs 21.3 % long), but the same average
  return. So neither the image's "high-probability" claim nor auction theory's "HVNs cause chop" appears in the returns.
- **Statistically detectable, economically nothing.** The short-side correlation is detectable with 77,000 events
  (p = 0.002), but at 0.011 it explains about 0.01 % of the variation in outcomes.

## 4. Why random entries beat the setup (post-hoc explanation, P3)
The null test entered at random points of the same trend (3 closes above a rising VWAP), with the same trade count, exit
and cost. It lost less than the setup:

![Null test](results/null.png)

| | Distance from VWAP at entry (median) | Bars held | Exits on a VWAP close | Out within 3 bars | Gross per trade |
|---|---|---|---|---|---|
| Setup, long | 0.6 × ATR | 14.2 | 80 % | 25 % | +0.8 bp |
| Random entries in the same trend, long | 1.5 × ATR | 20.7 | 60 % | 10 % | +2.0 bp |
| Setup, short | 0.6 × ATR | 14.8 | 79 % | 24 % | +1.0 bp |
| Random entries in the same trend, short | 1.5 × ATR | 21.6 | 58 % | 9 % | +1.9 bp |

**Entering at VWAP puts the entry right next to the exit.** A quarter of the setup's trades are out within
10 minutes, after a close back below VWAP. Random entries start further away, survive longer and capture a little more of the
intraday drift. For longs, the random entries furthest from VWAP did best (+0.9 bp nearest fifth to +3.8 bp furthest
fifth); for shorts there was no clear pattern. Either way, the drift is about 2 bp per trade, a fifth of the cost.

## 5. Searching for a better version (pre-registered IS/OOS protocol)
- **Search.** 24 versions: profile (developing session, prior day, 5-day composite) × HVN rule (≥ 0.7 × POC, or VWAP
  within one bin of the POC) × exit (X1, X2) × side. Each was scored on 2022–2024 and tested once on 2025–2026.
- **In sample.** Every version lost (−0.079 % to −0.108 % per trade); the best t-statistic was −8.1.
- **Out of sample.** The selected versions (5-day composite profile, VWAP at the POC, exit X1) lost −0.098 % (long) and
  −0.087 % (short), both CIs below zero, both years negative. **FAIL.**
- **Prior-day and multi-day profiles behave like the developing one.** Gross per trade averaged +0.4 to +0.9 bp in
  sample and about 0 out of sample.
- **Persistence.** The rank correlation between in-sample and out-of-sample results across the 24 versions was +0.33
  (p = 0.11). The ranking of versions carries little information, as expected when all of them are near zero.

## 6. Robustness

| Check | Long gross / net | Short gross / net | Changes the verdict? |
|---|---|---|---|
| Bin width 0.05 % / 0.20 % | +0.8 / +0.8 bp; net −0.092 % | +1.0 / +1.0 bp; net −0.090 % | No |
| HVN threshold 0.6 / 0.8 | +0.8 / +0.5 bp | +0.9 / +1.1 bp | No |
| *Post-hoc P1:* 15-minute bars | +1.3 bp; net −0.087 % | +1.0 bp; net −0.090 % | No |
| *Post-hoc P2:* first setup per stock per day only | +0.7 bp; net −0.093 % | +1.0 bp; net −0.090 % | No |
| *Post-hoc P5:* strict trend days (≥ 90 % of closes above VWAP, VWAP rising for an hour) | +1.4 bp; net −0.086 % | +0.6 bp; net −0.094 % | No |
| *Post-hoc P4:* break-even cost | 0.75 bp per round trip | 1.0 bp | Sell-side STT alone is 2.5 bp |

Points from the post-hoc checks:
- **Strict trend days.** These look most like the image's chart. On them, VWAP was on an HVN in only 41–44 % of
  rejections (64 % overall), and the HVN − non-HVN difference was −0.1 bp (long) and −0.3 bp (short), CIs ±2 bp.
- **One information test cleared zero.** On 15-minute bars, long rejections at an HVN did +1.8 bp better than those
  away from one (CI +0.5 to +3.0 bp). Six such tests were run (two pre-registered, four post-hoc). This is the only one
  whose CI cleared zero; the 15-minute short side shows nothing (+0.1 bp). With six tries, one such result by chance is
  not unusual. Even if real, +1.8 bp is a fifth of the cost.

**Per year, per stock, time of day, market direction.**
- Net per trade is negative in all 5 years and in all 40 stocks, long and short.
- Gross by year (long): +1.7, +1.0, +0.7, +0.7, −0.2 bp for 2022–2026.
- Gross by time of day (long): 10:15–11:25 +1.2 bp, 11:30–12:55 +0.0 bp, 13:00–14:40 +0.9 bp.
- Gross with Nifty above its open (long): +1.1 bp, against +0.4 bp when it is not.

No slice comes within 8 bp of the cost.

## 7. How this fits with the earlier studies

| Study (40 large caps unless stated) | Bars | Gross per trade | Net per trade |
|---|---|---|---|
| EMA 20/50/100 pullback, intraday | 15-min | −0.024 % | −0.124 % |
| VWAP + Keltner pullback | 5-min | +0.007 % | −0.093 % |
| VWAP + RVOL retest | 5-min | +0.009 % | −0.091 % |
| VWAP + CVD breakout | 5-min | +0.004 % | −0.095 % |
| **VWAP + Volume Profile (this study)** | 5-min | +0.008 % long / +0.010 % short | −0.092 % / −0.090 % |
| Oversold reversal, daily (178 unseen F&O stocks, [`oversold_system/`](../oversold_system/REPORT.md)) | daily, held up to 10 sessions | **+1.30 %** | +1.05 % (after costs and cash return) |

The four VWAP studies are now consistent. Four different "confirmations" (Keltner, relative volume, candle-based order
flow, volume profile) were added to a VWAP entry, and each left the gross edge at 0–1 bp. **On liquid NSE large caps,
the next 5–60 minutes after a VWAP test are close to a coin toss.** No indicator built from the same OHLCV candles has
changed that. The daily oversold signal is the only idea so far with a per-trade edge larger than its costs, about 100
times larger than any intraday setup tested.

## 8. Can this help build the next profitable system?
**No.** Facts, evidence, hypotheses and recommendations, kept separate:
- **Facts.**
  - With a 5-minute-candle volume profile, the image's setup earns +0.75 bp (long) and +1.0 bp (short) per trade before
    costs, against a 10 bp cost.
  - It loses in every year and every stock, and does worse than random entries in the same trend.
  - An HVN at VWAP does not change the outcome.
- **Evidence.**
  - The result holds for both sides, both exits, 5- and 15-minute bars, three profile ranges, three bin widths, three
    HVN thresholds, first-of-day setups and strict trend days.
  - A 24-version search found nothing that survives 2025–2026.
- **Hypotheses (untested).**
  - A tick-built volume profile (true volume at each price) might differ from this candle approximation. The
    approximation was checked at three bin widths and two bar sizes with the same answer, so a large difference is
    unlikely but cannot be ruled out with this data (Rule 7).
  - Less liquid stocks, or index futures, could behave differently.
  - Survivorship: these are today's large caps, which usually *flatters* a long test.
- **Assumptions.**
  - Fills at the next 5-minute open with no extra slippage beyond the 0.10 % cost; real fills would be worse.
  - The rules are one reasonable reading of an ambiguous infographic. The main alternatives were tested and gave the
    same answer.
- **Recommendations.**
  1. Do not trade this setup and do not tune it further on this data.
  2. **Stop testing intraday indicator combinations on large-cap 5-minute candles.** Five intraday studies, with several
     hundred thousand trades and events, found gross edges of 0–1 bp against a 10 bp cost. The next intraday idea is worth testing only if
     it brings information that is *not* derived from these candles (for example real order-book or trade data,
     scheduled events, or a less efficient market), or holds positions long enough for moves to exceed costs.
  3. **Build the next system on the daily horizon, where an edge exists.** The oversold reversal has a real per-trade
     edge on unseen stocks (+1.30 % gross vs +0.66 % for random timing). It failed as a 10-slot portfolio. Two post-hoc
     ideas from that study are candidates for a *pre-registered forward paper test*, not results:
     - wider, smaller positions (40 × 2.5 %);
     - the danger-map filter: skip oversold signals when the stock is above its 200-day average but Nifty is below.
  4. For the original goal (a filter that protects your *existing* strategy), the decisive input is still that
     strategy's rules and trade log. A risk filter can be tested against real trades, where avoided losses are measured
     in your own P&L.

No orders were placed and no production files were changed. All data access was read-only.

## 9. Reproduce
```bash
cd research/vwap_profile           # needs the 5- and 15-minute panel built by ema_pullback/fetch_5m.py and fetch_15m.py
python3 check_vp.py RELIANCE TATASTEEL HINDUNILVR > results/check_output.txt
python3 study_vp.py 1000 > results/study_output.txt        # about 2 minutes
python3 posthoc_vp.py > results/posthoc_output.txt         # post-hoc checks P1-P5, about 3 minutes
python3 analyze_vp.py                                       # charts
```
