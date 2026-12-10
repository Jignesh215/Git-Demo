# Oversold-40F: technical design of a paper-trading system

**Status:** design only. It was written and committed before any implementation code (your rule 15).
- **No orders (rule 13).** The system reads market data and writes an order sheet and a paper ledger. It never places,
  changes or cancels a broker order, and the code contains no order endpoint.
- **No production files (rules 10 and 14).** Nothing here touches your existing strategy, which keeps running as it is.

**What you asked for:** "build the oversold system with 40 slots and filter". I read it as:
- the E1 signal, the market filter M1 and the 10-session time stop X2 (version E1_M1_X2);
- 40 positions of 2.5 % each, with no daily cap on new entries.

E1 already requires the stock to be above its 200-day average. So the market filter is the same rule as the danger-map
advice: no oversold entries when the stock is above its 200-day average but Nifty is below its own.

## 1. What the evidence supports
### Facts from the earlier studies
Sources: `../oversold_system/REPORT.md`, and `results/posthoc_p7_slots_all_sets.csv` in that folder.

40 × 2.5 % with the market filter, at 0.10 % cost, idle cash at 6 %:

| Stocks | Period | Return a year | Over cash | Excess Sharpe | Max drawdown | Average invested | Trades |
|---|---|---|---|---|---|---|---|
| 178 F&O stocks | 2019–2026 | 14.4 % | 7.9 % | 1.37 | −3.5 % | 13.5 % | 1,734 |
| same, at 0.30 % cost | 2019–2026 | 13.2 % | 6.8 % | 1.18 | −3.7 % | 13.5 % | 1,734 |
| 40 large caps | 2019–2026 | 7.3 % | 1.2 % | 0.86 | −1.2 % | 4.4 % | 547 |
| 40 large caps | 2005–2018 | 7.1 % | 1.0 % | 0.52 | −3.2 % | 2.9 % | 660 |
| 178 F&O stocks | 2005–2018 | 6.8 % | 0.8 % | 0.29 | −5.3 % | 3.5 % | 787 |

The same construction without the market filter (the shadow track below):

| Stocks | Period | Over cash | Excess Sharpe | Max drawdown |
|---|---|---|---|---|
| 178 F&O stocks | 2019–2026 | 6.7 % | 0.99 | −10.9 % |
| 40 large caps | 2019–2026 | 0.5 % | 0.27 | −4.4 % |
| 40 large caps | 2005–2018 | 1.3 % | 0.62 | −3.2 % |
| 178 F&O stocks | 2005–2018 | 1.2 % | 0.41 | −5.3 % |

### What these numbers do not show
- **Post-hoc choice.** The 40 × 2.5 % construction and the filter were picked after seeing the 2019–2026 results.
- **Survivorship.** Both stock lists are today's F&O list. In the unfiltered 40-slot version, replacing the
  surviving stocks' drift with Nifty's removed about 2.5 points of its 6.7 % a year. The filtered version was not
  measured this way.
- **The filter is regime-dependent.** It helped in 2019–2026 and hurt in 2005–2018 (P4 in the oversold report).
- **Few independent events.** The best 20 signal days gave 69 % of the profit, so the sample is a few dozen sell-offs,
  not thousands of independent trades.
- **Thin before 2019.** Before 2019 the same rules earned about 1 % a year over cash.

### Planning expectation
This is a judgement, not a forecast. Expect an excess return over cash of roughly 0–4 % a year at 0.30 % cost. The
account will be mostly in cash: on average 80–95 % idle. The full-universe backtest in `REPORT.md` should be read as
a ceiling.

The paper test exists to find out whether the 2019–2026 behaviour continues on prices nobody has seen.

## 2. Frozen rules (main track: Oversold-40F)
Every value below is fixed for the whole paper test. It lives in `config.json`, and each ledger row records a hash of
that file and the git commit of the code.

