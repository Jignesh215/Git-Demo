# 9/15 EMA + liquidity sweep (screenshot setup) on Nifty options: 6-month backtest

*13 December 2026.*
- **Rules:** read from the screenshot ("9, 15 EMA + Liquidity Sweep — SMC & EMA Crossover Strategy", Fintrade with
  Deb; `RULES.md`).
- **Test plan:** committed before any trade was simulated (`PREREGISTRATION.md`, commit e0ed454).
- **Data:** Upstox 1-minute Nifty 50 candles and the 1-minute candles of every ATM weekly option traded, 12 June to
  11 December 2026.
- No order was placed.

## Bottom line
- **Fact: the setup is rare.** On the 5-minute Nifty chart it formed 16 times in six months, and 15 were traded (one
  came while a position was open). None formed in November or December 2026.
- **Fact: the result was a small profit.**
  - Buying 10 lots of the ATM option per signal (CE for bullish, PE for bearish), ₹10 lakh made **+₹16,965 (+1.7 %)**
    after all charges and slippage.
  - Per lot that is +₹1,696, or ₹113 a trade.
  - 5 of 15 trades won. Three reached the 1:4 target and earned ₹82,794; ten were stopped out and lost ₹77,896.
- **Evidence: that profit cannot be told apart from luck.**
  - The average trade made +₹1,131, but its 95 % interval runs from −₹5,957 to +₹9,163.
  - On the Nifty chart the setup averaged +0.27 R per trade. Random entries on the same days, in the same direction
    with the same stop, did as well or better in 31 % of 1,000 trials; a real edge would need under 5 %.
- **Evidence: the result depends on fine print.** Small changes to definitions the screenshot leaves open flip the
  sign:
  - "equal lows" within 0.02 %: +₹56,778; within 0.08 %: −₹50,795;
  - 15-minute chart: −₹34,154;
  - 3-minute chart: +₹1,73,155 from 44 trades, but its interval still includes zero, and it is the best of 12 versions
    picked after the fact.
- **Supported in direction, not proven:**
  - Without the liquidity sweep, the plain 9/15 crossover-and-retest lost ₹2,14,463 over 174 trades.
  - Without waiting for the retest, the setup lost ₹1,20,806 over 19 trades and never reached the target.
  - So the sweep and the retest are the parts that matter, but 15 trades cannot prove they work.
- **Recommendation: do not trade it with real money on this evidence.**
  - Six months hold too few setups to judge.
  - The next step is a two-year backtest (Upstox has the option data) or a forward paper test with these exact rules.

![Cumulative](results/cumulative_sw.png)

## 1. The setup as tested
Read from the screenshot (full detail and every choice in `RULES.md`):
1. **Equal lows:** in a downtrend (9 EMA below 15 EMA), two swing lows form within 0.04 % of each other (about 10
   Nifty points).
2. **Liquidity sweep:** a candle wicks below those lows and closes back above them.
3. **Crossover and MSS:** within 12 candles, the 9 EMA crosses above the 15 EMA and price closes above the last lower
   high.
4. **EMA retest:** within the next 12 candles, price pulls back to touch the 9 EMA while holding above the 15 EMA.
5. **Entry:** on the first green candle closing above the 9 EMA, buy the ATM call of the next weekly expiry at that
   moment.
6. **Exits:**
   - stop below the retest low (at least 10 points);
   - target at 4 × the risk on the Nifty chart;
   - otherwise out at 15:15.
7. **Bearish:** the mirror image (equal highs, sweep above, cross down), buying the ATM put.

**Execution:**
- 5-minute Nifty candles; entries between 09:30 and 14:30; one position at a time.
- Option prices: the actual traded prices of that minute, plus 0.25 point slippage each way.
- Upstox charges: ₹20 per order, STT 0.15 % of the sale, exchange, SEBI, stamp and GST.
- 10 lots (650 units) per trade on a ₹10 lakh account.

## 2. Results (5-minute chart, as in the screenshot)

