# Test plan: EMA 9 + VWAP gold scalping, pre-registered

*Written 18 December 2026, before any version was simulated. Nothing here changes after results are seen. The rules
are in [RULES.md](RULES.md).*

## Data
1. **XAUUSD (the reel's market):** Dukascopy's public historical feed, one-minute BID and ASK candles with tick
   volume.
   - Period: 1 December 2022 to 17 December 2026 (four years). Times are UTC; minutes with no ticks are dropped.
   - Indicators use BID candles, as most charts do.
   - Buys fill on the ASK and sells on the BID, so the real spread is paid on every trade.
2. **MCX Gold Mini futures (the Indian market, tradeable through Upstox):** Upstox one-minute candles with exchange
   volume.
   - The contract is GOLDM January 2027 (MCX_FO|578779), from 2 November 2026 to 17 December 2026.
   - This short window is all there is: Upstox does not serve expired MCX contracts, and the January contract was
     thinly traded before November (median 1,249 lots a day in October against 10,259 in November).
   - It is a second-market check, not the main test.

## Costs
- **XAUUSD:**
  - The spread in the data.
  - Commission of $7 per 100-ounce lot per round trip ($0.07 per ounce).
  - Stress case: $0.10 extra slippage on every stop-order fill (entry and stop-loss).
- **MCX GOLDM, per lot (100 g; price per 10 g, so ₹1 of price = ₹10 per lot):**
  - Brokerage ₹20 per order.
  - Commodity transaction tax 0.01 % of the sell value.
  - Exchange charges 0.0021 % and SEBI fees ₹10 per crore, on both sides.
  - Stamp duty 0.002 % of the buy value.
  - GST 18 % on brokerage, exchange and SEBI fees.
  - Fills: stop orders fill 2 ticks worse, since the candles are traded prices with no bid/ask. Target limit orders
    fill only if price trades one tick through.

## Versions (each changes one thing from the primary)

| Code | Change |
|---|---|
| A | **Primary**, as in RULES.md |
| B | No "repeated crossing" filter |
| C | Bullish/bearish engulfing only |
| D | Rejection candle only |
| E | Swing over 3 candles |
| F | Swing over 10 candles |
| G | Entry order valid 1 candle |
| H | Entry order valid 5 candles |
| I | Skip trades whose stop is narrower than 1 × ATR(14, 1-minute) |
| J | Target 1:1.5 |
| K | Target 1:3 |
| L | No entries 08:15–09:00 and 09:45–10:15 New York time (US data releases): a rough stand-in for "no news" |
| M | 5-minute conditions on the live price (1-minute close against the current VWAP), not the completed 5-minute bar |
| N | No 5-minute VWAP/EMA conditions at all: tests whether the trend filter adds anything |
| O | "Near EMA 9" tolerance 0.25 × ATR |

## Measures
- **Per-trade results in R** (R = risk from entry fill to stop): trades, trades per day, win rate, the win rate needed
  to break even after costs, average R, profit factor, total R, maximum drawdown in R, longest losing streak.
- **95 % confidence interval for the average R:** a bootstrap that resamples whole trading days, 10,000 times.
- **Money:**
  - XAUUSD: a $10,000 account risking 1 % per trade, compounding, giving final value, yearly return and maximum
    drawdown.
  - MCX: rupee P&L for one lot per trade.
- **Breakdowns:** by year, by long and short, by session hour, and by stop width.
- **Random-entry check:** 1,000 replications. Each trade is replaced by one at a random minute of the same session,
  in a random direction, with the same stop distance and target multiple and the same fills and costs. The strategy's
  average R is compared with the spread of these averages.

## Verdict rule (XAUUSD, primary)
The strategy works only if all three hold:
1. Average R after costs over the four years is above zero, with the bootstrap 95 % interval's lower end above zero.
2. The average R is above zero in both two-year halves (December 2022 – November 2024 and December 2024 – December
   2026).
3. The average R beats the 95th percentile of the random-entry check.

The variants show how sensitive the result is. They are not used to pick a "best" version.

## Claims checked
1. **The opening trade:** gold sold at 4468.21 and bought back at 4416.83 on 7 September 2026 for +$1,027.60.
   - Did XAUUSD trade at both prices that day?
   - Do the rules give a sell there?
   - Is a 51-dollar move consistent with a 1:2 scalp from a one-minute swing stop?
2. **The example trade (stop $5 below a $4,200 entry):** are stops of this size typical under the rules?
3. **"1:2 risk-reward":** what win rate is needed after costs, and what win rate the rules achieve.

## Addendum, 18 December 2026, before any XAUUSD result: a forced data change
- **The problem:** Dukascopy's feed rate-limits this session. It answered "429 Too Many Requests" after the first few
  dozen files, then held requests open for about a minute each. At that pace the four years (2,534 files) cannot be
  downloaded.
- **The fix:** the downloader now fetches the newest days first, politely and one at a time, for up to about two hours.
  - The test uses the longest unbroken run of downloaded days that ends on 17 December 2026.
  - The "both halves" rule of the verdict applies to the two halves of that run.
- **Nothing else changes.** The run's length will be stated in the report.
