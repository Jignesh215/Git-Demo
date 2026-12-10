# EMA 9/21/50/200 "complete system": pre-registered 2-year test

*Written 10 December 2026, before any backtest of these rules was run. Data was fetched and checked first (section 3).
Nothing below is changed after results are seen; any deviation is logged in the report.*

## 1. The image, transcribed
Source: a Facebook post by "Green Workshops" ("Ishan's Notes"), labelled "AI content" in the app. Title: "The only EMA
system you'll ever need. Same EMAs. Different jobs. A complete system." Chart: Micron (MU), daily, with EMA 9, 21,
50 and 200.

| Panel | Stated job | Stated use |
|---|---|---|
| 9 + 21 EMA | Entries and short-term moves. Fastest signals, good for pullbacks, works in trending markets. | When the trend is strong and volatility is normal. |
| 21 + 50 EMA | Swings and handling volatility. Filters noise, keeps you in trades longer. | When markets are choppy or volatile. |
| 50 + 200 EMA | Bigger trends and stability. Identifies the major trend, avoids false breakouts. | To capture big trends with less noise. |
| 9 + 21 + 50 + 200 | "Complete system": 9/21 for entries, 50 for volatility, 200 for the trend filter. "Works in all market conditions." | "One system. Different roles. Trade with context." |

Chart annotations: low volatility base ("EMAs tight, not many trades"); trending move "captured with 9/21"; pullback
"buy near 21 EMA"; high volatility "use 50 EMA"; trend weakness "exit below 50 EMA"; 200 EMA "major trend filter".

## 2. A-priori assessment (before results)
- **What it is:** classic long-side trend following with moving-average crossovers. Nothing in it is new.
- **"Works in all market conditions" cannot be true** for a trend follower. Crossovers lose through whipsaws in
  sideways markets, which is exactly the "base" phase the chart shows without trades.
- **The chart is one hand-picked stock** with a large trend, drawn after the fact. Losing trades are not shown. No
  stop, size, cost or exit rule is given for the single-pair panels.
- **Evidence already in this repository** (`research/ema_pullback/REPORT.md`, daily data since 1996):
  - being long only while EMAs were stacked cut Nifty's drawdown (−24 % against −60 % for buy-and-hold), at a
    similar return;
  - buying pullbacks to an EMA did no better than random entries in the same uptrend.
- **Hypotheses for this test:**
  - H1: the systems earn roughly the stocks' drift while invested, with lower drawdowns than buy-and-hold.
  - H2: the fast pair (9/21) loses much of its gross return to costs and whipsaws.
  - H3: the entry timing does not beat random timing with the same exposure.
- **Two years is a short sample.** It holds few independent trend episodes, so a pass here would justify only a
  forward paper test, not live money.

## 3. Data, window and universe
- **Source:** Upstox daily candles (official OHLC), the stored research panel to 4 December 2026 spliced with a
  live read-only fetch to 9 December 2026. Checked: 220 instruments, 161,554 overlapping rows, 0 mismatches, no
  duplicate dates (`results/data_check.csv`).
