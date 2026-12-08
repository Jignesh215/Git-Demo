# Upstox data capabilities — verified facts (probed 2026-12-08)

Everything below was observed directly from the Upstox API with a Plus-plan
**extended (Analytics, read-only)** token. Nothing here is inferred from docs alone.

| Dataset | Endpoint | Earliest available | Granularity | Notes |
|---|---|---|---|---|
| Nifty 50 spot | `v3/historical-candle` | **1995-01** daily; **2022-01-03** intraday | 1-min … monthly | No 1-min data before Jan 2022 (empty responses for 2020/2021). |
| India VIX | `v3/historical-candle` | **2009-03** daily; 2022-01 intraday | 1-min … daily | |
| Expired index options (Nifty, Bank Nifty, Sensex) | `v2/expired-instruments/*` | **Oct 2024** (first Nifty expiry 2024-10-03) | 1/3/5/15/30-min, day | 114 Nifty, 113 Sensex, 32 Bank Nifty expiries (Bank Nifty weekly discontinued Nov-2024). |
| Expired index futures | `v2/expired-instruments/future/contract` | Oct 2024 | 1-min … day | Usable as the forward for IV back-out. |
| Live option chain incl. Greeks | `v2/option/chain` | current only | snapshot | **No historical Greeks/IV** from the broker. |

## Quality observations
- Expired option 1-min candles: full 375 bars/session, include **OI** and lot size.
- Candles are **trade prices only — no historical bid/ask**. Spread/slippage must be modelled, not measured.
- Far-OTM strikes are stale: a ~7 % OTM Nifty monthly put had **19 % zero-volume minutes** (last price carried forward).
- Lot size changed over the sample (e.g. 75 in Jun-2025) — must be taken from the contract record per expiry, never hard-coded.

## Consequences for research design
1. **Options backtests are limited to ~26 months / ~114 weekly Nifty expiries.** That is too few independent
   samples to train any non-trivial classifier on per-trade outcomes without severe overfitting risk.
2. **Historical IV/Greeks must be reconstructed** (Black-76 on option close vs synchronous futures close).
   Reconstructed IV on stale/illiquid strikes is unreliable; restrict to liquid strikes and flag stale bars.
3. **Regime/conditions features can use much longer history** (spot 1-min since 2022, daily since 1995, VIX since 2009),
   so a "poor-conditions" filter can be studied on far more data than the option P&L itself.
4. Execution costs (STT, exchange fees, GST, stamp duty, slippage) must be applied explicitly; with no quotes,
   slippage will be a stress-tested assumption, not an estimate.

## Usage
```bash
export UPSTOX_ACCESS_TOKEN=...   # never commit; keep in a local .env (gitignored)
python -c "from research.upstox_client import Upstox; ..."
```
The client only calls GET market-data endpoints; it contains no order-placement code.
