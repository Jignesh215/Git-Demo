# EMA 9 + VWAP gold scalping (Facebook reel): the rules as shown, and how the engine reads them

*Transcribed 18 December 2026 from seven screenshots of a 21-second Facebook reel, "9 EMA + VWAP Scalping", by
TraderSuraj. The slides are in Marathi; the translations below are mine. Written before any data was tested.*

## What the reel shows
**Opening frame:** a closed trade from a MetaTrader account, "GOLD sell 0.2, 4468.21 → 4416.83, 1 027.60,
2026.09.07 11:14:31", under the title "EMA 9 + VWAP Scalping Strategy".

**1. What the strategy needs**

| Setting | Value |
|---|---|
| Market | XAUUSD (gold) |
| EMA | 9 |
| VWAP | Session VWAP |
| Main timeframe | 5 minutes |
| Entry timeframe | 1 minute |
| Risk:reward | 1:2 |

**2. EMA 9:** "EMA 9 gives weight to the price of the last 9 candles". It is used for the short-term trend, momentum and
pullback entries.
- "Price above EMA 9 = bullish momentum may be present"; below = bearish.

**3. VWAP:** the session's volume-weighted average price.
- "Price above VWAP = buyers' pressure may be present"; below = sellers'.

**4. Buy setup** ("suppose gold is in a bullish trend"):
1. On the 5-minute chart, price should be above VWAP.
2. EMA 9 should also be above VWAP.
3. On the 1-minute chart, wait for price to pull back near EMA 9.
4. A bullish rejection candle or a bullish engulfing candle should form near EMA 9.
5. Consider a buy entry when the high of this confirmation candle is broken.
- **Stop loss:** below the recent swing low.
- **Target:** 1:2 risk-reward.

**5. Sell setup:** the mirror image.
- On the 5-minute chart, price and EMA 9 are below VWAP.
- On the 1-minute chart, wait for a pullback to EMA 9, then a bearish rejection or bearish engulfing candle.
- Enter when the confirmation candle's low breaks.
- **Stop loss:** above the recent swing high. **Target:** 1:2.

**6. Example:** buy at 4200, stop 4195, target 4210 ("a hypothetical example; decide lot size and risk accordingly").

**7. When not to trade:**
1. EMA 9 and VWAP are crossing repeatedly.
2. The market is sideways.
3. High-impact news is running.
4. Price has moved far away from EMA 9.
5. No confirmation candle has formed.

**8. Formula:** "Price above VWAP + EMA 9 above VWAP + pullback + bullish confirmation = BUY". The mirror gives SELL.

**Illustrations:** the chart images are not the author's.
- One is a TradingView chart titled "XAUUSD Simple $20 Profit / $100 Loss Strategy" (1-hour, EMA 10). That chart's own
  title describes a 1:5 reward-to-risk, the opposite of the reel's 1:2.
- Another image carries a capital.com watermark.

## What the reel leaves open, and the reading used here (the "primary" version)

| Not stated | Primary reading | Why |
|---|---|---|
| Which EMA 9 in steps 2 and 3 | Step 2: EMA 9 of the 5-minute closes. Step 3: EMA 9 of the 1-minute closes | Each step names its chart |
| "Price above VWAP" on the 5-minute chart | The last **completed** 5-minute bar closed above that bar's session VWAP, and its EMA 9 is above VWAP | A completed bar is what can be known; no look-ahead |
| VWAP formula and session | TradingView's: typical price (high+low+close)/3 × volume, summed from the session start, on 5-minute bars. XAUUSD session starts 17:00 New York; MCX at 09:00 IST | "Session VWAP" in TradingView |
| Volume for XAUUSD | The data source's tick volume (spot gold has no central volume) | As in the reel's own chart ("Vol · Ticks") |
| "Near EMA 9" (pullback) | The low of the confirmation candle or the candle before it is at or below the 1-minute EMA 9 + 0.1 × ATR(14, 1-minute), and the confirmation candle closes at or above EMA 9 (mirror for shorts) | Touches EMA 9 and holds it |
| Bullish rejection candle | Lower wick at least half of the candle's range | Usual "pin bar / hammer" reading |
| Bullish engulfing | A bullish candle whose body covers the previous bearish candle's body (open ≤ previous close, close ≥ previous open, larger body) | Standard definition |
| Entry | A buy-stop one tick above the confirmation candle's high, valid for the next 3 one-minute candles. It is cancelled if price first trades through the stop level, at the session end, or when a newer confirmation candle replaces it | "Consider entry when the high breaks" |
| "Recent swing low" | Lowest low of the last 5 one-minute candles (confirmation candle included), minus one tick | Short, scalping-sized stop |
| Target | Entry + 2 × (entry − stop) | 1:2 |
| Same-candle stop and target | Stop is assumed first | Conservative |
| End of day | Any open position is closed at the last candle of the session | Scalping, no overnight risk |
| "EMA 9 and VWAP crossing repeatedly" | Skip if the 5-minute EMA 9 crossed VWAP 2 or more times in the last 12 completed 5-minute bars (one hour) of the session | Operational version of rule 7.1 |
| "Sideways market" | Covered by the crossing rule only | No separate definition in the reel |
| "High-impact news" | Not in the primary (no event calendar); one variant blocks entries in the usual US data windows | Approximation, labelled |
| "Far from EMA 9" and "no confirmation" | Built into the pullback and pattern rules | |
| Positions | One at a time per instrument | Scalping |
| Ticks | XAUUSD 0.01; MCX GOLDM ₹1 | Contract specifications |
