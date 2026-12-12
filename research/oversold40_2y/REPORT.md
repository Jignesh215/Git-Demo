# Oversold-40F: 2-year backtest on a fresh Upstox pull, ₹10 lakh

*12 December 2026. The plan was committed before any trade was simulated (`PLAN.md`, commit 9c1e89e).*
- **Data:** daily candles for the 218 stocks and Nifty 50, pulled from Upstox at 13:33 IST today.
- **Rules:** the frozen Oversold-40F configuration, hash a4ca01704b1f, unchanged and the same one the paper ledger uses.
- **Window:** 12 December 2024 to 11 December 2026, 496 sessions.
- No order was placed, and no production or paper-ledger file was changed.

## Bottom line
- **Fact: it finished ahead of cash and of Nifty, but only just ahead of cash.** ₹10,00,000 became **₹11,39,910**
  (+14.0 %, 6.8 % a year).

  | Alternative | Final value |
  |---|---:|
  | Cash at 6 % | ₹11,23,421 |
  | Nifty 50 buy-and-hold | ₹10,55,934 |

- **Fact: most of the gain is interest, not trading.**
  - On average 89 % of the account sat in cash, credited at 6 %. That interest was **₹1,11,536** of the
    ₹1,39,910 profit.
  - The 348 trades made **₹28,374** after ₹26,453 of costs.
  - With no interest on idle cash, the account would have ended at ₹10,25,961 (+2.6 %).
- **Fact: the risk was very low.**
  - Maximum drawdown −3.8 % (₹39,826) in July–August 2025, recovered in five weeks. Nifty's was −15.6 %.
  - 21 of 25 months were positive.
- **Evidence: the trading edge is small and not distinguishable from zero over two years.**
  - Mean net return per trade over cash: +0.16 %, with a 95 % interval of −0.69 % to +1.14 %.
  - Without its 5 best signal days, trading lost ₹10,088.
  - Year 1 trades made +₹32,647. Year 2 trades lost −₹4,273: the market filter kept the system out for most of 2026.
- **The filter earned its place.**
  - The same rules without it ended at ₹10,89,494, below cash, with trades losing ₹2,915 and a −6.1 % drawdown.
  - The filter also hurt at times: in Year 2 the unfiltered trades made money while the filter stood aside.
- **Caveat: this is not out of sample.**
  - These dates, up to 4 December 2026, were in the post-hoc backtest used to choose the design.
  - The fresh pull reproduced the stored-data result exactly (section 7).
  - Over this window the system earned +0.7 % a year over cash, at the bottom of the planning range of 0–4 %. The
    earlier full backtest showed +6.6 % for 2019–2026.
- **Recommendation: keep the paper test running unchanged; do not put real money in yet.** Two years of history say
  "safe but barely profitable after cash", and taxes and real-world costs would take part of the ₹28,374.

![Equity](results/equity_os40.png)

## 1. What was run
- **The rules, frozen (`research/oversold40/DESIGN.md`):**
  - **Entry:** buy at the next open when a stock's 5-day RSI closes below 20 while the stock is above its 200-day
    average, is liquid (median daily value ₹20 crore or more), and Nifty is above its own 200-day average.
  - **Exit:** at the next open after RSI5 closes above 50, or after 10 sessions.
  - **Sizing:** 40 slots of 2.5 % each, lowest RSI first.
- **The account:**
  - ₹10,00,000, whole shares, positions of about ₹25,000;
  - 0.30 % round-trip delivery cost;
  - idle cash earns 6 % a year, standing in for a liquid fund;
  - starts flat at the 12 December 2024 close;
  - the 3 positions still open at the 11 December 2026 close are sold at that close.
- **The shadow track:** identical rules without the market filter, run alongside for comparison.
- **Data checks** (`results/data_check.txt`):
  - all 218 stocks have the 11 December candle;
  - no duplicates, zero prices or broken bars;
  - the pull equals the stored research data on all 259,882 overlapping rows.

## 2. The account

