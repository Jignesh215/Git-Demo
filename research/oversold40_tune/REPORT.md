# Tuning Oversold-40F: 5,760 settings tested, judged on years they never saw

*12 December 2026. The search was pre-registered in `PLAN.md` (commit 69bc9bf) before any setting other than the
frozen one was run.*
- **Data:** the stored daily panel for the 218 stocks and Nifty 50 from 2005, plus the fresh Upstox sessions to
  11 December 2026.
- **Costs and cash:** 0.30 % round-trip cost; idle cash at 6 %.
- **No production change:** the running paper test and `research/oversold40/` were not changed.

## Bottom line
- **Fact: with hindsight, the most profitable setting for your 2-year window made ₹12,46,836.**
  - Window: 12 December 2024 to 11 December 2026; ₹10 lakh, whole shares.
  - Setting: RSI5 below 15, exit when RSI5 is above 60, 5-session time stop, stock above its 100-day average, no market
    filter, 10 positions of 10 %, no price stop.
  - That is +24.7 % against +14.0 % (₹11,39,910) for the frozen settings.
  - **But the setting was picked after seeing those two years.** Before December 2024 it ranked only 206th of
    5,760.
- **Fact: chosen honestly, in advance, tuning added nothing over your two years.**
  - The rule was the most profitable setting on 2005 to 11 December 2024 with a drawdown better than −20 %.
  - It picked RSI5 below 20, exit above 40, 20-session time stop, SMA100, no filter, 10 × 10 %, 10 % price stop.
  - Result: **₹11,39,125**, the same as the frozen ₹11,39,910, with twice the drawdown (−7.4 % against −3.8 %) and
    four times the costs (₹1,13,049 against ₹26,453).
- **Evidence: the same procedure since 2011 did worse than the frozen settings.**
  - It beat the frozen settings in only 4 of 8 two-year periods.
  - Chained together, 2011–2026, it earned **+21.7 % over cash against +89.2 %** for the frozen settings.
  - The worst period was 2019–20: −11.5 % a year over cash, with a −31 % drawdown, against +2.4 % for the frozen
    settings.
- **Verdict under the pre-registered rule: tuning is not useful. The frozen settings stay.**
  - The rule required the in-advance picks to beat the frozen settings in total and in at least 5 of 8 periods.
    They did neither.
  - The overfitting probability (PBO) of 0.32 was the one condition that passed.
- **What the search does teach (it holds in both periods):**
  - RSI5 beats RSI3 and RSI2, which trade too often.
  - Deeper entries (RSI below 10–15) beat shallower ones (25–30).
  - Bigger positions (10 × 10 %, 20 × 5 %) raise the drawdown far more than the return.
  - The market filter cuts drawdowns.
  - A 10 % price stop does not help.
  - The frozen settings already sit on this good ground. They beat 90.5 % of all 5,760 settings over the last two
    years. 79 % of settings earned less than cash.

![Walk-forward](results/walkforward_tune.png)

## 1. What was searched

| Input | Values tried | Frozen |
|---|---|---|
| RSI length | 2, 3, 5 | 5 |
| Entry: RSI below | 10, 15, 20, 25, 30 | 20 |
| Exit: RSI above | 40, 50, 60, 70 | 50 |
| Time stop (sessions) | 5, 10, 15, 20 | 10 |
| Stock trend: close above its SMA | 100, 200 | 200 |
| Market filter: Nifty above its 200-day SMA | on, off | on |
| Positions × size | 40 × 2.5 %, 20 × 5 %, 10 × 10 % | 40 × 2.5 % |
| Price stop | none; sell at the next open after a close 10 % below entry | none |

- **Combinations:** 3 × 5 × 4 × 4 × 2 × 2 × 3 × 2 = **5,760**.
- **Each one:** a continuous run from January 2005 to 11 December 2026.
- **Everything else fixed:** liquidity floor, ranking, next-open fills, costs and cash rate.

## 2. Hindsight: the most profitable settings on your two years
Whole shares from ₹10 lakh, 12 December 2024 to 11 December 2026, flat start. **These are hindsight, not
recommendations.**

