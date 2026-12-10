# IBS mean reversion and Supertrend(10, 3): two-year backtest on Indian markets

*Research date: 10 December 2026.*
- **Data:** Upstox official daily candles, 10 December 2024 to 9 December 2026; weekly candles built from them.
- **Instruments:** Nifty 50, Nifty Bank and 210 F&O stocks.
- **Pre-registration:** the rules and pass criteria were fixed before any test, in
  [PREREGISTRATION.md](PREREGISTRATION.md) (commit 6999eba).

## Verdict
**Neither strategy is validated over the last two years.** Neither showed timing skill beyond what random entries held
just as long would have earned. All three pre-registered cells fail.

| Pre-registered cell (fill at the close, as the images) | Trades | After costs per trade [95 % interval] | Random entries held as long | p (needs < 0.0167) | Verdict |
|---|---|---|---|---|---|
| IBS, Nifty 50 | 19 | +0.32 % [−0.74, +1.25] | +0.07 % | 0.36 | not validated |
| IBS, 210 stocks | 3,774 | +0.46 % [−0.27, +1.13] | +0.33 % | 0.12 | not validated |
| Supertrend weekly, 210 stocks | 319 | **+4.2 %** [+1.3, +8.1] | **+12.1 %** | 1.00 | not validated |

1. **IBS (buy a close near the day's low, sell a close near the high) leans the right way but proves nothing in two
   years.**
   - **Ahead of random entries:** +0.24 % per trade on Nifty and +0.14 % on stocks, with 59–63 % winners.
   - **Within chance:** both gaps are within what chance gives over this period.
   - **No next-day bounce:** the classic IBS effect, a bounce the day after a close near the low, was absent. Nifty
     fell 0.14 % on average the next day.
2. **Supertrend's "profit per trade" is mostly the market's rise, not timing.**
   - **The weekly version on 210 stocks:** +4.2 % per trade after costs, positive in both years.
   - **Random entries held for the same number of weeks:** +12.1 %, and every one of 1,000 random runs did better.
   - **The daily version:** likewise behind random timing on stocks (+1.3 % against +2.0 %, p = 0.99).
3. **In money, both cut drawdowns about as much as their time out of the market explains.**

   | Two years, after costs | Return | Worst drawdown | Time in the market |
   |---|---|---|---|
   | 210 stocks, buy and hold | +18.2 % | −17.3 % | 100 % |
   | 210 stocks, IBS | +8.6 % | −8.5 % | 48 % |
   | 210 stocks, Supertrend daily | +8.9 % | −6.5 % | 50 % |
   | 210 stocks, Supertrend weekly | +6.6 % | −7.1 % | 41 % |

   - **The same stocks bought and held half the time** (the rest in cash) would have made about +9 % with a drawdown
     near −8 %.
   - **On Nifty 50 alone:** buy and hold made +5.5 %, IBS +5.7 % and Supertrend daily +8.3 %. These are on 19 and 9
     trades, too few to separate skill from luck.

![Return per trade against random timing](results/per_trade.png)

## 1. The images and what was tested
**Image 1, "RSI & ADX Trading Strategies (Backtest and Rules)" (QuantifiedStrategies.com):**
- **The rules:** buy QQQ at the close when IBS < 0.1; sell at the close when IBS > 0.9.
- **IBS** (internal bar strength) = (close − low) / (high − low): 0 means the close was the day's low, 1 the day's
  high.
- **Despite the title,** the rules shown use no RSI or ADX.
- **The claim:** an equity curve from 2001 to 2022 ending near 1.53 million.

**Image 2, "Supertrend Indicator Strategy (11.07 % Profit per Trade!)":**
- **The rules:** buy when a close crosses above the previous Supertrend value; sell when a close crosses below it.
- **The example:** SPY on weekly candles with SuperTrend(10, 3).
- **The claims:** 11.07 % profit per trade, and most of the market's return with smaller drawdowns.

**What could not be tested:**
- **The images' own markets.** This environment cannot reach a US price source, so QQQ and SPY could not be fetched,
  and Upstox covers Indian markets only. The images' own claims are therefore not re-checked here.
- **The rules were tested on what you can trade:**
  - the Nifty 50, the closest analogue of a broad index fund;
  - Nifty Bank;
  - the 210 F&O stocks of earlier daily studies, for statistical power.

Your message mentions "EMA systems"; neither image uses an EMA.

| Rule | Test |
|---|---|
| IBS entry and exit | IBS < 0.1 buys and the first later IBS > 0.9 sells. A day with high = low is skipped. No stop or time limit; a position open on 9 December 2026 is valued at that close. |
| Supertrend | ATR(10) Wilder, as in TradingView; bands (high + low) / 2 ± 3 × ATR carried forward. A trend turns when a close crosses the previous Supertrend value. Long only. Weekly (the image's chart) and daily. |
| Fills | **E1 (primary, as the images):** at the signal candle's close. **E2:** at the next candle's open. |
| Costs, round trip | indices 0.05 % (0.10 % stress); stocks 0.10 % via stock futures (0.30 %, delivery, as stress) |

**Checks passed before results** (`results/checks_output.txt`):
- **K1, indicators:** IBS, ATR and Supertrend match loops written separately. In those loops, the turn is coded
  literally as the image words it: a close crossing the previous Supertrend value.
- **K2, signals:** correct on a hand-built series. IBS of exactly 0.10 or 0.90 does not trigger, flat days are
  skipped, and next-open fills land where expected. Every Supertrend turn on real data is a close beyond the previous
  value, and no such close went without a turn.
- **K3, no look-ahead:** the data were cut at 15 random dates. 386 finished trades were unchanged.
- **K4, trades:** 604 trades matched a bar-by-bar loop. The portfolio slices compound correctly, and the random-entry
  null reproduces by hand.
- **K5, trades by hand:** listed Nifty trades were checked against the candles.

## 2. Results
**IBS, daily** (after costs per trade, fills at the close):

| | Trades | Winners | Before costs | After costs [95 % interval] | Avg win / loss | Held (days, median) | Year 1 | Year 2 | Random entries | p |
|---|---|---|---|---|---|---|---|---|---|---|
| **Nifty 50** | 19 | 63 % | +0.37 % | **+0.32 % [−0.74, +1.25]** | +1.5 % / −1.8 % | 7 | +0.89 % | −0.21 % | +0.07 % | 0.36 |
| Nifty Bank | 14 | 71 % | −0.13 % | −0.18 % [−1.82, +1.07] | +1.0 % / −3.2 % | 5 | +0.27 % | −0.52 % | +0.26 % | 0.72 |
| **210 stocks** | 3,774 | 59 % | +0.56 % | **+0.46 % [−0.27, +1.13]** | +4.4 % / −5.2 % | 8 | +0.25 % | +0.62 % | +0.33 % | 0.12 |

- **Next-open fills (E2)** give much the same: Nifty +0.48 %, stocks +0.48 %.
- **Stocks at the delivery cost of 0.30 %:** +0.26 % per trade.
- **The losses are larger than the wins.** With no stop, a few long holds through falls offset many small gains; the
  win rate flatters the strategy.

**Supertrend(10, 3):**

| | Trades | Winners | After costs [95 % interval] | Avg win / loss | Held (median) | Random entries | p |
|---|---|---|---|---|---|---|---|
| Nifty 50, daily | 9 | 44 % | +1.0 % [−1.8, +4.5] | +5.2 % / −2.3 % | 22 days | +0.3 % | 0.31 |
| Nifty Bank, daily | 8 | 38 % | +1.7 % [−2.3, +6.2] | +9.3 % / −2.8 % | 22 days | +1.4 % | 0.45 |
| 210 stocks, daily | 1,467 | 40 % | +1.3 % [−0.9, +3.2] | +13.1 % / −6.7 % | 25 days | +2.0 % | 0.99 |
| **210 stocks, weekly** | 319 | 44 % | **+4.2 % [+1.3, +8.1]** | +24.7 % / −12.0 % | 24 weeks | +12.1 % | 1.00 |

- **Weekly on the two indices:** two trades each (Nifty +0.4 % and +3.7 %; Nifty Bank −1.0 % and +11.4 %), too few
  to judge.
- **31 % of weekly stock trades were still open on 9 December 2026** and were valued there.
- **Why random entries win:** Supertrend buys after a rise has already happened and sells after a fall has. In a
  market that rose about 18 %, entries at random times held just as long caught more of the rise.

**Pre-registered tests:**

| | P1: positive, interval above zero | P2: beats random timing (p < 0.0167) | P3: positive in both years | Verdict |
|---|---|---|---|---|
| IBS, Nifty 50 | fail | fail (0.36) | fail | **not validated** |
| IBS, 210 stocks | fail | fail (0.12) | pass | **not validated** |
| Supertrend weekly, 210 stocks | pass | fail (1.00) | pass | **not validated** |

**The IBS effect itself (post-hoc; not pre-registered).** Close-to-close return on the day after each IBS level,
compared with all days:

| | IBS below 0.1 (the entry) | IBS above 0.9 (the exit) |
|---|---|---|
| Nifty 50 | −0.14 % (−0.16 % against all days [−0.42, +0.08]) | +0.09 % (+0.08 %) |
| 210 stocks | +0.07 % (+0.03 % [−0.14, +0.19]) | +0.01 % (−0.03 %) |

- **No bounce on Nifty:** in these two years, a close near the low was not followed by a bounce. If anything, weakness
  continued.
- **Stocks:** the effect was tiny.
- **Where the IBS trades' small advantage came from:** the exit, which sells on strong closes, and multi-day holds in a
  rising market.

## 3. Money over two years
![Growth of the strategies](results/growth_2y.png)

| | Return | Worst drawdown | Time in the market | Buy and hold for the same share of time |
|---|---|---|---|---|
| **Nifty 50, buy and hold** | +5.5 % | −15.6 % | 100 % | |
| Nifty 50, IBS | +5.7 % | −10.7 % | 38 % | +2.1 % (−6.1 %) |
| Nifty 50, Supertrend daily | +8.3 % | −11.6 % | 58 % | +3.2 % (−9.4 %) |
| Nifty 50, Supertrend weekly | +4.1 % | −7.3 % | 47 % | +2.6 % (−7.6 %) |
| **Nifty Bank, buy and hold** | +20.0 % | −18.3 % | 100 % | |
| Nifty Bank, IBS | −3.1 % | −15.2 % | 19 % | +3.8 % (−3.9 %) |
| Nifty Bank, Supertrend daily | +13.2 % | −9.4 % | 64 % | +12.7 % (−12.2 %) |
| Nifty Bank, Supertrend weekly | +10.3 % | −18.3 % | 69 % | +13.9 % (−13.2 %) |
| **210 stocks, buy and hold** | +18.2 % | −17.3 % | 100 % | |
| 210 stocks, IBS | +8.6 % | −8.5 % | 48 % | +8.7 % (−8.3 %) |
| 210 stocks, Supertrend daily | +8.9 % | −6.5 % | 50 % | +9.1 % (−8.6 %) |
| 210 stocks, Supertrend weekly | +6.6 % | −7.1 % | 41 % | +7.4 % (−7.0 %) |

- **How it is measured:**
  - indices are fully invested during a trade;
  - stocks get one equal slice each, never rebalanced;
  - idle money earns nothing; after costs, fills at the close.
- **The fairest comparison is the last column:** buy and hold for the same share of time, the rest in cash.
  - **On the 210 stocks,** every strategy lands next to it. Supertrend daily shaved the drawdown by about 2 points at
    the same return.
  - **"Most of the market's returns" did not happen here:** the strategies kept about half of the market's +18 %.
- **On the indices the strategies look better than that mix.** This rests on 2–19 trades and one market path, which
  is not enough to separate skill from luck.

## 4. Facts, evidence, hypotheses, recommendations
**Facts** (this test):
- **IBS:** over the last two years in Indian markets, IBS trades earned +0.32 % (Nifty) and +0.46 % (210 stocks) per
  trade after costs. That is slightly more than random entries held just as long, but not significantly.
- **Supertrend:** it earned positive returns per trade, less than random entries of the same length. It cut drawdowns
  roughly in proportion to its time out of the market.

**Evidence:**
- **Published:** the IBS effect is documented mainly for US index funds over long histories, and reported as weaker
  recently.
- **This repository:** buying short-term weakness in Indian stocks has some support; that is the oversold system in
  paper testing.
- **These two years:** the next-day IBS effect was absent on Nifty and tiny on stocks.

**Hypotheses:**
- **IBS:** an edge, if it exists in India, is small, at most a few tenths of a percent per trade. Two years cannot
  confirm an edge that size.
- **Supertrend:** a risk control that trades upside for lower exposure, not a source of returns.

**Recommendations:**
- **Do not trade either rule as shown on the strength of these results.**
  - The headline numbers in the images, an equity curve and "11.07 % per trade", come from long US histories with
    trading at the close.
  - Here they did not survive a fair comparison.
- **If you want a trend filter to cut drawdowns, treat Supertrend as one,** knowing it gives up about as much return as
  it saves risk.
- **IBS is the more interesting of the two,** and it overlaps with your oversold system, which also buys short-term
  weakness. If you want to pursue it:
  - test it on a long history of Indian data (for example 2010–2024), pre-registered;
  - or add it as a filter to the oversold paper test, rather than trading it alone.
- **The US claims:** an exact QQQ/SPY check needs network access to a US price source (for example stooq.com), which
  this environment blocks. Ask if you want that set up.

## 5. Assumptions and limits
- **Fills at the close (E1)** need the close to decide. In practice the order goes into the closing session just
  before it, which flatters every close-based test slightly. Next-open fills (E2) gave much the same results.
- **Costs:**
  - indices 0.05 % per round trip;
  - stocks 0.10 % via stock futures. Futures need margin and lot sizes; delivery at 0.30 % is also shown.
  - Index futures roll costs and dividends are ignored.
- **Universes:**
  - today's F&O list, so survivorship is possible;
  - for stocks, the data segment active at the window start.
- **No stop and no time limit, as in the images.** Open positions at the end of the window are valued at its last
  close, which affects 31 % of weekly Supertrend trades.
- **Random-timing null:** each trade is replaced by an entry on a random day of the same instrument, held as long. In
  a rising market this sets a high bar for long holds, which is the point: a timing rule should beat it.
- **Two years is one market path.** You asked for this window only.

## 6. Reproduce
Run from the repository root. The daily data come from `research/ema_system/data_prep.py`; no new data was fetched.

1. Run the checks:

```bash
python research/ibs_supertrend/check_ist.py > research/ibs_supertrend/results/checks_output.txt
```

2. Run the study:

```bash
python research/ibs_supertrend/study_ist.py > research/ibs_supertrend/results/study_output.txt
```

3. Run the post-hoc check:

```bash
python research/ibs_supertrend/posthoc_ist.py > research/ibs_supertrend/results/posthoc_output.txt
```

4. Draw the charts:

```bash
python research/ibs_supertrend/charts_ist.py
```

**Outputs** in `results/`:
- `summary.csv`, `null_means.csv`, `money.csv` and `paths.csv`;
- `trades_indices.csv` and `trades_stocks_E1.csv.gz`;
- `posthoc_ibs_next_day.csv`;
- the two charts.

`trades_all.parquet` holds every trade and is gitignored.

## Deviations from the pre-registration
- **None in the rules or tests.**
- **Added after the results, labelled as such:** the next-day IBS effect (section 2).
