# Bollinger Bands squeeze breakouts: backtest and Monte Carlo parameter search

*17 December 2026.*
- **Data:** Upstox daily candles for the 218 current NSE F&O stocks and Nifty 50, 2003 to 11 December 2026.
- **Method:** the test plan ([PLAN.md](PLAN.md)) and the exact rules ([RULES.md](RULES.md)) were committed before any
  version was simulated, and nothing in them was changed afterwards. All 14 engine checks pass
  ([results/checks.txt](results/checks.txt)).

## Bottom line
1. **The strategy as the infographic draws it lost money in the recent eight years.**
   - The test traded long and short on daily candles.
   - **2005–2018:** ₹10 lakh made **+₹6.85 lakh** (3.8 % a year).
   - **2019 to 11 December 2026:** it lost **₹2.19 lakh**, with a **maximum drawdown of −34.5 % (−₹3.88 lakh)**.
   - **Last two years:** it lost ₹2.15 lakh.
   - **Win rate: 21 %.** Half of all trades hit the stop.
2. **The Monte Carlo search found a version that makes money, but it is not an edge.**
   - **The search:** 2,000 random versions out of 14.5 million combinations.
   - **The version chosen on 2005–2018 data:**
     - long only;
     - 40-day bands;
     - RSI 21;
     - a 2-ATR stop;
     - 5 positions;
     - longs only when Nifty is above its 200-day average.
   - **2019–2026 result:** **+₹13.54 lakh (11.4 % a year) with a −34.1 % drawdown (−₹5.34 lakh)**.
   - **Holding Nifty instead made +₹13.86 lakh.**
   - **Random entries do about as well:** buying random stocks on the same days, with the same stops and exits, makes
     as much (the version beats 59 % of 500 such runs).
   - **Ten trades made all the profit.** The other 506 trades together lost ₹58,600.
3. **Verdict under the test fixed in advance: the best version does not work out of sample.**
   - **Passes:**
     - it made a profit;
     - the bootstrap's 5th percentile is above zero;
     - overfitting is low (PBO 0.16).
   - **Fails:** it does not beat the 95th percentile of random entries.
   - **What does matter:** the side traded (long beat short) and wide stops, not the squeeze.
4. **Recommendation: do not trade this setup as a source of edge.**
   - A long-only version returns about what the index returns, with an equally deep drawdown at a different time.
     For example, −31.5 % in 2022, when Nifty rose 4.3 %.
   - If you want that exposure, a Nifty index fund gives it without 500 trades.

## 1. The strategy and how it was read
*Source: the Spider Software infographic.*
- **Premise:** "when the Bollinger Bands contract it implies that there might be a potential volatility and breakout in
  the stock."
- **Longs:**
  1. A squeeze.
  2. Enter when the stock "starts trading above the middle line" and "RSI crosses above 50".
  3. A stop "below few points of entry".
  4. "Book profits when the price moves below the middle band".
- **Shorts:** the mirror image.

**What the infographic leaves open, and the literal reading ("the baseline") used here:**

| Not stated | Baseline reading | Searched |
|---|---|---|
| Timeframe and instrument | Daily candles; the 218 F&O stocks, both sides | long / short / both |
| Band settings | 20-day middle band (the standard) | 10–50 days |
| What counts as a squeeze | Band width in its lowest 5 % of the last 125 days (about a six-month low) | lookback 50–250 days; lowest 2–30 % |
| How recent the squeeze must be | Within the last 5 sessions | 1–20 sessions |
| RSI | RSI 14 crossing 50 | RSI 7–21; threshold 50, 55 or 60 |
| "A few points" of stop | 2 % below entry | 1–8 % or 1–3 × ATR, or none |
| Positions | 10 at a time, equal weight | 5, 10, 20 |
| Extra filters | none | volume 1.5 × average; Nifty 200-day trend; maximum holding 10–40 days |

- **Signal and entry:** a signal is the day the close moves above the middle band with RSI above the threshold (both
  true today, not both yesterday), within a few days of a squeeze, in a liquid stock (median turnover at least
  ₹20 crore a day). Entry is at the next day's open.
