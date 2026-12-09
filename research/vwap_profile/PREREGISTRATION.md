# Volume Profile + VWAP "trend confirmation" — pre-registered test

Written and committed **before** any result was computed. The user asked for the strategy in the image to be analysed and
backtested, for any edge or pattern in it to be found, and for a verdict on whether it can help build the next profitable
system. The image leaves the timeframe, the profile range, the definition of a high-volume node (HVN), "rejection", the
stop and the short side unspecified. Every choice made to fill those gaps is listed here, together with the reasoning.

## 1. The image, transcribed
Infographic, "DAY 370", signed by a SEBI-registered research analyst (name and registration number on the image).

| Section | Text |
|---|---|
| Title | VOLUME PROFILE + VWAP · TREND CONFIRMATION SETUP |
| Claim | "A high-probability setup that uses Volume Profile (key price areas) and VWAP to identify the trend and take entries in its direction." |
| Chart | Price trends up above a rising VWAP (blue line). A volume profile is drawn on the left, with a yellow band labelled "HVN (High Volume)". A circled candle at the band is labelled "Rejection at HVN + VWAP (Bullish)", followed by "Trend Continuation". Volume bars below. |
| Long setup | "Buy on rejection at HVN and VWAP" |
| Exit | "Exit on weakness or close below VWAP." |

Not specified: timeframe, instruments, the range the profile covers, how an HVN is defined, what counts as a rejection,
a stop, a target, and the short side ("take entries in its direction" implies one). "High-probability" is not quantified.

## 2. A-priori critique (written before any result)
1. **Track record on this exact data.** Three VWAP-entry setups have already been tested on the same 40 stocks, 5-minute
   bars, 2022–2026: VWAP + Keltner pullback (+0.007 % per trade before costs), VWAP + RVOL retest (+0.009 %) and VWAP + CVD
   breakout (+0.004 %). Against a 0.10 % round-trip cost, all lost about 0.09 % per trade. Entering at VWAP in an
   intraday trend has been indistinguishable from entering at random in the same trend. The only new ingredient here is
   the volume profile, so the core question is narrow: **does requiring the VWAP touch to sit on a high-volume node add
   anything?** To pass, it would have to lift the gross return per trade roughly tenfold.
2. **The idea contradicts volume-profile theory.** In auction-market theory an HVN is an area of *acceptance*: price
   tends to rotate and chop there, because both sides were willing to trade. Clean rejections are expected at
   *low*-volume nodes and at the edges of value, not at HVNs. If the theory holds, VWAP touches at an HVN should see
   *more* whipsaw (closes back below VWAP), not cleaner continuation.
3. **VWAP and the profile measure the same thing.** Session VWAP is the volume-weighted *mean* of the session's trades;
   the profile's point of control (POC) is the *mode* of the same distribution. On a one-peaked day they nearly coincide,
   so "VWAP is on an HVN" may be true most of the time and add little information. Where they differ (trend days with
   skewed profiles), the condition removes exactly the strongest trend days.
4. **Data limit (Rule 7).** A true volume profile needs volume-at-price from trade-level data. Upstox history has
   candles only (OHLCV, no ticks). The profile is therefore *approximated* by spreading each 5-minute bar's volume evenly
   over its high–low range. The median 5-minute bar range on these stocks is about 0.15 %, against a 0.10 % bin, so node
   locations are uncertain by about one bin. Results apply to this approximation (which is also what charting packages do
   when they build a profile from lower-timeframe bars). They cannot rule out a tick-built profile.
5. **Win rate is not profit (Rule 3).** Entering at VWAP and exiting on the first close below it gives many small losses
   and a few large wins. The payoff after costs decides, not the hit rate.
6. **Survivorship.** The 40 stocks are today's large caps, which normally flatters a long test.
7. **Many unspecified choices.** Each is fixed below before results. Only the small grid in section 7 is searched, and
   only on 2022–2024 data, with one out-of-sample test.

**Stated prior.** I expect gross returns per trade within a few basis points of zero, and no meaningful difference
between VWAP rejections at an HVN and those away from one.