| Item | Rule |
|---|---|
| Universe | The 218 current NSE F&O stocks used so far: the 40 large caps plus the 178 others. The list is frozen. |
| RSI5 | Wilder's 5-day RSI on daily closes, `ewm(alpha=1/5, adjust=False)` of gains and losses. 100 when the average loss is 0. |
| SMA200 | Simple average of the last 200 closes. |
| Liquid | The median of close × volume over the last 126 sessions, including today, is at least ₹20 crore. |
| Eligible (hygiene) | SMA200 and RSI5 are defined; not within 10 sessions after a hole of 3 or more missing sessions; over the trailing 250 sessions (minimum 200), at most 5 % unchanged closes and at most 5 % flat bars. |
| Signal at the close of day t | RSI5 < 20, close > SMA200, liquid, eligible, and Nifty's close > Nifty's SMA200. |
| Ranking | Lowest RSI5 first. Ties go by the stock's position in `universe.json`. |
| Entry | At the open of the next session. A stock already held cannot be bought again. |
| Size | 2.5 % of the previous close's equity, or the remaining cash if that is less. |
| Limits | 40 positions. No daily cap on new entries (max_new = 40). |
| Exit | At the next open after the first close with RSI5 > 50, or after the 10th of the stock's own sessions after the signal day, whichever comes first. No price stop. |
| Order at each open | Exits first, then entries. |
| Idle cash | Earns 6 % a year, standing in for a liquid fund. |
| Corporate actions | Unadjusted demergers and similar breaks split the series (section 5). A position is closed at the last close before the break, and the stock needs 200 new sessions before it can signal again. |

Nothing in the table may change during the test. A change to a rule restarts the test clock (section 11).

## 3. Shadow track (Oversold-40)
- **What it is:** the same rules without the market filter.
- **How it runs:** in parallel, with its own cash and positions.
- **Why:** the filter (H2) is the least-supported part of the design, so the paper test should show what it costs or
  saves on new data.
- **Status:** the shadow track is for learning only. It is not a second strategy to pick from after the fact.

## 4. Capital, sizing and cost routes
**The paper ledger:**
- notional capital of ₹10,00,000 per track;
- whole shares only;
- delivery cost of 0.30 % round trip, charged half at entry and half at exit;
- each trade also records its gross return, so the futures-route cost of 0.10 % can be applied in the evaluation.

**Why delivery.** Stock-futures lots are large (the oversold report used about ₹15 lakh per contract), so 40 futures
positions need crores of rupees. At ₹10 lakh, each position is about ₹25,000, which only delivery can do.

**What makes up the 0.30 %:**
- STT of 0.1 % on each side alone makes 0.2 %.
- Stamp duty, exchange charges, GST and the flat DP charge on each sale add the rest.
- Positions smaller than about ₹20,000 cost more, because the DP charge is flat.
- Check these against a real contract note.

**Sizing in whole shares:**
- Shares = floor(allocation × (1 − cost/2) ÷ signal-day close), because the order is prepared before the open.
- The fill is at the official open of the next session.
- If the fill would cost more than the available cash, the share count is reduced to fit.
- Stocks priced above the allocation cannot be bought; at ₹25,000 that is BOSCHLTD, POWERINDIA and PAGEIND today.
  Each such skip is logged.

**Research mode** (fractional units, sized at the open) exists only for the equivalence checks in section 9.

## 5. Data pipeline
**Source.** Upstox v3 historical daily candles, read-only GET requests.
- The token is read from `UPSTOX_ACCESS_TOKEN` and never written to disk by this code or committed.
- The same source and fields as the backtest data.

**What I checked on 9 December 2026:**
- The historical daily candle carries the exchange's official close. For 7 December it equals the after-close print
  in the 1-minute data, for example RELIANCE 1339.0, and not the last regular trade (1333.3).
- The candle for the latest session had appeared by the next afternoon. Whether such candles are ever revised later is
  measured by the revision check from the first run.
- It is not served on the evening of the session itself: at 16:49 IST on 9 December the latest daily candle was
  8 December.
- The intraday endpoint does serve a same-day daily candle, but its close was the last trade price (RELIANCE on
  9 December: 1324.9, the close of the last 30-minute bar), not the official close. The system does not use it,
  because the backtest used official closes.
- *Correction, 10 December 2026:* the example above is wrong. The official close for 9 December, published the next
  morning, is 1324.9: a closing-session print at 15:38 IST, not the last regular trade (1320.4). The decision stands
  for another reason: on 8 December RELIANCE's 1-minute data have no closing print and end at the last trade
  (1322.1), while the official close is 1327.1. A same-evening close therefore matches the official one only on some
  days.