| # | Setting | Final value | Trades | Max drawdown | Rank before Dec 2024 (of 5,760) |
|---:|---|---:|---:|---:|---:|
| 1 | RSI5 <15, exit >60, 5-day stop, SMA100, no filter, 10 × 10 % | ₹12,46,836 | 184 | −5.1 % | 206 |
| 2 | RSI5 <15, exit >70, 5-day stop, SMA100, no filter, 10 × 10 % | ₹12,45,645 | 184 | −5.4 % | 238 |
| 3 | RSI3 <10, exit >40, 20-day stop, SMA100, no filter, 10 × 10 % | ₹12,42,346 | 469 | −8.2 % | 22 |
| 4 | #1 with a 10 % price stop | ₹12,37,715 | 184 | −5.1 % | 217 |
| 5 | #2 with a 10 % price stop | ₹12,36,619 | 184 | −5.4 % | 243 |
| 6 | RSI5 <15, exit >60, 20-day stop, SMA100, no filter, 10 × 10 % | ₹12,34,905 | 148 | −8.6 % | 570 |
| 7 | RSI3 <10, exit >40, 15-day stop, SMA100, no filter, 10 × 10 % | ₹12,34,897 | 470 | −8.2 % | 23 |
| 8 | RSI5 <20, exit >70, 10-day stop, SMA200, filter on, 10 × 10 %, 10 % stop | ₹12,29,880 | 184 | −6.5 % | 2,538 |
| 9 | RSI5 <15, exit >40, 20-day stop, SMA100, no filter, 10 × 10 % | ₹12,29,223 | 167 | −6.0 % | 28 |
| 10 | RSI5 <15, exit >40, 5-day stop, SMA100, no filter, 10 × 10 % | ₹12,27,013 | 187 | −6.8 % | 59 |
| | **Frozen Oversold-40F** (rank 547 on these two years) | **₹11,39,910** | 348 | −3.8 % | 1,011 |
| | Median of all 5,760 | ₹10,54,027 | | | |
| | Cash at 6 % | ₹11,23,421 | | | |

**What the table shows.**
- **Size:** all ten use 10 positions of 10 %. In a period when buying the dip worked, the biggest bets made the most.
  That is leverage on the same signal, not a better signal (section 5).
- **Ranks before December 2024:** most of the ten were good but not the best, so nobody would have picked them in
  advance.
- **Most settings lost to cash:** 79 % of all 5,760 ended below cash; the frozen settings beat 90.5 % of them.

## 3. The honest test: picking in advance, eight times
For each two-year period, the setting was picked using only the years before it, by the pre-registered rule: highest
return over cash with a drawdown better than −20 %.

| Test period | Setting picked on the years before | Picked: over cash a year | Frozen | Median setting |
|---|---|---:|---:|---:|
| 2011–12 | RSI5 <30, exit >70, 5-day, SMA100, no filter, 10 × 10 %, 10 % stop | −4.8 % | −0.3 % | −2.0 % |
| 2013–14 | same | +1.7 % | +5.3 % | +3.8 % |
| 2015–16 | RSI3 <15, exit >40, 5-day, SMA200, no filter, 10 × 10 %, 10 % stop | +5.2 % | −0.1 % | +0.9 % |
| 2017–18 | same | +4.6 % | +1.3 % | −0.1 % |
| 2019–20 | same | **−11.5 %** (drawdown −31 %) | +2.4 % | −4.3 % |
| 2021–22 | RSI5 <25, exit >40, 5-day, SMA100, no filter, 10 × 10 %, 10 % stop | +0.4 % | +12.8 % | −1.6 % |
| 2023 – 11 Dec 2024 | RSI5 <20, exit >40, 20-day, SMA100, no filter, 10 × 10 %, 10 % stop | +15.7 % | +11.5 % | +13.8 % |
| **12 Dec 2024 – 11 Dec 2026** | same | +1.2 % | +0.9 % | −3.4 % |
| **Chained, 2011 – 2026** | | **+21.7 %** | **+89.2 %** | |

The secondary rule (highest Sharpe over cash) did no better: it beat the frozen settings in 2 of 8 periods, +56.1 %
chained.

**Why tuning fails here.**
- **The best past setting kept changing.** RSI3 for one stretch, RSI5 with entries anywhere from 20 to 30 for
  others, time stops of 5 and 20 days.
- **The pick always leaned to the riskiest sizing.** It chose 10 × 10 % with no market filter every time, so one bad
  crash (2020) wiped out years of gains.
- **The frozen settings were already near the top.** The search could not reliably find anything better.

![Training against later](results/scatter_tune.png)

**Overfitting probability (PBO):**
- **How it was measured:** the 2006–2026 history was cut into 16 blocks. In every one of 12,870 ways to choose on
  half and judge on the other half, the best setting on the choosing half was ranked on the judging half.
- **Result:** it landed in the bottom half 32 % of the time (PBO 0.32). Its average judged return over cash was
  +2.6 % a year.
- **Why that does not contradict section 3:** the grid's ranking is not pure noise, because bad settings stay bad. But
  PBO compares the pick with the median setting, which is poor. Section 3 compares it with the frozen settings, which
  are already in the top tenth.

