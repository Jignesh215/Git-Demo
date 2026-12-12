# VIX-sized weekly Nifty iron condor: 2-year backtest on real option prices

*12 December 2026. The test was pre-registered in `PREREGISTRATION.md` (commit 82f4afc) before any profit or loss was
computed. Data: Upstox 1-minute candles of the actual option contracts traded each week, plus Nifty spot and India VIX.
No live orders were placed.*

## Bottom line
- **Fact: the condor lost money.** ₹10,00,000 became **₹9,53,378 (−4.7 %)** over 103 weeks at the traded prices, and
  **₹8,55,326 (−14.5 %)** when each fill is 0.25 point worse. Cash at 6.5 % would have ended at ₹11,33,638.
- **Fact: a high win rate did not make it profitable.** It won 79 of 103 weeks (76.7 %), averaging +29.7 points per
  winning week and −97.6 points per losing week. With those sizes it needed a 76.7 % win rate just to break even before
  charges (77.3 % after), and it won 76.7 %. Before charges it made −₹15,603 in total, which is nothing.
- **Fact: the downside was large.**
  - Maximum drawdown was ₹3,40,194 (30.4 %), from ₹11,20,090 on 3 February 2025 to ₹7,79,896 on 25 April 2025.
  - The account never regained the February 2025 peak.
  - Nine weeks lost 150 points or more; the worst lost ₹1,02,250.
- **Evidence: no edge.** Both pre-registered tests failed.
  - Mean profit per trade was −₹453, with a 95 % interval of −₹6,393 to +₹5,312.
  - The two years split −₹62,940 and +₹16,318.
- **Interpretation: the VIX overstatement was real, but the option prices already reflected it.**
  - Fact: Nifty finished inside ±1 implied SD in 75.7 % of these weeks, matching the 883-week calibration (76.7 %).
  - Fact: the credit collected at those strikes, 38 points on average against a 200-point wing, only just paid for the
    weeks that went beyond them (gross result −₹151 per trade).
- **Recommendation: do not trade this condor.** Do not pick a better-looking version from the sensitivity table either
  (section 3). None of them is distinguishable from zero, and none made money in both years.

## 1. The trade (as pre-registered)
Every week, on the Wednesday (Thursday if Wednesday is a holiday), using prices at 14:31:
1. **Implied move:** σ = spot × VIX/100 × √(days to exit/365). This is the move the market implies until the Tuesday
   exit; it averaged 438 points.
2. **Sell** the call at spot + 1σ and the put at spot − 1σ (nearest 50-point strike). **Buy** the call 200 points
   above and the put 200 points below.
3. **Hold** to Tuesday 15:10 and close all four legs at the traded prices of that minute. If the expiry comes first
   (7 holiday weeks with a Monday expiry), the legs settle at the official closing value of Nifty.
4. **Size and charges:**
   - ₹10 lakh, 8 lots per leg, using each contract's own lot size (25 / 75 / 65);
   - ₹20 per order, STT (including the April 2026 rise), exchange, SEBI and stamp charges, and GST.

The largest possible loss in a week was (200 − credit) × lot × 8: up to ₹1,12,080 at lot 75 and ₹97,292 at lot 65.

## 2. Primary results (1σ shorts, no stop)

![Equity](results/equity_ic.png)

| | Real prices | 0.25 point slippage per fill |
|---|---:|---:|
| Trades | 103 | 103 |
| Final capital | ₹9,53,378 | ₹8,55,326 |
| Net profit | −₹46,622 (−4.7 %) | −₹1,44,674 (−14.5 %) |
| CAGR | −2.4 % | −7.5 % |
| Maximum drawdown (daily, marked to market) | ₹3,40,194 (30.4 %) | ₹3,54,587 (31.8 %) |
| Sessions spent below the previous peak (longest run) | 455 of 494 | 455 of 494 |
| Sharpe / Sortino / Calmar | −0.10 / −0.11 / −0.08 | −0.30 / −0.33 / −0.24 |
| Win rate | 76.7 % | 75.7 % |
| Average win / average loss | ₹15,995 / −₹54,592 | ₹15,259 / −₹53,395 |
| Payoff ratio / profit factor | 0.29 / 0.96 | 0.29 / 0.89 |
| Expectancy per trade | −₹453 | −₹1,405 |
| Best / worst week | ₹31,547 / −₹1,02,250 | ₹30,347 / −₹1,02,849 |
| Longest losing streak | 3 weeks | 3 weeks |
| Exits | 96 scheduled, 7 settled | 96 scheduled, 7 settled |
| Average credit | 38.3 points (19 % of the wing) | 37.3 points |
| Charges / slippage | ₹31,019 / – | ₹30,977 / ₹98,094 |
| Year 1 (signals to 9 Dec 2025) / Year 2 | −₹62,940 / +₹16,318 | −₹1,18,377 / −₹26,297 |
| Thursday-expiry weeks (36) / Tuesday-expiry weeks (67) | −₹46,029 / −₹593 | −₹87,609 / −₹57,065 |

