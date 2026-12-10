# Nifty VWAP + EMA 9/20 breakout ("CALL BUY"): pre-registered 2-year test

*Written 10 December 2026, before any backtest of these rules was run. All data was already downloaded and checked in
earlier studies; the duplicate-bar defect found today in the April 2025 futures and options was corrected first
(commit 81fb349). Nothing below changes after results are seen; any deviation is logged in the report.*

## 1. The image, transcribed
A post in Hindi, "NIFTY Intraday की बेस्ट रणनीति" ("the best NIFTY intraday strategy"), tagged "Beginner Friendly
Setup", with a "chartmath" chart.

**1. Chart settings:**
- time frame 5 minutes;
- VWAP, EMA 9, EMA 20 and volume on;
- RSI 14.

**2. "CALL BUY कब करें?" (when to buy a call):**
1. "NIFTY VWAP के ऊपर हो": Nifty is above VWAP.
2. "9 EMA, 20 EMA के ऊपर हो": the 9 EMA is above the 20 EMA.
3. "हरी कैंडल पिछले हाई को तोड़े": a green candle breaks the previous high.
4. "Volume बढ़ रहा हो": volume is rising.
5. "अगली कैंडल में ब्रेकआउट टिके, तभी एंट्री पर विचार करें": consider entering only if the breakout holds on the next
   candle.

**The chart:** price climbs above a rising line and breaks a horizontal line drawn at an earlier peak, with taller
volume bars.

**Not given:**
- a stop-loss, target or exit;
- which option to buy (strike, expiry) and how much;
- what "previous high" means;
- what RSI is for;
- the put side, which is cut off.

The request text mentions "different EMA systems"; this image has one pair, EMA 9 and EMA 20.

## 2. A-priori assessment (before results)
- **The index has no volume.** Nifty 50 spot has no volume, so VWAP and "volume rising" cannot be computed on it.
  Charts that show them use Nifty futures, so the signals here are computed on front-month Nifty futures.
- **Half a strategy.** With no stop and no exit, the result depends on choices the image leaves out. Two exits are
  fixed below, in advance.
- **Option buying adds two costs that the futures do not have:**
  - time decay;
  - charges and spreads of about 0.5 % of the premium per round trip, against 0.05 % of notional on futures.
- **The rules are a momentum breakout with trend filters.** In this repository, similar rules on Nifty futures earned
  about zero before costs: MACD + Bollinger + VWAP made +0.000 % per trade on Nifty and Bank Nifty futures after
  today's correction.
- **Waiting for the next candle** raises the entry price after a move that may already be spent.
- **Hypotheses:**
  - H1: on futures, the setup's return before costs is within ±0.02 % per trade.
  - H2: buying at-the-money calls on the same signals loses more than the futures, through time decay and costs.
  - H3: the VWAP/EMA filters, the volume condition and the confirmation candle each change the result by less than
    their uncertainty.

## 3. Data and window
| Data | Source in this repository | Used for |
|---|---|---|
| Nifty front-month futures, 5-minute bars | `research/macd_bb_vwap` (corrected loader) | signals, VWAP, volume, stops and targets, the futures trade |
| Nifty 50 spot, 5-minute bars | `research/oi_cpr` | the at-the-money strike at entry |
| Nifty weekly options, 5-minute bars | `research/oi_cpr` (corrected loader) | the option trade |

- **Futures:**
  - the nearest monthly expiry after each session;
  - indicators are computed on each contract's own bars, which include at least 10 days of warm-up.
- **Options:**
  - the nearest weekly expiry strictly after the session date, so expiry days use the next week's contracts;
  - strikes within 10 steps of 50 points around the previous close, calls and puts.
- **Known gaps (from the earlier studies):**
  - The December 2024 futures contract has no vendor data, so 10–24 December 2024 use January 2025.
  - The 26 December 2024 option expiry has no data, so its sessions use the next expiry.
