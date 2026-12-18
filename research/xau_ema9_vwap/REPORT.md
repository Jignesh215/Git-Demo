# EMA 9 + VWAP gold scalping (Facebook reel): backtest on XAUUSD and MCX gold

*18 December 2026.*
- **Method fixed in advance:** the reel's rules ([RULES.md](RULES.md)) and the test plan ([PLAN.md](PLAN.md)) were
  committed before any data was tested.
- **Checks:** all engine checks pass: 13 on XAUUSD and 14 on MCX.
- **Data:**
  - XAUUSD: Dukascopy's public feed (bid and ask minutes).
  - MCX Gold Mini futures: Upstox.

## Bottom line
1. **The rules lose money in both gold markets.**

   | | XAUUSD (spot gold) | MCX Gold Mini (India) |
   |---|---|---|
   | Period | 5 Oct – 17 Dec 2026 (55 sessions) | 2 Nov – 17 Dec 2026 (35 sessions) |
   | Trades | 2,078 (38 a day) | 541 (15 a day) |
   | Win rate | **28.7 %** (34.5 % needed to break even) | **35.3 %** (43.6 % needed) |
   | Average per trade (95 % interval) | **−0.17R** (−0.23R to −0.11R) | **−0.25R** (−0.37R to −0.13R) |
   | Profit factor | 0.77 | 0.71 |
   | In money | $10,000 risking 1 % per trade → **$241** in ten weeks | One lot per trade: **−₹1,20,972** (₹1,45,772 of it charges) |

   R is the risk on each trade, the distance from entry to stop. −0.17R means losing 17 % of the amount risked, per
   trade, on average.
2. **There is no edge before costs, and costs then make it a steady loss.**
   - On a market with no spread and no commission, the same rules earn +0.03R per trade (95 % interval −0.03R to
     +0.09R) with a 34.6 % win rate. That is what random 1:2 brackets earn.
   - The real spread (about $0.51 against a typical $3 stop, or 0.16R) and MCX's charges (about ₹264 a lot, 0.23R)
     turn that zero into a loss on every version tested.
   - Random entries with the same stops and targets do about as well: the rules sit at the 85th (XAUUSD) and 70th
     (MCX) percentile of 1,000 random runs.
3. **No version rescues it.** All 15 versions lose in both markets, and every 95 % interval is below zero. The 15
   include other candle patterns, swing lengths, targets, a no-news filter and dropping the VWAP filter.
4. **The reel's opening trade is not this strategy.** It shows a sell at 4,468.21 and a buy-back at 4,416.83 for
   +$1,027.60.
   - Gold last traded at 4,468.21 at 12:30 UTC on Friday 4 September 2026, the minute gold fell $80. That is
     8:30 New York, the usual time of the monthly US jobs report.
   - The reel shows the trade closed on Monday 7 September, so it was held over a weekend.
   - Its 1:2 ratio implies a stop near $25.70, about eight times the rules' typical stop.
5. **Verdict under the test fixed in advance: it does not work.** It fails all three conditions:
   - an average above zero with confidence;
   - positive in both halves of the period;
   - better than random entries.
6. **For an Indian resident:** XAUUSD is offered as a CFD by overseas brokers, which RBI does not permit residents to
   trade. MCX gold is the legal route, and there these rules lose too.
7. **Limitation:** the XAUUSD sample is ten weeks. Dukascopy's feed rate-limited the download, so the planned four
   years could not be fetched.
   - It covers one regime: gold fell from $4,217 (12 October) to $3,426 (25 November), then ended at $3,690.
   - The finding of no edge before costs matches the MCX test and the random-entry check.
   - A longer sample can be added by running the downloader for longer.

## 1. The strategy, as the reel shows it
**Source:** seven screenshots of "9 EMA + VWAP Scalping" by TraderSuraj (Facebook reel, 21 seconds, Marathi slides).
Full transcription: [RULES.md](RULES.md).

| Setting | Value (from the reel) |
|---|---|
| Market | XAUUSD (gold) |
| Indicators | EMA 9, session VWAP |
| Main / entry timeframe | 5 minutes / 1 minute |
| Risk:reward | 1:2 |

**Buy:**
1. On the 5-minute chart, price is above VWAP.
2. EMA 9 is also above VWAP.
3. On the 1-minute chart, wait for a pullback near EMA 9.
4. A bullish rejection or bullish engulfing candle forms there.
5. Buy when that candle's high breaks.
- **Stop:** below the recent swing low. **Target:** 1:2.
- **Sell:** the mirror image.