- **Exits:** the stop is checked during each day. Gaps fill at the open.
  - The band exit is decided at the close and filled at the next open.
- **Costs:** 0.30 % per round trip. Shorts are treated like stock futures.
- **Band width:** its setting (2 standard deviations) changes nothing. The squeeze compares band width with its own
  past, and entries and exits use only the middle band.

## 2. Test design
- **Two periods:**
  - **In-sample, 2005–2018:** used for choosing.
  - **Out-of-sample, 2019 to 11 December 2026:** never used for choosing.
  - Each run starts flat with ₹10 lakh and compounds.
- **The search:** 2,000 versions drawn at random (seed 20261217) from the 14,515,200 combinations of the "Searched"
  column.
- **Selection rule, fixed in advance:** the highest in-sample CAGR among versions with all three of:
  - in-sample drawdown better than −30 %;
  - at least 200 trades;
  - profit factor above 1.

  707 versions qualified.
- **Monte Carlo checks:**
  - **Overfitting (PBO):** probability of backtest overfitting by CSCV over all 2,000 versions, with 12,870
    in-sample/out-of-sample splits.
  - **Bootstrap:** a block bootstrap of the chosen version's daily returns, 10,000 paths.
  - **Random-entry runs:** 500 runs each of two kinds. Each takes the same number of entries each day, with the same
    sizing, stops and exits:
    - the pre-registered kind: any liquid stock;
    - a stricter kind, added in RULES.md before results: only stocks already above their middle band.

## 3. Results: the infographic's rules as drawn

| Period | Net P&L | Final value | CAGR | Max drawdown | Trades | Win rate | Profit factor |
|---|---|---|---|---|---|---|---|
| In-sample 2005–2018 | **+₹6.85 lakh** | ₹16.85 lakh | 3.8 % | −24.6 % (−₹5.43 lakh) | 3,006 | 22.9 % | 1.10 |
| **Out-of-sample 2019–2026** | **−₹2.19 lakh** | ₹7.81 lakh | −3.1 % | **−34.5 % (−₹3.88 lakh)** | 2,424 | 21.3 % | 0.94 |
| Last two years (Dec 2024 – Dec 2026) | −₹2.15 lakh | ₹7.85 lakh | −11.4 % | −29.8 % (−₹3.14 lakh) | 621 | 21.4 % | 0.74 |
| Whole period 2005–2026 | +₹2.77 lakh | ₹12.77 lakh | 1.1 % | −45.5 % (−₹10.07 lakh) | 5,435 | 22.1 % | 1.02 |
| Out-of-sample at 0.50 % costs | −₹5.13 lakh | ₹4.87 lakh | −8.7 % | −53.3 % | 2,423 | 20.1 % | 0.83 |

**Why it fails:**
- **Shorts lose in every period:**
  - −₹4.88 lakh in-sample;
  - −₹7.44 lakh out-of-sample;
  - −₹16.9 lakh over the whole period.
- **Longs made money until 2024:** +₹5.25 lakh out-of-sample, but −₹1.17 lakh in the last two years.
- **The 2 % stop is far too tight for daily candles.** 53 % of trades are stopped out.
  - Most of the others are closed a few days later by the first close back across the middle band.
  - The average holding is 8 days. The average win is +6.9 % and the average loss −2.0 %, but only one trade in five
    wins.
- **The account is still under water.** Its peak was in October 2021 and its low in July 2026.
- **At 0.50 % costs even the in-sample profit disappears** (−₹0.66 lakh).
- **Luck does not explain the loss.**
  - In the bootstrap, it loses money in 80 % of paths.
  - Random entries with the same stops and exits do about as badly. The rules sit at the 76th and 62nd percentiles of
    the two random-entry kinds.
  - So the squeeze and the RSI cross are no better than picking stocks at random.

## 4. The Monte Carlo parameter search

![IS vs OOS CAGR of 2,000 versions](results/search_scatter.png)