![Weekly result](results/weekly_ic.png)

**Where it lost.**
- **Losing weeks:** 24 in all, split almost evenly between the two sides. 11 were on the call side (−₹6,35,358) and 13
  on the put side (−₹6,74,846). Hedging only one side would not have fixed it.
- **Early 2025 drawdown:** seven of the 13 weeks from February to April 2025 lost money, as Nifty swung 0.9 to 2σ,
  down and then up, week after week.
- **Later losses:** they came in the sharp moves of October 2025, March 2026 (the worst month, −₹1,84,480),
  May–June 2026 and September–November 2026.
- **Settled weeks:** the 7 holiday weeks that settled at expiry lost ₹2,92,291 net (4 losses, 3 wins). The 96 weeks
  closed on Tuesday made +₹2,45,669. This is an observation from 7 weeks, not a finding. It echoes the earlier
  credit-spread study, where all 4 settled weeks lost.

![Payoff](results/payoff_ic.png)

The scatter is the trade's payoff shape:
- **Inside the short strikes:** a small gain almost every week.
- **Beyond them:** a loss that reaches its 150–170-point maximum once Nifty is about half a standard deviation (the
  200-point wing) further out.

In 24.3 % of weeks Nifty ended beyond a short strike. That was enough to cancel all the small gains.

## 3. Sensitivities (fixed before results; descriptive only)

![Variants](results/variants_ic.png)

| Version | Net, real prices | 95 % interval of mean per trade | Year 1 / Year 2 | Max drawdown | Net with 0.25 pt slippage |
|---|---:|---:|---:|---:|---:|
| Shorts at 0.75σ | +₹90,950 | −₹5,408 to +₹7,116 | −₹1,07,543 / +₹1,98,494 | 34.5 % | −₹7,611 |
| **Shorts at 1.0σ (primary)** | **−₹46,622** | **−₹6,393 to +₹5,312** | **−₹62,940 / +₹16,318** | **30.4 %** | **−₹1,44,674** |
| Shorts at 1.25σ | −₹86,798 | −₹6,157 to +₹4,151 | +₹17,394 / −₹1,04,192 | 24.1 % | −₹1,83,746 |
| 1.0σ, stop at 2× credit (every 5 min) | +₹1,29,402 | −₹4,238 to +₹6,443 | −₹21,694 / +₹1,51,095 | 31.0 % | +₹26,247 |

**How to read this table.**
- **Moving the strikes:** further away made things worse, not safer. At 1.25σ the win rate rose to 81.6 % but the
  credit fell to 24.9 points, and the version lost more.
- **Closer strikes:** 0.75σ made money at traded prices. All of it came in Year 2, and 0.25 point of slippage per fill
  erased it.
- **The stop:**
  - It fired in 22 weeks. In 16 of them the condor would have lost anyway, and the stop saved ₹4,26,393. In the other 6
    it would have won, and the stop cost ₹2,50,369.
  - It is the best-looking line here, but it lost money in Year 1. With slippage it made ₹26,247 in two years, a fifth
    of what cash earned.
  - Stop exits in real markets usually fill worse than a 5-minute last-traded-price check assumes.
- **Selection bias:** every interval includes zero. Picking the best of four versions after seeing them is how
  backtests overfit. None of these is a candidate without a new test on data not used here.

## 4. Pre-registered tests and hypotheses

| Test | Result | Verdict |
|---|---|---|
| P1: mean net profit per trade > 0, 95 % interval excluding zero | −₹453 (−₹6,393 to +₹5,312) | **Fail** |
| P3: net profit in both years | −₹62,940 / +₹16,318 | **Fail** |
| H1: average trade profitable before charges and slippage | −₹151 per trade (−₹6,077 to +₹5,597) | **Not supported**: no premium visible in these prices |
| H2: after charges and 0.25 pt slippage, interval includes zero | −₹1,405 (−₹7,359 to +₹4,356) | Supported; the estimate is negative |
| H3: five worst weeks cost more than half of all winning weeks' profit | ₹4,47,830 vs ₹12,63,582 (35 %) | **Not supported**: losses were spread over 24 weeks, 12 of them within 50 points of the maximum |

**Verdict: no edge on this sample.** Two years is also only one market period, with Nifty up just 5.2 %.