## 4. Candidates on your two years, all metrics
Whole shares from ₹10 lakh, 12 December 2024 to 11 December 2026. Only the first two columns are fair tests. The last
two used these same two years to choose.

| | **Frozen** | Tuned to Dec 2024 (max profit) | Tuned to Dec 2024 (max Sharpe) | Hindsight best | Tuned on all data to Dec 2026 |
|---|---:|---:|---:|---:|---:|
| Setting | RSI5 <20, >50, 10-day, SMA200, filter, 40 × 2.5 % | RSI5 <20, >40, 20-day, SMA100, no filter, 10 × 10 %, 10 % stop | RSI5 <15, >40, 20-day, SMA100, filter, 20 × 5 %, 10 % stop | RSI5 <15, >60, 5-day, SMA100, no filter, 10 × 10 % | RSI5 <15, >40, 20-day, SMA100, no filter, 10 × 10 %, 10 % stop |
| Final value | **₹11,39,910** | ₹11,39,125 | ₹11,23,693 | ₹12,46,836 | ₹12,07,180 |
| Total return / CAGR | +14.0 % / 6.78 % | +13.9 % / 6.74 % | +12.4 % / 6.02 % | +24.7 % / 11.69 % | +20.7 % / 9.89 % |
| Over cash, a year | +0.72 % | +0.69 % | +0.00 % | +5.35 % | +3.66 % |
| Profit from trades / from interest | ₹28,374 / ₹1,11,536 | ₹63,334 / ₹75,791 | ₹7,886 / ₹1,15,807 | ₹1,36,844 / ₹1,09,992 | ₹99,920 / ₹1,07,260 |
| Maximum drawdown | **−3.8 %** | −7.4 % | −4.5 % | −5.1 % | −6.0 % |
| Volatility / Sharpe over cash | 3.9 % / 0.21 | 10.4 % / 0.12 | 3.0 % / 0.02 | 6.6 % / 0.83 | 6.9 % / 0.57 |
| Trades / win rate | 348 / 62 % | 373 / 65 % | 105 / 64 % | 184 / 55 % | 173 / 66 % |
| Average win / loss | ₹800 / −₹1,094 | ₹2,688 / −₹4,482 | ₹1,396 / −₹2,254 | ₹4,027 / −₹3,251 | ₹3,340 / −₹4,761 |
| Profit factor | 1.20 | 1.11 | 1.09 | 1.51 | 1.36 |
| Worst trade | −₹7,251 | −₹14,894 | −₹9,830 | −₹21,588 | −₹15,134 |
| Costs paid | ₹26,453 | ₹1,13,049 | ₹15,965 | ₹61,872 | ₹57,053 |
| Average invested | 11 % | 36 % | 6 % | 17 % | 18 % |
| Mean per trade over cash (95 % interval) | +0.16 % (−0.69 to +1.14) | +0.07 % (−0.67 to +0.77) | +0.02 % (−1.14 to +1.94) | +0.61 % (−0.31 to +1.70) | +0.46 % (−0.59 to +1.56) |
| 2005 – Dec 2024: over cash a year / drawdown | +3.4 % / −8.7 % | +6.7 % / −17.6 % | +3.6 % / −4.0 % | +4.8 % / −12.5 % | +6.5 % / −9.6 % |

**Reading the hindsight columns.**
- **No column is distinguishable from zero.** Even the hindsight best's per-trade interval includes zero.
- **The all-data pick:** it looks attractive at +6.25 % a year over cash on 2005–2026. But section 3 shows that settings
  chosen this way lost most of their edge in the following years.

![Candidates](results/equity_tune.png)

## 5. Which inputs matter
Average return over cash a year of every setting sharing a value, in 2005 to 11 December 2024 and in the last two
years:

![Inputs](results/inputs_tune.png)

**Consistent in both periods:**
- **RSI length:** 5 best, 2 worst. RSI2 trades about five times as often, and costs eat it.
- **Entry level:** the deeper the better. Below 10–15 beats below 25–30.
- **Position size:** 40 × 2.5 % has the shallowest drawdowns: −15 % average over 2005–2024 against −32 % for
  10 × 10 %. In the last two years it also had the best average return.
- **Market filter:**
  - Drawdowns are lower with it on: −21 % against −27 % average before December 2024, −8 % against −15 % since.
  - The return over cash was about the same before December 2024 and better with the filter since.
- **Price stop of 10 %:** no help in either period.

**Not consistent:** the exit level (40–70) and the time stop beyond 10 sessions. A 5-session stop was the worst.

**One change at a time from the frozen settings** (`results/neighbours.csv`):