**Across all 2,000 versions, out-of-sample:**
- **Only half make money:** 52 % made a profit, and the median version earned 0.3 % a year.
- **Only 71 of the 2,000 (3.6 %) beat Nifty buy-and-hold** (11.6 % a year).
- **The side traded decides almost everything:**

  | Side traded | Versions | Profitable out of sample | Median CAGR out of sample |
  |---|---|---|---|
  | Long only | 655 | 85 % | 5.6 % |
  | Both sides | 702 | 63 % | 1.8 % |
  | Short only | 643 | 7 % | −3.6 % |

- **In-sample rank carries over:** the rank correlation of in-sample with out-of-sample CAGR is 0.62. That is why the
  overfitting probability is low, but it comes from the side traded and the stop width, which hold in both periods.
- **The squeeze settings barely matter.**
  - The lookback, quantile and recency barely move the median.
  - Wider stops, longer bands, no time exit and the Nifty filter help.

![Median OOS CAGR by setting](results/params.png)

### The chosen version
**Rules:**
- Long only.
- 40-day middle band.
- **Squeeze:** band width among the 30 lowest of the last 100 days, within the last 3 sessions. This is a loose
  "squeeze", close to no squeeze.
- **Entry:** close moves above the 40-day average with RSI 21 above 50, only while Nifty is above its 200-day average.
- **Stop:** 2 × ATR(14) below the entry.
- **Exit:** at the next open after a close below the 40-day average.
- **Positions:** 5, each 20 % of the account.

| Period | Net P&L | Final value | CAGR | Max drawdown | Trades | Win rate | Profit factor |
|---|---|---|---|---|---|---|---|
| In-sample 2005–2018 (chosen here) | +₹46.10 lakh | ₹56.10 lakh | 13.1 % | −28.0 % (−₹16.83 lakh) | 765 | 27.8 % | 1.44 |
| **Out-of-sample 2019–2026** | **+₹13.54 lakh** | ₹23.54 lakh | **11.4 %** | **−34.1 % (−₹5.34 lakh)** | 516 | 26.2 % | 1.52 |
| Last two years | +₹0.42 lakh | ₹10.42 lakh | 2.1 % | −11.2 % (−₹1.12 lakh) | 90 | 25.6 % | 1.11 |
| Whole period 2005–2026 (in-sample-biased) | +₹1.18 crore | ₹1.28 crore | 12.3 % | −34.1 % (−₹29.06 lakh) | 1,273 | 26.9 % | 1.48 |
| Out-of-sample at 0.50 % costs | +₹9.42 lakh | ₹19.42 lakh | 8.7 % | −36.8 % | 516 | 24.6 % | 1.38 |
| *Nifty 50 buy-and-hold, out-of-sample* | *+₹13.86 lakh* | *₹23.86 lakh* | *11.6 %* | *−38.4 % (−₹4.37 lakh)* | | | |
| *Nifty 50, last two years* | *+₹0.52 lakh* | | *2.6 %* | *−15.6 %* | | | |
| *Nifty 50, whole period* | *+₹1.15 crore* | | *12.2 %* | *−59.9 %* | | | |

- **Risk-adjusted returns:**
  - Sharpe 0.40 over 6 % cash, out-of-sample; 0.79 with a zero rate, against Nifty's 0.73.
  - It holds positions 81 % of the time, on average for 15.5 sessions.
- **Over the whole period it matches Nifty's return with a much smaller drawdown** (−34 % against −60 %).
  - That comes from the Nifty 200-day filter keeping it out of 2008.
  - It is a property of any trend filter, not of the squeeze. It also helped less out of sample: −34.1 % against
    Nifty's −38.4 %.

**Calendar-year returns out of sample (2026 to 11 December):**

| Year | Chosen version | Infographic rules | Nifty 50 |
|---|---|---|---|
| 2019 | +7.7 % | −11.9 % | +12.0 % |
| 2020 | −7.0 % | +10.5 % | +14.9 % |
| 2021 | +56.4 % | +8.2 % | +24.1 % |
| 2022 | **−31.5 %** | −13.6 % | +4.3 % |
| 2023 | +59.5 % | +7.2 % | +20.0 % |
| 2024 | +23.2 % | −0.2 % | +8.8 % |
| 2025 | +15.5 % | −10.9 % | +10.5 % |
| 2026 | −3.4 % | −10.1 % | −0.8 % |