- **Test window (the user's "last 2 years"):** the 496 sessions from 10 December 2024 to 9 December 2026. Earlier
  history is used only to warm up the indicators.
- **Stocks:** the 218 current F&O stocks of `research/oversold40/universe.json`, with the same data hygiene
  (`core.clean`, splits at recorded corporate-action breaks).
  - **Eligible: 210 stocks** with at least 200 sessions of history before the window, so every EMA is valid on day 1.
  - **Excluded: 8 recent listings:** VMM, WAAREEENER, SWIGGY, PREMIERENE, SAGILITY, HYUNDAI, ENRIN, ATHERENERG.
  - **Breaks inside the window:** SIEMENS (7 April 2025), TMPV (14 October 2025), VEDL (30 April 2026). Any position
    is closed at the last close before the break, and that stock's money stays in cash for the rest of the window,
    in every system and in buy-and-hold.
  - **Survivorship:** the list is today's F&O list, so stocks that rose into it are over-represented. This flatters
    buy-and-hold and every long system about equally.
- **Indices:** Nifty 50 and Nifty Bank, each tested alone, as a proxy for index futures.

## 4. Rules as tested
**Indicators.** EMA of the close with α = 2/(n+1), seeded with the simple average of the first n closes of each data
segment (the TradingView convention), for n = 9, 21, 50, 200.

**Timing.** Every condition is read at the close of day t. Orders fill at the open of the next session. Long only.

| ID | System | Long when (read at the close) |
|---|---|---|
| S1 | 9/21 | EMA9 > EMA21 |
| S2 | 21/50 | EMA21 > EMA50 |
| S3 | 50/200 | EMA50 > EMA200 |
| S4 | Complete system (primary) | See below |
| S5 | "Right pair for the condition" | EMA9 > EMA21 when volatility is normal; EMA21 > EMA50 when it is high |

**S1–S3** are state systems: the position follows the condition, so a crossover up opens it and a crossover down
closes it. If the condition already holds at the close before the window, the position opens at the first open.

**S4, the complete system:**
- **Entry when flat**, if at the close: close > EMA200 and close > EMA50, and either:
  - (a) EMA9 crosses above EMA21 that day (EMA9 > EMA21 today, EMA9 ≤ EMA21 the day before); or
  - (b) a pullback to the 21: EMA9 > EMA21 > EMA50, low ≤ EMA21 and close > EMA21.
- **Exit** after any close below EMA50.
- It starts the window flat.

**S5:** volatility is the 20-session standard deviation of daily log returns. It is "high" when above its own median
over the last 250 sessions (at least 120 needed; otherwise "normal").

## 5. Money, execution and costs
- **Stocks, equal slices:** the capital is split equally across the 210 stocks. Each slice is fully in its stock while
  the system is long and in cash otherwise. Fractional units; slices are never rebalanced.
- **Buy-and-hold benchmark:** the same slices, always invested from the first open to the last close.
- **Indices:** one slice, fully in the index while long.
- **Costs, round trip:** stocks 0.30 % (delivery) base and 0.10 % (futures) sensitivity; indices 0.05 % base and
  0.10 % stress. Half is charged on each side.
- **End of window:** open positions are closed at the last close, with costs, and counted as trades.
- **Idle cash earns 0 %** in the headline; 6 % a year is a sensitivity.

## 6. Measures
- **Portfolio:** total return, annual return, annualised volatility, Sharpe (daily, no risk-free deduction), maximum
  drawdown, average share of capital invested.
- **Trades:** number, win rate, mean and median net return, average win and loss, profit factor, holding days.
- **Halves:** first and second year of the window separately.

## 7. Tests and pass criteria
**Random-timing null (P2).**
- Each system's position history is shifted in time by the same number of sessions k for every stock (circular,
  within each stock's window). This keeps exposure, trade count, holding periods and the cross-stock overlap of
  positions, and breaks their alignment with prices.
- All shifts from k = 20 to k = T − 20 are enumerated, with T = 496 sessions; nearer shifts are almost unshifted
  trend signals.
- **p** is the share of shifts whose total return is at least the system's.

**Pass criteria for S4 (primary), stocks, 0.30 % cost.** All three must hold:
- **P1:** mean net return per trade > 0, with a 95 % confidence interval that excludes 0. The interval is a
  bootstrap that resamples entry months (10,000 resamples).
- **P2:** beats the random-timing null at p < 0.05.
- **P3:** higher Sharpe than buy-and-hold of the same stocks, and a smaller maximum drawdown.

**Other systems.** S1, S2, S3 and S5 are reported with the same measures. With five systems tested, any of them
other than S4 counts as beating the null only at p < 0.01.

**Indices.** Each index gets about 1–15 trades in two years, so these results are descriptive only.

## 8. Diagnostics (reported whatever they show; not used to choose a rule)
- **S1–S3 counting fresh crossovers only:** no position at the window start.
- **S4 ablations:**
  - without the 200 filter;
  - crossover entries only (no pullback entries);
  - exit when EMA9 crosses below EMA21 instead of below EMA50.
- **Sensitivities:** 0.10 % cost; 6 % on idle cash.
- **No parameter search.** Tuning EMA lengths on two years of data would mostly fit noise.

## 9. Checks before results
- **E1:** the EMA code against an independent loop implementation.
- **E2:** no look-ahead: positions computed on data cut at a decision day equal the full-data positions, on random
  days.
- **E3:** accounting: each slice's final value equals its compounded net trade returns, and the portfolio is the sum
  of its slices.
- **E4:** the null with shift 0 reproduces the system.
- **E5:** a printed trade list for one stock, checked by hand against its EMA values.
