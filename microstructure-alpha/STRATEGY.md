# MICRO-ALPHA: Order-Flow Information & Liquidity-Regime Strategy

**Strategy specification, v1.0.** Built from Y. Malhotra (2018), *Alpha Trading Strategies
Analysis, Maximizing Alpha for Hedge Funds, and High Frequency Econometrics for Analyzing
Price Impact of Trades, Liquidity, and Market Microstructure*, SSRN 3306817.

Code: `microalpha/` · Tests: `tests/` · Demo: `python run_demo.py` → `reports/demo_results.md`

---

## 0. What the source document is, and what it is not

* **Not a Goldman Sachs research paper.** It is a consulting report by Dr. Yogesh Malhotra
  (Global Risk Management Network) written for a hedge fund *founded by Goldman Sachs alumni*.
* **It contains no trading strategy.** There are no entry or exit rules, no universe, no
  position sizing, no backtest and no performance figures. It has three parts:
  1. a critique of how a vendor (State Street's *SSA Quarterly Scan*) screened ~400 published
     strategies, with the advice to "build your own selection process";
  2. 26 findings on post-2008 hedge-fund risk: liquidity as a third dimension next to style
     and leverage, risk is not volatility, losses of more than 2× the past maximum drawdown,
     liquidity mismatch between positions and investors;
  3. a replication of **Hasbrouck's (1991) VAR model of the price impact of trades**, run on
     TAQ data for two stocks, plus the **Dufour & Engle (2000)** result on time between trades.
* Part 3 is the **only fully specified model** in the paper: two equations, 5 lags, no trend,
  OLS, orthogonalized impulse responses over 12 lags, Lee-Ready trade signing, prints with the
  same price in the same second combined, and the 5-second / 15-second TAQ timing rules.

So no "exact strategy" can be copied out of the paper. What follows is a **complete, exact
strategy built on the paper's model and findings**. Every rule is tagged **PAPER** (taken from
the document) or **DESIGN** (my choice, to turn a finding into a rule you can trade).
Section 2 maps each finding to the rule it became.

---

## 1. The strategy in one paragraph

Trades carry information, and quotes take in that information **over several trades, not
at once** (PAPER xxxiii, xl–xliii). **Layer A (alpha):** estimate Hasbrouck's VAR on each
stock's recent trades and quotes. After every trade, forecast the part of the permanent
price impact that is not yet in the quotes. Trade in the direction of the forecast only when
it beats the full round-trip cost by 25%, and hold for H trades. **Layer B (regime):** a daily
liquidity-stress score (spreads, permanent impact, Amihud illiquidity, trade intensity,
realized volatility, plus macro liquidity indicators) sets exposure to 100% / 50% / 0%.
**Layer C (risk and execution):** limit risk with expected shortfall, drawdown and
liquidity-adjusted VaR, not volatility alone. Size capital for 2× the historical maximum
drawdown. Check fund liquidity against redemption terms. Route every order the fund sends,
including orders from other strategies, through an impact-aware scheduler.