![Out-of-sample equity and drawdown](results/equity_oos.png)

### The in-sample top 10
- **8 of the 10 made money out of sample.** The median made ₹9.1 lakh, 8.5 % a year, which is below Nifty.
- **Only 4 of the 10 made money in the last two years.**
- **They share structure, not squeeze settings.**
  - None trades short only.
  - 9 of the 10 use the Nifty filter, 8 hold 5 positions and 6 use 40–50-day bands.
  - Their squeeze settings are all over the grid. See [results/top10.csv](results/top10.csv).

**The best with hindsight is not a candidate:**
- **The version:**
  - long only;
  - 30-day bands;
  - RSI 14 above 55;
  - a 3-ATR stop;
  - a 40-day maximum holding;
  - no Nifty filter.
- **Out of sample:** +₹37.44 lakh, 21.6 % a year, with a −40.6 % drawdown.
- **In-sample:** 3.5 % a year with a −57.1 % drawdown. Nobody choosing in 2019 would have picked it.
- **Its return is the universe's:** 21.6 % is what simply holding every liquid F&O stock earned out of sample
  (21.2 %).

## 5. Is the chosen version an edge? The Monte Carlo checks

![Random entries and bootstrap](results/nulls_bootstrap.png)

| Pre-registered test | Result | Pass |
|---|---|---|
| Out-of-sample net profit above zero | +₹13.54 lakh | yes |
| Bootstrap 5th percentile of out-of-sample profit above zero | +₹0.77 lakh (median +₹13.3 lakh, 95th +₹41.7 lakh; loss in 3.6 % of paths) | yes |
| Beats the 95th percentile of random entries (liquid stocks) | 95th percentile +₹22.5 lakh; the version sits at the 82nd percentile | **no** |
| PBO below 0.5 | 0.16 (0.16 on Sharpe too) | yes |
| **Works out of sample (all four)** | | **no** |

- **Random entries match it.** The stricter random-entry kind buys random stocks already above their 40-day average on
  the same days, with the same stops and exits.
  - Those runs averaged **+₹13.2 lakh**, almost exactly the version's +₹13.5 lakh, which sits at their 59th percentile.
  - Their median drawdown was −32 %.
  - **So the profit comes from being long liquid Indian stocks in up-markets.** The squeeze and RSI choose no better
    than chance.
- **Most of the profit is the stock list's survivor bias.** The universe is today's F&O list, so every stock in it is
  a survivor.
  - Holding all of them equally from 2019 earned 21.2 % a year (no costs), against Nifty's 11.6 %.
  - Any long strategy tested on this list is flattered by that bias, so the version's 11.4 % is, if anything, an
    overstatement.
- **The drawdown risk is real.** In the bootstrap, the median maximum drawdown is −26.8 %, the 5th percentile −44.4 %.
  36 % of paths fall more than 30 %.
- **It depends on a few big winners.**
  - The ten best trades out of sample made ₹14.1 lakh. They include:
    - NMDC (+124 %, 2023–24);
    - MCX (+53 %);
    - Kalyan Jewellers (+88 %);
    - Bosch (+42 %).
  - The other 506 trades together lost ₹58,600.
  - The median trade lost 1.6 %. The average win was +11.3 %, the average loss −2.6 %.
  - Missing two or three of those trends, through a skipped signal, a full book or slippage, changes the result a lot.

## 6. Facts, judgement and recommendation
- **Facts (from the data):**
  - The literal rules lost ₹2.19 lakh over 2019–2026 and ₹2.15 lakh in the last two years, with drawdowns of about
    −30 % to −35 %.
  - The search's best version made +₹13.54 lakh with a −34.1 % drawdown, which is about the same as Nifty.
  - Random stock picks with the same exits made the same.