**Each run:**
1. Fetch about 1,100 calendar days of daily candles for the 218 stocks and Nifty 50: one request each, about
   219 requests, about one minute.
2. Recompute every indicator from scratch. No price store is kept, so vendor re-adjustments for splits and bonuses
   are picked up automatically. Rescaling past prices does not change RSI5 or the trend rule. Liquidity could shift if
   the vendor adjusted prices but not volumes; the revision check would show it.
3. **Clean** the data, as in the research:
   - drop rows with a non-positive price;
   - drop rows before a hole of 250 or more missing sessions;
   - take only the series segment after the stock's last recorded break.
4. **Validate before deciding.** The run stops and writes nothing if any check fails:
   - Nifty has a candle for the session to process;
   - at least 98 % of the universe has one;
   - no duplicate dates.
5. **Revision check:**
   - Compare the stored closes of the last processed session with the fresh fetch.
   - A uniform ratio on a held stock means a split or bonus adjustment: units are rescaled so the value is unchanged,
     and the change is logged.
   - Any other revision is logged and does not alter past decisions.
6. **Jump scan.** Any stock with an overnight gap or a daily move beyond ±15 % is listed under "check for a corporate
   action". The rule itself is not changed: the ledger follows the frozen rules unless a break is recorded.

**Corporate actions.** Demergers are not adjusted by the vendor and are announced weeks ahead, with a record date.
- Weekly, check announcements for held stocks and add confirmed breaks to `universe.json` before the ex-date.
- A break recorded late is booked at the last pre-break close and flagged as late. This matches the research engine,
  which closes positions at the last close of a series segment.

## 6. Daily cycle
Decisions use the close of session t. Fills happen at the open of session t+1.

**Steps for each new session t, in this order (identical to the research simulator):**
1. Interest on idle cash from t−1 to t (calendar days ÷ 365).
2. **Exits at the open of t:**
   - positions flagged at the close of t−1 are sold at the official open;
   - a stock with no candle on t keeps its exit pending.
3. **Entries at the open of t:**
   - candidates from the close of t−1, lowest RSI5 first;
   - skipped if already held, if the stock has no candle on t, if 40 positions are held, or if cash is used up.
4. **Close of t:**
   - for every held position, including ones bought that morning, flag an exit if RSI5 > 50 or if 10 of the stock's own
     sessions have passed since the signal;
   - close at this close any position whose series ends here (a recorded break).
5. **Mark to market** at the close; a stock without a candle keeps its last close. Equity = cash + positions.
6. **New candidates:** signals at the close of t among stocks not held.
7. **Write the order sheet** for t+1.

**Catch-up and timing:**
- If runs are missed, the runner processes each missing session in order.
- Every decision depends only on data up to its own close, so a late run produces the same decisions; it is flagged as
  late in the ledger.
- The intended timing is once a day, before 09:00 IST, after the previous session's candle is available.
- A run with no new session changes nothing.

**Fills.** Paper fills use the official open. On NSE that is the price of the pre-open call auction (orders
09:00–09:08), so an order placed in the pre-open session trades at that price if it matches. Slippage beyond the cost
assumption is not modelled.

## 7. Order sheet and ledger
Everything below is written to `paper/`, which is committed after each run.

**The order sheet** (`orders/YYYY-MM-DD.md` and `.csv`, for the session to trade):
1. **Header:** data as of the close of t, generation time, code commit, config hash, and whether the run is late.
2. **Market state:** Nifty's close, its SMA200, and whether the filter is on.
3. **SELL at the open:** stock, shares, reason (RSI5 > 50 or time stop), entry date and price, last close, open P&L.
4. **BUY at the open:**
   - rank, stock, RSI5, close, distance above SMA200;
   - planned amount and indicative shares;
   - which candidates fit within the free slots and cash.
5. **After the orders:** positions held, cash and exposure (estimated at the close of t).
6. **Data checks:** missing candles, revisions, jumps and possible corporate actions.
7. **Shadow track:** the same blocks for Oversold-40.
8. **Footer:** "Paper only. No order has been sent."

