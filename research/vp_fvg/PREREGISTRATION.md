# Volume Profile + Fair Value Gap (FVG): pre-registered 2-year test

*Written 10 December 2026, before any backtest of these rules was run. Data was fetched and checked first (section 3).
Nothing below changes after results are seen; any deviation is logged in the report.*

## 1. The image, transcribed
Facebook post, "Trading Education Series — Strategy 1", signed by a SEBI-registered research analyst (name and
registration number on the image). Title: "Volume Profile + Fair Value Gap (FVG)". Claim: "Combine Volume Profile
(value zones) with FVG (price gap) to spot high-probability trades."

- **Chart:**
  - A volume profile on the left, with a green band labelled "HVN (Value Area)".
  - Price moves sideways at the band, then rises sharply and leaves a green box labelled "FVG".
  - Later it falls back into the box ("FVG Retest") and rises further.
- **Trade setup:** Key VP level (HVN/LVN) → FVG confirmation → Entry on FVG retest (with VP) → Trade with trend (next
  VP/LVN).
- **Not specified:** timeframe, instruments, the price range and resolution of the profile, how an HVN or LVN is
  defined, the stop, the target beyond "next VP/LVN", the short side and costs. "High-probability" is not quantified.

The request text mentions "EMA systems"; it was carried over from the previous request. The image has no EMAs, and this
test covers what the image shows.

## 2. A-priori assessment (before results)
- **A fair value gap** is a three-candle imbalance: in an up-move, candle 3's low stays above candle 1's high.
  Intraday such gaps form several times a session and are often revisited. So a retest alone is not a signal.
- **Evidence in this repository:**
  - Four intraday setups on these same 40 stocks (VWAP + Keltner, VWAP + RVOL, VWAP + CVD and Volume Profile + VWAP)
    made about 0.01 % per trade before costs, against a 0.10 % round-trip cost.
  - In the Volume Profile + VWAP study, being at a high-volume node added nothing.
- **This idea is at least consistent with volume-profile theory,** unlike the VWAP one, which bought at a high-volume
  node. The theory: price leaves the value area (acceptance) with force, so the gap marks an imbalance, and the next
  high-volume node or the range edge is the natural target. The question is whether that sequence beats random entries
  given the same stop and target distances.
- **Data limit:** a true profile needs trade-level data. Here it is approximated from 5-minute candles, with each bar's
  volume spread evenly over its range, as charting tools do.
- **Hypotheses:**
  - H1: intraday, the gross return per trade is near zero, so the 0.10 % cost makes it negative.
  - H2: the volume-profile condition does not improve on plain FVG retests.
  - H3: the swing version has more room relative to costs, but its entry timing is no better than random with the
    same stop and target distances.

## 3. Data, window and universe
- **Stocks:** the 40 large-cap NSE stocks of `research/ema_pullback/stock_keys.json`, the only ones with 5-minute
  history for building the profile.
- **Indices excluded:** their candles carry no volume, so no profile can be built.
- **5-minute bars:** the stored panel to 4 December 2026, spliced with a read-only Upstox fetch to 9 December. Checked:
  12,000 overlapping bars, 0 mismatches (`results/data_check.csv`).
  - Sessions with fewer than 60 bars (special sessions) are dropped.
  - Bars starting after 15:35 are dropped.
- **Daily bars:** the official daily candles checked in `research/ema_system` (220 instruments, 0 mismatches).
- **Window, the user's "last 2 years":** 10 December 2024 to 9 December 2026. Earlier data only builds the first
  profiles.
- **How the session ends:**
  - From 3 August to 4 December 2026, continuous trading ended at 15:15 and a closing auction printed at about 15:29.
  - From 7 December, trading ran to 15:30, with the auction print after it.
  - Intraday trading here uses only bars that end by 15:15, so every day is treated alike.

## 4. Definitions
- **Timeframes:**
  - T1 intraday: 15-minute bars built from the 5-minute bars, 09:15 to 15:15.
  - T2 swing: official daily candles.
- **Volume profile** (the chart's "visible range" profile):
  - It is built from the 5-minute bars of a rolling window that ends with FVG candle 1 (T1: the last 375 five-minute
    bars, about five sessions; T2: the last 60 sessions).
  - The window's low-to-high range is split into **24 equal rows** (TradingView's default).
  - Each 5-minute bar's volume is spread evenly over its low–high range, or put in one row if low = high.
- **POC:** the row with the most volume.
- **Value area:** 70 % of the window's volume, grown from the POC one row at a time toward the side with more volume.
  VAL and VAH are its bottom and top edges.
