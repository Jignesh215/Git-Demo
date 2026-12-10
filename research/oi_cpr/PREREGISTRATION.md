# OI + CPR + EMA 20 (Nifty intraday): pre-registered 2-year test

*Written 10 December 2026, before any backtest of these rules was run. The option and spot data were being downloaded
while this was written; no signal or trade has been computed. Nothing below changes after results are seen; any
deviation is logged in the report.*

## 1. The image, transcribed
Facebook post, "Day 354", signed by a SEBI-registered research analyst (name and registration number on the image).
Title: "OI + CPR + EMA 20".

- **Setup:**
  1. Check option OI (for buildup/breakdown).
  2. Use CPR for key intraday levels (Pivot, R1, S1).
  3. Trade in the direction of EMA 20.
- **Why it matters:** OI shows where traders are building positions; CPR gives key intraday support and resistance;
  EMA 20 confirms the active trend.
- **Example:** OI ↑ +15 % (call buildup); CPR P 24,350, R1 24,420, S1 24,280; EMA 20 24,360 (uptrend). These are Nifty
  50 levels.
- **Chart:**
  - Price rises from S1 through the pivot, moves sideways under R1, then breaks above it. The label reads "Breakout
    above CPR R1 + OI buildup (Long Trade)", with a rising EMA 20 below ("trend support").
  - A panel of OI change "compared to prev. period" turns from negative to about +15–20 % at the breakout.
- **Bullish signal:** call OI buildup (positive change); price above CPR with hold (partly hidden; R1 in the chart);
  price above EMA 20, take long.
- **Bearish signal:** put OI buildup (positive change); price below CPR (P/S1) with hold; price below EMA 20, take
  short.
- **Not specified:** chart timeframe, which expiry and strikes, the OI threshold, what "hold" means, the exit, stop,
  target, the instrument traded, and costs.

The request text mentions "different EMA systems". This image has a single EMA (20) inside a three-condition system,
and it is tested as shown.

## 2. A-priori assessment (before results)
- **Each ingredient is a standard Indian intraday tool.** The question is whether together they time Nifty entries
  better than chance.
- **The OI reading is ambiguous.**
  - The image treats call OI build-up as bullish, as if call buyers were adding.
  - Option sellers usually read it the other way: call writing marks resistance, which is bearish.
  - OI alone cannot tell buyers from writers, so both readings are tested; the image's is primary.
- **"Positive change" is common to both sides.** OI tends to build on calls and puts in the same session as the expiry
  week goes on. A literal "positive change" condition would be true most of the time, so the build-up is read as the
  side building more.
- **Evidence in this repository:** intraday entry rules on Nifty and on large caps (EMA pullback, VWAP + Keltner,
  VWAP + RVOL, VWAP + CVD, Volume Profile + VWAP, Volume Profile + FVG, extreme VWAP distance) have all shown about zero
  return per trade before costs.
- **Sample size:** at most one long and one short a day on one index, about 496 sessions. Intervals will be wide.
- **Hypotheses:**
  - H1: the full setup's gross return per trade is small next to the 0.05 % cost.
  - H2: the OI condition adds nothing over CPR + EMA 20 alone.
  - H3: the image's OI reading and the opposite reading give similar results.

## 3. Data, window and instrument
- **Nifty 50 spot 5-minute bars:** the stored panel spliced with a live fetch to 9 December 2026, with the overlap
  checked. The official daily high, low and close give the CPR.
- **Option open interest:**
  - Expiry: for each session, the nearest weekly Nifty expiry strictly after that day. On an expiry day, the next
    week's chain is used.
  - Strikes: at the money (the previous official close rounded to 50) ± 10 strikes, calls and puts.
  - Data: 5-minute candles with OI, from Upstox's expired-instruments API (Upstox Plus), and the live contract list
    for the expiry not yet expired at the end of the window.
  - The expiries, sessions and contracts are listed in `results/oi_plan.csv`.
  - **One missing expiry:** the 26 December 2024 monthly expiry returns no candles for any contract, interval or date
    range; the other 104 expiries in the window have full sessions (`results/oi_probe.csv`). Its four sessions (19–24
    December 2024) use the next expiry, 2 January 2025.