**The ledger**, one set of files per track:
- `state_<track>.json`: cash, previous equity, last session, positions, pending exits, candidates.
- `trades_<track>.csv`: closed trades, with gross and net returns and the reason for each exit.
- `equity_<track>.csv`: daily equity, cash, exposure and number of positions.
- `inputs/YYYY-MM-DD.csv`: for each stock, the decision inputs at the close (close, RSI5, SMA200, liquid, eligible,
  signal). This is the audit trail.
- `runs.csv`: when each run happened, the sessions it processed, data checks, commit and config hash.

**Immutability.** Trades, equity, inputs, order sheets and the run log are append-only. The state file is the current
snapshot, and git keeps its history. A past decision is never rewritten; corrections are new, dated rows.

## 8. Components
All of them live in `research/oversold40/`:

| File | Job |
|---|---|
| `config.json` | Frozen parameters and the two tracks. |
| `universe.json` | The 218 stocks (symbol, NSE name, Upstox key) and the recorded breaks. |
| `core.py` | Indicators, eligibility, signal, and `Book`, the per-session portfolio state machine. |
| `data.py` | Read-only fetch, cleaning, validation, revision and jump checks. |
| `run_daily.py` | The daily cycle: catch-up, order sheet, ledger. |
| `replay.py` | Runs `Book` over stored history, for the checks and backtests. |
| `checks.py` | The equivalence and safety checks in section 9. |
| `backtest.py` | The post-hoc backtests in section 10. |
| `evaluate.py` | Paper-test evaluation and kill switches (section 11). |
| `README.md` | Runbook. |
| `REPORT.md` | Backtest results and the first paper run. |

The live code does not import the research engines. `checks.py` does, to compare against them.

## 9. Checks before the first paper run
All of these must pass:

| # | Check | Pass condition |
|---|---|---|
| V1 | Indicators, liquidity, eligibility, market filter and signal vs `oversold_system/engine_os.py`, all 218 stocks, full history | Signals and eligibility identical; RSI within 1e-9 |
| V2 | `replay.py` (research mode) vs `engine_os.portfolio`: 178 stocks 2019–2026, 40 large caps 2005–2018, with and without the filter | Same trades (stock, dates, prices, reasons); equity within 1e-9 relative |
| V3 | Truncation: decisions for sampled days computed with data cut at that day | Identical to the full-data decisions (no look-ahead) |
| V4 | The 1,100-day live window vs full history at the latest session | Same signals; RSI within 1e-9 |
| V5 | Save and reload the state after every session over a sample year | Identical trades and equity |
| V6 | Whole-share accounting | Cash never negative; cash + positions = equity; shares are integers |
| V7 | Offline dry run of `run_daily.py` on stored data, including catch-up over several sessions | Same decisions as the replay for those sessions |

## 10. Backtests (post-hoc, labelled as such)
These are run after the checks and reported in `REPORT.md`. They describe history; they do not validate the rules,
which were chosen on part of this data.
- **Universe:** the full 218-stock list. The 40 and the 178 were run separately before; their union was not.
- **Periods:** 2005-01-01 → 2018-12-31, and 2019-01-01 → 2026-12-04.
- **Tracks:** main and shadow.
- **Costs:** 0.10 % and 0.30 %.
- **Sizing:** research mode, and whole shares at ₹10 lakh.
- **Reported:**
  - return a year, excess over cash, excess Sharpe, maximum drawdown, worst month;
  - average and maximum exposure, maximum positions, maximum entries in a day;
  - trades a year, skipped signals, unaffordable stocks;
  - results by year;
  - the distribution of rolling 12-month excess returns, which sets kill switch K2.

## 11. Forward paper-test protocol (pre-registered here)
**Data that counts:**
- Only sessions after 4 December 2026, the last date in any backtest.
- The ledger starts flat. Its first session is 9 December 2026 (`paper_start` in `config.json`): the first decision
  is made at that close, and the first fills are at the open of 10 December 2026. If the first run happens later, the
  catch-up rule processes 9 December onward and flags the late decisions.

**Duration and reviews:**
- The test runs at least 24 months.
- Reviews at 6, 12 and 18 months are descriptive only: nothing is changed because of them.
- The verdict comes at 24 months. It can be extended once, to 36 months.

**Verdict criteria, main track, at 24 months:**