- **HVN row:** a row with at least 0.7 × the POC's volume.
- **Next VP level above a price p:** the nearest of:
  - the bottom edge of any HVN row lying above p;
  - the profile's high.

  Below p, it is the mirror: the top edge of any HVN row below p, or the profile's low.

## 5. Rules (long; the short side is the exact mirror)
**Setup**, at the close of bar t (candle 3), with candle 1 = t−2 and candle 2 = t−1:
1. **FVG:** low of candle 3 > high of candle 1, and candle 2 closes above its open.
   - T1: all three candles are in the same session, and candle 3 starts by 14:15.
2. **Key VP level:** candle 1 closes inside the value area (VAL ≤ close1 ≤ VAH).
3. **FVG confirmation (leaving value):** candle 3 closes above VAH.
4. **Room to the next level:**
   - The target is the next VP level above the FVG top (candle 3's low).
   - The reward to the target must be at least the risk to the stop (1:1). Otherwise there is no trade.
   - If no level lies above, the target is 2 × the risk.

**Order:**
- **Buy limit** at the FVG top (low of candle 3); **stop** at the low of candle 1; **target** as above.
- **Valid** T1 for fills in bars starting up to 14:45 the same session; T2 for the next 10 sessions.
- **Cancelled** if price reaches the target before the retest. If one bar both reaches the target and dips to the
  limit, the order counts as cancelled.
- **Fill:** in the first later bar whose low reaches the limit, at the limit, or at the open if the bar opens below it.
  No fill if that open is at or below the stop.

**Exits:**
- **Stop and target fills:** at the level, or at the open if a bar opens beyond either.
- **Same-bar ambiguity:** if one bar touches both, the stop counts first. On the fill bar, only the stop can trigger.
- **Time exit:**
  - T1: at 15:15, the close of the 15:00 bar.
  - T2: at the close of the 20th session after the fill. Positions still open on 9 December 2026 close at that day's
    close.

**One at a time:** each stock has at most one pending order or one position. A new valid setup replaces a pending
order; no new setups while a position is open.

**Costs, round trip:** T1 0.10 % base and 0.20 % stress; T2 0.30 % (delivery) base and 0.10 % (futures) sensitivity.

## 6. Arms (each on T1 and T2, long and short)
| Arm | Setup conditions | Target | Question |
|---|---|---|---|
| A0 FVG retest | 1 | 2 × risk | plain FVG retest, no volume profile |
| A1b VP + FVG, fixed target | 1–3 | 2 × risk | does the profile filter help? |
| **A1 VP + FVG (the image)** | 1–4 | next VP level | the image's full setup (primary) |

## 7. Tests and pass criteria
**Primary cells:** A1 long on T1 and on T2. A cell passes only if all three hold:
- **P1:** mean net return per trade > 0, with a 95 % confidence interval that excludes 0. The interval comes from a
  bootstrap that resamples calendar months (10,000 resamples).
- **P2:** it beats the random-entry null at p < 0.025 (0.05 split over the two primary cells).
- **P3:** mean net return per trade > 0 in each year of the window (10 December 2024 – 9 December 2025 and the year to
  9 December 2026).

**Random-entry null:**
- Each A1 trade is replaced by an entry at the open of a random bar of the same stock, on the same side, with the same
  stop and target distances in % and the same time exit.
- T1 draws a random window session and a bar starting from 10:00 to 14:45; T2 draws a random window day.
- 1,000 repetitions; p is the share whose mean net return is at least the system's.

**Information tests:** A1b − A0 (the profile filter) and A1 − A1b (the profile target). Each is a difference in mean
net return per trade, with a month-resampled 95 % interval.

**Also reported:**
- the short side, judged at p < 0.0125;
- the cost stress and cost sensitivity;
- trade counts and the share of setups that got a retest fill;
- an equal-slice portfolio across the 40 stocks, for drawdown;
- for T2, buy-and-hold of the same 40 stocks.

**No parameter search.** Two years of data would mostly fit noise.

## 8. Checks before results
- **C1:** each profile's rows add up to its window's volume; POC and value area are correct on a hand-built profile.
- **C2:** no look-ahead: trades from data cut at a random time equal the full-data trades that ended before the cut.
- **C3:** fill and exit logic on hand-built bar sequences: a gap through the stop, a stop and a target in one bar, a
  gap open into the gap zone, a target before the retest, and the time exit.
- **C4:** the random-entry simulator reproduces a system trade when given that trade's entry bar and prices.
- **C5:** a printed list of trades for one stock, checked by hand.