**Where the money is depends on who runs it.** For a co-located prop desk, Layer A is a
direct alpha source. For a large multi-strategy fund (the paper's client), most of the value
is in Layers B and C: lower trading cost on billions of turnover, and lower exposure in
liquidity crises.

---

## 2. Traceability: paper finding → strategy rule

| Paper (section, item) | Finding | Rule in this strategy | Code |
|---|---|---|---|
| Ph.3 i–v | Spread = order processing + inventory + adverse selection; dealers shade quotes for inventory | Spread decomposition: effective = realized + impact. The VAR separates the permanent (information) part from the transient (inventory) part | `spreads.py`, `var_model.py` |
| Ph.3 vi–x | Execution time, order splitting and price impact drive the cost of trading | Cost hurdle on every trade, square-root impact, Almgren-Chriss slicing | `backtest.py`, `execution.py` |
| Ph.3 xi–xii, xxvii, xxx, xxxii, xxxvii | Hasbrouck VAR, 2 equations, 5 lags, no trend, OLS | `HasbrouckVAR(lags=5)`, no trend | `var_model.py` |
| Ph.3 xiv–xvii | Trade (price, size, time) and quote (bid, ask, time) variables; prevailing quote before each trade | `build_events` | `data.py` |
| Ph.3 xviii–xix | 15-second quote window, 5-second trade reporting lag | `quote_lag_seconds` (5 for legacy TAQ, **0 for modern NSE/TAQ**) | `config.py` |
| Ph.3 xx–xxii | Tick test and quote test | Lee-Ready (quote test, then tick test at the midpoint); exact aggressor side when the feed has it | `classify.py` |
| Ph.3 xxiii | Combine prints with the same price in the same second | `aggregate_trades("1s")` | `data.py` |
| Ph.3 xxiv | Net order flow; effective, absolute and relative spreads | `trade_spreads`, `daily_spread_summary` | `spreads.py` |
| Ph.3 xxv, xxviii | Check lag length, trend and intercept first | `specification_check` (AIC/BIC, t-tests) | `var_model.py` |
| Ph.3 xxix, xxxiv–xxxv, xxxviii–xxxix | Orthogonalized impulse responses that die out within 12 lags | `irf_table(12)`; model rejected if the response has not converged | `var_model.py` |
| **Ph.3 xxxiii, xl–xliii** | **Permanent impact builds up over several trades; order flow has a long-lasting effect on quotes** | **The alpha: forecast the part of the impact still to come** | `forecast_cum` |
| Ph.3 xliv–xlv | Faster trading → larger impact, faster adjustment, more trade-sign autocorrelation, more informed traders | Duration interaction terms in both equations; trade intensity counts as *stress*; slower participation in fast markets | `var_model.py`, `regime.py`, `execution.py` |
| Ph.2 iv, xii–xiii | Liquidity signals lead prices; macro liquidity indicators (credit spreads, bid-ask spreads, volumes, curves) | Liquidity-stress score with room for external indicators | `regime.py` |
| Ph.2 v, x–xi | Risk ≠ volatility; size *and* probability of loss | Expected shortfall, drawdown, L-VaR limits | `risk.py` |
| Ph.2 vi | 64% of funds lost more than 2× their past max drawdown in the crisis | Capital sized so that 2× historical MDD fits the risk budget | `stress_capital_scale` |
| Ph.2 vii–viii | HFT raises correlations when volatility rises; high volume ≠ liquidity | Volume never counts as liquidity; same-day spread circuit-breaker | `regime.py`, `backtest.py` |
| Ph.2 xx–xxii | Runs on funds come from position-liquidity vs fund-liquidity mismatch | Liquidity coverage ratio vs redemption notice and gates | `liquidity_coverage` |
| Ph.2 xxvi | Prepare for normal, crisis and black-swan markets | 3-state regime with hysteresis, kill switches | `regime.py`, §8 |
| Ph.1, all phases "Recommendations" | Build your own strategy selection and review process; beware publication bias | Section 11 validation protocol: walk-forward only, placebo test, multiple-testing control | `tests/`, §11 |

---

## 3. Universe and data

**India (primary)**
* **Universe:** NSE stocks in the F&O segment (liquid, can be shorted intraday in cash, have
  futures for overnight hedges). Start with NIFTY 50. Each day, exclude stocks that are under
  ASM/GSM surveillance, locked at a price band, in the F&O ban period (market-wide position
  limit), or that have results or corporate actions that day.
* **Instruments:** cash equity intraday, or stock and index futures (cost presets for both).
* **Data:** NSE tick-by-tick (order and trade messages), historical from NSE's data products
  or vendors, live from the co-location feed. If the trade messages carry both order ids,
  **the later order is the aggressor**, so signing is exact; Lee-Ready is only the fallback.
  Order-level data also lets you rebuild the book, which is needed for any passive (maker)
  version (§13).
* **Clock:** IST. Continuous session 09:15–15:30; the pre-open call auction is excluded.

**US / global:** TAQ with millisecond or microsecond timestamps, `quote_lag_seconds = 0`. The
paper's 5-second rule fixes a reporting delay in 1990s TAQ data. On modern data it would
*introduce* errors (Holden & Jacobsen, 2014).

---

## 4. Data pipeline (exact steps, `data.build_events`)

1. Keep prints and quotes inside 09:15:00–15:30:00. Drop prints with price ≤ 0 or size ≤ 0.
   Drop quotes with bid ≤ 0, ask ≤ bid (locked or crossed), or spread > 5% of the midpoint.
2. **Aggregate:** prints with the same symbol, same price and same second become one trade.
   Sizes are summed and the first timestamp is kept (PAPER xxiii).
3. **Prevailing quote:** the last quote stamped *strictly before* (trade time − lag), on the
   same symbol and same day. A quote stamped at the trade's own timestamp is treated as the
   post-trade revision (PAPER xvii).
4. **Sign** each trade: exact aggressor if available, else Lee-Ready (PAPER xx–xxii).
5. **Quote revision** r_t = 10⁴ · [ln m_{t+1} − ln m_t] in bps, where m_t is the midpoint
   prevailing before trade t. For the last trade of the day, use the day's last valid quote.
6. **Duration** T_t = seconds since the previous trade of the same day (floor 1 ms; the first
   trade counts from the open). ld_t = ln T_t − mean(ln T) over the training window.
7. Trade variable x_t = sign (default), or sign·size/median size, or sign·√(size/median size).

---

## 5. The model

### 5.1 Equations (event time t = trade number within a symbol-day)

```
r_t = c_r + Σ_{i=1..p} a_i r_{t-i} + Σ_{i=0..p} (b_i + g_i·ld_{t-i}) x_{t-i} + v1_t   (quote equation)
x_t = c_x + Σ_{i=1..p} c_i r_{t-i} + Σ_{i=1..p} (d_i + h_i·ld_{t-i}) x_{t-i} + v2_t   (trade equation)
```

* With g = h = 0 this is exactly Hasbrouck (1991). x_t enters the quote equation
  contemporaneously (a trade comes before the quote revision it causes), so v1 (public news)
  and v2 (trade innovation) are orthogonal. This is algebraically identical to a reduced-form
  VAR with a Cholesky ordering trade-first, i.e. the paper's "orthogonalized IRF". The test
  suite checks this equivalence to 1e-8.
* The g, h terms are the Dufour & Engle (2000) extension: the impact of a trade, and the
  persistence of trade signs, depend on how fast trades are arriving.

### 5.2 Estimation protocol

| Item | Value | Tag |
|---|---|---|
| Lags p | 5 | PAPER |
| Trend | none | PAPER |
| Intercepts | estimated; **left out of the forecast** so the training week's drift cannot leak into the signal | PAPER / DESIGN |
| Estimator | OLS equation by equation, HC1 robust standard errors | PAPER / DESIGN |
| Day boundaries | lags never cross the overnight gap; the first p trades of each day are lags only | DESIGN (Hasbrouck practice) |
| Window | rolling 5 trading days, re-estimated every morning before the open, per stock | DESIGN |
| Specification check | monthly: AIC/BIC over p = 1..10 on a common sample, t-tests on trend and intercept | PAPER |

### 5.3 Outputs of each fit
* **Permanent impact** α = Σ_h ∂r_{t+h}/∂v2_t (bps per unit trade innovation; h up to 100).
* **Immediate impact** (the part in the first revision) and **impact half-life** in trades.
* **Information share of trades** R²_w = α²σ²_{v2} / (α²σ²_{v2} + α_r²σ²_{v1}) (Hasbrouck 1991b).
* **Fast-market and slow-market impact:** α at ld = −1 and ld = +1.

### 5.4 Model acceptance (each stock, each morning). If any check fails, the stock is not traded that day.
1. Permanent impact > 0, and the t-stat on b₀ > 3.
2. The IRF has converged by lag 12: |r_12| < 1% of the permanent impact (PAPER xxxix,
   "well behaved").
3. Trade-sign persistence is stable: Σ d_i < 1.
4. Out-of-sample IC of the previous day's forecasts > 0.

---

## 6. Signal and trading rules (exact)

**Signal.** After trade t is signed and its quote revision is observed:

```
f_t = E[ r_{t+1} + … + r_{t+H} | information at t ]      (bps)
```

Computed by running the fitted VAR forward with all future shocks set to zero. Future
log-durations are set to the EWMA of recent ld (half-life 20 trades), and intercepts are
excluded. In production, **recompute f on every quote update**, not only on every trade.

**Hurdle.** `K_t = 1.25 × ( quoted spread (bps) at the quote you would trade at + round-trip fees (bps) )`

| Rule | Value | Tag |
|---|---|---|
| Long entry | f_t > K_t | DESIGN |
| Short entry | f_t < −K_t (cash intraday shorts allowed; overnight shorts only via futures) | DESIGN |
| Entry window | 09:30 – 15:10 IST | DESIGN |
| Same-day liquidity breaker | no entry if spread > 2.5 × median spread of the training window | DESIGN (PAPER Ph.2 xiii) |
| History | ≥ p trades of same-day history | PAPER (day boundaries) |
| Positions | at most one per stock, no pyramiding, no re-entry before exit | DESIGN |
| Order type | marketable IOC limit at the touch (buy at ask, sell at bid); cancel if not filled, never chase | DESIGN |
| Exit | first of: H = 10 trades, 300 s, 15:20 square-off; exit with a marketable IOC | DESIGN |
| Size | min(₹5 lakh × regime multiplier × stress scale, 2 × median trade value of the training window) | DESIGN |
| Daily stop | day P&L ≤ −0.5% of capital → flatten, no more trades that day | DESIGN |

The backtest runs with stress scale = 1 and reports the computed scale separately (demo §9).

Size is capped at 2× the median trade value **on purpose**. The VAR's impact estimates only
hold for trades of typical size, so a much larger order would move the price in ways the model
has never seen.

---

## 7. Liquidity regime overlay (exact)

1. **Daily features per stock** (higher = worse liquidity): value-weighted absolute
   effective spread (bps), VAR permanent impact (bps), Amihud = |daily return (bps)| /
   traded value (₹ crore), trade intensity (trades per minute), realized volatility
   √Σr² (bps).
2. **Market feature** = cross-sectional median of each feature.
3. **Robust z** against the trailing 60 days, **ending yesterday**:
   `z = (x − median) / max(1.4826·MAD, 0.10·|median|)`, clipped to ±5. The scale floor stops a
   3% wiggle in a calm month from scoring as a 5-sigma event.
4. **Score** = weighted mean of z: spread 0.30, permanent impact 0.25, realized vol 0.20,
   Amihud 0.15, intensity 0.10. Volatility is deliberately only one of five inputs (PAPER
   Ph.2 x–xi).
   *Optional macro inputs (PAPER Ph.2 xiii), India:* India VIX, AAA corporate – G-sec spread,
   overnight MIBOR/TREPS – repo, 10y – 91-day T-bill term spread. Pass them via
   `external=` with weights of ~0.10 each.
5. **Regime** with hysteresis: crisis if score ≥ 2.5; stressed if ≥ 1.0. To step down, the
   score must fall 0.5 below the threshold.
6. **Multiplier** for day d = regime decided at the close of d−1: normal 1.0, stressed 0.5,
   crisis 0.0, warm-up (first 5 days) 0.5.
7. **Same-day protection:** the daily regime reacts one day late, so the intraday spread
   breaker (§6) is the same-day circuit breaker.

---

## 8. Risk management (exact limits)

| Control | Limit | Why (paper) |
|---|---|---|
| Daily loss stop | −0.5% of capital → flat for the day | Ph.2 xxvi |
| Expected shortfall | ES₉₇.₅ of daily P&L (rolling 250d) ≤ 1% of capital | Ph.2 x: size and probability of loss |
| Drawdown sizing | scale = min(1, risk budget / (2 × historical MDD)) | Ph.2 vi |
| Liquidity-adjusted VaR (any overnight book) | VaR + ½ × (mean spread + 3σ spread) + impact | Ph.2 v, xi |
| Position liquidity | ≤ 10% ADV participation; days-to-liquidate reported per position | Ph.2 xxii |
| Fund liquidity | coverage = sellable within notice period / max redeemable ≥ 1.5 | Ph.2 xx–xxii |
| Regime | crisis → zero new risk | Ph.2 xxvi |
| Kill switches | order-rate cap (exchange order-to-trade limits), 3 consecutive rejects, no quote update for 5 s in an active stock, live slippage > backtest + 2 bps over 50 trades | DESIGN |

The daily loss stop, regime multiplier, spread breaker and model gates are enforced in the
backtest. The kill switches and the ES and fund-liquidity limits are live and portfolio-level
controls: `risk.py` computes them, but the single-strategy backtest does not simulate them.

---

## 9. Execution layer (all fund orders)

1. **Pre-trade cost estimate** = half-spread + explicit fees + Y·σ_daily·√(Q/ADV), with Y
   starting at 0.8 and recalibrated per stock from realized fills.
2. **Schedule:** Almgren-Chriss trajectory. Risk aversion is set from urgency (0 = TWAP).
   Participation cap 10% of ADV.
3. **Speed:** participation = base × exp(0.5·ld) clipped to [2%, 25%]. Trade more slowly
   when trades arrive fast, because informed traders are present and impact is higher
   (PAPER xliv–xlv).
Items 1–3 are implemented in `execution.py`; items 4–6 are operating rules for the execution desk.

4. **Child spacing:** at least one VAR impact half-life (in trades) between child orders, so
   the transient part of the previous child's impact has decayed.
5. **Avoid trading against the flow:** delay passive child orders when Layer A's |f_t| is
   large and against your side, since you are about to be adversely selected.
6. **Post-trade analysis:** effective and realized spread plus implementation shortfall
   against the arrival price, per broker, algo and stock.

---

## 10. India-specific implementation notes

* **The cost wall is the single most important number.** Explicit round-trip costs in the
  presets (illustrative 2024-25 schedule; **verify against current SEBI and exchange circulars
  and your contract notes**):

  | Preset | Round trip (bps, excl. spread) | Main items |
  |---|---|---|
  | `india_eq_intraday_prop` | ≈ 4.0 | STT 2.5 (sell), stamp 0.3 (buy), NSE txn ≈0.3/side, SEBI fee, GST, latency haircut |
  | `india_futures_prop` | ≈ 3.1 | STT on futures (sell; raised Oct-2024, may have changed since), lower exchange fee |
  | `india_eq_intraday_retail` | ≈ 12.6 | adds ~3 bps/side brokerage and a 1 bp/side latency haircut |
  | `us_eq_institutional` | ≈ 1.7 | for comparison (the paper's setting) |

  The forecast for the next 10 trades is typically 1–6 bps. **Only the top tail of the signal
  clears an Indian cost hurdle.** For a retail-cost account the taker version of Layer A does
  not trade at all.
* **Regulation:** SEBI requires algorithmic orders to go through exchange-approved or
  broker-tagged algos (algo IDs), and its February 2025 framework covers retail API algos.
  Check the current requirements with your broker or exchange membership before going live.
  Exchanges also charge for excessive order-to-trade ratios.
* **Shorting:** cash intraday shorts must be squared off the same day. Overnight shorts need
  futures or SLB.
* **Tick size:** NSE tick sizes depend on the price band and have been revised. Use the
  current circular. The tick relative to the spread affects how lumpy quote revisions are.
* **Expiry days and results days** behave differently. Exclude them, or estimate the model on
  them separately.
* **Latency:** in liquid stocks the impact half-life is 0–2 trades. Without co-location the
  predictable part is largely gone before your order arrives. Keep `latency_slippage_bps`
  honest.

---

## 11. Validation and go-live protocol

This is the paper's main recommendation in all three phases: build your own selection
process and do not rely on published results.

1. **Pipeline validation on the simulator (done).** The tests check that the estimator
   recovers the planted impact (±15%), that the structural and Cholesky IRFs are equivalent,
   that the backtest does not look ahead, and that the **placebo** market (efficient quotes)
   gives IC ≈ 0 and no trades.
2. **Historical NSE tick-by-tick data, ≥ 12 months, NIFTY 50**, walk-forward only. (A 1-minute-bar proxy of this step has been run: see 12b. It failed.) Report IC
   by stock, time of day and regime, plus decile calibration.
3. **Acceptance:** mean daily IC > 0.03 with t > 3 over ≥ 120 days; net ≥ 1 bp per trade
   after costs *and* latency haircut; ≥ 500 trades; P&L not concentrated in < 3 stocks or < 5
   days; same sign in both halves of the sample.
4. **Multiple testing:** log every variant tried. Choose H and the cost multiple on the first
   half only. Report the deflated Sharpe ratio (Bailey & López de Prado, 2014).
5. **Paper trading for 4 weeks** on the live feed: compare IOC fill rates and slippage with
   the backtest assumptions.
6. **Go live at 10% size.** Scale up over 8 weeks only while live slippage ≤ backtest + 0.5 bps.
7. **Monthly review:** re-run the specification check and monitor IC decay. Retire the
   strategy if the 20-day rolling IC is < 0 for two months in a row.

---

## 12. What the synthetic demo shows (`reports/demo_results.md`)

The simulator plants a known impact structure: slow quote adjustment, persistent trade
signs, duration-dependent impact, inventory shading, tick rounding and 3 stress days.

* **Estimation works:** true permanent impact 1.5 / 3.0 / 5.0 bps → estimated 1.62 / 3.11 /
  5.05 bps. Fast-market impact is about 2× slow-market impact, as Dufour & Engle predict.
  Lee-Ready accuracy is 97.4%.
* **The forecast is calibrated** out of sample: decile forecasts of −6.3 … +6.2 bps against
  realized −6.6 … +6.1 bps, IC 0.21.
* **The regime overlay** flags the stress days at the close (score 4.1–5.0) and cuts exposure
  to zero the next day.
* **Costs decide everything:** 1,601 trades at spread-only cost, 64 at US institutional, 7
  for Indian futures (prop), 5 for Indian cash (prop), **0 at retail cost**, all from the same
  signal.
* **Placebo** (efficient quotes): IC 0.003, zero trades. The strategy does not invent alpha.

**None of this is evidence of live profitability.** The simulator builds in predictability on
purpose. Real NSE order flow will show a much smaller IC.

### 12b. First real-data test: NIFTY 50, Dec 2025 to Nov 2026 (`reports/nse_proxy_results.md`)

Tick-by-tick data was not available, so this ran on **1-minute candles** (Upstox public API)
with order flow estimated by bulk volume classification and spreads set at 1 tick
(optimistic) or estimated (Abdi-Ranaldo, conservative). It covers 50 stocks, 246 days and
4.56 million one-minute events, walk-forward with a 20-day estimation window.

| Question | Answer on real NSE data |
|---|---|
| Is there out-of-sample forecasting power? | Yes, small: IC 0.039 / 0.023 / 0.019 at 1 / 5 / 15 min; positive in 48 of 50 stocks and in both halves of the year |
| Does it come from order flow (the paper's mechanism)? | **No.** Shuffling the order-flow series within each day leaves the IC unchanged (0.0225 vs 0.0234). The edge comes from short-term return patterns, most likely partly bid-ask bounce |
| Do flow-driven moves continue (PAPER xli-xlii)? | At 1-minute resolution they slightly **reverse** (median −0.11 bps in the 12 min after a 1-s.d. shock; 40 of 50 stocks) |
| Paper-faithful specification (duration terms)? | Worse than nothing out-of-sample: IC −0.012 |
| Tradeable after Indian costs? | **No.** Every scenario loses: −0.5 bps/trade even with zero fees, −4.4 to −6.2 bps/trade with prop costs. Forecasts (~0.5 bps typical, ~1.5 bps in the top decile and about 3× too large) are an order of magnitude below the ~4–5 bp cost hurdle |
| Go-live criteria (section 11) | **3 of 6 fail** (IC < 0.03, no gain over placebo, negative net bps). **Do not trade.** |

What this does **not** settle: the paper's effect lives within seconds, between individual
trades, and 1-minute candles cannot see it. Only tick-by-tick data (section 3) can test
Layer A as specified. Given the cost wall, even a positive tick result is likely to be
tradeable only for a co-located desk or a maker (passive) variant.

---

## 13. Limitations and honest assessment

* The paper's empirical work is a replication on **two US stocks with old TAQ data**.
  Hasbrouck's VAR was built to *measure* how informative trades are; using it as a
  *forecaster* is a design step taken here, not a claim made in the paper.
* In liquid markets, mid-quote returns are close to unpredictable from past order flow:
  impact decays just enough to offset the autocorrelation in trade signs (Bouchaud et al.,
  2004). Expect a real IC well below the simulator's 0.2.
* The event-time backtest assumes you act on the quote that prevails before the next trade.
  In reality some quote updates arrive before you can act. The latency haircut approximates
  this; a definitive test needs an order-level replay.
* Only taker execution is backtested. A **maker version** (quote on the forecast side,
  capture the spread) is the natural way to beat the Indian cost wall. It needs queue
  position modeling from order-level data, and it is exposed to adverse selection, so it is
  not claimed here.
* **Capacity** of Layer A is small: positions are a few lakh rupees per trade per stock. This
  is a prop or HFT book. For a fund the size of the paper's client, Layers B and C carry the
  economic value.
* Indian statutory charges change with budgets and circulars. Re-verify the cost presets
  before every research cycle.

---

## 14. Repository map

```
microstructure-alpha/
├── STRATEGY.md              this document
├── run_demo.py              end-to-end demo -> reports/demo_results.md
├── microalpha/
│   ├── config.py            every parameter, tagged PAPER / DESIGN; cost presets
│   ├── data.py              TAQ / tick-by-tick -> event-time panel
│   ├── classify.py          tick test, quote test, Lee-Ready, exact aggressor
│   ├── spreads.py           quoted / effective / realized spread, price impact
│   ├── var_model.py         Hasbrouck VAR + Dufour-Engle, IRF, R²_w, forecasts, spec check
│   ├── regime.py            liquidity-stress score and regimes
│   ├── risk.py              ES, MDD, 2×MDD sizing, L-VaR, fund liquidity coverage
│   ├── execution.py         square-root impact, Almgren-Chriss, duration-aware participation
│   ├── backtest.py          walk-forward event-time backtest
│   └── simulate.py          synthetic market with known impact (validation only)
└── tests/                   35 tests (pytest)
```

To use real data, load trades (`symbol, ts, price, size[, side]`) and quotes
(`symbol, ts, bid, ask`) into DataFrames in exchange local time, then call
`build_events` → `daily_liquidity_features` / `regime_path` → `walk_forward`.

---

## References

* Malhotra, Y. (2018). *Alpha Trading Strategies Analysis, Maximizing Alpha for Hedge Funds, and High Frequency Econometrics…* SSRN 3306817.
* Hasbrouck, J. (1991a). Measuring the information content of stock trades. *Journal of Finance* 46(1).
* Hasbrouck, J. (1991b). The summary informativeness of stock trades. *Review of Financial Studies* 4(3).
* Hasbrouck, J. (2007). *Empirical Market Microstructure*. Oxford University Press.
* Dufour, A. & Engle, R. F. (2000). Time and the price impact of a trade. *Journal of Finance* 55(6).
* Lee, C. & Ready, M. (1991). Inferring trade direction from intraday data. *Journal of Finance* 46(2).
* Holden, C. & Jacobsen, S. (2014). Liquidity measurement problems in fast, competitive markets. *Journal of Finance* 69(4).
* Bangia, A., Diebold, F., Schuermann, T. & Stroughair, J. (1999). Modeling liquidity risk. *Risk*.
* Almgren, R. & Chriss, N. (2000). Optimal execution of portfolio transactions. *Journal of Risk* 3(2).
* Amihud, Y. (2002). Illiquidity and stock returns. *Journal of Financial Markets* 5(1).
* Bouchaud, J.-P., Gefen, Y., Potters, M. & Wyart, M. (2004). Fluctuations and response in financial markets. *Quantitative Finance* 4(2).
* Bailey, D. & López de Prado, M. (2014). The deflated Sharpe ratio. *Journal of Portfolio Management* 40(5).