## 5. Context over the same dates (11 Dec 2024 to 8 Dec 2026)

| | Final value of ₹10 lakh |
|---|---:|
| VIX-direction ATM credit spread, real prices (earlier report) | ₹15,62,783 (+56.3 %), but its interval also included zero |
| Cash at 6.5 % a year | ₹11,33,638 (+13.4 %) |
| Nifty buy-and-hold (index, no dividends) | ₹10,52,494 (+5.2 %) |
| **Iron condor, real prices** | **₹9,53,378 (−4.7 %)** |
| Iron condor, 0.25 pt slippage | ₹8,55,326 (−14.5 %) |

## 6. Checks before the results were read (K1–K5)
- **K1, look-ahead: pass.** Strikes recomputed from data cut at 14:31 matched every week. Scrambling every option
  price after 14:31 left all strikes, fills and credits unchanged.
- **K2, payoff bounds: failed as written, explained.**
  - Entry spreads were all within [0, 200].
  - In the primary run, 6 of 103 trades fall outside the [credit − 200, credit] band. Five came out 0.05 point above the
    credit; one lost 0.25 point beyond the 200-point wing.
  - In each case the two legs' last trades in the 15:09 minute were not simultaneous. For example, the long wing last
    traded at 0.10 and the short strike at 0.05, or a deep in-the-money spread printed at 200.20.
  - The effect is ₹26–₹130 per trade and +₹4 in total. The pre-registered rule (fill at the traded price) was kept and
    this is logged as a deviation.
- **K3, independent re-implementation: pass.** 0 mismatches in 515 trades across five runs.
- **K4, hand checks: pass.**
  - Scheduled week (26 Nov 2025): credit 27.75 points, closed for 0.05, net ₹16,385.
  - Settled week (8 Apr 2026): all legs expired worthless, net ₹20,931.
  - Stop week (25 Feb 2026): the stop fired at 09:20 on expiry day, net −₹28,693.
- **K5, charges and completeness: pass.** Charges recomputed by hand: ₹235.15 against the engine's ₹235.15. No missing
  prices; every entry and exit price was at most 1 minute old.

**Deviations from the plan:**
1. K2, as above.
2. The intervals and yearly totals for the three sensitivities (section 3) were added for description only; the plan
   tests only the primary run.

Nothing else was changed after results were seen.

## 7. Assumptions and how they affect the conclusion
1. **Fills at the last traded price, with no bid/ask spread.** This is optimistic, which is why the slippage column
   exists. Real costs on four legs, entered and exited every week, are probably at least 0.25 point per fill. That makes
   the true result closer to the right-hand column, so it strengthens the "do not trade" conclusion.
2. **Margin.** I assumed ₹10 lakh covers 8 hedged condors. This was not checked against a broker's margin calculator.
   If margin were short, the size would be smaller and the rupee figures scale down, but the per-trade conclusion does
   not change.
3. **The stop** is checked on last traded prices every 5 minutes. Real stops in gaps fill worse.
4. **Sample.** 103 weeks, one 2-year period. The 18 December 2024 week is missing from Upstox and excluded. Other years
   could differ, but nothing here suggests a hidden edge.
5. Taxes on profits are not included.

## 8. Recommendation
- **Do not trade the VIX-sized weekly condor as specified.** It is roughly a zero-gross, negative-net trade with a 30 %
  drawdown and a 77 % win rate that hides the risk.
- **Do not adopt the 0.75σ or stop versions from this table.** If either is pursued, it must be written down and
  tested afresh: on more years of option prices, or forward on paper, before any capital.
- **What this changes in the earlier top-3 ranking.**
  - #3 (this condor) is now tested and rejected on this sample.
  - #2, the VIX-direction credit spread, remains promising but unproven: its interval included zero.
  - The only strategy with a confirmed out-of-sample edge is still Oversold-40F, which is in its paper test.

## Files
- **Code:** `data_ic.py` (fetch), `engine_ic.py` (trade simulation), `check_ic.py` (data checks and K1–K5), `study_ic.py`
  (all runs and tests), `charts_ic.py`.
- **Results:**
  - `results/summary.csv`, `results/tests.csv`, `results/context.csv`, `results/monthly.csv`;
  - `results/trades_*.csv` (every trade of every run), `results/equity_*.csv`;
  - `results/data_check.csv`, `results/checks_output.txt`.
- **Re-running:**
  - `python research/iron_condor/study_ic.py`, then `charts_ic.py`;
  - `check_ic.py data` and `check_ic.py` for the checks;
  - the option data is in `research/data_cache/ic/` (not committed; `data_ic.py` refetches it with an Upstox token).