- **Window (the user's "last 2 years"):** 10 December 2024 to 9 December 2026, 494 regular sessions. Muhurat sessions
  are dropped. Bars run 09:15–15:10, so every position is flat by 15:15.

## 4. Definitions (futures 5-minute bars)
- **VWAP:** session VWAP from 09:15, typical price (high + low + close) / 3, futures volume.
- **EMA 9 and EMA 20:** exponential averages of closes (α = 2 / (n + 1)), running across sessions.
- **RSI 14:** Wilder's (used only by arm A3).
- **Previous high, PH[t]:** the highest high of the 12 candles before candle t (the last hour), as the chart's line
  drawn at a recent peak. The short mirror uses PL[t], the lowest low.
- **Volume rising:** volume[t] above the average volume of the 5 candles before t.
- **Continuity:** everything runs on each contract's own bars, so a roll never mixes two contracts' prices.

## 5. Rules (long = "CALL BUY", primary; short = "PUT BUY" mirror, secondary)
**Breakout candle t** (its start time between 09:30 and 14:30):

| Code | Long | Short mirror |
|---|---|---|
| C1 | close[t] > VWAP[t] | close[t] < VWAP[t] |
| C2 | EMA 9[t] > EMA 20[t] | EMA 9[t] < EMA 20[t] |
| C3 | green candle (close > open) with close[t] > PH[t] | red candle with close[t] < PL[t] |
| C4 | volume rising | volume rising |
| C5 | the next candle holds: close[t+1] > PH[t] | close[t+1] < PL[t] |

- **Entry:** the open of candle t+2. Candles t, t+1 and t+2 must be in the same session.
- **Stop:** the breakout candle's low (long) or high (short). The trade is skipped if the entry is at or beyond it.
- **Exits:**
  - **X1 (primary):** a target at 2 × the risk.
  - **X2:** the next open after a close below VWAP or an EMA 9 cross below EMA 20; for the short, a close above VWAP
    or a cross above.
  - **Both:**
    - the stop stays in place, and everything closes at 15:15 (the close of the 15:10 candle);
    - stops and targets fill at their level, or at the open on a gap;
    - a stop and a target in one candle count as the stop.
- **One position at a time per side:** a new breakout candle must start at or after the previous trade's exit candle.

**Arms:**

| Arm | Rule |
|---|---|
| A0 | C3 + C5: a breakout that holds, no filters |
| A1 | A0 + C1 + C2: with the VWAP and EMA trend filters |
| **A2 (the image, primary)** | A1 + C4: with the volume condition |
| A2n | A2 without C5: entry at the open of t+1, without waiting |
| A2p | A2 with PH = the previous candle's high (the shortest reading of "previous high") |
| A3 | A2 + RSI 14 above 50 (short: below 50), a guess at RSI's role |

## 6. The trades
**F, futures:**
- one front-month Nifty future at 1 × notional;
- cost 0.05 % of notional per round trip, with 0.10 % stress.

**O, options (the image's instrument):**
- **Contract:** the at-the-money call for longs, the put for shorts.
  - Strike: the Nifty spot open in the entry candle, rounded to the nearest 50.
  - Expiry: the nearest weekly expiry after the session date.
- **Buy:** at the option's open in the entry candle. If the option has no candle then, the trade is skipped and
  counted.
- **Sell:** when the futures trade exits.
  - If the futures exit at a candle's open (a gap through the stop or target, or X2's next-open exit): at the option's
    open in that candle.
  - If the futures stop or target is touched inside a candle, or at the 15:15 time exit: at the option's close in that
    candle. This is an approximation; its bias is measured on the futures, where both prices are known.
  - If the option has no candle at that time: the last earlier close.
- **Return per trade:** sell / buy − 1 − cost.
- **Cost:** 0.5 % of premium per round trip, with 1.0 % stress. For one lot of an at-the-money weekly option near
  ₹150, the approximate charges at a discount broker are:
  - brokerage about ₹20 per order;
  - STT 0.1 % of the sell premium;
  - exchange charges about 0.035 % a side, plus GST and stamp duty;
  - a bid-ask spread of roughly 0.1–0.2 % of premium.

## 7. Tests and pass criteria
**Primary cells:** A2 long with exit X1, on futures (F) and on options (O). Each passes only if all three hold, at
α = 0.025:
- **P1:** mean net return per trade > 0, with a 95 % confidence interval that excludes 0. The interval comes from a
  bootstrap that resamples calendar months (10,000 resamples).
- **P2:** it beats random entries at p < 0.025:
  - **F:** each trade is replaced by an entry at the open of a random futures candle starting 09:40–14:40. The side,
    the stop and target distances in % and the 15:15 limit stay the same.
  - **O:** each option trade is replaced by buying the at-the-money option of the same type at the open of a random
    candle starting 09:40–14:40. It is held for the same number of candles as the trade (at most to the 15:10 candle),
    sold at that candle's close, and charged the same cost.
  - Both use 1,000 runs; p is the share of runs whose mean net return is at least the setup's.
- **P3:** mean net return per trade > 0 in each year of the window. Year 1 is entries up to 9 December 2025.

**Comparisons** (difference in mean net return per trade, with a month-resampled interval; F and O, both sides, X1):
- A1 − A0: what the VWAP/EMA filters add;
- A2 − A1: the volume condition;
- A2 − A2n: waiting for the next candle;
- A3 − A2: RSI.

**Also reported:**
- the put mirror (with its own random-entry runs, no verdict);
- exit X2, the other arms and the cost stress;
- the option-exit approximation's bias, measured on futures;
- option details: premium paid, days to expiry, holding time, and option against futures returns per trade;
- money:
  - futures compounded at 1 × notional, against Nifty futures bought and held;
  - options as the rupee result of spending ₹10,000 of premium on every trade.

**No parameter search.**

## 8. Checks before results
- **K1:** VWAP, EMA 9/20, RSI 14, PH/PL and the volume average against step-by-step loops.
- **K2:** signal detection on hand-built series: each condition, the confirmation candle, the time limits and session
  boundaries.
- **K3:** no look-ahead: trades from data cut at random times equal the full-data trades that ended before the cut.
- **K4:**
  - futures trades against a candle-by-candle loop;
  - option strike, expiry and prices against direct lookups in the option files.
- **K5:** printed trades, futures and options, checked by hand.