| | **Oversold-40F (filter)** | Without filter | Nifty 50 buy-and-hold | Cash at 6 % |
|---|---:|---:|---:|---:|
| Final value | **₹11,39,910** | ₹10,89,494 | ₹10,55,934 | ₹11,23,421 |
| Net profit | **₹1,39,910** | ₹89,494 | ₹55,934 | ₹1,23,421 |
| from trades, after costs | ₹28,374 | −₹2,915 | – | – |
| from interest on idle cash | ₹1,11,536 | ₹92,409 | – | ₹1,23,421 |
| Total return | **+14.0 %** | +8.9 % | +5.6 % | +12.3 % |
| CAGR | **6.78 %** | 4.39 % | 2.76 % | 6.00 % |
| Return over cash, a year | **+0.72 %** | −1.53 % | −3.06 % | 0 |
| Volatility, a year | 3.9 % | 6.5 % | 13.6 % | 0 |
| Sharpe over 6 % cash | **0.21** | −0.21 | −0.17 | – |
| Sharpe with a zero risk-free rate (as most platforms show it) | 1.74 | 0.70 | 0.27 | – |
| Sortino over cash | 0.31 | −0.27 | – | – |
| Maximum drawdown | **−3.77 % (₹39,826)** | −6.12 % (₹61,584) | −15.56 % | 0 |
| Drawdown dates | peak 16 Jul 2025, low 1 Aug 2025, recovered 5 Sep 2025 | peak 2 Jan 2025, low 28 Jan 2025, recovered 9 Sep 2025 | low 8 Oct 2026 | – |
| Longest stretch below a previous high | 56 sessions | 169 sessions | – | – |
| Calmar (CAGR ÷ drawdown) | 1.80 | 0.72 | – | – |
| Best / worst month | +2.46 % (Oct 2025) / −1.50 % (Jul 2025) | +2.46 % / −3.67 % (Jan 2025) | worst −11.31 % (Mar 2026) | – |
| Positive months | 21 of 25 | 16 of 25 | – | – |

**Read the Sharpe ratios carefully.** The 1.74 that a platform would show comes almost entirely from the steady 6 %
interest. Measured over cash, which is the money's alternative, the Sharpe is 0.21.

![Monthly](results/monthly_os40.png)

## 3. The trades

| | **Oversold-40F** | Without filter |
|---|---:|---:|
| Signals (stock-days meeting the entry rule) | 819 | 1,593 |
| Trades | **348** (174 a year) | 698 (350 a year) |
| Win rate after costs | **62.1 %** | 59.5 % |
| Average win | ₹800 (+3.16 %) | ₹779 (+3.23 %) |
| Average loss | −₹1,094 (−4.32 %) | −₹1,153 (−4.81 %) |
| Payoff ratio (average win ÷ average loss) | 0.73 | 0.68 |
| Profit factor | **1.20** | 0.99 |
| Expectancy per trade | **+₹82 (+0.32 %)** | −₹4 (−0.03 %) |
| Median trade | +1.29 % | +1.03 % |
| Best trade | ₹2,962 (PGEL, +11.8 %) | ₹4,502 (+17.3 %) |
| Worst trade | −₹7,251 (PNBHOUSING, −27.5 %) | −₹6,723 (−27.5 %) |
| Average holding | 6.6 sessions | 6.7 sessions |
| Exits: RSI5 above 50 / 10-session time stop / window end | 253 / 92 / 3 | 487 / 208 / 3 |
| Longest losing streak | 6 trades | 10 trades |
| Costs paid | ₹26,453 | ₹50,732 |
| Average position | ₹25,279 | ₹24,211 |
| Average invested / highest | 10.8 % / 95.3 % (4 Aug 2025, 40 positions) | 22.1 % / 95.9 % |
| Sessions with any position | 222 of 496 (45 %) | 440 of 496 (89 %) |
| Signals skipped, all 40 slots full | 6 (29 Jul – 4 Aug 2025) | 6 |
| Signals that could not be afforded at about ₹25,000 | 17 (BOSCHLTD, PAGEIND, SHREECEM) | 28 (also POWERINDIA) |

