# VWAP + Cumulative Volume Delta (CVD) breakout — backtest report

**Verdict: FAIL on all four pre-registered criteria, and no exploitable pattern found.** A 5-minute VWAP breakout makes
+0.004 % per trade before costs. Adding "CVD confirms the move" leaves it at +0.005 %, and CVD moving the *wrong* way gives
+0.003 %. After the 0.10 % cost every version loses about 0.095 % per trade, in every year. Across about 260,000
breakouts, estimated order flow tells you nothing about the rest of the day that price doesn't already tell you.

**Important limit.** True CVD needs trade-by-trade data with buyer/seller aggressor flags, which the Upstox history does not
contain. This study tests *candle-based estimates* of delta, as pre-registered. It shows that **CVD indicators computed
from candles**, which is what most retail charting does, add nothing. It cannot rule out real tick-level order flow.

Spec: [`PREREGISTRATION.md`](PREREGISTRATION.md), committed (c7f2de7) before any result was computed.
Code: `engine_cvd.py`, `check_cvd.py`, `study_cvd.py`, `analyze_cvd.py`.
Output: [`results/analysis_cvd.txt`](results/analysis_cvd.txt), [`results/study_output.txt`](results/study_output.txt), CSVs in `results/`.

---

## 1. What was tested
Image: *"Take trades in the direction of VWAP when CVD supports the price move with rising or falling delta"*. Setup:
price breaks above/below VWAP → CVD moves the same way → enter on the next candle's open → trade with the VWAP trend.
Nothing in the image specifies the timeframe, the size of the CVD move, the stop, or the exit.

| Image | Rule |
|---|---|
| Price breaks above VWAP | 5-minute close above session VWAP, previous close at or below it |
| CVD rising | session CVD higher than 3 bars ago |
| Entry on next candle open | next bar's open, 09:30–14:45 |
| Trade with the VWAP trend (exit not given) | **X1**: exit after a close back below VWAP (primary) · X2: stop at the breakout bar's low · X4: hold to 15:15 |

Delta estimates:
- **BVC (primary):** bulk volume classification. Volume × (2Φ(return / σ) − 1).
- **Close location:** volume × (2C − H − L) / (H − L).

Both reset each session. Data: 5-minute bars of 40 large-cap NSE stocks, Feb 2022 → Dec 2026. Costs 0.10 % round trip
(0.20 % stress). Engine checks (3 stocks) pass:
- **No look-ahead:** none in σ, delta, CVD or any signal.
- **Trade rules:** every trade is intraday, inside the entry window, and exits only by its allowed rule. P&L matches raw prices.
- **Forward returns:** those used in the information test match the simulator.

**How much of this is circular:** the BVC delta correlates 0.84 with signed price change × volume, and its 3-bar imbalance
correlates 0.78 with the 3-bar return. A candle-based "CVD rising" is mostly "price went up on volume".

## 2. Pre-registered verdict (long, BVC, exit on close below VWAP)

| Criterion | Result | Pass? |
|---|---|---|
| Net expectancy > 0, CI above 0 (clustered by month) | **−0.095 %** per trade, CI (−0.101 %, −0.089 %) | ✗ |
| ≥ 95th percentile vs random entries above VWAP | **0th percentile**: worse than all 1,000 runs (random mean −0.091 %) | ✗ |
| Positive at 0.20 % cost | −0.195 % | ✗ |
| Positive in ≥ 3 of 5 years | **0 of 5** (−0.080, −0.097, −0.102, −0.100, −0.094 %) | ✗ |

Trade profile:
- **Volume and holding:** 96,001 trades, about 2 per stock per day. Median hold 20 minutes; 87 % end on the VWAP exit.
- **Payoff:** win rate 15.9 %, average win +0.64 %, average loss −0.23 %, profit factor 0.52.
- **Costs:** the 0.10 % cost is 43 % of the average absolute move per trade.
- **By stock:** 31 of 40 stocks are slightly positive before costs (about +0.5 bp); **0 of 40** are profitable after costs.

![equity](results/equity_cvd.png)

Before costs: +12 % over almost five years, from tens of thousands of trades. After costs the equal-capital portfolio
loses 90 %, because it trades about twice per stock per day.

## 3. Does the CVD condition matter? (exit X1)

