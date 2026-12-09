# Oversold reversal system (built from the Triple RSI findings): pre-registered test

Written and committed **before** any result for these rules was computed on the new stocks. Beforehand I looked only at
data quality (listing dates, price artefacts, liquidity, quantised prices); those findings are in section 3.

## 1. Why this test, and what it can and cannot show
The Triple RSI study (`../triple_rsi/REPORT.md`) found one effect worth a fresh test, plus some ways to make it safer:
- **The effect:** deep oversold readings (5-day RSI below 20) in stocks above their 200-day average bounced more than
  random days. The extra return was +0.80 % per trade in 2005–2011, +0.53 % in 2012–2018 and +0.21 % in 2019–2026.
- **Tips taken from that report and tested here:**
  - **T1:** stay out when the market itself is below its 200-day average ("dangerous entries").
  - **T2:** cap the number of positions and daily entries (signals cluster in sell-offs).
  - **T3:** use RSI5 < 20 instead of < 30.
  - **Time limit:** add a 10-day time stop.
  - **Futures route:** trade through stock futures at about 0.10 % round-trip cost instead of 0.30 % for delivery.

Those ideas came from looking at the 40 large caps over 2005–2026. Re-testing them on the same stocks would only confirm
what I already saw. So the only test that counts is on **stocks never used in any study so far, over 2019–2026**. The 40
old stocks are used only to choose between 8 pre-listed versions, using 2005–2018 data.

## 2. Rules
Indicators as in the Triple RSI study:
- RSI5 is Wilder's 5-day RSI on daily closes.
- SMA200 is the simple average of the last 200 closes.

**Signal at the close of day t.** All of these are required:
- **Base signal (E1):** RSI5[t] < 20 and close[t] > SMA200[t].
- **Liquid:** the median daily traded value (close × volume) over the last 126 sessions, including t, is at least
  ₹20 crore. This stands in for "liquid enough for F&O at the time", since historical F&O membership is not available.
- **Eligible:** all of the following hold:
  - the date is on or after 2005-01-01;
  - SMA200 and RSI5 are defined;
  - the day is not within 10 sessions after a hole of 3 or more missing sessions;
  - over the last 250 sessions, at most 5 % of closes were unchanged and at most 5 % of bars were flat.

**Versions.** 2 × 2 × 2 = 8 configurations:

| Code | Choice |
|---|---|
| E1 | Base signal only. |
| E2 | Base signal plus the Triple RSI conditions: RSI5 fell three days in a row, and RSI5[t−3] < 60. |
| M0 | No market filter. |
| M1 | Market filter (T1): Nifty's close[t] > Nifty's SMA200[t]. |
| X1 | Exit at the next open after the first close with RSI5 > 50. |
| X2 | X1, or at the open after the 10th session after the signal, whichever comes first. |

**Trading.** Entry at the open of day t+1. There is no price stop (the Triple RSI study found a 3×ATR stop made results
worse).

**Portfolio (T2).**
- 10 slots. Each new position gets 10 % of the previous close's equity, or the remaining cash if that is less.
- At most 3 new entries per day; candidates are ranked by lowest RSI5.
- A stock already held cannot be bought again.
- At each open, exits are done before entries.
- Uninvested cash earns 6 % a year.
- A position whose stock stops trading is sold at its last close. At the end of the test period, open positions are
  sold at the last close.

**Per-stock trades**, used for criteria C1–C3:
- Every eligible signal is taken, with one position per stock at a time and no portfolio limit.
- Trades are counted by the signal date. They run to their normal exit even if that falls after the period end; trades
  still open at the end of the data are dropped.

## 3. Universes, periods and data hygiene

| Set | Stocks | Signals | Role |
|---|---|---|---|
| **Development** | The 40 large caps of the earlier studies | 2005-01-01 → 2018-12-31 | Choose one of the 8 versions. |
| **Validation (primary)** | The 178 F&O underlyings in the Upstox instrument master (fetched December 2026) that are not among the 40 | 2019-01-01 → 2026-12-04 | The verdict. |
| Secondary A | The 178 | 2005-01-01 → 2018-12-31 | New stocks, old period. |
| Secondary B | The 40 | 2019-01-01 → 2026-12-04 | Old stocks, a period already seen for related rules. |

Data come from the Upstox v3 historical-candle API: daily bars, split- and bonus-adjusted by the vendor.

**Liquidity check, done before testing.** The table counts stocks with at least ₹20 crore median daily traded value;
the denominator is the number with price history at that date.

| Date | 40 old stocks | 178 new stocks |
|---|---|---|
| 2005-06-30 | 15 of 32 | 5 of 69 |
| 2018-12-31 | 39 of 40 | 85 of 139 |
| 2022-06-30 | 40 of 40 | 132 of 163 |
| 2026-12-04 | 40 of 40 | 178 of 178 |