- **Window (the user's "last 2 years"):** 10 December 2024 to 9 December 2026.
- **Traded instrument:** Nifty futures, proxied by the spot index, whose intraday moves are nearly the same; the basis
  is ignored.
  - Option buying is not simulated. Option premium decay and spreads make it harder, not easier, if the direction
    has no edge.
- **Session end:** trades close by 15:15, as in the previous studies.

## 4. Definitions
- **CPR from the previous session's official high H, low L and close C:**
  - P = (H + L + C)/3, BC = (H + L)/2, TC = 2P − BC;
  - R1 = 2P − L, S1 = 2P − H;
  - R2 = P + (H − L), S2 = P − (H − L).
- **EMA 20** on 5-minute closes, carried across sessions (as charting tools do).
- **OI change** at bar t of session d:
  - ΔCE(t) = ΣOI_CE(t) / ΣOI_CE(last bar of d−1) − 1, over that session's strike set and expiry; ΔPE likewise for
    puts.
  - A contract's OI is carried forward inside the session where a bar is missing.
  - Bar t's OI is the OI at the end of the bar.
- **Build-up, the image's reading:**
  - call build-up: ΔCE(t) > 0 and ΔCE(t) > ΔPE(t);
  - put build-up: ΔPE(t) > 0 and ΔPE(t) > ΔCE(t).

## 5. Rules (long; the short side is the mirror)
**Signal** at the close of 5-minute bar t, with t starting 09:25–14:25 so that the session's OI has had time to
change:
1. **OI:** call build-up.
2. **CPR "breakout above R1 with hold":** the bar closes above R1.
3. **EMA:** the bar closes above EMA 20.

Only the first such bar of a session counts: one long and one short at most per session. Entry is at the next bar's
open.

**Exits:**
- **X1 (primary; the image calls EMA 20 "trend support"):**
  - a hard stop at the pivot P, filled at P, or at the open if a bar opens through it;
  - otherwise, exit at the next bar's open after the first 5-minute close below EMA 20;
  - otherwise at 15:15 (the close of the 15:10 bar).
- **X2:** stop at P, target R2, otherwise 15:15. If one bar touches both, the stop counts first.

**Short side:**
- put build-up in place of call build-up;
- a close below S1 in place of above R1, and below EMA 20 in place of above it;
- stop at P, target S2.

**Costs, round trip:** 0.05 % base (Nifty futures: STT, charges and about one tick of slippage); 0.10 % stress.

## 6. Arms (each with X1 and X2, long and short)
| Arm | Conditions | Question |
|---|---|---|
| C0 CPR + EMA only | 2, 3 | the setup without OI |
| **C1 the image** | 1, 2, 3 | the image's setup (primary) |
| C1r the opposite OI reading | long on put build-up, short on call build-up; 2, 3 | the option sellers' reading |
| C1tc CPR top/bottom instead of R1/S1 (sensitivity) | 1; close above TC (short: below BC); 3 | the other reading of "above CPR" |

## 7. Tests and pass criteria
**Primary cells:** C1 with exit X1, long and short (two cells). Each passes only if all three hold:
- **P1:** mean net return per trade > 0, with a 95 % confidence interval that excludes 0. The interval comes from a
  bootstrap that resamples calendar months (10,000 resamples).
- **P2:** it beats the null at p < 0.025.
- **P3:** mean net return per trade > 0 in each year of the window.

**Null: random entries on the same side of EMA 20.**
- Each C1 trade is replaced by an entry at the open of a random 5-minute bar from 09:30 to 14:30, on a random window
  session where the previous bar closed on the trade's side of EMA 20.
- Same side, a hard stop at the trade's starting stop distance in %, and the same X1 exit.
- 1,000 repetitions; p is the share whose mean net return is at least the system's.
- This asks whether OI and CPR add anything beyond being on the right side of EMA 20.

**Information tests:** C1 − C0 (the value of OI) and C1 − C1r (which reading), for each side and exit. Each is a
difference in mean net return per trade, with a month-resampled 95 % interval.

**Also reported:**
- trade counts, win rates, exits by reason and both years;
- the cost stress;
- equity curves against Nifty buy-and-hold.

**No parameter search.**

## 8. Checks before results
- **K1:** CPR levels against a hand calculation on random days; EMA 20 against a loop.
- **K2:** OI aggregation: the session totals equal the sum over contracts, and the base is the previous session's last
  bar; checked by hand for one day.
- **K3:** no look-ahead: decisions from data cut at random times equal the full-data decisions before the cut.
- **K4:** exit logic on hand-built bar sequences: a gap through the stop, the EMA exit, the time exit and the target.
- **K5:** printed trades for sample days, checked by hand.