| Side | Rule | Trades | Before costs | After costs | 95 % CI | Random entries |
|---|---|---:|---:|---:|---|---:|
| Long | VWAP breakout, no CVD rule | 135,884 | +0.004 % | −0.096 % | (−0.102, −0.091) | −0.094 % |
| Long | **+ CVD rising (BVC) = the rule** | 96,001 | +0.005 % | −0.095 % | (−0.101, −0.089) | −0.091 % |
| Long | + CVD rising (close-location) | 91,838 | +0.005 % | −0.095 % | (−0.101, −0.090) | −0.091 % |
| Long | + CVD moving the *wrong* way | 34,133 | +0.003 % | −0.097 % | (−0.104, −0.090) | −0.085 % |
| Short | VWAP breakdown, no CVD rule | 136,021 | +0.003 % | −0.097 % | (−0.101, −0.092) | −0.093 % |
| Short | **+ CVD falling (BVC)** | 93,678 | +0.002 % | −0.098 % | (−0.104, −0.094) | −0.089 % |
| Short | + CVD falling (close-location) | 85,720 | +0.001 % | −0.099 % | (−0.104, −0.094) | −0.088 % |
| Short | + CVD moving the *wrong* way | 36,089 | +0.006 % | −0.094 % | (−0.099, −0.088) | −0.085 % |

![ablation](results/ablation_cvd.png)

Confirming, contradicting, or ignoring CVD changes the result by at most about half a basis point. On the short side,
"CVD against you" is marginally the *best* of the four. Every version is worse than random entries taken while price is
above (or below) VWAP.

Other exits (BVC rule): with the stop at the breakout bar's low, longs make −0.098 % and shorts −0.097 % per trade.
Holding to 15:15 gives −0.097 % (longs) and −0.105 % (shorts), with worst single trades of −14.8 % and −17.1 %. The stop
version is the only cell to beat its random entries (99.9th percentile for longs), by 0.35 bp, which is economically nothing.

## 4. Is there any pattern in the order-flow estimate? (information test, 259,903 breakouts)
Each breakout was grouped by the strength of the delta behind it (3-bar delta ÷ volume, quintiles). The test measured what
the stock did from the next open to 15:15.

![information](results/information_cvd.png)

- **Every group is within −1.8 to +1.7 bp before costs**, against a 10 bp cost. There is no monotonic pattern. Longs show
  a U-shape; for shorts, the strongest selling delta is slightly the *worst*.
- **Regression with the price move held fixed:** the delta effect is −0.7 to −1.4 bp per standard deviation. That is
  *negative*, the opposite of the image's claim. It is significant only for the close-location estimate on shorts
  (t = −2.9).
- **Not stable:** the small group differences change between 2022–24 and 2025–26. For example, long BVC Q1 is +1.8 bp,
  then +0.1 bp.

**Conclusion: a candle-based CVD estimate carries no information beyond price and does not predict the rest of the day.**

## 5. Can this help build the next profitable system?
**Not with the data available, and probably not at 5-minute retail horizons even with better data.**
- **Facts.** With candle data, the VWAP breakout and the CVD confirmation both have about zero gross edge (≤ 0.6 bp).
  They lose the full cost in every year, on all 40 stocks, long and short, with every exit.
- **What remains untested.** Real aggressor-signed order flow. There is academic evidence that order-flow and order-book
  imbalance predict prices over seconds to minutes (e.g. Cont, Kukanov & Stoikov 2014, *The Price Impact of Order Book
  Events*). Such effects are typically small and short-lived, and the published evidence is not about a retail trader paying about
  0.10 % per round trip. Turning it into a 20-minute, 5-minute-bar system is a hypothesis with a low prior.
- **How it could be tested properly, if you want to.**
  - Record trades plus best bid/ask from a live market-data feed for 3–6 months and build true CVD forward. This is data
    collection only, no orders.
  - Or buy historical tick-by-tick data from the exchange's data vendor.

  Either is weeks to months of work before a first valid test, with a low chance of success at retail costs.
- **The pattern across five studies.** EMA pullback on daily/1-hour bars, EMA pullback on 15-minute bars, VWAP + Keltner,
  VWAP + RVOL, and now VWAP + CVD. Every time, the entry signal adds nothing beyond random entry in the same trend. On
  intraday bars the gross edge on Indian large caps is 0–4 bp against a cost of about 10 bp. **The next profitable system
  is very unlikely to come from another indicator overlay on 5-minute charts.**
- **Recommendation.**
  1. Stop testing infographic intraday setups.
  2. For the original goal (protect and improve your *existing* strategy), use your strategy's rules and trade log.
     Filters such as "in-play morning" (the only consistent, if small, signal found in the RVOL study) and regime/trend
     conditions can then be tested against real trades, where avoiding a few bad entries matters.
  3. If you want a new system, look at longer holding periods. There costs are small relative to the move, and the first
     study found a real (if modest) trend/drift effect on daily bars.

Assumptions and limits:
- **Execution:** fills at the next 5-minute open with no extra slippage, which flatters the strategy.
- **Survivorship:** these are today's large caps.
- **CVD reading:** CVD reset daily, and "rising" = higher than 3 bars ago, is one reasonable reading. The ablation shows the
  direction of CVD makes no difference, so other thresholds are very unlikely to change the conclusion.
