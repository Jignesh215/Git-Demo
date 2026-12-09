# Triple RSI (daily mean reversion) — pre-registered test

Written and committed **before** any strategy result was computed. Only data-quality facts (date ranges, duplicate
rows, quantised prices, open-price artefacts) were looked at beforehand; they are listed in section 3.

## 1. The image, transcribed
Source: a Quantified Strategies post (screenshot).
- "The Triple RSI strategy won 90% of its trades in our backtest. It buys pullbacks while price is above its 200-day
  moving average. It sells at the close when the 5-day RSI crosses above 50."
- "A strategy can trade just a few times a year and still earn its place. If it makes money when other strategies are
  losing, even a handful of trades can soften a portfolio drawdown."
- "Before trading it live, we keep the rules fixed and track new signals for 3–6 months."
- Chart: "90% of trades were winners"; portfolio equity from 100,000 to 304,857. Market and period not shown.
- "Buy at the close when all four are true: 01 5-day RSI is below 30. 02 5-day RSI has fallen three days in a row.
  03 5-day RSI was below 60 three trading days ago." Rule 04 is cut off in the screenshot; the text above gives it:
  price above its 200-day moving average.

## 2. Rule as tested (no parameter is changed from the image)
RSI = Wilder's 5-day RSI on daily closes (gains and losses smoothed with α = 1/5; RSI = 100 when the average loss is 0).
SMA200 = simple average of the last 200 closes, including today.

Entry signal at the close of day t, all four required:
1. RSI5[t] < 30.
2. RSI5 fell three days in a row: RSI5[t] < RSI5[t−1] < RSI5[t−2] < RSI5[t−3].
3. RSI5[t−3] < 60.
4. close[t] > SMA200[t].

Exit: at the close of the first day u > t with RSI5[u] > 50 (entry needs RSI5 < 30, so this is the first cross above 50).
No stop and no time limit, as in the image. One position at a time per instrument; signals while in a position are
ignored. 100 % of the instrument's capital per trade, no leverage. Returns are price returns (dividends excluded from
both the strategy and buy-and-hold).

Interpretation choices (my defaults, stated before testing):
- "Fallen three days in a row" = three consecutive daily declines (above). Two declines is an exploratory variant.
- "Crosses above 50" = RSI5 > 50 at a close.

## 3. Markets, periods and data hygiene
| Market | Role | Trades from | Notes |
|---|---|---|---|
| Nifty 50 index | **Primary** (closest analogue of a US index ETF test) | 1996-01-01 | 1995 closes used only to warm up SMA200 (most 1995 bars have close only). |
| Bank Nifty index | Secondary | 2001-01-01 | Bars before mid-2005 have close only. 4 duplicate dates in 2015: keep the last row. Missing sessions: 8 in Feb 2009, 5 in Dec 2009; no new entries in the 10 sessions after each gap. |
| 40 large-cap stocks (same list as earlier studies) | Secondary (breadth, statistical power) | 2005-01-01 | 28 of the 40 series miss 22 sessions (24 May – 22 Jun 2004), which turns a month's move into a one-day move; trading starts in 2005, after the gap has left RSI5. See exclusions below. |

All series end 2026-12-04. Weekend special sessions in the vendor data are kept as trading days.

Stock prices are split/bonus-adjusted by the vendor: no one-day move above 20 % falls on a known split or bonus date;
the moves above 20 % that exist are market-wide days (May 2004, October 2008, May 2009, March 2020), stock-specific news
days, 20 % circuit days, or the 2004 data gap described in the table.

**Excluded stock-years** (no new entries): a stock-year is excluded when more than 5 % of its days have an unchanged
close or a flat (high = low) bar, which marks adjusted prices quantised to a few ticks. Within the trading period this
removes BAJFINANCE 2005–2017, KOTAKBANK 2005–2006 and 2010–2012, EICHERMOT 2005–2006 and 2009, HDFCBANK 2005 and
BAJAJFINSV 2014. Duplicate dates: keep the last row. Scattered single missing sessions (12–20 per stock) are ignored.

**Survivorship bias (stated before testing):** the 40 stocks are today's large caps. Going back to 2005 selects
companies that recovered and grew; for a long-only dip-buying rule this biases stock results upward. The indices are
free of this bias, which is one reason the Nifty test is primary.

## 4. Execution and costs
- **E1 (as stated; primary):** signal and fill at the official daily close. NSE's close is a weighted average of the
  last 30 minutes; it is reachable approximately by trading in the last half hour or in the post-close session. Over
  2022–2026 the daily close differs from the last 5-minute bar's close by a median 3.5 bp (Nifty) and 7–8 bp (two
  stocks checked).
