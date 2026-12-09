# Triple RSI (daily mean reversion) — backtest report

**Verdict on the published rule: FAIL on Nifty, the pre-registered primary test, on all four criteria.** Over 31 years
(103 trades) it won 63 % of trades, not 90 %. The average loss (−2.8 %) was larger than the average win (+1.7 %). The
rule made +0.08 % per trade before costs (+0.03 % after); buying random days in the same uptrend and holding them as
long made +0.34 % before costs. One trade in February–March 2020 lost 26.6 % and took the account back to its April 2000 level. ₹1 became
₹0.95 while Nifty buy-and-hold became ₹28. Bank Nifty also fails.

**Stocks: passed the pre-registered test, but the edge is gone.** The rule run on 40 large-cap stocks passed all four
criteria over 2005–2026: +0.43 % per trade after 0.30 % costs, better than random timing. Splitting that by period
(post-hoc) shows the edge sat entirely in 2005–2018. Since 2019 the rule's entries do no better than random entries
(40th percentile), and a realistic 10-position portfolio lost 0.55 % a year with a 28 % drawdown. Survivorship bias in
the stock list flatters the early years.

Spec: [`PREREGISTRATION.md`](PREREGISTRATION.md), committed (2934297) before any result was computed.
Code: `engine_trsi.py`, `check_trsi.py`, `study_trsi.py`, `diagnostics_trsi.py` (post-hoc), `analyze_trsi.py` (charts).
Output: [`results/study_output.txt`](results/study_output.txt), [`results/posthoc_output.txt`](results/posthoc_output.txt),
CSVs in `results/`.

---

## 1. What was tested
The image (Quantified Strategies) claims 90 % winning trades and shows an equity curve from 100,000 to 304,857; it does
not say which market or period. "Buy at the close when all four are true":

| Image | Rule as coded |
|---|---|
| 5-day RSI is below 30 | Wilder RSI(5) < 30 at the close |
| 5-day RSI has fallen three days in a row | RSI5 today < yesterday < 2 days ago < 3 days ago |
| 5-day RSI was below 60 three trading days ago | RSI5 three days ago < 60 |
| (rule 4, cut off; from the text) price above its 200-day moving average | close > 200-day simple average |
| Sells at the close when the 5-day RSI crosses above 50 | first close with RSI5 > 50 |

No stop and no time limit, as published. One position at a time; 100 % of capital per trade.

Markets and costs:
| Market | Role | Period | Round-trip cost (base / stress) |
|---|---|---|---|
| Nifty 50 index | **Primary** | 1996 → Dec 2026 | 0.05 % / 0.15 % (ETF or index futures) |
| Bank Nifty index | Secondary | 2001 → Dec 2026 | 0.05 % / 0.15 % |
| 40 large-cap stocks | Secondary | 2005 → Dec 2026 | 0.30 % / 0.40 % (delivery: 0.1 % STT each side) |

Data checks, all done before any result:
- **Stock prices** are split- and bonus-adjusted by the vendor.
- **Bad stock-years excluded:** quantised prices removed BAJFINANCE 2005–2017, KOTAKBANK 2005–06 and 2010–12, EICHERMOT
  2005–06 and 2009, HDFCBANK 2005 and BAJAJFINSV 2014.
- **Data gap:** a 22-session gap in most stock series (May–June 2004) is why stocks start in 2005.

Engine checks all pass:
- **Independent reference:** a slow re-implementation (classic Wilder RSI, row-by-row rules) gives identical trades on 8
  instruments, with close fills and next-open fills.
- **No look-ahead:** truncating the data at four dates changes no completed trade.
- **Trade rules:** every exit is the first close with RSI5 > 50, fills are at the right prices, and costs are charged once.

One fix during checking: two identical consecutive Nifty closes (7–8 May 2024) leave RSI unchanged. Float noise had
counted that as a fall; the rule now needs a real decline.

## 2. Pre-registered verdict: Nifty 50 (primary)

| Criterion | Result | Pass? |
|---|---|---|
| Net mean per trade > 0, bootstrap CI above 0 | **+0.026 %**, CI (−0.74 %, +0.68 %) | ✗ |
| ≥ 95th percentile vs random timing in the same uptrend, same holding periods | **23rd percentile** (random mean +0.335 %, strategy gross +0.076 %) | ✗ |
| Positive at 0.15 % cost | −0.074 % | ✗ |
| Positive in ≥ 2 of 3 decades, including 2016–2026 | +0.46 % (1996–2005), +0.04 % (2006–15), **−0.36 % (2016–26)** | ✗ |

