# OI + CPR + EMA 20 (Nifty intraday): two-year backtest

*Research date: 10 December 2026. Data: Nifty 50 5-minute bars and Nifty weekly option open interest from Upstox,
10 December 2024 to 9 December 2026 (494 regular sessions). The rules and pass criteria were fixed before any test:
[PREREGISTRATION.md](PREREGISTRATION.md) (commit b0f915f).*

## Verdict
**Not validated. Do not trade it.** Both pre-registered cells fail: the image's setup, long and short, with its
primary exit.

1. **The image's setup barely trades, and loses when it does.**
   - Long: 25 trades in two years, −0.139 % per trade after costs. That is worse than 99.8 % of random entries on the
     same side of EMA 20.
   - Short: 38 trades, −0.032 % per trade.
2. **The image reads open interest the wrong way round for these breakouts.**
   - At the first close above R1 (and above EMA 20) on 189 days, put OI was building faster than call OI 91 % of the
     time; call OI only 7 %.
   - At the first close below S1, call OI was building faster 92 % of the time.
   - So when Nifty breaks out, option sellers are writing puts, and when it breaks down they are writing calls. The
     image's "call build-up = bullish" rule therefore fires only on the rare breakouts that go against this pattern.
3. **The rest of the setup has no edge either.**
   - Without any OI condition, CPR breakout + EMA 20 makes about +0.01 % per trade before costs (189 long and 202 short
     trades).
   - That loses −0.04 % per trade after the 0.05 % futures cost.
   - Adding OI in the opposite (option-seller) reading changes nothing, because it agrees with the breakout almost
     every time.
4. **Nifty's 10:30 OI balance did not predict the rest of the day** (post-hoc check; correlation −0.03).

Traded together, long and short with the primary exit, the setups lost 5–14 % over the two years while Nifty rose 5 %.

![Return per trade, every arm](results/per_trade.png)

## 1. What was tested
The image lists three conditions and the bullish and bearish combinations, but no timeframe, expiry, threshold, exit or
instrument. Each became a fixed rule:

| Image | Rule |
|---|---|
| Chart timeframe | Nifty 50, 5-minute bars, signals 09:25–14:25, flat by 15:15 |
| CPR levels (Pivot, R1, S1) | From the previous regular session's official high, low and close: P = (H+L+C)/3, R1 = 2P − L, S1 = 2P − H, R2 = P + (H − L), S2 = P − (H − L) |
| "Breakout above CPR R1 … with hold" | A 5-minute close above R1 (short: below S1) |
| "Price above EMA 20" | Close above the 20-period EMA of 5-minute closes (short: below) |
| Option OI build-up | Change in total OI since the previous close, as in NSE's option chain. Nearest weekly expiry after the day; at-the-money ± 10 strikes (about 42 contracts) |
| "Call OI buildup (+ve change)" | Call OI change above zero and above the put OI change (short: put OI building faster) |
| Entry | The next 5-minute open after the first bar of the day that meets all three conditions. At most one long and one short a day. |
| Exit (not in the image) | **X1 (primary): stop at the pivot P; else exit after a close back through EMA 20; else 15:15.** X2: stop at P, target R2 (short: S2), else 15:15. |

**Arms:**
- **C0:** CPR + EMA only, without the OI condition.
- **C1:** the image's setup.
- **C1r:** the opposite OI reading. Long on put build-up, short on call build-up, which is how option sellers read OI.
- **C1tc (sensitivity):** "above CPR" read as above the top of the central range instead of R1.

**Instrument and cost:**
- Nifty futures, proxied by the spot index.
- 0.05 % round-trip cost (STT, charges and a tick of slippage); 0.10 % stress.
- Option buying is not simulated. Premium decay and spreads would make a directionless signal worse, not better.

**Data:**
- **Option candles:** 5-minute candles with OI for 6,187 option contracts across 105 weekly expiries, from Upstox's
  expired-instruments API (Upstox Plus).
- **The missing expiry:** one monthly expiry (26 December 2024) has no data from the vendor. Its four sessions use the
  next expiry, as fixed in the pre-registration.
- **Nifty spot:** 5-minute bars spliced to 9 December; 300 overlapping bars, 0 mismatches.

**Checks passed before results** (`results/checks_output.txt`):
- **K1:** CPR levels and EMA 20 against hand formulas and a loop.
- **K2:** OI changes rebuilt by hand from the raw contracts (exact).
- **K3:** no look-ahead: 454 trades were identical when the data were cut at random times.
- **K4:** exit logic on hand-built sequences, and against a step-by-step version on 400 random cases.
- **K5:** printed trades checked by hand.