- **E2 (conservative):** signal at the close; buy at the next day's open; exit signal at a close, sell at the next
  open. Run on 2011–2026 for the indices (before 2011, up to 11 % of index opens in a year equal the previous close, a
  data artefact) and on the full period for stocks. E1 is also reported on 2011–2026 for a like-for-like comparison.

Round-trip costs:
| Market | Base | Stress | Basis |
|---|---|---|---|
| Indices (via ETF or index futures) | 0.05 % | 0.15 % | Stamp duty, exchange fees, depository charge, spread; stress adds fixed charges on small accounts and the close-vs-traded-price gap. |
| Stocks (cash delivery) | 0.30 % | 0.40 % | Securities transaction tax 0.1 % on each side dominates; plus stamp duty, fees, spread. |

Exploratory: stocks at 0.10 % (stock-futures route).

## 5. Baselines and null
- Buy-and-hold of the same instrument over the same period.
- **Matched-holding random-timing null (primary null):** draw as many entry days as the strategy has trades,
  uniformly (with replacement) from the days on which close > SMA200; give each a holding period drawn without
  replacement from the strategy's own holding periods; gross close-to-close return. 1,000 runs. For stocks this is done
  per stock with the stock's own trade count and holding periods, excluded stock-years removed from the draw pool,
  and the pooled mean is compared. Question answered: *is buying this dip better than buying a random day of the same
  uptrend and holding for the same time?*

## 6. Primary test and pass criteria
**Primary: Nifty 50, full rule, E1, base cost 0.05 %, 1996-01-01 → 2026-12-04.** All four required:
1. Net mean return per trade > 0 with the bootstrap 95 % CI (trades resampled, 10,000 resamples) excluding 0.
2. Gross mean per trade ≥ 95th percentile of the matched-holding null.
3. Net mean per trade > 0 at stress cost (0.15 %).
4. Net mean per trade > 0 in at least 2 of 3 sub-periods (1996–2005, 2006–2015, 2016–2026), including 2016–2026.

The same four criteria are reported for Bank Nifty (sub-periods 2001–2008, 2009–2017, 2018–2026) and for the stocks
(sub-periods 2005–2011, 2012–2018, 2019–2026; CI by month-clustered bootstrap of trades grouped by entry month). They
do not change the primary verdict.

Power note: Nifty will give on the order of 100 trades. A CI that includes 0 can mean "no edge" or "too few trades";
the stock test exists to add power, at the price of survivorship bias.

The 90 % win rate is reported but is not a criterion: a high win rate says nothing about profit without the payoff.

## 7. Descriptive analyses (pre-registered, reported whatever they show)
- **Payoff profile and tail risk:** win rate, average win and loss, payoff ratio, profit factor, worst trade,
  5th-percentile trade, maximum adverse excursion (lowest close below entry during the trade), holding-day
  distribution, the share of gross profit erased by the worst 5 % of trades; strategy CAGR, exposure (share of days
  invested), Sharpe (daily, cash at 0 %) and max drawdown against buy-and-hold.
- **Ablation** (same exit, E1; Nifty and stocks; gross and net): A1 = RSI5 < 30 only; A2 = A1 + close > SMA200;
  A3 = A2 + three falls; A4 = A3 + RSI5[t−3] < 60 (full rule). Drop-one: full rule without the trend filter, without
  the three falls, without the "< 60 three days ago" condition.
- **Pattern map:** mean forward 1-, 3-, 5- and 10-day close-to-close return by RSI5 bucket (< 20, 20–30, 30–40, 40–50,
  50–60, 60–70, 70–80, ≥ 80) × trend state (close above or below SMA200), for Nifty and pooled stocks. Key contrast:
  5-day forward return of (RSI5 < 30 and uptrend) minus that of all uptrend days, with a month-clustered bootstrap CI.
  For RSI5 < 30 days in an uptrend, the next day's return split into overnight (close → next open) and day session
  (open → close): Nifty 2011–2026, stocks full period.
- **The diversification claim** ("makes money when other strategies are losing"): monthly correlation of strategy
  returns with Nifty buy-and-hold and with a 200-day trend-following benchmark (hold Nifty from close t to close t+1
  when close[t] > SMA200[t], else cash; 0.05 % per round trip); strategy returns in the worst 10 % of Nifty months;
  strategy returns during Nifty's five largest drawdowns.

## 8. Exploratory (labelled as such; nothing here is used to select a rule)
- Parameter neighbourhood: entry threshold {20, 25, 30, 35} × exit threshold {40, 50, 60, 70}, Nifty and stocks.
- Downside controls: a 10-day time stop; a close-based stop at entry − 3 × ATR14 (ATR at entry).
- Condition 2 read as two declines; E2 for stocks; stocks at 0.10 % cost.