**Hygiene rules, all fixed before testing:**
1. **Bad price rows.** Drop rows with a zero or negative price (e.g. VEDL 2003–05, MAZDOCK 2017–18).
2. **Pre-listing fragments.** Drop everything before a hole of 250 or more missing sessions. The vendor keeps fragments
   from before listing, and the listing day then shows a jump of +118 % to +9,228 %. This affects:
   - 360ONE (series now starts 2019-09-19);
   - SBICARD (2020-03-16);
   - ANGELONE (2020-10-05);
   - DELHIVERY (2022-05-24);
   - KFINTECH (2022-12-29);
   - HINDZINC (2006-11-21).

   VEDL rows before 2005-02-01 are dropped: they show daily ranges of 80–190 % on ordinary volume.
3. **Series breaks.** The series is split at each date in the table below. No position or random draw may span a
   split, and indicators restart after it. The new segment needs 200 sessions before its first signal. Each date was
   found by scanning all 355 one-day moves above 20 % since 2005 and all opening gaps of 8 % or more since mid-2018.
   - **What marks an artefact:** most of the move happens at the open, the intraday range is small, there is no
     follow-through, and there is no market-wide event that day.
   - **Causes:** the causes named in the table are my reading of the pattern, except the Siemens and Tata Motors
     demergers, which are public record.
4. **Quantised prices.** The vendor rounds adjusted prices; MCX's 2016 prices, for example, are whole rupees. RSI on
   such prices is distorted.
   - **Kept from the Triple RSI study:** the 5 % threshold on unchanged closes and flat bars.
   - **Changed:** the share is measured over the trailing 250 sessions instead of the calendar year. The calendar-year
     version looks ahead within the year: a crash that later leaves a stock trading at coarse ticks removes its own
     earlier trades. Yes Bank in 2020 is an example.
5. **Everything else is kept as real.** That includes every other move above 20 %: market-wide days (January and
   October 2008, May 2009, the PSU bank rally of October 2017, March 2020, 4 June 2024) and stock-specific collapses or
   jumps (Yes Bank 2020, Paytm 2024, Policybazaar 2026). These are losses or gains a holder really had.

| Stock | Break date | What the data show | Likely cause |
|---|---|---|---|
| ABB | 2019-12-20 | +14.7 % at the open on 0.8× normal volume, range 5 %, no follow-through | Mis-applied adjustment for the power-products demerger |
| ADANIENT | 2015-06-03 | −83 % close; the bar's range is 439 % | Group restructuring |
| ADANIENT | 2018-09-06 | −29 % at the open, −22 % close | Adani Gas demerger |
| CGPOWER | 2015-01-01 | +190 % at the open on 0.3× volume, range 1.8 % | Adjustment artefact |
| CGPOWER | 2016-03-15 | −66 % at the open, −72 % close | Consumer-business demerger |
| CONCOR | 2015-01-01 | +24 % at the open on 0.5× volume, range 2.2 % | Adjustment artefact |
| MFSL | 2015-01-01 | +36 % at the open on 0.2× volume, range 2.2 % | Adjustment artefact |
| MFSL | 2016-01-27 | −30 % at the open on 0.1× volume, range 5 % | Max group restructuring |
| NMDC | 2022-10-27 | +71 % at the open, +96 % close on 1.8× volume | Artefact around the NMDC Steel demerger |
| FORCEMOT | 2024-02-14 | First bar after 76 missing sessions, 31 % above the last close | Missing data |
| SIEMENS | 2025-04-07 | −50 % at the open, −43 % close | Siemens Energy India demerger |
| TMPV | 2025-10-14 | −40 % at the open, flat afterwards | Tata Motors commercial-vehicle demerger |
| VEDL | 2026-04-30 | −63 % at the open, range 9 %, then rises | Demerger pattern (not independently confirmed) |

After the splits the validation set has 191 series and the development set 40. No series in the development set is
split.

## 4. Execution, costs and accounting
- **Fills:** at the official open of the next session, for entries and exits. Choosing on the close and filling at that
  same rounded close would bias results on rounded data; filling at the next open avoids that.
- **Costs, round trip:**

  | Case | Cost | Route |
  |---|---|---|
  | Base | 0.10 % | Stock futures (STT, fees and slippage) |
  | Stress | 0.20 % | Stock futures |
  | Cash route, descriptive | 0.30 % | Delivery |
- **Excess-of-cash accounting.** Futures embed the cost of carry, so a futures trade earns roughly the stock's return
  minus interest. Accordingly:
  - **Per trade:** gross = exit open / entry open − 1; net = gross − cost; net excess = net − 6 % × calendar days
    held / 365.
  - **Portfolio:** daily return minus 6 % a year. Sharpe is computed on these excess returns.

## 5. Development: choosing one version
For each of the 8 versions:
1. Run the slot portfolio on the 40 stocks, signals 2005-01-01 → 2018-12-31, at 0.10 % cost.
2. Compute its excess Sharpe.

The version with the highest excess Sharpe is selected; a tie goes to the earlier version in the order E1 before E2,
M0 before M1, X1 before X2. If even the best version has a negative excess Sharpe, it is still validated, and the report
says so.

## 6. Primary validation and pass criteria
The selected version runs on the 191 validation series, signals 2019-01-01 → 2026-12-04. All four criteria are
required:

| # | Criterion |
|---|---|
| C1 | Mean net excess per trade (0.10 % cost) > 0, and its 95 % confidence interval excludes 0. The interval is a month-clustered bootstrap: 10,000 resamples, with signal months as clusters. |
| C2 | Mean gross per trade ≥ 95th percentile of the matched-holding random-timing null. |
| C3 | Mean net excess per trade > 0 at the 0.20 % stress cost. |
| C4 | Slot-portfolio excess Sharpe ≥ 0.5 (annualised with √252). |

**How the random-timing null for C2 is built:**
- **Number of entries:** for each stock, as many random entries as the rule made trades in it.
- **Which days:** days that pass every filter the rule uses (eligible, liquid, uptrend, and the market filter if the
  version has one), but not the RSI conditions.
- **Fills and holding:** entry at the next open, holding periods shuffled from the rule's own trades in that stock,
  gross open-to-open returns.
- **Comparison:** 1,000 runs; each run's mean over all stocks is compared with the rule's mean.

**Verdict:**
- **All four pass:** a paper-trade candidate (no live orders in any case).
- **C1–C3 pass but C4 fails:** a real but weak effect, not a stand-alone system.
- **Anything else:** no tradeable edge.

## 7. Reported whatever they show (none of these changes the verdict)
- **S1, Secondary A:** the selected version on the 178 stocks over 2005–2018. The same statistics as the primary test.
- **S2, Secondary B:** the selected version on the 40 stocks over 2019–2026. The same statistics.
- **S3:** all 8 versions on the validation set, to show whether the development choice mattered.
- **S4:** validation sub-periods: 2019–2022 and 2023–2026.
- **S5, crashes:**
  - the portfolio's loss from Nifty's January 2020 peak to its March 2020 low, against Nifty's;
  - worst month, maximum drawdown, and the correlation of monthly returns with Nifty.
- **S6, benchmark:** Nifty buy-and-hold over each period: excess CAGR, excess Sharpe and maximum drawdown.
- **S7, hygiene sensitivity:** C1–C4 recomputed without the series breaks of section 3, rule 3.
- **S8, survivorship break-even:** how many positions per year (at 10 % weight) going to zero would remove the
  portfolio's excess return.
- **T1, the dangerous-entry map**, for use on the user's own strategy:
  - **Data:** all eligible, liquid stock-days of the validation set in 2019–2026.
  - **Measure:** the return from the next open to the open 10 sessions later.
  - **Groups:** stock above or below SMA200 × Nifty above or below SMA200 × RSI5 below 20 or not.
  - **Statistics per group:** mean, 5th percentile, share at or below −10 %, and number of stock-days.
  - Windows overlap, so this is descriptive only, with no confidence intervals.
- **T2, entry cap:** the selected version with at most 3 new entries a day against no daily cap (10 slots in both).
- **T3, threshold:** the selected version at RSI5 < 30 against < 20.
- **Cash route:** the selected version at 0.30 % cost.

## 8. Implementation checks (run before any result is read)
- **K1, portfolio = per-stock trades:**
  - **Setup:** unlimited slots and daily entries, with a weight small enough that cash never binds.
  - **Requirement:** the portfolio's trades (stock, signal date, entry date, exit date) must equal the per-stock trades
    in at least 99 % of cases. Differences are allowed only at holes in a stock's data and at series ends.
- **K2, accounting identity:** with cash at 0 %, final equity − 1 must equal the sum over trades of
  alloc × ((1 − c/2)² × (1 + gross) − 1), to within 1e-9.
- **K3, look-ahead:** a run on data cut at an interior date must give identical signals, trades and equity up to that
  date.

## 9. Known limits, stated before testing
- **Contamination:** every design choice (threshold 20, time stop, cap, market filter, futures cost) came from looking
  at the 40 stocks over 2005–2026. The development step only picks among 8 pre-listed versions. The validation set is
  the only clean evidence.
- **Survivorship bias:**
  - The validation stocks are today's F&O list.
  - Stocks that were liquid in 2019 and later collapsed, were delisted or left F&O are missing. Those are exactly the
    stocks a dip-buyer would have bought on the way down.
  - This biases results upward. S8 shows how much bias the result could absorb.
- **F&O membership history is unknown.** The liquidity floor is only a proxy. Many of these stocks joined F&O after
  2019, so the 0.10 % futures cost is optimistic for their early years.
- **Contract size:**
  - SEBI's minimum futures contract value is about ₹15 lakh.
  - 10 slots therefore need roughly ₹1.5–2 crore of capital; smaller accounts would pay the 0.30 % cash-route cost.
- **Cash rate:** fixed at 6 %. Indian T-bill yields ranged from about 3.3 % to 7 % over 2019–2026.
- **Returns:** price returns only. Dividends are excluded, which slightly understates the cash route.
- **Fills:** no slippage beyond the stated costs. A stock locked at its lower price limit cannot really be sold;
  daily bars cannot model that.
- **Undetected corporate actions:** demergers smaller than about 8 % at the open may remain unadjusted in the vendor
  data.
- **Random seeds** are fixed, so every figure can be reproduced exactly.