Trade profile:
- **Frequency:** 103 trades, 3.3 a year; invested 9 % of days; median hold 5 days, longest 24.
- **Payoff:** win rate 63 % (65 % before costs); average win +1.70 %, average loss −2.84 %; payoff ratio 0.60; profit
  factor 1.02.
- **Tail:** worst trade −26.6 % (bought 25 Feb 2020, sold 27 Mar 2020; at its low it was −35.5 %). Next worst: −10.1 %
  (Jan 2008) and −9.3 % (Oct 1997). The worst 5 % of trades erase 51 % of all gross profit.
- **Portfolio:**

  | | CAGR | Sharpe | Max drawdown | ₹1 became |
  |---|---|---|---|---|
  | Triple RSI | −0.17 % | 0.03 | −39 % | ₹0.95 |
  | Nifty buy-and-hold | 11.4 % | 0.60 | −60 % | ₹28.3 |

  The strategy's drawdown happened while it was invested only 9 % of the time.
- **Years:** 18 of 31 years with trades were positive.

![Nifty equity](results/equity_nifty.png)

![Nifty trades](results/trades_nifty.png)

The failure is not about costs: before costs the rule made +0.08 % per trade, against +0.34 % for random entries in the
same uptrend held for the same time.

Execution check, 2011–2026:
- **Buying at the next open instead of the close:** net +0.09 % per trade (55 trades, CI −1.21 % to +0.94 %), against
  −0.24 % at the close.
- **Neither is distinguishable from zero.** NSE's official close is a weighted average of the last 30 minutes, so "buy at
  the close" is only approximately tradable.

## 3. Secondary markets

| Criterion | Bank Nifty (89 trades) | 40 stocks (2,467 trades) |
|---|---|---|
| Net mean, CI | −0.048 %, CI (−1.34 %, +1.00 %) ✗ | **+0.426 %**, CI (+0.10 %, +0.73 %), clustered by month ✓ |
| vs random timing | 13th percentile ✗ | 97.7th percentile (random +0.52 %, strategy gross +0.73 %) ✓ |
| Stress cost | −0.148 % ✗ | +0.326 % at 0.40 % ✓ |
| Sub-periods | +0.53 %, +0.92 %, **−1.62 % (2018–26)** ✗ | +0.90 % (2005–11), +0.42 % (2012–18), +0.05 % (2019–26) ✓ |
| Win rate / payoff | 70 % / 0.42 | 69 % / 0.59 |
| Worst trade | −37.2 % | −41.8 % |

Bank Nifty:
- **Equity:** ₹1 became ₹0.81; buy-and-hold became ₹66.

Stocks:
- **Edge before and after costs:** 33 of 40 stocks are positive before costs, 29 after.
- **Returns on capital are small:** with equal capital per stock (invested 7.8 % of the time) the portfolio made 1.3 % a
  year, with a −9.9 % max drawdown.
- **Next-open fills** keep the result (+0.48 % per trade).

## 4. Why the stock pass is not an edge you can use today (post-hoc checks, labelled as such)
These checks were added after seeing the stock result; they were not pre-registered.

**1. The edge over random timing disappeared after 2018.** Each period's trades were compared with random entries
drawn from that same period, held for the same number of days (1,000 runs each):

| Period | Trades | Strategy gross | Random entries | Excess | Percentile | Net after 0.30 % |
|---|---|---|---|---|---|---|
| 2005–2011 | 731 | +1.20 % | +0.70 % | +0.50 % | 98th | +0.90 % |
| 2012–2018 | 821 | +0.72 % | +0.42 % | +0.30 % | 97th | +0.42 % |
| 2019–2026 | 915 | +0.35 % | +0.39 % | **−0.04 %** | **40th** | +0.05 % |

![Stocks by period](results/stocks_by_period.png)

**2. Survivorship bias.** The 40 stocks are today's large caps. Their earlier dips were bought knowing, in effect, that
they would recover and grow. 2019–2026, when most of these companies were already large caps, is the period least
affected, and it is the one where the edge is zero.

**3. A realistic portfolio lost money recently.**