![Trades](results/trades_os40.png)

**Where the trading profit came from (Oversold-40F):**

| Part | Trades | Won | Profit after costs |
|---|---:|---:|---:|
| Exit on RSI5 above 50 | 253 | 84 % | +₹1,57,109 |
| Exit by the 10-session time stop | 92 | 3 % | −₹1,24,533 |
| Still open on 11 Dec 2026, sold at that close (KARURVYSYA, CHOLAFIN, ADANIGREEN) | 3 | 1 of 3 | −₹4,201 |
| **All trades** (₹54,827 before costs, minus ₹26,453 of costs) | **348** | **62 %** | **+₹28,374** |

**How the trades behaved.**
- **The two exits split the result.** Trades that bounced won 84 % of the time. Trades that did not bounce within
  10 sessions almost all lost, by 5.4 % on average.
- **No price stop.** The rules have no price stop, so the worst trades ran their full 10 sessions:
  - PNBHOUSING −27.5 % (July–August 2025);
  - KAYNES −25.5 % (November–December 2025);
  - NBCC −15.1 % (January 2026).
- **Concentration:** 122 signal days in all. The best 5 produced ₹38,462, which is 136 % of the trading profit:
  26 Sep 2025, 28 Aug 2025, 20 Jan 2026, 8 Dec 2025 and 19 Jun 2025. As in the longer backtests, the edge comes
  from a handful of sell-off-and-rebound episodes.
- **Crowding:** in the late-July 2025 sell-off the account filled all 40 slots, 95 % invested. The drawdown came then.
  A broad crash while fully invested could cost much more than the −3.8 % seen here.

![Exposure](results/exposure_os40.png)

## 4. By year

| | Year 1: 12 Dec 2024 – 11 Dec 2025 | Year 2: 12 Dec 2025 – 11 Dec 2026 |
|---|---:|---:|
| Oversold-40F return | +7.97 % | +5.58 % |
| over cash | **+1.87 %** | **−0.40 %** |
| Trades closed / won | 256 / 64 % | 92 / 57 % |
| Profit from trades | +₹32,647 | −₹4,273 |
| Without the filter: return (over cash) | +2.47 % (−3.32 %) | +6.33 % (+0.31 %) |
| Without the filter: profit from trades | −₹16,478 | +₹13,563 |
| Nifty 50 | +5.50 % | +0.09 % |

**Where the filter stood aside:** Nifty was below its 200-day average on 51 % of sessions, so the filter blocked new
entries then.
- The two long spells were 6 January to 17 April 2025 and 27 February to 4 November 2026.
- In the first spell this saved money: the unfiltered version lost 3.7 % in January 2025.
- In the second it cost a little: the unfiltered trades made money in the 2026 downtrend while 40F sat in cash.

## 5. Statistics and the design's own yardsticks
Descriptive only, because the window was already seen.

| Yardstick (DESIGN.md section 11) | Value | Reading |
|---|---|---|
| F1: mean net return per trade over cash above 0, 95 % interval excluding 0 (month-clustered bootstrap, 10,000 resamples) | +0.16 % (−0.69 % to +1.14 %) | **Would fail**: not distinguishable from zero |
| F3: return over cash above 0 and drawdown better than −10 % | +0.72 % a year, −3.8 % | Would pass |
| K1: drawdown worse than −10 % | −3.8 % at worst | Never close |
| K2: rolling 12-month return over cash below −3.24 % | lowest −1.62 % (12 Nov 2026) | Never triggered |

Without the filter, the mean per trade is −0.19 % (−1.01 % to +0.65 %).

## 6. Sensitivities

| Version | Final value | Profit from trades | CAGR | Over cash, a year |
|---|---:|---:|---:|---:|
| **Primary** (0.30 % cost, whole shares, idle cash at 6 %) | **₹11,39,910** | ₹28,374 | 6.78 % | +0.72 % |
| Idle cash earns nothing | ₹10,25,961 | ₹25,961 | 1.29 % | – |
| 0.10 % cost (futures route), fractional units | ₹11,62,399 | ₹50,332 | 7.83 % | +1.72 % |