| Metric | Value |
|---|---:|
| Trades | **15** (6 calls, 9 puts) in 126 sessions |
| Net profit, ₹10 lakh account (10 lots) | **+₹16,965 (+1.7 %)** |
| Per lot | +₹1,696 in total, +₹113 a trade |
| Gross profit / charges | ₹20,508 / ₹3,543 |
| Win rate | 33 % (5 of 15) |
| Hit the 1:4 target / stopped out / squared off | 3 (20 %) / 10 (67 %) / 2 (13 %) |
| Average win / average loss | +₹18,972 / −₹7,790 |
| Payoff ratio / profit factor | 2.44 / 1.22 |
| Expectancy per trade (95 % interval) | +₹1,131 (−₹5,957 to +₹9,163) |
| Best / worst trade | +₹36,551 / −₹18,010 |
| Maximum drawdown | −₹35,531 (−3.4 %) |
| Sharpe (daily) | 0.41 |
| Longest losing streak | 3 |
| Average holding time | 53 minutes |
| Median risk on the Nifty chart | 19.3 points |
| Average option premium paid | ₹121 |
| Average Nifty result / best move after entry | +0.27 R / +1.66 R |
| Months positive | 3 of 5 months with trades (none in November or December) |

![Trades](results/trades_sw.png)

**By month:**

| | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
|---|---:|---:|---:|---:|---:|---:|---:|
| Trades | 2 | 2 | 6 | 1 | 4 | 0 | 0 |
| Net | −₹877 | +₹5,258 | +₹26,720 | −₹15,156 | +₹1,020 | – | – |

**By side:**
- Puts: 9 trades, +₹12,587.
- Calls: 6 trades, +₹4,377.

**How the option behaved:**
- When Nifty hit the 1:4 target, the option gained 44 % on average.
- When Nifty hit the stop, the option lost 9 %.
- This favourable asymmetry is why three winners paid for ten losers.

## 3. Pre-registered tests

| Test | Result | Verdict |
|---|---|---|
| Mean net profit per trade above zero, interval excluding zero | +₹1,131 (−₹5,957 to +₹9,163) | **Not shown** |
| Profitable in at least 4 of 6 months | 3 of 5 months with trades | **Not met** |
| Beats random entries (95th percentile) on the Nifty chart | +0.27 R against a random mean of +0.06 R; 69th percentile (95th = +0.84 R) | **Not shown** |

![Random entries](results/null_sw.png)

## 4. Versions (one change each; fixed before results)

| Version | Trades | Net (₹10 lakh, 10 lots) | Per trade (95 % interval) | Win rate | 1:4 reached |
|---|---:|---:|---:|---:|---:|
| **A screenshot rules, 5-minute** | **15** | **+₹16,965** | **+₹1,131 (−₹5,957 to +₹9,163)** | **33 %** | **20 %** |
| B 3-minute chart | 44 | +₹1,73,155 | +₹3,935 (−₹1,350 to +₹9,577) | 30 % | 25 % |
| C 15-minute chart | 4 | −₹34,154 | −₹8,538 (−₹15,226 to −₹2,395) | 25 % | 0 % |
| D equal lows within 0.02 % | 13 | +₹56,778 | +₹4,368 (−₹3,250 to +₹13,033) | 46 % | 31 % |
| E equal lows within 0.08 % | 22 | −₹50,795 | −₹2,309 (−₹8,062 to +₹4,933) | 23 % | 14 % |
| F plain 9/15 crossover + retest, no sweep | 174 | −₹2,14,463 | −₹1,233 (−₹4,102 to +₹1,994) | 22 % | 15 % |
| G no retest: enter right after the MSS and crossover | 19 | −₹1,20,806 | −₹6,358 (−₹13,760 to +₹1,835) | 21 % | 0 % |
| H target 1:2 | 15 | −₹19,236 | −₹1,282 | 33 % | 33 % (2R) |
| I target 1:3 | 15 | +₹10,996 | +₹733 | 33 % | 27 % (3R) |
| J same-day expiry on expiry days | 15 | +₹17,602 | +₹1,173 | 33 % | 20 % |
| K no slippage | 15 | +₹21,836 | +₹1,456 | 33 % | 20 % |
| L 0.5 point slippage | 15 | +₹12,093 | +₹806 | 33 % | 20 % |