| Change | 2005–2026 over cash a year | Max drawdown | Last 2 years (₹10 lakh) | 2-year periods better than frozen |
|---|---:|---:|---:|---:|
| none (frozen) | +3.20 % | −8.7 % | ₹11,39,910 | – |
| time stop 20 sessions | +3.49 % | −8.7 % | ₹11,68,373 | 7 of 8 |
| time stop 15 sessions | +3.45 % | −8.7 % | ₹11,54,629 | 5 of 8 |
| exit RSI above 60 | +3.37 % | −8.6 % | ₹11,60,283 | 6 of 8 |
| exit RSI above 40 | +3.19 % | −7.8 % | ₹11,42,988 | 4 of 8 |
| SMA100 | +3.11 % | −7.1 % | ₹11,30,298 | 4 of 8 |
| 10 % price stop | +3.02 % | −7.0 % | ₹11,43,863 | 3 of 8 |
| entry RSI below 15 | +2.56 % | −4.4 % | ₹11,21,354 | 2 of 8 |
| 20 × 5 % | +3.07 % | −17.4 % | ₹11,22,656 | 4 of 8 |
| 10 × 10 % | +2.30 % | −21.0 % | ₹10,78,767 | 3 of 8 |
| filter off | +2.72 % | −15.7 % | ₹10,89,494 | 5 of 8 |
| RSI3 | +2.35 % | −13.1 % | ₹11,06,318 | 4 of 8 |
| RSI2 | −0.63 % | −15.7 % | ₹10,62,772 | 0 of 8 |

**What the one-change table shows.**
- **A plateau, not a peak:** no single change improves the frozen settings by more than 0.3 point a year, and most
  make them worse.
- **The most consistent tweak is a 20-session time stop.** It was better in 7 of 8 periods and made ₹28,463 more in
  your window.
- **That could still be luck:** with 16 changes examined, there is roughly a 40 % chance that at least one looks
  this consistent by chance. It is worth testing forward, not adopting.

## 6. Checks (all pass; `results/checks_output.txt`)
- **C1, the search engine with the frozen settings:**
  - reproduces the production replay exactly over 2005 to 4 December 2026, with and without the filter: 3,643 and
    4,477 identical trades, equity difference 0;
  - reproduces the 2-year report exactly: ₹11,39,910 and the same 348 trades.
- **C2:** the stop-capable book without a stop gives the same 7,465 trades as the production book on a non-frozen
  setting.
- **C3:** all 210 stop exits in a test run had a close at least 10 % below entry on the flag day, and none earlier.
- **C4:** for RSI2 and SMA100, signals computed on data cut at 10 random dates equal the full-data signals.

## 7. Limits
- **Survivorship bias:** today's F&O list flatters every setting alike. It matters most for the aggressive ones, which
  hold fewer, bigger positions.
- **Search mode:**
  - the search ran in research mode (fractional units); the candidates in section 4 were re-run with whole shares;
  - 10 × 10 % positions of about ₹1 lakh are easier to fill than 40 small ones, but each loss hurts more.
- **Not modelled:** taxes and dividends.
- **Idle cash at 6 %:** this is again most of every setting's profit except the hindsight ones.

## 8. Recommendation
- **Keep the frozen Oversold-40F settings and the paper test exactly as they are.** The pre-registered test says
  fine-tuning for maximum profit would not have helped. Since 2011 it would have cost about three-quarters of the
  excess return.
- **Do not trade the hindsight winners.** Their extra profit came from 10 × 10 % sizing in a period that happened to
  reward it. The same choice made in 2019 lost 11.5 % a year over cash with a −31 % drawdown.
- **To try one improvement, test the 20-session time stop forward,** as a separate paper track next to the current
  one. It must not replace the frozen rules; that would restart the paper-test clock (DESIGN.md section 11).

## Files
- **Code:**
  - `engine_tune.py`: search runner on the production core;
  - `check_tune.py`: checks C1–C4;
  - `grid.py`: 5,760 runs;
  - `study_tune.py`: walk-forward, PBO, hindsight, inputs, candidates;
  - `charts_tune.py`: the charts.
- **Results:**
  - `results/walkforward.csv`, `results/pbo.csv`, `results/hindsight_top10.csv`, `results/input_effects.csv`,
    `results/neighbours.csv`, `results/candidates_summary.csv`;
  - `results/grid_meta.csv` (every setting's trade statistics) and `results/grid_window_stats.csv`;
  - `results/two_year_whole_shares.csv` (every setting on your window);
  - each candidate's trades and equity: `results/trades_cand_*.csv` and `results/equity_cand_*.csv`.
