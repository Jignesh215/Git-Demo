# "Nifty Alpha Edge" (hedged131): backtest of its weekly trade from ₹10 lakh, last 2 years and last 6 months

*Pre-registered in [`PREREGISTRATION.md`](PREREGISTRATION.md) (commit f7d7729) before any profit or loss was computed.
Data: Upstox 1-minute candles. Every figure is after charges and slippage unless it says otherwise. Run on
11 December 2026.*

## 1. Bottom line
**What could be tested:**
- The provider's direction signal reads the live Nifty order book. No history of the order book exists in Upstox's data,
  so **the provider's exact strategy cannot be backtested by anyone without that data.**
- This study tests everything else in the PDF exactly as written: the strikes, timing, size, the futures-target exit,
  the Tuesday 15:10 exit and the costs. The weekly direction comes from three simple rules instead:
  - always bearish;
  - always bullish;
  - a VIX rule built from the PDF's own filter: bearish when India VIX is below 12.5, bullish otherwise.
- Random directions and a "skill curve" show what the signal would have to achieve.

**Results:**

| ₹10 lakh start | Always bearish | VIX rule | Always bullish | Random direction (median of 1,000) |
|---|---|---|---|---|
| **Last 2 years** (102 weeks) | **₹15.2 lakh (+52.0 %)** | **₹15.1 lakh (+51.1 %)** | **Account wiped out** (below ₹0 by 30 Apr 2026) | ₹7.9 lakh (−21.2 %) |
| **Last 6 months** (26 weeks) | ₹7.7 lakh (−23.4 %) | ₹15.9 lakh (+58.7 %) | ₹12.3 lakh (+22.6 %) | ₹10.0 lakh (−0.3 %) |

**What it means:**
- **The trade has no edge of its own.** With random directions, 69 % of 2-year runs lost money. All the profit or loss
  comes from the direction call.
- **No rule passed the pre-registered test.** Always bearish and the VIX rule made about +51 % over 2 years, and both
  beat random directions. But their profit per trade is not statistically different from zero: the 95 % intervals run
  from about −₹4,000 to −₹5,500 at the low end to +₹14,000 to +₹15,000 at the high end, per trade.
- **The results flip between periods.**
  - Always bearish made ₹7.5 lakh in the first 76 weeks, then lost ₹2.3 lakh in the last 26.
  - The VIX rule lost ₹77,000 in the first 76 weeks; all of its 2-year profit came from the last 6 months.
  - Always bullish lost ₹11.7 lakh in the first 76 weeks, then made ₹2.3 lakh.
- **The risk is large even when the result is good.**
  - Worst single weeks were ₹76,000–89,000 (7.6–8.9 % of the ₹10 lakh).
  - The VIX rule's equity fell ₹5.4 lakh from its peak (39 %).
  - Always bearish ended the 2 years with 8 losing weeks in a row.
- **The provider's signal would need to be right about 60 % of weeks.** At 55 % accuracy the trade only matches cash
  on average; at 60 % it loses money in 1 run in 10. The PDF gives no evidence of any accuracy.

![2-year equity](results/equity_W2.png)

## 2. What was tested
The trade, exactly as the PDF specifies it (details in the pre-registration):

