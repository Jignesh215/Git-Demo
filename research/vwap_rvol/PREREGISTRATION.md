# VWAP + Relative Volume (RVOL) retest — pre-registered test and enhancement protocol

Written and committed **before** any result was computed. The user asked for the strategy to be extracted from the
image, backtested, and improved where quant methods justify it. The image leaves the timeframe, the "near VWAP" tolerance
and every exit unspecified. The defaults below follow the user's choices in the previous study (5-minute bars, 40
large-cap stocks, intraday). Every assumption is listed here.

## 1. The image, transcribed
*"VWAP + Relative Volume (RVOL) — Trade with the trend and institutional activity"* (infographic, "Day 253").

| Section | Text |
|---|---|
| Setup | Price above VWAP (below VWAP for shorts) · RVOL > 1.5 shows strong participation · Look for pullback/retest near VWAP and then entry |
| Why it matters | VWAP = average price institutions trade at · High RVOL confirms strong participation · Filters false breakouts |
| Chart notes | "RVOL < 1 (low activity)" during the decline · "Price takes support at VWAP" marked with "RVOL > 1.5 (strong volume)" · "Breakout with high RVOL" · "Trend continues above VWAP" · "Sustained high RVOL during uptrend" |
| Bullish signal | Price above VWAP · RVOL > 1.5 · Entry on pullback/retest near VWAP (partly hidden by the app overlay) |
| Bearish signal | Price below VWAP · RVOL > 1.5 · Entry on pullback/retest near VWAP |

Not specified: timeframe, instruments, RVOL formula, "near" tolerance, stop, target, exit.
**This contradicts the previous infographic (Day 251)**, which asked for the pullback on *low* volume. Both are tested on
the same retests (section 4, arm R1-low).

## 2. Data and conventions (unchanged from `vwap_keltner/`)
5-minute bars of the same **40 large-cap NSE stocks**, 2022-01-03 → 2026-12-04, from Upstox (read-only). Nifty 50 5-minute
data is used only for the market filter; an index has no volume, so it has no VWAP. Bars after 15:25 and sessions with
< 60 bars are dropped, and the first 21 sessions are warm-up. Signals use bar-close data and fill at the next open.
Entries only fill 09:30–14:45, one position per stock, forced square-off at the 15:15 open, nothing held overnight.
Costs 0.10 % round trip (base) and 0.20 % (stress).

## 3. Definitions
- **VWAP**: session VWAP from 09:15, typical price × volume, reset daily.
- **RVOL (bar)**: bar volume ÷ median volume of the same time slot over the previous 20 sessions.
- **ATR**: Wilder ATR(14) on 5-minute bars.

## 4. Base rule (long; the short is the exact mirror)
Signal at bar t, all conditions required:
1. **Price above VWAP**: the 3 previous closes (same session) are all above VWAP.
2. **Pullback / retest near VWAP**: low[t] ≤ VWAP[t] + 0.25 × ATR[t].
3. **Support holds**: close[t] > VWAP[t].
4. **RVOL > 1.5** on the retest bar.
Entry at the open of bar t+1.

Exits (no exit is given in the image):
- **X1 (primary): close below VWAP.** The "price above VWAP" premise is broken, so exit at the next open; otherwise at 15:15.
- X2: stop at the retest bar's low (intrabar, filled at min(open, stop)), otherwise hold to 15:15.
- X3: the same stop, plus a target at 2 × the initial risk; otherwise 15:15.

**Primary cell: Long, base rule, X1.** The short and exits X2/X3 are reported as separate variants.

Ablation (exit X1, both sides):
- R0 = conditions 1–3 only (retest, no volume condition).
- R1 = base rule (RVOL > 1.5).
- R1-low = conditions 1–3 with RVOL < 1 instead (the Day-251 "low-volume pullback" reading).

Random-entry null: while flat, inside the entry window and in the "above VWAP" state (conditions 1 and 3), enter with
probability p. The trade count is matched per stock; same exit, square-off and costs; 1,000 runs.

## 5. Pass criteria (primary), all required
1. Net expectancy > 0, with the month-clustered bootstrap 95 % CI excluding 0.
2. ≥ 95th percentile against the random-entry null.
3. Positive at stress cost.
4. Positive in ≥ 3 of the 5 calendar years.

## 6. Enhancement protocol ("use quant engineering to enhance")
Searching for an improvement on the same data it is judged on only finds noise. So:
- **In-sample (IS)**: warm-up → 2024-12-31. **Out-of-sample (OOS)**: 2025-01-01 → 2026-12-04, untouched during selection.
- Candidate switches, fixed now, each on or off, added to the base rule:
  - E1 *stock in play*: today's cumulative volume up to bar t is > 1.5 × the median cumulative volume to the same slot
    over the previous 20 sessions.
  - E2 *market aligned*: Nifty 50 above its 09:15 open at bar t (below for shorts).
  - E3 *relative strength*: the stock's return since its 09:15 open exceeds Nifty's (lower for shorts).
  - E4 *morning only*: signal bar at or before 11:25.
  - E5 *rising VWAP*: VWAP[t] > VWAP[t−6] in the same session (falling for shorts).
  - Exit ∈ {X1, X2, X3}.
  That gives 2⁵ × 3 = 96 configurations per side, 192 in total.
- **Selection**: for each side, the configuration with the highest IS t-statistic of net per-trade return, among those
  with ≥ 200 IS trades.
- **One OOS test of the two selected configurations.** An enhanced version passes only if, out of sample: net
  expectancy CI > 0, positive at stress cost, and both 2025 and 2026 positive. The percentile against a random-entry null
  that uses the same filters is reported as a diagnostic.
- **Persistence diagnostic**: Spearman rank correlation of IS and OOS net expectancy across all 192 configurations. A
  value near zero means IS ranking carries no information, i.e. any "enhancement" is selection noise.
