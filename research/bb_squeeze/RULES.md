# Exact rules used by the engine

*Written 17 December 2026, after PLAN.md and before any version was simulated. These are the details PLAN.md leaves
open. Where a choice had to be made, the reason is given.*

## Indicators
- **Every window runs over the stock's own sessions.**
  - A day the stock did not trade is skipped, not filled.
  - The panel has 5,063 such missing sessions across 1.37 million stock-days.
- **Middle band and band width:** the middle band is the *n*-session simple average of closes. The band width is
  2 × the *n*-session standard deviation (population form) ÷ the middle band.
- **Squeeze:** fewer than or equal to ⌊*q*·(*L*−1)⌋ of the last *L* band widths (today's included) are strictly
  smaller than today's.
  - This is the same test as "band width at or below the *q* quantile of the window" with linear interpolation, the
    usual quantile. The two can differ only on exact ties, and check K2 tests both.
  - Example: *q* = 0.05 and *L* = 125 means today's band width is among the 7 lowest of the last 125.
- **Squeeze within the last *W* days:** a squeeze on today or one of the *W*−1 sessions before.
- **RSI:** Wilder smoothing, the formula of the production Oversold-40F code (`core.wilder_rsi`).
- **ATR:** Wilder, 14 sessions. The first true range is high − low.
- **Volume filter:** the signal day's volume is at least 1.5 × the average volume of the 20 sessions before it.
- **Liquidity:** the median of close × volume over the last 126 sessions (today's included) is at least ₹20 crore.
- **Market filter:** the Nifty 50 close against its 200-session average on the signal day.

## Signal
- **Long signal:** "close above the middle band and RSI above θ" is true today and was not true at the stock's
  previous session.
- **Short signal:** the same with "below" and 100 − θ.

## Entries
- **Timing:** at the next session's open.
  - If the stock does not trade that session, the signal is dropped.
  - Signals from the last session before a run starts are taken at the run's first open. The in-sample run starts in
    2005 and the out-of-sample run in 2019.
- **Ranking:** when signals outnumber free slots, they are taken in order of the signal day's band width (the
  version's *n*), lowest first. Ties go to the earlier series in the panel.
- **Already held:** a stock held at the signal day's close cannot be entered, even if it is being sold at the next
  open.
- **Size:** fractional shares, so expensive stocks are not left out.
  - Each entry gets the smaller of:
    - equity ÷ *P*;
    - equity minus the gross value of open positions (at the previous close) and of that morning's earlier entries.
  - Equity is the previous close's. Gross exposure therefore never exceeds 1× equity at entry, and shorts give no cash.

## Exits
- **Stop:** set at entry. The ATR is the signal day's.
  - It is checked from the entry day on: a long exits at the open if that day opens at or below the stop, otherwise
    at the stop if the low reaches it. Shorts mirror this with the high.
- **Band exit:** the close is below the middle band (above, for shorts).
- **Time exit:** the position has been held *H* of the stock's sessions, the entry day counting as the first.
- **When band and time exits fill:** both are decided at the close and filled at the next open the stock trades.
- **Same-day order:** a stop is checked intraday, before the close decides anything else.
- **Series end:** a series that ends before 11 December 2026 (13 corporate-action breaks) is closed at its last close.
- **Run end:** all positions are closed at the last close of the run (31 December 2018 in-sample, 11 December 2026
  out-of-sample), with costs.

## Accounting
- **Costs:** 0.15 % of the value of each fill.
- **Equity:**
  - It is marked at each close. A position whose stock did not trade that day keeps its last close.
  - Short P&L is quantity × (entry − price), like a stock future.
  - Idle cash earns nothing.

## Metrics
- **Net profit:** final equity minus ₹10 lakh, after costs.
- **CAGR:** over calendar years, measured from the close of the session before the run.
- **Maximum drawdown:** on daily closing equity, as a % and as the largest fall in rupees.
- **Sharpe ratio:** on daily returns, shown in two forms:
  - over 6 % cash, as in the earlier reports;
  - with a zero risk-free rate, as most platforms show it.
- **Trade statistics:**
  - A trade wins if its net P&L after costs is positive.
  - Profit factor is the sum of winning net P&L ÷ the sum of losing net P&L.
- **Nifty buy-and-hold:** the price index (dividends excluded, no costs), from the close of the session before the
  period.

## Monte Carlo checks
- **PBO:** the performance measure inside CSCV is the mean daily log return, the quantity the CAGR selection ranks on.
  The Sharpe ratio is shown as a second measure.
  - The selection's drawdown, trade-count and profit-factor screens are not applied inside the splits.
  - The daily returns are the in-sample run followed by the out-of-sample run. The few sessions at the start that do
    not fill 16 equal blocks are dropped.
- **Bootstrap:**
  - Politis–Romano stationary bootstrap, mean block 20 sessions, 10,000 paths, seed 20261217.
  - Each path is as long as the out-of-sample period and starts from ₹10 lakh.
- **Random-entry nulls:** 500 runs each, seeds 1–500. Each run makes the best version's number of entries per day and
  side, on random stocks.
  - **The pre-registered null:** a random stock that is liquid, trades on the signal day and the entry day, and is not
    held.
  - **A stricter null, added here before any result:** the stock must also be on the entry side of its middle band at
    the signal close, with the version's *n*.
  - **Why the stricter null:** under the first null, about half the random longs would sit below their middle band and
    be sold by the band exit the next morning. That makes the first null an easy bar. The second asks whether the
    squeeze and the RSI cross pick better stocks than any stock already above its band.
- **Cost stress:** the best version and the baseline are also run at 0.50 % per round trip. This is a sensitivity
  only, not part of the selection.