| Period | 10 positions × 10 % of equity, 0.30 % costs | Nifty buy-and-hold |
|---|---|---|
| 2005–2026 overall | 3.3 % a year, max drawdown −28 % (average exposure 27 %, 2,200 of 2,467 trades taken) | 12.2 % a year |
| 2005–2011 | 7.2 % a year | 12.1 % a year |
| 2012–2018 | 3.8 % a year | 13.0 % a year |
| 2019–2026 | **−0.55 % a year**, max drawdown −28 % | 11.5 % a year |

**4. Signals cluster in sell-offs, and there is no stop.**
- **Clustering:** up to 25 stocks held at once (January 2008); 9 or more on 10 % of invested days. A dip-buyer is fully
  invested exactly when markets crash.
- **COVID:** the 13 stock trades entered between 1 February and 20 March 2020 lost 16.3 % on average. Examples: BAJFINANCE
  −41.5 %, ICICIBANK −34.4 %, HDFCBANK −25.7 %.

## 5. The pattern: where the idea does and does not work

**Ablation** (same exit, close fills). Gross mean per trade, with the percentile against random timing:

| Variant | Nifty trades | Nifty gross | vs random | Stock trades | Stocks gross | vs random |
|---|---|---|---|---|---|---|
| RSI5 < 30 only | 278 | −0.04 % | 4th | 7,157 | +0.48 % | 17th |
| + above 200-day average | 176 | **+0.27 %** | 42nd | 4,127 | +0.60 % | 88th |
| + RSI fell 3 days | 132 | +0.18 % | 31st | 3,001 | +0.68 % | 97th |
| + RSI < 60 three days ago (full rule) | 103 | +0.08 % | 21st | 2,467 | +0.73 % | 99th |
| Full rule without the trend filter | 185 | −0.13 % | 3rd | 4,732 | +0.61 % | 73rd |
| Full rule without "fell 3 days" | 153 | +0.22 % | 37th | 3,672 | +0.62 % | 94th |

