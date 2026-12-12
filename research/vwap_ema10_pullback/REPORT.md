# "If you have ₹20,000 trade this simple strategy": the VWAP + 10 EMA pullback, tested on Upstox data

*12 December 2026.*
- **Video:** Upsurge Club, ft. Mukul Choudhary, uploaded 2 December 2026
  (https://www.youtube.com/watch?v=gxHZMqLPqEc).
- **Rules:** transcribed from the video's Hindi captions in `RULES.md`.
- **Test plan:** committed before any trade was simulated (`PREREGISTRATION.md`, commit 6f266c0).
- **Data:** Upstox 5-minute candles of the 17 stocks named in the video and 9 sector indices, 24 March 2022 to
  11 December 2026.
- No order was placed.

## Bottom line
- **Fact: the strategy lost money in every year, every stock and every version tested.**
  - With the video's sizing, 5x intraday margin and two positions at a time:
    - **₹10,00,000 became ₹98**;
    - **₹20,000 became ₹44**, and by August 2022 it was too small to buy a single share.
  - At a fixed size, positions sized from ₹10 lakh every day: 4,547 trades lost ₹53.7 lakh, more than five times the
    capital.
- **Fact: the problem is that there is no edge, not bad luck.**
  - Before any charges or slippage, the average trade made −0.01 R (95 % interval −0.05 to +0.03 R): break-even.
  - The trades won 34 % of the time; a 1:2 target needs about 33 % just to break even.
  - Real Upstox charges (0.038 % of the traded value) were three times the setup's gross profit (0.013 %).
  - Two basis points of slippage on each side cost another 0.04 %.
- **Evidence: the entry pattern adds nothing.**
  - **Against random entries:** entering on a random candle of the same stock, day and direction, on the same side of
    VWAP, with the same stop distance, did *better* in 99 % of 1,000 trials. The video's entries scored −0.45 R per
    trade; random entries averaged −0.41 R.
- **Claims:** none of the twelve was confirmed (section 4).
  - The structure and sector filters help a little, but every version still loses.
  - The "touch" rule and the VWAP-side rule add nothing.
  - "After a gap-up the stock should go up" is the opposite of what these stocks did: gap-ups faded.
- **Recommendation: do not trade this strategy, least of all with ₹20,000 and 5x margin.**
  - Its stops are tiny (median 0.23 % of the price), so charges and slippage are a large fraction of every trade's risk.
  - The leverage turns a steady loss into ruin.

![Equity](results/equity_v10.png)

## 1. The strategy as tested
Full transcription with timestamps in `RULES.md`; mechanical rules in `PREREGISTRATION.md`. In short:
- **Setup:**
  - stocks in the cash market on 5-minute candles;
  - VWAP with default settings and a 10-period EMA;
  - longs only above VWAP and shorts only below it.
- **Entry:**
  - a pullback candle (red before a long, green before a short) that touches the 10 EMA;
  - then an engulfing candle in the trade's direction;
  - the trade is taken at the next candle's open.
- **Filters:** the last two swing highs and lows must agree with the direction (the video's "Dow theory" check), and
  the stock's sector index must be green for a long, red for a short (the heat map).
- **Stop and quantity:**
  - VWAP within 0.5 %: the stop is at VWAP and the quantity is full;
  - VWAP further away: the stop is beyond the engulfing candle and the quantity is half;
  - half quantity also when most sectors point the other way.
- **Exit:** target at 2 × the risk (1:2); square-off at 15:20.
- **Size:**
  - 5x intraday margin, two positions at a time, so a full position is 2.5 × the account;
  - at most four trades a day ("3–4 trades a day").
- **Costs:** Upstox intraday charges (₹20 per order, STT, exchange, SEBI, stamp, GST) and 0.02 % slippage on every
  market fill.

## 2. Results

| | ₹10 lakh, video's sizing (compounding) | ₹10 lakh, fixed size | ₹20,000, video's sizing |
|---|---:|---:|---:|
| Trades | 3,056 (account too small for the rest) | **4,547** (964 a year) | 375 (to 23 Aug 2022) |
| Final value | **₹98** | −₹43,66,879 (lost ₹53.7 lakh) | **₹44** |
| Win rate | 29.6 % | **31.2 %** | 21.1 % |
| Average win / average loss | ₹2,898 / −₹1,682 | ₹9,081 / −₹5,826 | ₹71 / −₹86 |
| Payoff ratio / profit factor | 1.72 / 0.72 | **1.56 / 0.71** | 0.82 / 0.22 |
| Mean net result per trade | −1.08 R | **−0.45 R (−0.49 to −0.40)** | −5.25 R |
| Mean result before charges (after slippage) | −0.19 R | −0.20 R | −0.08 R |
| Charges paid | ₹7,75,838 | ₹34,69,535 | ₹19,842 |
| Positive months | 5 % | 10 % | 0 % |
| Longest losing streak | 59 trades | 18 trades | 46 trades |
| Sharpe (daily) | −4.4 | −4.3 | −2.5 |

**Why the R figures differ between accounts.** In the compounding accounts the trades shrink as the money runs out,
and the flat ₹20 brokerage then weighs more on each one. The fixed-size column is the fair measure of the setup itself.

**Before and after frictions** (fixed size, `results/primary_no_slippage.csv`):

| | Profit | Per trade |
|---|---:|---:|
| No slippage, no charges | +₹11.98 lakh | −0.01 R (−0.05 to +0.03); 0.013 % of the traded value |
| Charges only | −₹22.76 lakh | charges are 0.038 % of the traded value |
| 0.02 % slippage and charges (primary) | **−₹53.67 lakh** | −0.45 R |
| 0.05 % slippage and charges (stress) | −₹1.01 crore | −0.59 R |

**By year** (fixed size; every year lost):

| | 2022 (from 24 Mar) | 2023 | 2024 | 2025 | 2026 (to 11 Dec) |
|---|---:|---:|---:|---:|---:|
| Trades | 756 | 957 | 974 | 956 | 904 |
| Net | −₹7.05 lakh | −₹12.80 lakh | −₹7.35 lakh | −₹14.93 lakh | −₹11.54 lakh |
| Mean R | −0.40 | −0.48 | −0.43 | −0.48 | −0.44 |

**The last two years only** (12 Dec 2024 to 11 Dec 2026):
- 1,911 trades, −0.46 R per trade (−0.52 to −0.39);
- at fixed size, −₹27.2 lakh;
- with the video's sizing, ₹10 lakh became ₹36,576.

**Other cuts:**
- Long trades: −0.52 R. Short trades: −0.37 R.
- Trades with the VWAP stop: −0.48 R. Trades with the engulfing stop: −0.31 R.
- Exits: 67 % hit the stop, 27 % the target, 6 % were squared off.

![Variants](results/variants_v10.png)

## 3. Pre-registered tests

| Test | Result | Verdict |
|---|---|---|
| P1: mean net R above zero, 95 % interval excluding zero | −0.45 R (−0.49 to −0.40) | **Fail** |
| P2: profitable in at least 4 of 5 years | 0 of 5 | **Fail** |
| P3: beats the 95th percentile of random entries | 1st percentile (random mean −0.41 R, 95th percentile −0.38 R) | **Fail** |
| ₹20,000 account ends above its start | ₹44 | **Fail** |

**Verdict: not effective.** The setup has no edge before costs, and costs and leverage make it a reliable way to lose
money.

![Random entries](results/null_v10.png)

## 4. The video's claims, one by one

| # | Claim | What the data say | Verdict |
|---|---|---|---|
| V1 | "Very simple and very effective", "bread and butter" | Lost every year, every stock; 10 % of months positive | **False** |
| V2 | "If you have ₹20,000, trade this" | ₹20,000 → ₹44. On a ₹50,000 position, charges are 0.13 % a round trip (₹40 of it brokerage) and 0.17 % with slippage: about three-quarters of the median stop (0.23 %) | **False** |
| V3 | "When it makes money, it makes good money" | Average win 1.63 R against average loss 1.39 R, but only 31 % of trades win | **False**: wins are too rare to pay for losses |
| V4 | The structure and sector filters give better trades | They help a little: without the structure filter −0.53 R, without the sector filter −0.48 R, against −0.45 R with both. Still a loss | **Partly true, irrelevant** |
| V5 | "The touch is very important" | Without the touch: −0.41 R, slightly *better* than with it (−0.45 R; intervals overlap) | **Not supported** |
| V6 | Pullbacks give "a small stop and staying power" | The stops are small (median 0.23 %), so 67 % of trades are stopped out and charges eat a large share of each trade's risk | **Small stop true; staying power false** |
| V7 | The best stop is at VWAP; above 0.5 % away, halve the size | Stop always at VWAP −0.38 R, always at the engulfing candle −0.40 R, the video's mix −0.45 R, skipping far trades −0.47 R | **Not supported**: the 0.5 % rule makes it worse |
| V8 | VWAP shows who has the advantage: longs above, shorts below | Dropping the VWAP side rule: −0.45 R, no change | **Not supported** |
| V9 | After a gap-up or strong up-day, "the stock should go up the next day" | After a gap-up above 0.5 %, the same day fell 0.18 % on average (44 % up) against −0.06 % on all days. After an up-day above 2 %, the next day's open-to-close averaged −0.18 % and its close-to-close +0.06 %, the same as all days | **False**: gap-ups faded |
| V10 | The heat-map sector filter avoids bad trades | +0.04 R better with it; still −0.45 R | **Partly true, irrelevant** |
| V11 | Bajaj Finance and Bajaj Finserv the most consistent; Dixon "fits every example" | Bajaj Finance −0.49 R, Bajaj Finserv −0.45 R, Dixon −0.46 R: middle of the pack, all losing | **False** |
| V12 | The listed stocks all trade above ₹200 and 3 lakh shares a day | Britannia met it on 47 % of days, Gland 37 %, Dixon 58 %, HPCL 62 %, Phoenix 77 %, Maruti 80 %. Applying the screen daily: −0.41 R | **Partly false**; the screen does not rescue the strategy |

**Other changes tried, all losing:**
- target 1:3: −0.43 R;
- half out at 1:2 and the rest at 1:3: −0.45 R;
- morning trades only (to 11:30): −0.45 R;
- the core list of 8 only: −0.46 R.

![By stock](results/stocks_v10.png)

![Gap claim](results/gap_v10.png)

## 5. Checks (all pass; `results/checks_output.txt`)
- **K1, look-ahead:** signals and indicators recomputed on data cut at 20 random candles match the full-data values.
- **K2, independent re-implementation:**
  - a row-by-row version found exactly the same signals on four stocks (655, 686, 748 and 809);
  - re-walking 300 random trades gave the same exits.
- **K3, hand checks** (all match the candle data):
  - a Titan VWAP-stop long hit its 1:2 target;
  - a Dixon engulfing-stop short was stopped out;
  - a DLF trade was squared off.
- **K4, charges:** recomputed by hand, equal to the paisa.
- **K5, sanity:** VWAP always inside the day's range; never more than 2 positions open or 4 entries a day; no entry
  outside 09:30–14:30.
- **Data:** no duplicates or broken candles. Prices are split- and bonus-adjusted. Four special sessions were skipped.
  Trading starts 24 March 2022, when all nine sector indices exist (PREREGISTRATION section 8).

## 6. Deviations from the plan and limits
1. **Fixed-size accounting added.**
   - The pre-registered compounding account fell to almost nothing by 2025. Its later trades were then tiny, and the
     flat brokerage dominated them.
   - Per-trade statistics, the tests and the variant comparisons are therefore reported on a fixed size (positions
     sized from the starting capital every day). The compounding accounts are reported as well.
   - Both fail every test.
2. **Discretion is not tested.** The video leans on judgment: "A+ setups", conviction, "a big fall is not a trend".
   This test follows the stated rules mechanically. A skilled discretionary trader may do differently, but the rules
   as taught have no edge here, even before costs.
3. **Choices the video leaves open** (EMA type, engulfing by body, swing definition, entry hours, square-off time)
   were fixed in advance (`RULES.md` section 9). The variants show the result does not hinge on them.
4. **Charges:** Upstox's published intraday structure, with ₹20 per order assumed. If a percentage cap applies to
   small orders, the ₹20,000 account pays slightly less, which does not change its outcome.
5. **What was not seen:** the chart frames of the video could not be downloaded here, and 100 seconds of the audio had
   no captions. Only what was said is used.

## 7. Recommendation
- **Do not trade it.** With the video's 5x-margin sizing it is a fast way to lose the account.
  - The two-stocks-at-a-time sizing puts 2.5 × the account in each trade.
  - Each trade risks only about 0.23 % of the price, but loses about 0.45 of that risk on average once charges and
    slippage are paid.
- **If you want to study the idea further,** there is nothing to tune. The setup is break-even before costs, and
  random entries did as well or better.

## Files
- **Rules and plan:** `RULES.md`, `PREREGISTRATION.md`.
- **Code:** `data_v10.py`, `engine_v10.py`, `check_v10.py`, `study_v10.py`, `charts_v10.py`.
- **Results:**
  - `results/summary_primary_accounts.csv`, `results/summary_variants.csv`, `results/tests.csv`;
  - `results/by_year.csv`, `results/by_stock.csv`, `results/by_side.csv`, `results/by_stop_type.csv`;
  - `results/gap_claim.csv`, `results/primary_no_slippage.csv`;
  - every trade: `results/trades_primary.csv` (fixed size), `results/trades_primary_compounding.csv` and
    `results/trades_primary_20k.csv`;
  - `results/data_check.txt`, `results/checks_output.txt`, `results/study_output.txt`.