| Step | Rule used |
|---|---|
| Signal day | Wednesday (Thursday if Wednesday is a holiday); one trade a week |
| Decision time | 14:30 (the PDF's latest decision time); orders at 14:31 |
| Expiry | Next weekly expiry at least 2 days away. From Sep 2025: next Tuesday |
| Strikes | ATM = strike nearest Nifty spot. Bearish: buy the call at ATM + 200, sell the ATM call. Bullish: buy the put at ATM − 200, sell the ATM put |
| Size | 1 lot per leg per ₹1,25,000 → **8 units**, constant. Lot 65 in 2026, 75 in 2025 (25 in two early weeks) |
| Profit exit | When Nifty futures move 300 points the trade's way (400 on Mon/Tue), close the spread |
| Time exit | Tuesday 15:10; if that Tuesday is a holiday, the options settle at expiry |
| Stop loss | None (as in the PDF); the most a spread can lose is 200 points minus the credit |
| Fills | Last traded price ± 0.25 point per leg per fill (stress test: ± 1.0) |
| Charges | ₹20 per order, STT 0.1 % on sales, NSE 0.03503 %, SEBI fee, stamp duty 0.003 %, GST 18 % |

**Data:** 1-minute candles for every option leg, the nearest Nifty future, Nifty spot and India VIX.
- At every entry and exit the last trade used was at most 1 minute old.
- Two weeks (11 and 18 December 2024) are excluded because Upstox has no candles for the December 2024 expiry.
- The 2-year window covers 102 weeks, 26 December 2024 to 8 December 2026. The 6-month window covers 26 weeks,
  10 June to 8 December 2026, and is the last part of the 2-year window, restarted at ₹10 lakh.

**Checks** (`check_nae.py`), all passed before results were read:
- **Look-ahead:** none. Every entry stays the same when the data after the order time is removed or scrambled.
- **Independent rebuild:** a second implementation reproduced all 816 trades with 0 differences.
- **Hand checks:** a target week, a Tuesday-exit week and an expiry-settlement week were checked by hand from raw
  candles.
- **Charges:** one week was recomputed by hand and matched to the paisa.

## 3. Last 2 years (102 weeks, 26 Dec 2024 – 8 Dec 2026)

### 3.1 All metrics
| Metric | Always bearish | VIX rule | Always bullish |
|---|---|---|---|
| Start capital | ₹10,00,000 | ₹10,00,000 | ₹10,00,000 |
| **Final capital** | **₹15,19,956** | **₹15,10,934** | **₹59,876 ¹** |
| Net profit | +₹5,19,956 | +₹5,10,934 | −₹9,40,124 |
| Total return | +52.0 % | +51.1 % | −94.0 % |
| Annual return (CAGR) | +23.9 % | +23.6 % | n/a ¹ |
| Max drawdown, ₹ | ₹3,72,477 | ₹5,36,871 | ₹13,25,194 |
| Max drawdown, from peak | 19.7 % | 39.0 % | wiped out |
| Max drawdown, as % of the ₹10 lakh start ² | 37.2 % | 53.7 % | 132.5 % |
| Lowest equity | ₹9,79,468 (20 Oct 2025) | ₹6,69,047 (9 Apr 2025) | −₹3,09,147 (1 Oct 2026) |
| Longest time below a previous peak | 183 sessions | 176 sessions | 474 sessions |
| Sharpe ratio (weekly, annualised) | 0.87 | 0.83 | −1.44 |
| Sortino ratio | 1.20 | 1.10 | −1.62 |
| Calmar ratio (CAGR ÷ drawdown from peak) | 1.22 | 0.61 | n/a |
| Trades | 102 | 102 | 102 |
| Bearish / bullish weeks | 102 / 0 | 37 / 65 | 0 / 102 |
| Win rate | 62.7 % | 65.7 % | 53.9 % |
| Win rate needed to break even (given its average win and loss) | 56.5 % | 59.8 % | 64.7 % |
| Average win | ₹35,477 | ₹34,240 | ₹30,192 |
| Average loss | ₹46,067 | ₹50,947 | ₹55,334 |
| Payoff ratio (average win ÷ average loss) | 0.77 | 0.67 | 0.55 |
| Profit factor | 1.30 | 1.29 | 0.64 |
| Expectancy per trade | +₹5,098 | +₹5,009 | −₹9,217 |
| Expectancy, index points per unit | +9.6 | +9.2 | −16.5 |
| Best week | +₹56,601 | +₹55,444 | +₹43,498 |
| Worst week | −₹75,619 | −₹76,596 | −₹89,316 |
| Longest losing streak | 8 weeks | 4 weeks | 5 weeks |
| Average credit collected | 89.1 points | 77.4 points | 68.2 points |
| Exits: futures target / Tuesday 15:10 / expiry settlement | 35 % / 61 % / 4 % | 35 % / 61 % / 4 % | 25 % / 72 % / 3 % |
| Average days held | 4.6 | 4.6 | 5.0 |
| Charges paid | ₹37,044 | ₹34,308 | ₹35,314 |
| Slippage paid | ₹53,958 | ₹53,832 | ₹53,814 |
| Weeks on the side that did better | 52.9 % | 59.8 % | 47.1 % |
| *Same dates: Nifty 50 +9.2 %; cash at 6.5 % a year +13.1 %* | | | |

¹ The always-bullish account fell below ₹2 lakh on 13 March 2026 and below zero on 30 April 2026. The PDF keeps the
unit count fixed, so the simulation kept trading, but a broker would have stopped the account. The later figures could
not have happened.

² Because the size stays at 8 units whatever the profit, a drawdown is also shown against the ₹10 lakh the size is
based on.

### 3.2 Against random directions and the pre-registered tests
**Random directions:** 1,000 runs with a coin flip each week, same weeks and costs.
- Median result −₹2.1 lakh (−21 %); middle 90 % of runs from −₹9.2 lakh to +₹4.2 lakh.
- 69 % of runs lost money.
- The median run's worst drawdown was 48 % from peak.

| Test | Always bearish | VIX rule | Always bullish |
|---|---|---|---|
| **P1:** mean profit per trade > 0, with its 95 % interval (months resampled) above 0 | +₹5,098 (−₹3,989 to +₹14,085): **fail** | +₹5,009 (−₹5,453 to +₹14,825): **fail** | −₹9,217 (−₹18,931 to +₹211): **fail** |
| **P2:** above the 95th percentile of random runs (₹4,113 a trade) | **pass** | **pass** | fail |
| **P3:** profit in both years | +₹2,38,657 and +₹2,81,299: **pass** | +₹1,60,030 and +₹3,50,904: **pass** | −₹5,40,018 and −₹4,00,106: fail |
| **Verdict (all three needed)** | **not shown** | **not shown** | no |

Year 1 = 50 trades signalled up to 9 December 2025; Year 2 = 52 trades.

### 3.3 By expiry era
Until August 2025 Nifty weekly options expired on Thursday. The PDF's rules then pick the next week's Thursday expiry
and exit on Tuesday, two days before it. From September 2025 the rules give exactly the documented trade.

| Era | Always bearish | VIX rule | Always bullish |
|---|---|---|---|
| Thursday expiry (35 weeks) | +₹1,43,046; 65.7 % wins | −₹6,855; 60.0 % wins | −₹4,24,149; 45.7 % wins |
| Tuesday expiry (67 weeks, the documented trade) | +₹3,76,910; 61.2 % wins | +₹5,17,789; 68.7 % wins | −₹5,15,975; 58.2 % wins |

### 3.4 Profit and loss by month (₹ thousand, by exit date)
| Month | Bearish | VIX rule | Bullish | | Month | Bearish | VIX rule | Bullish |
|---|---|---|---|---|---|---|---|---|
| Dec 2024 | +16.1 | −10.0 | −10.0 | | Jan 2026 | +143.6 | +129.0 | −90.9 |
| Jan 2025 | +83.3 | −40.5 | −40.5 | | Feb 2026 | +162.2 | +131.1 | −72.7 |
| Feb 2025 | +85.7 | −149.7 | −149.7 | | Mar 2026 | +123.6 | −250.0 | −250.0 |
| Mar 2025 | −132.4 | +8.0 | +8.0 | | Apr 2026 | +70.7 | −28.7 | −28.7 |
| Apr 2025 | −30.1 | −70.0 | −70.0 | | May 2026 | −29.6 | −64.9 | −64.9 |
| May 2025 | +55.3 | +64.2 | +64.2 | | Jun 2026 | +116.3 | −184.5 | −184.5 |
| Jun 2025 | −34.6 | +0.9 | +0.9 | | Jul 2026 | −101.7 | +142.2 | +142.2 |
| Jul 2025 | +48.3 | +138.7 | −138.7 | | Aug 2026 | −0.1 | −24.3 | +65.0 |
| Aug 2025 | +51.5 | +51.5 | −88.4 | | Sep 2026 | +159.4 | +204.2 | −246.8 |
| Sep 2025 | −6.8 | −6.8 | −42.2 | | Oct 2026 | −26.7 | +158.6 | +158.6 |
| Oct 2025 | −57.7 | −57.7 | +99.5 | | Nov 2026 | −178.7 | +106.2 | +106.2 |
| Nov 2025 | +60.5 | +131.8 | −76.0 | | Dec 2026 | −110.2 | +79.4 | +79.4 |
| Dec 2025 | +52.1 | +52.1 | −110.1 | | | | | |

Losing months: always bearish 11 of 25, VIX rule 11 of 25, always bullish 16 of 25 (December 2026 holds only two exits).

![Weekly P&L](results/weekly_pnl.png)

## 4. Last 6 months (26 weeks, 10 Jun – 8 Dec 2026, fresh ₹10 lakh)
| Metric | Always bearish | VIX rule | Always bullish |
|---|---|---|---|
| **Final capital** | **₹7,66,145** | **₹15,87,441** | **₹12,25,725** |
| Net profit | −₹2,33,855 | +₹5,87,441 | +₹2,25,725 |
| Return over 6 months | −23.4 % | +58.7 % | +22.6 % |
| Annualised (extrapolated from 26 weeks, not a forecast) | −41.6 % | +155.3 % | +51.1 % |
| Max drawdown, ₹ | ₹3,72,477 | ₹1,38,786 | ₹2,72,911 |
| Max drawdown, from peak / as % of start | 32.7 % / 37.2 % | 13.1 % / 13.9 % | 24.2 % / 27.3 % |
| Longest time below a previous peak | 49 sessions | 24 sessions | 65 sessions |
| Sharpe / Sortino (26 weeks only, very noisy) | −1.45 / −1.77 | 5.09 / 8.45 | 1.47 / 1.98 |
| Trades (bearish / bullish) | 26 (26 / 0) | 26 (7 / 19) | 26 (0 / 26) |
| Win rate | 42.3 % | 84.6 % | 73.1 % |
| Average win / average loss | ₹38,984 / ₹44,179 | ₹35,498 / ₹48,379 | ₹33,064 / ₹57,499 |
| Payoff ratio / profit factor | 0.88 / 0.65 | 0.73 / 4.04 | 0.58 / 1.56 |
| Expectancy per trade | −₹8,994 | +₹22,594 | +₹8,682 |
| Best / worst week | +₹53,945 / −₹66,037 | +₹53,945 / −₹61,514 | +₹43,498 / −₹78,137 |
| Longest losing streak | 8 weeks | 2 weeks | 3 weeks |
| Average credit | 85.3 points | 79.2 points | 71.1 points |
| Exits: target / Tuesday / settlement | 19 % / 69 % / 12 % | 38 % / 62 % / 0 % | 31 % / 69 % / 0 % |
| Charges / slippage | ₹8,877 / ₹12,454 | ₹6,399 / ₹13,156 | ₹7,001 / ₹13,182 |
| Weeks on the side that did better | 30.8 % | 80.8 % | 69.2 % |
| *Same dates: Nifty 50 +11.7 %; cash at 6.5 % a year +3.2 %* | | | |

**Random directions over these 26 weeks:** median −₹3,070; middle 90 % from −₹3.3 lakh to +₹3.3 lakh; half the runs
lost money.

**Read with care:**
- **The VIX rule's +₹5.9 lakh is above 95 % of the random runs, but 26 trades prove little.**
  - In the 76 weeks before, the same rule was on the better side only 52.6 % of the time and lost ₹77,000.
  - The 6 months were a rising market (+11.7 %), and the rule was bullish in 19 of 26 weeks.
  - It is one of three rules, in a window chosen after the 2-year period.
- **Always bearish shows how quickly this trade turns.** It was the best rule over the first 76 weeks (+₹7.5 lakh,
  on the better side 60.5 % of weeks). It then lost ₹2.3 lakh in the last 26, ending with 8 losing weeks in a row.

![6-month equity](results/equity_W6.png)

## 5. How accurate must a direction signal be?
The provider's order-book signal can't be tested here. The question it must answer can be.
- In each of the 102 weeks, one side (bear call or bull put) did better.
- A signal that picks that side with probability *p* was simulated 1,000 times per level, with the same trade, size and
  costs.

| Weeks on the better side | Median 2-year profit | Middle 90 % of runs | Chance of a loss | Chance of beating cash (6.5 %) | Median drawdown from peak |
|---|---|---|---|---|---|
| 50 % (coin flip) | −₹2.3 lakh | −₹9.4 to +₹4.6 lakh | 72 % | 20 % | 50 % |
| 55 % | +₹1.5 lakh | −₹4.9 to +₹8.1 lakh | 37 % | 51 % | 34 % |
| 60 % | +₹5.1 lakh | −₹1.6 to +₹11.7 lakh | 10 % | 84 % | 25 % |
| 65 % | +₹9.4 lakh | +₹2.5 to +₹15.3 lakh | 1 % | 97 % | 18 % |
| 70 % | +₹13.0 lakh | +₹7.0 to +₹18.7 lakh | < 0.1 % | > 99 % | 14 % |

**What this means:**
- Being right 55 % of weeks only matches cash on average.
- About 60 % is needed before a loss over 2 years becomes unlikely.
- The VIX rule reached 59.8 % over the 2 years and landed on the median of the 60 % runs.
- Even at 60 %, the median drawdown is a quarter of the peak equity.

![Skill curve](results/skill_curve.png)

## 6. Why bearish won and bullish lost over these 2 years
- **The bullish version collects less for the same risk.**
  - The bull put spread collected 68.2 points on average; the bear call spread collected 89.1.
  - The protective put 200 points below the money costs more than the protective call 200 points above, because index
    options charge more for crash protection (the "volatility skew").
  - So the bull put risked about 132 points to make 68. Given its average win and loss, it needed to win 64.7 % of
    weeks; it won 53.9 %.
  - The bear call risked about 111 points to make 89. It needed 56.5 % and won 62.7 %.
- **The holding window mattered more than the trend.** Nifty rose 9.2 % over the period, yet the bear side did better
  in 52.9 % of the Wednesday-to-Tuesday holds.
- This is a fact about these 102 weeks, not a rule. In the last 6 months the bear side did better in only 31 % of
  weeks.

## 7. Sensitivity checks (pre-registered)
| Setting | Always bearish | VIX rule | Always bullish |
|---|---|---|---|
| **2 years, primary** (decision 14:30, slippage 0.25) | ₹15.20 lakh (+52.0 %), drawdown 19.7 % | ₹15.11 lakh (+51.1 %), 39.0 % | wiped out (−94.0 %) |
| 2 years, decision at 10:15 | ₹17.16 lakh (+71.6 %), 18.7 % | ₹15.84 lakh (+58.4 %), 34.2 % | wiped out (−90.6 %) |
| 2 years, slippage 1.0 point per leg | ₹13.62 lakh (+36.2 %), 22.5 % | ₹13.55 lakh (+35.5 %), 43.9 % | wiped out (−109.6 %) |
| **6 months, primary** | ₹7.66 lakh (−23.4 %) | ₹15.87 lakh (+58.7 %) | ₹12.26 lakh (+22.6 %) |
| 6 months, decision at 10:15 | ₹10.29 lakh (+2.9 %) | ₹15.20 lakh (+52.0 %) | ₹10.05 lakh (+0.5 %) |
| 6 months, slippage 1.0 point | ₹7.31 lakh (−26.9 %) | ₹15.51 lakh (+55.1 %) | ₹11.90 lakh (+19.0 %) |

- **Decision time matters.** Moving the decision from 14:30 to 10:15 changes the 6-month result of the two fixed-side
  rules by 22–26 percentage points. That is a sign of noise, not of an edge.
- **Slippage matters.** At 1 point per leg per fill, slippage costs ₹2.1 lakh over 2 years instead of ₹0.5 lakh.

## 8. Deviations from the plan, and data notes
1. **Two weeks excluded instead of one.** The plan excluded 18 December 2024 (no option candles). The 11 December 2024
   week also has no candles for its futures monitor, the December 2024 future. The plan's data check missed this
   because it did not count missing futures. Both weeks are left out, so the 2-year window has 102 trades, not 103.
2. **An account below zero.** The plan did not say what happens when capital runs out. The always-bullish result is
   reported as simulated and marked as wiped out from 30 April 2026.
3. **Drawdown is also shown as a share of the ₹10 lakh start** (added), because the size never changes.
4. **"Weeks on the side that did better"** was added for each rule, to place the rules on the skill curve.
5. **One price artifact, left as is:**
   - At the 28 October 2026 Tuesday exit, the bear call's two legs last traded a minute apart, so the spread was
     valued at 212.3 points, 12.3 above its maximum.
   - Capping it at 200 would add ₹6,396 to always bearish. The other rules were bullish that week.
   - Apart from it, 13–16 exit values in each set of 204 trades fell outside 0–200, by one tick (−0.05) or by up to
     1.9 points.

6. **Correction added 11 December 2026: STT.**
   - Budget 2026 raised STT on option sales from 0.10 % to 0.15 % of premium, from 1 April 2026. This report used
     0.10 % throughout.
   - With the dated rate (`study_real.py 6m`, `results/stt_correction_2y.csv`), the 2-year net profit is lower by ₹2,413
     for always bearish, ₹1,954 for the VIX rule and ₹2,073 for always bullish. No conclusion changes.
   - The 6-month real-price report, [`REPORT_6M.md`](REPORT_6M.md), uses the dated rate.

## 9. Assumptions and their effect
- **Not the provider's signal.** The rules here are benchmarks.
  - The VIX rule is my construction from one part of the PDF. Its 12.5 cutoff is the provider's, which avoids tuning
    it here, but the provider may have chosen it on the same years.
- **Trade prices, not quotes.** Fills use the last trade ± slippage; 1 point per leg is shown as a stress case. Larger
  orders or fast markets would cost more.
- **Charges at the rates in force from October 2024.** A change in 2026 rates would move results far less than the
  slippage stress does.
- **Margin and idle cash.**
  - ₹1.25 lakh per unit follows the PDF. The exchange margin for a 200-point spread is lower, so most of the ₹10 lakh
    sits idle.
  - Interest on it is not included; at 6.5 % a year it would add about ₹1.3 lakh over 2 years.
- **The monitor future** is the nearest one still listed at the end of the hold (my reading). It differs from the
  literal "nearest" only in Thursday-era month-end weeks.
- **Lot size** comes from each contract: 25 in two early weeks, 75 in 2025, 65 in 2026. The 2025 weeks carry about
  15 % more rupee risk than the 2026 weeks.

## 10. Recommendations
- **Do not commit money to this product on the strength of the PDF.** The trade itself does not make money; only the
  direction call can, and the PDF shows no record of it.
- **If you are evaluating the subscription,** ask the provider for:
  - a broker-verified weekly P&L for at least 2 years, after costs;
  - the share of weeks its call was on the side that did better. Below 60 %, this trade is not worth its risk.
- **If you want to pursue the VIX rule,** paper-trade it forward with fixed rules for at least a year (about 50
  trades). It passed two of the three tests here, but it lost money for 76 weeks before its strong 6 months.
- **Size matters more than the rule.** At the PDF's ₹1.25 lakh per unit, single weeks lost up to 8.9 % of capital.
  Even the profitable rules had drawdowns of 37–54 % of the starting capital (20–39 % from their peaks). Half the
  size would halve those figures, and the returns.

## 11. Files and how to reproduce
- `data_nae.py`: data fetch (needs `UPSTOX_ACCESS_TOKEN`; read-only market data).
- `engine_nae.py`: the trade, costs, portfolio and statistics.
- `check_nae.py`: `data` for the coverage check, no argument for K1–K5.
- `study_nae.py`: both windows, all rules, random and skill runs, tests.
- `charts_nae.py`: the charts.
- `results/`: every trade (`trades_*.csv`, both sides of every week), the trades each rule took
  (`selected_trades.csv`), `summary.csv`, `tests.csv`, `null_*.csv`, `skill.csv`, `monthly.csv`, `eras.csv`,
  `accuracy.csv`, daily equity (`equity_*.csv`).

```bash
python research/nifty_alpha_edge/data_nae.py
```

```bash
python research/nifty_alpha_edge/check_nae.py data && python research/nifty_alpha_edge/check_nae.py
```

```bash
python research/nifty_alpha_edge/study_nae.py && python research/nifty_alpha_edge/charts_nae.py
```