**Don't trade when:**
- EMA 9 and VWAP keep crossing;
- the market is sideways;
- high-impact news is running;
- price is far from EMA 9;
- there is no confirmation candle.

**What the reel leaves open,** and the reading used here (fixed before testing):
- **5-minute conditions:** taken from the last completed 5-minute bar.
- **Pullback:** the candle's low within 0.1 ATR of the 1-minute EMA 9, with the close holding it.
- **Rejection candle:** a lower wick of at least half the candle.
- **Entry:** a buy-stop one tick above the candle, valid 3 minutes.
- **Swing:** the lowest low of the last 5 candles.
- **"Repeatedly crossing":** 2 or more crossings in the last hour.
- **End of day:** positions are closed at the session end.

## 2. Data and test design
- **XAUUSD:**
  - **Data:** Dukascopy one-minute BID and ASK candles with tick volume, 5 October – 17 December 2026: 74,175 minutes
    with ticks, 55 sessions. The session VWAP resets at 17:00 New York, as on TradingView.
  - **Fills:** indicators use bid prices, as charts do. Buys fill on the ask and sells on the bid, so the real spread
    is paid (median $0.52; 95th percentile $0.69). Commission is $7 per 100-ounce lot.
  - **Planned versus actual:** the plan was four years. The feed answered "Too Many Requests" and then about one file
    a minute.
    - As logged in the plan's addendum before any XAUUSD result, the test uses the longest unbroken recent run that
      downloaded in about two hours.
    - The halves used by the verdict split it on 11 November 2026.
- **MCX Gold Mini (GOLDM Jan-2027):**
  - **Data:** Upstox one-minute candles with exchange volume, 2 November – 17 December 2026 (35 sessions). Upstox does
    not serve expired MCX contracts, and this contract was thinly traded before November.
  - **Fills:** stop orders fill 2 ticks worse, and targets need price to trade one tick through.
  - **Charges:** brokerage, CTT, exchange and SEBI fees, stamp duty and GST.
- **Versions:** the primary reading plus 14 versions, each changing one thing (table in section 3).
- **Checks against chance:**
  - **Random-entry check:** each trade is replaced by one at a random minute of the same session, in a random
    direction, with the same stop distance and 1:2 target; 1,000 runs.
  - **95 % intervals:** resample whole days.

## 3. XAUUSD results

| Primary rules | Value |
|---|---|
| Trades | 2,078 (38 a session): 879 long, 1,199 short |
| Win rate | 28.7 % (34.5 % needed after costs) |
| Average per trade | **−0.17R** (95 % interval −0.23R to −0.11R) |
| First half / second half (split 11 Nov) | −0.22R / −0.12R |
| Average win / average loss | +1.95R / −1.02R |
| Profit factor | 0.77 |
| Total; worst drawdown; longest losing streak | −354R; −357R; 17 trades |
| Exits | stop 70.8 %, target 28.2 %, session end 1.1 % |
| Median stop / holding time | $3.06 (1.7 ATR) / 9 minutes |
| **$10,000 account, 1 % risk per trade** | **$241 after ten weeks** (worst drawdown −97.7 %). Each half alone: $878 and $2,740 |
| With $0.10 extra slippage on stop fills | −0.22R per trade |
| **No spread, no commission (diagnostic)** | **+0.03R** (95 % interval −0.03R to +0.09R), win rate 34.6 % |
| Random entries, same brackets and costs | −0.20R average; the rules beat 85 % of runs, not the 95 % needed |

![Cumulative R before and after costs](results/cum_R.png)

**Versions (average R per trade after costs, 95 % interval):**

| | Version | XAUUSD | MCX |
|---|---|---|---|
| A | Primary | −0.17 (−0.23 to −0.11) | −0.25 (−0.37 to −0.13) |
| B | No repeated-crossing filter | −0.16 | −0.25 |
| C | Engulfing candle only | −0.16 | −0.44 |
| D | Rejection candle only | −0.19 | −0.24 |
| E | Swing over 3 candles | −0.26 | −0.23 |
| F | Swing over 10 candles | −0.13 (−0.21 to −0.04) | −0.20 |
| G | Entry order valid 1 candle | −0.18 | −0.25 |
| H | Entry order valid 5 candles | −0.17 | −0.25 |
| I | Stop at least 1 ATR wide | −0.15 | −0.24 |
| J | Target 1:1.5 | −0.18 | −0.24 |
| K | Target 1:3 | −0.15 | −0.23 |
| L | No entries in US data windows | −0.18 | −0.25 |
| M | 5-minute conditions on the live price | −0.18 | −0.27 |
| N | No 5-minute VWAP/EMA conditions | −0.18 | −0.28 |
| O | Near-EMA tolerance 0.25 ATR | −0.18 | −0.23 |