![Versions](results/variants_sw.png)

**What the versions say.**
- **The 3-minute chart looked best:** +₹1,73,155, 6 of 7 months positive, maximum drawdown −₹52,579.
  - It is one of 12 versions, chosen here only because it did best, and its interval still includes zero.
  - Treat it as a hypothesis to test on other data, not a finding.
- **The sweep and the retest are the useful parts:**
  - Without the sweep, the plain crossover setup traded 174 times for −0.01 R on the Nifty chart: no edge.
  - Without the retest wait, no trade reached 1:4.

## 5. The screenshot's claims

| # | Claim | Result | Verdict |
|---|---|---|---|
| S1 | The setup reaches a 1:4 target ("TP reached") | 3 of 15 trades (20 %); 10 of 15 hit the stop. At 1:4, 20 % winners only breaks even before costs | **Not typical**: the example shows the best case |
| S2 | The EMA retest is the "optimal entry" | Entering without the retest: −₹1,20,806, no target hit; with it: +₹16,965 | **Supported in direction** (small samples) |
| S3 | The liquidity sweep adds an edge to the 9/15 crossover | Crossover alone: −₹2,14,463 over 174 trades; with the sweep +₹16,965 over 15. But the sweep version does not beat random timing | **Supported in direction, not proven** |
| S4 | A "clean impulse" follows the entry | Average best move after entry 1.66 R; only 20 % went on to 4 R | **Usually not** |
| S5 | It makes money trading Nifty options (your question) | +₹16,965 on ₹10 lakh in six months, interval spans zero | **Not proven** |

## 6. Checks (all pass; `results/checks_output.txt`)
- **K1, look-ahead:** setups found on data cut at 18 moments (12 random, 6 at entry instants) equal the full-data
  setups.
- **K2, independent re-implementation:** a candle-by-candle state machine found exactly the same setups on four
  versions (16, 47, 22 and 13).
- **K3, hand checks** (each step matches the candles):
  - call, 16 June 2026: equal lows at 11:35 and 12:00, sweep 12:20, armed 13:10, retest 13:15, trigger 13:20, entry
    13:25 at 23,956.35, stop 23,935.50, squared off;
  - put, 18 June 2026: stopped out.
- **K4, charges:** recomputed by hand, equal to the paisa.
- **K5:** no overlapping positions, no entry outside 09:30–14:30, no missing option price.

## 7. Limits
1. **Six months is too short for a setup this rare.** Fifteen trades cannot separate a real edge from luck; about 60 or
   more would be needed.
2. **The screenshot is a drawing.**
   - The timeframe, what counts as "equal", and the exact entry candle are not specified.
   - The choices made here were fixed before results and varied in section 4.
   - A discretionary trader reading the chart could pick different setups.
3. **The option exits when Nifty hits its level, using the option's price at the end of that minute.** Real fills
   would differ a little either way.
4. **Taxes are not included.**

## 8. Recommendation
- **Not with real money yet.** The six-month result is a small, statistically meaningless profit.
- **To pursue the setup, get more evidence before committing capital.** Either:
  1. **Backtest two years:** run the same pre-registered rules over 2025–2026, roughly 60 trades on the 5-minute
     chart. Test the 3-minute version there as a new, separately pre-registered hypothesis.
  2. **Paper-trade forward:** follow these exact rules for three to six months.

## Files
- **Rules and plan:** `RULES.md`, `PREREGISTRATION.md`.
- **Code:** `data_spot.py`, `data_opt.py`, `engine_sw.py`, `check_sw.py`, `study_sw.py`, `charts_sw.py`.
- **Results:**
  - every trade: `results/trades_primary.csv`;
  - versions B, C, F and G: `results/trades_*.csv`;
  - `results/summary_variants.csv`, `results/tests.csv`;
  - `results/by_month.csv`, `results/by_side.csv`, `results/by_exit.csv`;
  - `results/study_output.txt`, `results/checks_output.txt`.