| # | Criterion |
|---|---|
| F1 | Mean net excess return per closed trade (0.30 % cost and the cash rate deducted) above 0, with the month-clustered bootstrap 95 % CI excluding 0. |
| F2 | Mean gross return per trade above the 95th percentile of random timing: the same stocks on eligible days with the filter on, and holding periods drawn from the track's own. |
| F3 | Portfolio excess return over cash above 0 at 0.30 % cost, and maximum drawdown better than −10 %. |

**Outcomes:**
- **All three pass:** the edge survived out of sample. A separate design step can then consider live trading at a
  small size.
- **F2 and F3 pass but F1 is inconclusive:** extend to 36 months.
- **F2 or F3 fails:** stop. Do not trade it.

**The filter (H2)** is judged descriptively: main against shadow, on excess return and drawdown.
- No formal test, because 2–3 sell-off episodes a year are too few to separate the two in 24 months.
- A large difference either way is reported. It is not grounds to switch tracks mid-test.

**Kill switches (checked on every run, main track):**
- **K1:** a drawdown worse than −10 %. That is two to three times the worst backtest drawdowns with the filter
  (−3.5 % to −5.3 %).
- **K2:** a rolling 12-month excess return below the 5th percentile of the backtest's rolling 12-month distribution
  (section 10). The threshold is computed by `backtest.py` and written into `config.json` before the first paper run.
- **K3:** data validation failing on 3 sessions in a row, or a revision that would have changed a past decision.

K1 or K2 ends the test with a "fail" verdict. K3 pauses the test until the cause is found and documented.

**Note added 9 December 2026, after the backtest and before the first paper run:**
- The full 218-stock backtest's worst drawdown with the filter was −8.8 % (9–22 January 2008). That is deeper than the
  −3.5 % to −5.3 % of the separate stock lists quoted above.
- So K1 sits only about 1.1 times beyond the worst historical drawdown, not 2–3 times.
- K1 stays at −10 % as pre-registered. A loss of that size, on a strategy expected to earn a few percent a year over
  cash, is reason enough to stop.
- K2 was computed as planned: −3.24 %.

**Changes during the test:**
- A bug fix that does not change any rule is committed with a dated note in `README.md`, and the ledger keeps running.
- A rule change restarts the clock under a new name.

## 12. Deliberately not included
- **No price stop, sector cap, volatility sizing or machine-learning filter.** Each would be a new, untested rule. The
  order sheet does report how many positions were opened on the same day, so crowding stays visible.
- **No short side.** The research found no tested short rule.
- **No broker connection of any kind.**

## 13. Assumptions and how they affect the result

| Assumption | Effect if wrong |
|---|---|
| The current F&O list is a fair universe for the next 2–3 years. | New entrants are not added. In a forward test this is not a survivorship bias: stocks that fall apart stay in the test. |
| Fills at the official open, no extra slippage. | About ₹25,000 orders in stocks trading at least ₹20 crore a day should match in the pre-open auction. A worse fill lowers every trade by the same amount. |
| 0.30 % delivery cost. | Each extra 0.10 % cost about 0.6 % a year in the 178-stock backtest; more with the full list. |
| Cash earns 6 %. | A real liquid fund pays more or less. The test judges returns in excess of this rate. |
| No dividends. | Slightly understates returns. |
| No taxes. | All gains are short-term capital gains, taxed at 20 % plus surcharge and cess since 23 July 2024, or as business income. This matters for a live decision, not for the paper verdict. |
| Upstox official closes are correct and final the next day. | The revision check measures this from the first run. |
| ₹10 lakh notional. | A different capital changes whole-share rounding and the list of unaffordable stocks. The backtest reports the effect. |

## 14. Runbook outline (full version in README.md)
1. **Once:** install Python 3.11+ with pandas, numpy, requests and pyarrow, and set `UPSTOX_ACCESS_TOKEN`.
2. **Each trading day, before 09:00 IST:**
   - run `python research/oversold40/run_daily.py`;
   - read the order sheet;
   - commit the `paper/` folder.
3. **Weekly:** check corporate-action announcements for held stocks, and record any break in `universe.json`.
4. **Monthly:** run `python research/oversold40/evaluate.py` and review the kill switches.

A scheduled cloud run is possible, but it needs the token stored as an environment secret. It is not set up without
your go-ahead.