- **Judgement:**
  - The idea behind the infographic, that low volatility comes before a breakout, does not turn into a profitable
    entry on Indian F&O stocks on daily candles.
  - What profit appears comes from a long-only, trend-filtered exposure to the market, not from the squeeze.
- **Recommendation:**
  - Do not trade it, and do not add it to the Oversold-40F work.
  - If you still want to try it, use only the long side with the Nifty filter, a wide ATR stop and the middle-band exit.
    Paper-trade it first and expect:
    - a 25 % win rate;
    - years like 2022 (−31.5 %);
    - long flat spells.

## 7. Assumptions and their effect
- **The stock list is today's F&O list.** Survivor bias raises long results and lowers short results. The real long
  side would be weaker.
- **Shorts are modelled as stock futures with no borrowing or roll cost,** and fractional sizes.
  - A real single-stock futures lot is usually worth several lakh rupees, so ₹10 lakh cannot hold ten equal ₹1 lakh
    shorts.
  - This flatters the short side, which lost anyway.
- **Fractional shares** let expensive stocks (MRF, Page Industries) be bought with a ₹1–2 lakh slot. This only changes
  sizing granularity.
- **Costs are 0.30 % a round trip.** That is delivery STT, stamp duty and exchange fees with little slippage.
  - At 0.50 %, the literal rules lose ₹5.13 lakh out of sample.
  - The chosen version still makes ₹9.42 lakh.
- **Stops fill exactly at the stop price** unless the day opens beyond it. Real intraday stops slip a little, which
  hurts the tight-stop versions most.
- **Prices and Nifty exclude dividends,** so strategy and benchmark are on the same footing.
- **The readings of "squeeze", "starts trading above the middle line" and "a few points" are mine.**
  - The search covers the plausible range of each.
  - No version of the squeeze settings rescues the strategy.

## 8. Checks (results/checks.txt, 14 of 14 pass)
- **K1, look-ahead:**
  - Signals from data cut at 5 random dates equal the full-data signals.
  - Daily equity before each cut is unchanged by later data.
- **K2, independent re-implementation:**
  - The liquidity filter matches the stored one.
  - Signals rebuilt with numpy windows, `np.quantile` and the production RSI match for five stocks.
  - A separate plain-Python simulator reproduces the baseline (554 trades) and a long version with an ATR stop, time
    exit and both filters (128 trades), trade for trade and day for day, over 2019–2020.
- **K3, hand checks of two trades:**
  - **Zydus Life long:**
    - signal 1 Jan 2019, with band-width rank 0 of 125 and RSI 49.4 → 50.8;
    - entry at the 348.50 open;
    - exit at 345.00 after the 3 January close below the middle band;
    - net −₹1,299.81.
  - **Divi's Labs short:** checked the same way. The stop was never touched in either.
- **K4, accounting:**
  - In 33 versions × 2 periods, final equity − ₹10 lakh equals the sum of trade P&L.
  - Never more than *P* positions, and no overlapping trades in one stock.
  - Every entry follows a signal, and every stop fills at or beyond its level.
- **K5, random-entry runs:**
  - never more entries than the real version per day and side;
  - only eligible stocks;
  - ATR stops at the right level.

## 9. Reproduce
```
python research/bb_squeeze/data_bb.py      # daily matrices from the verified Upstox panel
python research/bb_squeeze/check_bb.py     # K1-K5
python research/bb_squeeze/search_bb.py    # 2,000-version Monte Carlo search (about 80 s)
python research/bb_squeeze/study_bb.py     # selection, out-of-sample, PBO, bootstrap, random entries
python research/bb_squeeze/charts_bb.py
```

**Outputs in `results/`:**
- `search.csv`: every version's in-sample, out-of-sample and last-two-years metrics.
- `study.json`: every number in this report.
- `top10.csv`.
- `trades_best_OOS.csv` and `trades_baseline_OOS.csv`: trade lists, plus the whole-period ones.
- `equity_*.csv`, `nulls.csv`, `bootstrap.csv`, `params.csv`.