## 3. Data and conventions (unchanged from `vwap_keltner/`, `vwap_rvol/`, `vwap_cvd/`)
- 5-minute bars of the same **40 large-cap NSE stocks** (`ema_pullback/stock_keys.json`), 2022-01-03 → 2026-12-04, from
  Upstox (read-only). Nifty 50 5-minute data is used only for one diagnostic (section 8).
- Bars after 15:25 and sessions with fewer than 60 bars are dropped. The first 21 sessions are warm-up.
- Signals use data up to the close of the signal bar and fill at the next bar's open. Entries fill only 09:30–14:45; one
  position per stock at a time (a new entry is allowed after an exit); forced square-off at the 15:15 open; nothing held
  overnight.
- Costs: **0.10 % round trip** (base: sell-side STT 0.025 %, exchange/SEBI/stamp/GST ≈ 0.012 %, brokerage ≈ 0.04 % at
  ₹1 lakh per order, about 1 bp slippage per side) and **0.20 %** (stress).

## 4. Definitions
- **VWAP**: session VWAP from 09:15, typical price × volume, reset daily.
- **ATR**: Wilder ATR(14) on 5-minute bars.
- **Price bins**: a fixed logarithmic grid of 0.10 % steps: bin(p) = floor(ln p / ln 1.001). Fixed across days, so
  profiles from different sessions can be added.
- **Volume profile**: each bar's volume is spread evenly (in log price) over [low, high] and added to the bins it
  overlaps (all of it to one bin if high = low).
  - **S, developing session profile (primary)**: bars of the current session from 09:15 up to bar t−1. The signal bar's
    own volume is excluded, so the node must exist *before* price comes back to it.
  - **P, prior-session profile**: the previous session's complete profile.
  - **C, composite profile**: the previous 5 complete sessions, added together.
- **POC**: the bin with the most volume in the profile. **High-volume bin**: volume ≥ **0.7 × the POC's volume**.
- **HVN at VWAP** (H70): the bin containing VWAP[t] is a high-volume bin. Alternative (POC1, section 7): VWAP[t]'s bin is
  within one bin of the POC.

## 5. Rules (long; the short is the exact mirror)
Signal at the close of bar t. All conditions required.
1. **Time**: bar t starts at or after 10:15, so the developing profile holds at least the first hour (12 bars); the
   fill bar must start by 14:45.
2. **Uptrend above a rising VWAP**: the 3 previous closes are above their VWAP, and VWAP[t] > VWAP[t−6] (30 minutes
   earlier, same session).
3. **Touch**: low[t] ≤ VWAP[t] + 0.25 × ATR[t] (the retest tolerance used in `vwap_rvol/`).
4. **Hold**: close[t] > VWAP[t].
5. **Rejection**: high[t] > low[t] and close[t] ≥ low[t] + 0.5 × (high[t] − low[t]) (closes in the upper half of its
   range).
6. **HVN at VWAP**: H70 on profile S.

Entry at the open of bar t+1.

Exits ("exit on weakness or close below VWAP"):
- **X1 (primary): the first close below VWAP** → exit at the next bar's open; otherwise at the 15:15 open.
- X2: stop at the signal bar's low (intrabar; filled at the stop, or at the open if the bar opens below it); otherwise
  the 15:15 open. ("Weakness" read as losing the rejection low.)

**Primary cell: Long, conditions 1–6, profile S, H70, exit X1.** The short mirror and X2 are reported as variants.

## 6. Baselines and ablations
**Ablation ladder** (exit X1, both sides; all arms share conditions 1–2):

| Arm | Conditions | Question |
|---|---|---|
| A0 VWAP retest | 1–4 | the earlier studies' setup, with this study's time and slope rules |
| A1 VWAP rejection | 1–5 | does the rejection candle add anything? |
| **A2 VWAP + HVN rejection** | 1–6 | **the image's setup (primary)** |
| A2c VWAP rejection, no HVN | 1–5 and not 6 | the complement of A2 |
| B1 HVN-only rejection | 1, 2, 5, plus: the bar trades into a high-volume bin whose lower edge is above VWAP + 0.25 × ATR and closes above that bin (bin(low) ≤ k < bin(close)); the low stays above VWAP + 0.25 × ATR | does an HVN work as support without VWAP? |