- **All intervals are below zero.** Full tables: `results/XAU_variants.csv` and `results/MCX_variants.csv`.
- **The VWAP/EMA filter adds nothing.** Without it, the zero-cost result is the same: +0.03R.

![Versions](results/variants.png)

![Random entries](results/null.png)

**Where it loses:**
- **Every session:**
  - Asia: −0.20R;
  - London: −0.15R;
  - New York: −0.15R.
- **Both directions:** long −0.18R, short −0.16R.
- **Every stop size but the widest:**
  - Stops under $1 lose 0.71R a trade: the spread alone is a large share of such a stop.
  - Only the 100 trades with stops over $8 broke even (+0.02R).

![Breakdown](results/XAU_breakdown.png)

## 4. MCX Gold Mini results (Indian market)

| Primary rules | Value |
|---|---|
| Trades | 541 (15 a session): 215 long, 326 short |
| Win rate | 35.3 % (43.6 % needed after charges) |
| Average per trade | **−0.25R** (95 % interval −0.37R to −0.13R); before charges +0.02R |
| November / December | −0.19R / −0.30R |
| Profit factor; total; worst drawdown | 0.71; −133R; −144R |
| Median stop / holding time | ₹117 per 10 g (₹1,170 a lot, 1.7 ATR) / 10 minutes |
| **One lot per trade** | **gross +₹24,800, charges ₹1,45,772 (median ₹264 a trade), net −₹1,20,972**; worst drawdown −₹1,35,618 |
| Random entries, same brackets and charges | −0.28R average; the rules beat 70 % of runs |

**Charges for one lot round trip at ₹1.25 lakh per 10 g:**
- commodity transaction tax about ₹125;
- exchange fees about ₹52;
- brokerage ₹40;
- stamp duty about ₹25;
- GST about ₹17.

The total, about a quarter of the typical risk, is spent before any edge is earned.

## 5. The reel's claims

| Claim | What the data shows |
|---|---|
| Opening frame: "GOLD sell 0.2, 4468.21 → 4416.83, +1,027.60, closed 2026.09.07 11:14:31" | The arithmetic is right: 0.2 lot is 20 ounces, and 20 × $51.38 = $1,027.60. Gold traded at 4,468.21 in 26 minutes on 3 September and 150 minutes on 4 September, last at 12:30 UTC (8:30 New York) on Friday 4 September. In that minute gold fell from about 4,470 to 4,389. It reached the 4,416.83 exit price by 13:30 UTC the same day. The close is shown on Monday 7 September (US Labor Day). From the week's Sunday-evening open through 7 September, gold never traded at 4,468.21 (bid range 4,380.94–4,434.93). So the position was held at least about 68 hours, over a weekend: a news-day swing trade, not a 1-minute EMA pullback. If it was open at 12:30, it was held through the US jobs report, which the reel's own rule 7.3 says to avoid. A 1:2 trade with a $51.38 target implies a $25.69 stop. The rules' median stop on 3–8 September was $3.19. |
| Example: buy 4,200, stop 4,195, target 4,210 | Stops of this size are typical: 81 % of the rules' XAUUSD stops are $5 or less (median $3.06). But a $0.51 spread is 10–17 % of such a stop before the trade starts. |
| "1:2 risk-reward" | With 1:2 targets the win rate must exceed 33.3 % before costs and about 34.5 % after them. The rules won 28.7 % of XAUUSD trades. On a market with no spread they win 34.6 %, the one-in-three that any 1:2 bracket wins by chance. |
| Illustrations | The charts in the reel are not its author's: one is titled "XAUUSD Simple $20 Profit / $100 Loss Strategy" (a 1:5 reward-to-risk, the opposite of 1:2); another has a capital.com watermark. |

## 6. Facts, judgement and recommendation
- **Facts (from the data):**
  - The rules lost on XAUUSD (ten weeks, real bid/ask) and on MCX Gold Mini (six weeks, real charges).
  - All 15 versions lose.
  - The rules earn about zero before costs.
  - The reel's headline trade was held over a weekend through a news-driven move.