- **Cash interest:** with idle cash earning nothing, positions are slightly smaller because they are 2.5 % of a
  smaller account. That is why trading profit differs a little from the primary run.
- **Cost:** the 0.10 % route shows how much cost matters. At ₹10 lakh it is not available in practice, because one
  stock-futures lot is far larger than a 2.5 % slot.

## 7. Checks
- **E1, fresh pull against stored data:** replaying 12 December 2024 to 4 December 2026 on today's pull and on the
  stored research data gives identical results.
  - 347 trades on the main track and 697 on the shadow track, identical in stock, dates, prices and exit reason.
  - Equity differs by at most 2 × 10⁻¹⁶.
  - The 5 sessions from 5 to 11 December 2026 are new data.
- **Rules and production files:**
  - the configuration hash is unchanged (a4ca01704b1f);
  - the code imports the production modules read-only;
  - nothing in `research/oversold40/` or its paper ledger was modified.
- **Corporate actions:**
  - The three recorded demergers in the window were handled by the frozen rules: SIEMENS on 7 April 2025, TMPV on
    14 October 2025 and VEDL on 30 April 2026.
  - None of the other 40 moves of 15 % or more is a recorded break (`results/data_check_jumps.csv`). Eight were
    opening gaps: six on 7 April 2025, a market-wide sell-off, plus NAM_INDIA and APARINDS on 3 February 2026. The
    rest happened during the session.
  - None looks like an unadjusted corporate action, but they were not checked against exchange announcements.
  - The two on the last day, PATANJALI and PIIND, fell during the session, and neither stock was held.

## 8. Assumptions and how they affect the result
1. **Idle cash earns 6 %.** This is the biggest assumption, because interest is 80 % of the profit.
   - It needs the idle money parked in a liquid fund or liquid ETF and moved in and out as positions open and close.
   - If it earns less, the result falls almost one for one; at zero it is +2.6 % in two years.
2. **Costs of 0.30 % per round trip.** The flat DP charge on each sale makes ₹25,000 positions cost a little more in
   practice. Each extra 0.10 % would cost about ₹8,800 over these 348 trades.
3. **Taxes are not deducted.** Trading gains are short-term capital gains (20 % plus surcharge and cess); liquid-fund
   income is taxed at your slab rate.
4. **Fills at the official open.** At about ₹25,000 per order in liquid stocks this is realistic, but not guaranteed
   in a gap.
5. **No dividends,** which slightly understates the result.
6. **Survivorship.** The universe is today's F&O list, so stocks removed from F&O during 2025–26 are missing. Over
   two years the bias is small, but it flatters the result.
7. **Not out of sample** (see the bottom line).

## 9. Recommendation
- **Keep the forward paper test exactly as designed.**
  - The last two years are consistent with the planning range: low risk, a small edge over cash that comes from a
    few sell-off rebounds, and long idle spells.
  - They do not show an edge large enough to trade with real money ahead of the 24-month verdict.
- **Know what you are buying.** In a year like 2026, when Nifty spends most of its time below its 200-day average,
  the system mostly earns the cash rate. Its value is the low drawdown and the occasional burst after a sell-off.
- **No rule changes.** Changing a rule because of these two years would restart the paper-test clock and is not
  supported by the numbers. That includes a price stop or switching off the filter.

## Files
- **Code:** `fetch_2y.py` (Upstox pull), `check_2y.py` (data checks), `study_2y.py` (replay and metrics),
  `charts_2y.py`.
- **Results:**
  - `results/summary.csv`, `results/by_period.csv`, `results/monthly.csv`, `results/context.csv`,
    `results/yardsticks.csv`, `results/study_output.txt`;
  - every trade: `results/trades_main.csv` and `results/trades_shadow.csv`;
  - daily equity: `results/equity_*.csv`;
  - skips and unaffordable signals: `results/events_*.csv`.
- **Re-running:** run `fetch_2y.py` (needs an Upstox token), then `check_2y.py`, `study_2y.py` and `charts_2y.py`.