## 2. Results (0.05 % cost)
**Primary exit X1** (stop at P, exit on a close back through EMA 20, 15:15):

| | Trades | Sessions with a trade | Winners | Before costs | After costs [95 % interval] | Profit factor | First year | Second year |
|---|---|---|---|---|---|---|---|---|
| CPR + EMA only, long | 189 | 38 % | 35 % | +0.011 % | −0.039 % [−0.083, +0.001] | 0.72 | −0.011 % | −0.070 % |
| **Image's setup, long** | **25** | 5 % | 20 % | **−0.089 %** | **−0.139 % [−0.264, −0.008]** | 0.24 | −0.138 % | −0.140 % |
| Opposite OI reading, long | 183 | 37 % | 37 % | +0.013 % | −0.037 % [−0.081, +0.005] | 0.74 | −0.009 % | −0.066 % |
| CPR + EMA only, short | 202 | 41 % | 36 % | +0.014 % | −0.036 % [−0.076, +0.005] | 0.73 | −0.051 % | −0.023 % |
| **Image's setup, short** | **38** | 8 % | 32 % | **+0.018 %** | **−0.032 % [−0.092, +0.028]** | 0.70 | −0.055 % | −0.020 % |
| Opposite OI reading, short | 200 | 40 % | 37 % | +0.016 % | −0.034 % [−0.074, +0.007] | 0.75 | −0.052 % | −0.018 % |

- **Exits:** 91–96 % of X1 trades end on the EMA exit, after a median of 15 bars (75 minutes).
- **Wins and losses:** the average win (+0.22 % to +0.29 %) and the average loss (−0.16 % to −0.23 %) are close in
  size, and only a third of trades win.

**Exit X2** (stop at P, target R2/S2, 15:15):
- **Without OI:** CPR + EMA alone loses −0.061 % (long) and −0.048 % (short) per trade, both significantly below zero.
- **The image's long setup** is the only positive cell in the study: +0.015 % per trade over 24 trades. Its interval
  runs from −0.165 % to +0.202 %, so it carries no information.
- **The image's short setup** made −0.050 % (34 trades).

**Sensitivity (C1tc):** reading "above CPR" as above the top of the central range lost too: −0.039 % long and −0.057 %
short with X1.

**Against random entries** on the same side of EMA 20, with the same stop distance and exit:
- Long: random entries averaged −0.046 %. The image's long setup (−0.139 %) did worse than 99.8 % of 1,000 runs
  (p = 0.998).
- Short: p = 0.31.
- Neither comes near the pre-registered p < 0.025.

**Information tests** (difference in mean net return per trade, month-resampled 95 % interval): every one includes zero.

| | X1 long | X1 short | X2 long | X2 short |
|---|---|---|---|---|
| OI condition (C1 − C0) | −0.100 % [−0.234, +0.032] | +0.004 % [−0.055, +0.063] | +0.076 % [−0.086, +0.250] | −0.002 % [−0.089, +0.088] |
| Image's vs opposite reading (C1 − C1r) | −0.102 % [−0.245, +0.034] | +0.002 % [−0.058, +0.063] | +0.073 % [−0.095, +0.255] | −0.001 % [−0.089, +0.090] |

## 3. What OI actually showed
- **Overall the sides are balanced.** Across all 5-minute bars, calls were building faster half the time (50 %) and
  puts the other half (49 %).
- **At breakouts the pattern is lopsided:**
  - first close above R1 and EMA 20: put build-up 91 %, call build-up 7 %;
  - first close below S1 and EMA 20: call build-up 92 %, put build-up 8 %.
- **Rising Nifty brings put writing; falling Nifty brings call writing.** This is the option sellers' reading, and the
  opposite of the image's.
- **Requiring the opposite (seller) reading changes nothing.** It is already true at nearly every breakout. Requiring
  the image's reading keeps only the few breakouts where OI disagreed, and those did worse.
- **When the image's rule fires, the margin is often thin.** At its signals, the median gap between call and put OI
  change was 5.8 points (long) and 4.7 points (short), on changes of 34–50 %. About a quarter of signals had a gap
  under 2 points.
- **Expiry rollovers distort the measure.** The day after an expiry, both sides jump 80–90 % as positions move to the
  new contract.

![OI balance at 10:30 and the rest of the day](results/oi_balance.png)

**Post-hoc check** (not pre-registered):
- Each session's 10:30 OI balance (call change minus put change) against Nifty's move from 10:35 to 15:15, over 492
  sessions.
- The five groups ranged from −0.11 % to +0.04 %, with no order to them, and the rank correlation was −0.03.
- The balance did not tell which way Nifty would go next.

## 4. Money over two years
Long and short trades together, primary exit, full position per trade, 0.05 % cost:

![Growth of the setups](results/growth_2y.png)

| | Two years |
|---|---|
| Nifty 50, buy and hold (first open to last 15:10 close) | +5.1 % |
| CPR + EMA only | −13.8 % |
| Opposite OI reading | −12.8 % |
| Image's setup | −4.6 % (fewer trades, so smaller losses) |

## 5. Facts, evidence, hypotheses, recommendations
**Facts** (this test):
- Over the last two years on Nifty, the image's OI + CPR + EMA 20 setup lost money after costs.
- Its OI reading was contradicted by the market at about nine in ten breakouts.
- The CPR + EMA breakout alone earned about 0.01 % per trade before costs.

**Evidence** (this and seven earlier intraday studies in this repository, on Nifty and on large caps: EMA pullback
on 15-minute bars, VWAP + Keltner, VWAP + RVOL, VWAP + CVD, Volume Profile + VWAP, Volume Profile + FVG and extreme
VWAP distance):
- No intraday entry rule built from indicators, VWAP, volume profile, gaps or now open interest has earned more than a
  few basis points per trade before costs.

**Hypotheses:**
- **What OI does track.** OI change tracks what option sellers do after price moves; it is not a lead on the move. A
  test of OI as a leading signal (for example, the change before the open or before a breakout) would be a new
  pre-registered study, not a tweak of this one.
- **The X2 long result.** The image's long setup with the R2 target (+0.015 % on 24 trades) is consistent with noise.

**Recommendations:**
- **Do not trade this setup**, and treat "call OI build-up = bullish" with caution. In this data, the build-up on the
  call side came with falling prices.
- **If you use OI at all, read it as option sellers do,** and know that it confirms what price has already done. It
  adds nothing to a price rule here.
- **Stop testing intraday Nifty entry patterns on 5-minute bars.** At realistic costs, none has shown an edge in this
  research.

## 6. Assumptions and limits
- **OI scope:** OI is measured on the nearest weekly expiry, at the money ± 10 strikes. Other choices (all strikes,
  monthly expiry, a percentage threshold such as the image's +15 %) were not tested.
- **OI timing:** a bar's OI is the vendor's OI at the end of that 5-minute bar. Exchange OI updates arrive in batches,
  so in real time OI may lag a little. That would only make a live version worse.
- **Instrument:**
  - Nifty futures are proxied by the spot index, so the basis is ignored.
  - Fills are at the next 5-minute open; stops fill at the level, or at the open on a gap.
  - Option buying is not tested.
- **Calendar:**
  - The two one-hour Muhurat sessions (21 Oct 2025, 8 Nov 2026) are excluded, and CPR levels after them come from the
    previous regular session.
  - One expiry without vendor data uses the next one (4 sessions).
- **Sample:** two years and one index. At most one trade a side per day, so the image's own setup produced only 25 and
  38 trades.

## 7. Reproduce
Run from the repository root.

1. Get the data. This needs the token; it is about 4,400 read-only requests and takes roughly 80 minutes within Upstox
   rate limits:

```bash
python research/oi_cpr/data_prep.py
```

2. Run the checks:

```bash
python research/oi_cpr/check_oicpr.py > research/oi_cpr/results/checks_output.txt
```

3. Run the study:

```bash
python research/oi_cpr/study_oicpr.py > research/oi_cpr/results/study_output.txt
```

4. Draw the charts:

```bash
python research/oi_cpr/charts_oicpr.py
```

**Outputs** in `results/`:
- `summary.csv`, `info_tests.csv` and `null_means.csv`;
- `trades_all.csv`, `paths.csv` and `session_info.csv`;
- `posthoc_oi_balance.csv`;
- `oi_plan.csv` and `oi_probe.csv`;
- the three charts.

## Deviations from the pre-registration
- **No change to rules or tests after any result.**
- **Two clarifications before the full run,** both committed beforehand:
  - one expiry has no vendor data, so its 4 sessions use the next one;
  - CPR levels skip the two one-hour Muhurat sessions, as the OI base already did.
- **The data download was interrupted twice** (a missing expiry, then rate limiting) and resumed from its cache. This
  had no effect on the data.
- **Data correction check (10 December 2026, later the same day):**
  - **The defect:** for the 3, 24 and 30 April 2025 expiries, Upstox's expired-instruments API returns a second
    5-minute series shifted by one minute, plus a bar stamped 03:30. The defect was found during a later study.
  - **The fix:** the option loader now keeps only the 09:15-aligned bars.
  - **Effect:** the OI change on one session (28 March 2025) moved by under 1 percentage point. No signal, trade or
    result changed: every summary file is identical. The only change is the OI values stored with 6 trades in
    `trades_all.csv`.