- **Judgement:**
  - A 1-minute pullback-to-EMA entry with a 1:2 bracket is a coin-toss bet with a 1:2 payout. On its own it breaks
    even only on a frictionless market, and gold's spread and India's charges are far from frictionless.
  - The VWAP/EMA "trend" conditions do not change the odds.
- **Recommendation:**
  - Do not trade it, on XAUUSD or MCX.
  - If you want to test a gold intraday idea, it needs a demonstrated edge before costs of at least 0.2–0.3R per trade
    to survive the spread (XAUUSD) or charges (MCX). This setup shows none.

## 7. Assumptions and their effect
- **The XAUUSD sample is ten weeks, mostly falling:** gold dropped 19 % from its high and then partly recovered. A
  different regime could change the numbers. But a strategy
  with no edge before costs in this sample, in MCX and in the random-entry check is unlikely to have one elsewhere.
  - Running `data_xau.py` for longer adds earlier months without other changes.
- **Dukascopy's spread is one ECN's.** Retail brokers' spreads range from about $0.10 to $0.40 plus commission.
  - Even a zero spread gives only +0.03R, statistically zero, so no realistic spread makes the rules profitable.
- **Volume for VWAP:**
  - XAUUSD uses Dukascopy's tick volume, while the reel's charts use OANDA's. VWAP levels differ slightly between
    feeds, but dropping the VWAP filter altogether gives the same result.
  - MCX uses real exchange volume.
- **The readings of "near EMA 9", "rejection candle" and "recent swing" are mine.** The versions cover the
  alternatives, and none is profitable.
- **Same-candle conflicts:**
  - When a stop and a target fall in the same one-minute candle, the stop is assumed first (conservative). This
    affects few trades: median holding is 9–10 minutes.
  - On MCX, fills are 2 ticks worse on stop orders, and targets need price to trade through.
- **MCX charges are approximations of the published rates** (exchange fee 0.0021 %, CTT 0.01 % on sells). Small
  changes do not matter next to the zero edge before charges.
- **Data I could not use:** expired MCX contracts are not served by Upstox, so the MCX sample is limited to the live
  contract's liquid weeks.

## 8. Checks
Results are in [results/checks_XAU.txt](results/checks_XAU.txt) and [results/checks_MCX.txt](results/checks_MCX.txt).
- **K1, look-ahead:** data cut at 5 random minutes gives identical signals and trades before the cut.
  - XAUUSD: 117,613 signals and 32,003 trades compared.
  - MCX: 20,775 signals and 7,169 trades compared.
- **K2, independent re-implementation:** a separate plain-loop version, written from RULES.md, reproduces versions A,
  B, C, F, I and N trade for trade on both markets.
- **K3, hand checks:** two trades per market checked candle by candle: pattern, EMA touch, 5-minute context, stop,
  fill, target.
  - **Example:** XAUUSD long, 6 November 2026, 15:44 New York.
    - Engulfing candle at the EMA, with the 5-minute close and EMA above VWAP.
    - Stop 4,062.38, fill at the ask open 4,064.26.
    - Target 4,068.00, hit at 16:50.
- **K4, accounting:**
  - R = (side × (exit − fill) − costs) ÷ risk, for every trade of all 15 versions.
  - Every exit inside its candle's range.
  - One position at a time.
  - MCX charges checked by hand.
- **K5, simulator test:** on a driftless random walk with no costs, random 1:2 brackets average −0.03R ± 0.04R,
  i.e. zero.

## 9. Reproduce
```
python research/xau_ema9_vwap/data_mcx.py            # needs UPSTOX_ACCESS_TOKEN
python -I research/xau_ema9_vwap/data_xau.py         # Dukascopy, newest days first; XAU_BUDGET_MIN sets the time
python research/xau_ema9_vwap/check_ev.py MCX XAU
python research/xau_ema9_vwap/study_ev.py MCX
python research/xau_ema9_vwap/study_ev.py XAU
python -I research/xau_ema9_vwap/claim_xau.py
python research/xau_ema9_vwap/charts_ev.py
```

**Outputs in `results/`:**
- `*_summary.json`: every number above.
- `*_variants.csv`.
- `*_trades_A.csv`: every primary trade.
- `*_null.csv`.
- `XAU_equity.csv`, `MCX_equity.csv`.
- `XAU_claim.json`.