**Random-entry null.** While flat, inside the entry window, at or after 10:15 and in the trend state (conditions 1, 2
and 4), enter with probability p, calibrated so the trade count matches the tested rule per stock. Same exit, square-off
and costs; 1,000 runs. Run for A2 and A1, long and short, exit X1.

**HVN information test (event level).** Every bar that satisfies A1, whether or not a position is already open, is an
event. For each event, two gross outcomes are measured: (i) from the next open to the X1 exit; (ii) from the next open to
the 15:15 open. HVN events (A2) are compared with non-HVN events (A2c) by the difference in mean outcome, with a
month-clustered bootstrap 95 % CI (10,000 resamples of calendar months). Outcome (i) is primary. The Spearman correlation
between the VWAP bin's volume ratio (its volume ÷ the POC's, 0 to 1) and outcome (ii) is also reported.

## 7. Search protocol ("find the edge or pattern")
Searching on the same data a result is judged on finds noise, so the search is fixed in advance and validated once.
- **In-sample (IS)**: warm-up → 2024-12-31. **Out-of-sample (OOS)**: 2025-01-01 → 2026-12-04, untouched during selection.
- **Grid**, all on conditions 1–5 plus the HVN condition: profile ∈ {S, P, C} × HVN rule ∈ {H70, POC1} × exit ∈ {X1, X2}
  = 12 configurations per side, 24 in total.
- **Selection**: for each side, the configuration with the highest IS t-statistic of net per-trade return, among those
  with ≥ 200 IS trades.
- **One OOS test** of the two selected configurations. A selected version passes only if, out of sample: the net
  expectancy CI is above 0, it is positive at stress cost, and both 2025 and 2026 are positive.
- **Persistence diagnostic**: Spearman rank correlation of IS and OOS net expectancy across all 24 configurations.

## 8. Diagnostics (descriptive; reported whatever they show)
Per year; per stock (how many are net positive); time of day of the signal (10:15–11:25, 11:30–12:55, 13:00–14:40);
Nifty aligned or not (Nifty above its 09:15 open at bar t for longs, below for shorts); exit-reason mix and holding time;
share of A1 rejections that are at an HVN; sensitivity of the primary to the bin width (0.05 %, 0.20 %) and the HVN
threshold (0.6, 0.8). A daily equal-weight portfolio (mean across the 40 stocks of each day's summed trade returns) is
reported for Sharpe and drawdown.

## 9. Pass criteria (primary cell), all required
1. Net expectancy > 0 at 0.10 % cost, with the month-clustered bootstrap 95 % CI excluding 0.
2. Mean net return at or above the 95th percentile of the random-entry null.
3. Positive net expectancy at 0.20 % stress cost.
4. Positive net expectancy in at least 3 of the 5 calendar years 2022–2026.

**Volume-profile claim.** "The HVN adds information" is supported only if the information test's primary CI for
HVN − non-HVN is entirely above 0.

## 10. How the results will be read
| Outcome | Reading |
|---|---|
| Primary passes all four | Candidate for paper trading only; no live use (Rule 13) until a forward period confirms it. |
| Primary fails, HVN information CI above 0 | The profile carries some information, but not enough to trade on its own. Worth testing only as a filter on another strategy. |
| Primary fails, HVN information CI includes 0 | No edge in this idea on this data. Drop it. |
| Selected IS/OOS version passes OOS | Report it as a lead, not a system: it was chosen from 24 and validated on two years. |

## 11. Checks before any result is read
- No look-ahead: profiles, features and signals rebuilt on data truncated at several cut points must match the full
  run up to the cut.
- Volume conservation: each session's profile adds up to the session's total volume.
- Brute force: for sampled bars, the HVN-at-VWAP ratio and POC are recomputed by a slow independent loop and must match.
- Trades: every trade is intraday and inside the entry window; square-off at 15:15; P&L matches raw prices; positions
  never overlap; VWAP and stop exits fire where they should; every entry follows a signal.