(Random-timing runs here use a separate draw; the primary's own null puts the full rule on Nifty at the 23rd percentile.)

- **The trend filter is the part that matters.** Without it, Nifty trades sit at the 3rd–4th percentile: buying
  oversold readings in a downtrend loses.
- **On Nifty, the extra "triple" conditions make it worse,** not better: the simplest version (RSI < 30 in an uptrend)
  makes more than the full rule. On stocks they added a little in the early years.

**Forward returns by RSI level** (every trading day, not just signals):

![Pattern map](results/pattern_map.png)

- **Only very oversold days bounce.** Inside an uptrend, days with RSI5 below 20 returned more than average over the next
  5 days:
  - Nifty: +0.68 % vs +0.25 %.
  - Stocks: +0.87 % vs +0.38 %.
- **RSI 20–30, where most of the rule's entries fall, was ordinary:** Nifty +0.24 %, stocks +0.44 %.
- **Below the 200-day average, oversold Nifty kept falling:** −0.11 % over 5 days, −0.37 % over 10.
- **The pre-registered contrast** (RSI5 < 30 in an uptrend vs all uptrend days, 5 days ahead) is not statistically
  significant:
  - Nifty: +0.13 %, CI (−0.22 %, +0.47 %).
  - Stocks: +0.19 %, CI (−0.02 %, +0.39 %).

**The bounce has been shrinking** (post-hoc; 5-day return in excess of all uptrend days):

| | 2005–2011 | 2012–2018 | 2019–2026 |
|---|---|---|---|
| Stocks, RSI5 < 20 | +0.80 % | +0.53 % | +0.21 % |
| Stocks, RSI5 20–30 | +0.15 % | +0.18 % | −0.09 % |

Nifty's RSI5 < 20 excess is unstable: +0.76 % (1996–2005), −0.18 % (2006–15), +0.79 % (2016–26), from 40–68 days per
decade.

**Why the win rate is high but the money is not:**
- **Capped upside:** the exit sells into the first bounce (RSI back above 50).
- **Uncapped downside:** nothing ever forces a sale while the price keeps falling.
- **Result:** many small wins and a few very large losses.
- **Stops don't fix it** (exploratory):
  - A 3×ATR stop made it worse: Nifty −0.09 %, stocks +0.26 % instead of +0.43 %.
  - A 10-day time limit halved the worst Nifty loss (−13 %) and the drawdown (−23 %), but the result stayed at +0.13 %
    per trade after costs: smaller losses, still no edge.

## 6. The image's claims, checked on Indian data
- **"Won 90 % of its trades."** 63 % on Nifty, 70 % on Bank Nifty, 69 % on stocks. Even so, the losses outweighed the
  wins on the indices. The image does not show its market or period, so its own figure could not be re-checked.
- **"If it makes money when other strategies are losing, even a handful of trades can soften a portfolio drawdown."**
  Not here:
  - **Worst months:** in the worst 10 % of Nifty months (average −10.6 %), the strategy was flat 61 % of the time, lost
    32 % of the time and made money 8 % of the time.
  - **March 2020:** from Nifty's January 2020 peak to its March low, the strategy lost 33.8 %; a simple 200-day trend
    rule lost 5.6 %.
  - **Why:** it buys exactly when other long strategies are under pressure, so it adds risk instead of hedging it.
    Monthly correlation with Nifty is 0.30.
- **"Before trading it live, we keep the rules fixed and track new signals for 3–6 months."** Fixed rules are right, but
  at 3.3 Nifty signals a year, 3–6 months gives 1–2 trades. That cannot confirm or reject anything.

## 7. Exploratory parameter check (not used to choose anything)
Entry threshold {20, 25, 30, 35} × exit threshold {40, 50, 60, 70}:
- **Nifty, lower entry thresholds look better:** entry 20 gives +0.39 % to +0.60 % per trade after costs, from 54–64
  trades in 31 years. That is consistent with the "only RSI below 20 bounces" pattern above. With so few trades, and
  after seeing the data, it is a hypothesis, not a result.
- **Stocks, higher exit thresholds raise the return per trade:** trades are held longer and collect more of the stocks'
  general upward drift.

## 8. Can this help build the next profitable system?
**Not as published. Short-term mean reversion is the first idea in these studies to show a real effect, but on the
evidence it has faded below retail costs.**

- **Facts.**
  - On Nifty and Bank Nifty the rule fails every pre-registered test and underperforms random timing.
  - On 40 large caps it passed over 2005–2026. Since 2019, though, it equals random timing, and a realistic portfolio
    lost money.
  - The payoff is many small wins against rare large losses, and the losses arrive in market crashes.
- **Research evidence.** Short-term reversal is a documented effect, usually explained as payment for providing
  liquidity to forced sellers (e.g. Nagel 2012, *Evaporating Liquidity*, Review of Financial Studies). It is strongest in
  stressed markets, which is also when this rule takes its largest losses. The decline found here is consistent with a
  widely known effect being competed away. That is an interpretation, not something this study proves.
- **Hypotheses worth no more than a forward test.**
  - Deep oversold (RSI5 < 20) inside an uptrend, in large caps. Still +0.21 % over 5 days above average in 2019–2026.
    That is below the 0.30 % delivery cost, but possibly above a 0.10 % futures-route cost.
  - The same signal used as a timing filter inside an existing strategy instead of as a stand-alone system, for example
    "do not add longs while the 5-day RSI is below 20 under the 200-day average."
- **Recommendations.**
  1. Do not trade the Triple RSI as published, on indices or stocks.
  2. If you still want to pursue mean reversion, the only defensible next step is a fresh, fixed test, judged only on
     data after today (paper-trade, no orders). Use RSI5 < 20 in an uptrend on large caps via futures, with a time limit
     and a cap on simultaneous positions. Be realistic about the timescale: the full rule at threshold 20 gave about 57
     trades a year across the 40 stocks. Confirming an effect of 0.2–0.5 % per trade at that rate takes years, not
     months. I would not prioritise it.
  3. For your original goal, improving your existing strategy, the useful outputs of this study are two conditions to test
     on your own trade log:
     - **Oversold below the 200-day average keeps falling.** A candidate "dangerous entry" filter for long trades.
     - **Signals cluster in sell-offs.** A case for capping how many positions open in one week.

Assumptions and limits:
- **Prices:** price returns only, without dividends. That slightly understates long-only results, by about 0.01 % on a
  5-day trade.
- **Fills:** at the official close (E1) or the next open (E2), with no extra slippage beyond the stated costs.
- **Costs:** today's costs are applied to every year.
- **Stock list:** today's 40 large caps (survivorship bias, discussed in section 4).
- **Index tests** have about 100 trades each, so their confidence intervals are wide. The stocks add statistical power
  at the price of that bias.
