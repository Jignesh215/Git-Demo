# "Nifty Alpha Edge" trade with India VIX direction: last 6 months on real data

*26 weekly trades, signals 10 June to 2 December 2026, exits to 8 December 2026. Starting capital ₹10,00,000.
Produced on 11 December 2026 by `study_real.py 6m`; the full trade log is in `results/trades_6m_vix_real.csv`.*

## 1. Result
**₹10,00,000 became ₹15,99,456: +₹5,99,456 (+59.9 %) in 26 weeks, after all charges.**
Over the same dates Nifty 50 rose 11.7 % (23,214.95 to 25,935.35).

| Metric | Value |
|---|---|
| Start capital | ₹10,00,000 |
| Final capital | **₹15,99,456** |
| Net profit | +₹5,99,456 (+59.9 %) |
| Trades | 26 (7 bearish, 19 bullish) |
| Winning / losing weeks | 22 / 4 (84.6 % won) |
| Average win / average loss | +₹35,957 / −₹47,900 |
| Profit factor | 4.13 |
| Average profit per trade | +₹23,056 (44.3 index points per unit) |
| Best week | +₹54,420 (signal Wed 26 Aug) |
| Worst week | −₹61,031 (signal Wed 24 Jun) |
| Longest losing streak | 2 weeks (17 and 24 June) |
| Maximum drawdown | ₹1,37,823, 13.0 % from the peak of 22 June to 1 July 2026; recovered by 28 July |
| Sharpe / Sortino (weekly, 26 weeks) | 5.20 / 8.71 |
| Exits | 10 at the futures target, 16 at Tuesday 15:10, none at expiry settlement |
| Average holding | 4.5 days |
| Average credit collected | 79.7 points per unit |
| Profit before charges | ₹6,06,996 |
| Charges paid | ₹7,540 (₹248–343 a week) |
| Bearish weeks (VIX below 12.5) | 7 trades, 5 won, +₹1,34,531 |
| Bullish weeks (VIX 12.5 or above) | 19 trades, 17 won, +₹4,64,924 |

**By month (exit date):**

| Month | Trades | Net |
|---|---|---|
| June | 3 | −₹77,572 |
| July | 4 | +₹1,43,896 |
| August | 4 | −₹22,438 |
| September | 5 | +₹2,06,646 |
| October | 5 | +₹1,61,035 |
| November | 3 | +₹1,07,587 |
| December | 2 | +₹80,301 |

![Equity](results/equity_6m.png)

## 2. What is real, and the three things real data cannot supply
**Real data, from Upstox:**
- **India VIX:** pulled again on 11 December 2026 into an empty folder, so nothing came from an earlier download.
  - 49,570 one-minute bars, 1 June to 9 December 2026.
  - Every bar matched the copy used in the earlier report, with zero difference.
- **Option prices:** the actual 1-minute traded prices of every contract traded. No price is modelled.
- **Nifty futures:** actual traded prices, used for the PDF's 300/400-point profit exit.
- **Lot size:** 65, from the contract records; 8 units, so 520 per leg.

**Charges:**
- Upstox brokerage ₹20 per order.
- STT 0.15 % on option sales (raised from 0.10 % in Budget 2026, from 1 April 2026).
- NSE 0.03503 %, SEBI ₹10 per crore, stamp duty 0.003 % on purchases, GST 18 %.

**The PDF's own rules, as written:**
- Wednesday signal (Thursday if Wednesday is a holiday), at-the-money strikes, a 200-point wing, the next weekly expiry.
- 8 units per ₹10 lakh.
- Exit when the futures move 300 points the trade's way (400 on Monday and Tuesday), else on Tuesday at 15:10.
- No stop loss.

**What real data cannot supply:**
1. **The direction.** The PDF's direction also uses the live order book (large orders and bid–ask imbalance). Upstox
   has no order-book history. Here the direction comes from India VIX alone, the part of the PDF's rule that real data
   does cover:
   - VIX at 14:31 below 12.5 (the PDF's cutoff): bearish, so sell the ATM call and buy the call 200 points higher;
   - otherwise: bullish, so sell the ATM put and buy the put 200 points lower.
2. **The signal time.** The PDF decides at 14:30 unless the order book triggers earlier, which cannot be known. 14:30
   is used every week. With a 10:15 decision, the earlier report (which added 0.25 point per order) found +52.0 %,
   against +58.7 % at 14:30.
3. **The exact fill.** Each order is filled at the price traded in that minute. A real order can fill a little worse.
   At 0.25 point worse per order, the result is ₹15,86,309 instead of ₹15,99,456.

![India VIX](results/vix_6m.png)

## 3. Every trade
Prices are the traded prices: at entry, the 14:30–14:31 minute; at a Tuesday exit, the 15:09–15:10 minute; at a target
exit, the minute after the futures touched the target. Points are per unit; net ₹ = points × 520 − charges.

| # | Signal | VIX 14:31 | Side | Sold @ | Bought @ | Credit | Exit | Short / long at exit | Points | Net ₹ | Equity ₹ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Wed 10 Jun | 15.53 | Bull | 23300 PE 16 Jun @ 177.35 | 23100 PE @ 96.90 | 80.45 | Target, Fri 12 Jun 14:32 | 51.00 / 23.90 | +53.35 | +27,413 | 10,27,413 |
| 2 | Wed 17 Jun | 13.28 | Bull | 24000 PE 23 Jun @ 151.00 | 23800 PE @ 74.35 | 76.65 | Tue 23 Jun 15:10 | 161.00 / 0.40 | −83.95 | −43,954 | 9,83,460 |
| 3 | Wed 24 Jun | 13.59 | Bull | 24050 PE 30 Jun @ 138.05 | 23850 PE @ 68.25 | 69.80 | Tue 30 Jun 15:10 | 190.30 / 3.70 | −116.80 | −61,031 | 9,22,428 |
| 4 | Wed 1 Jul | 13.35 | Bull | 24050 PE 7 Jul @ 150.50 | 23850 PE @ 75.50 | 75.00 | Target, Fri 3 Jul 09:29 | 22.25 / 9.75 | +62.50 | +32,223 | 9,54,652 |
| 5 | Wed 8 Jul | 14.93 | Bull | 23900 PE 14 Jul @ 199.30 | 23700 PE @ 120.25 | 79.05 | Target, Fri 10 Jul 09:48 | 30.05 / 12.65 | +61.65 | +31,718 | 9,86,370 |
| 6 | Wed 15 Jul | 13.38 | Bull | 24050 PE 21 Jul @ 157.35 | 23850 PE @ 81.45 | 75.90 | Tue 21 Jul 15:10 | 0.10 / 0.15 | +75.95 | +39,224 | 10,25,594 |
| 7 | Wed 22 Jul | 13.40 | Bull | 23950 PE 28 Jul @ 159.15 | 23750 PE @ 80.00 | 79.15 | Tue 28 Jul 15:10 | 0.40 / 0.10 | +78.85 | +40,730 | 10,66,324 |
| 8 | Wed 29 Jul | 12.08 | Bear | 24300 CE 4 Aug @ 114.40 | 24500 CE @ 41.00 | 73.40 | Tue 4 Aug 15:10 | 182.55 / 38.20 | −70.95 | −37,192 | 10,29,132 |
| 9 | Wed 5 Aug | 12.50 | Bull | 24500 PE 11 Aug @ 135.20 | 24300 PE @ 65.95 | 69.25 | Tue 11 Aug 15:10 | 41.15 / 0.55 | +28.65 | +14,644 | 10,43,776 |
| 10 | Wed 12 Aug | 11.86 | Bear | 24300 CE 18 Aug @ 171.70 | 24500 CE @ 74.55 | 97.15 | Tue 18 Aug 15:10 | 1.55 / 0.20 | +95.80 | +49,533 | 10,93,309 |
| 11 | Wed 19 Aug | 11.48 | Bear | 24050 CE 25 Aug @ 150.90 | 24250 CE @ 60.75 | 90.15 | Tue 25 Aug 15:10 | 211.70 / 27.15 | −94.40 | −49,423 | 10,43,886 |
| 12 | Wed 26 Aug | 10.84 | Bear | 24250 CE 1 Sep @ 174.15 | 24450 CE @ 68.15 | 106.00 | Tue 1 Sep 15:10 | 1.35 / 0.55 | +105.20 | +54,420 | 10,98,306 |
| 13 | Wed 2 Sep | 11.69 | Bear | 23900 CE 8 Sep @ 155.60 | 24100 CE @ 65.55 | 90.05 | Tue 8 Sep 15:10 | 2.00 / 0.55 | +88.60 | +45,807 | 11,44,112 |
| 14 | Wed 9 Sep | 11.60 | Bear | 23550 CE 15 Sep @ 135.50 | 23750 CE @ 51.25 | 84.25 | Target, Fri 11 Sep 09:16 | 20.75 / 7.70 | +71.20 | +36,770 | 11,80,882 |
| 15 | Wed 16 Sep | 13.18 | Bull | 23250 PE 22 Sep @ 159.35 | 23050 PE @ 88.10 | 71.25 | Tue 22 Sep 15:10 | 3.80 / 0.45 | +67.90 | +35,033 | 12,15,916 |
| 16 | Wed 23 Sep | 10.28 | Bear | 23450 CE 29 Sep @ 128.85 | 23650 CE @ 42.75 | 86.10 | Target, Thu 24 Sep 13:27 | 29.15 / 10.10 | +67.05 | +34,617 | 12,50,532 |
| 17 | Wed 30 Sep | 13.60 | Bull | 22650 PE 6 Oct @ 137.50 | 22450 PE @ 65.75 | 71.75 | Tue 6 Oct 15:10 | 4.80 / 0.30 | +67.25 | +34,722 | 12,85,254 |
| 18 | Wed 7 Oct | 13.68 | Bull | 22650 PE 13 Oct @ 138.45 | 22450 PE @ 67.05 | 71.40 | Tue 13 Oct 15:10 | 6.75 / 0.40 | +65.05 | +33,576 | 13,18,831 |
| 19 | Wed 14 Oct | 14.73 | Bull | 22650 PE 19 Oct @ 155.65 | 22450 PE @ 77.30 | 78.35 | Target, Thu 15 Oct 10:48 | 47.20 / 24.85 | +56.00 | +28,817 | 13,47,648 |
| 20 | Wed 21 Oct | 15.98 | Bull | 22650 PE 27 Oct @ 150.75 | 22450 PE @ 78.10 | 72.65 | Tue 27 Oct 15:10 | 2.75 / 0.35 | +70.25 | +36,266 | 13,83,914 |
| 21 | Wed 28 Oct | 16.26 | Bull | 22700 PE 3 Nov @ 178.20 | 22500 PE @ 102.30 | 75.90 | Target, Fri 30 Oct 11:21 | 40.20 / 18.10 | +53.80 | +27,653 | 14,11,568 |
| 22 | Wed 4 Nov | 15.27 | Bull | 23900 PE 9 Nov @ 159.75 | 23700 PE @ 82.00 | 77.75 | Target, Thu 5 Nov 09:16 | 29.35 / 14.60 | +63.00 | +32,466 | 14,44,034 |
| 23 | Wed 11 Nov | 17.61 | Bull | 25250 PE 17 Nov @ 218.25 | 25050 PE @ 133.00 | 85.25 | Tue 17 Nov 15:10 | 0.35 / 0.20 | +85.10 | +43,909 | 14,87,943 |
| 24 | Wed 18 Nov | 15.71 | Bull | 25250 PE 23 Nov @ 164.85 | 25050 PE @ 84.85 | 80.00 | Target, Fri 20 Nov 10:49 | 34.00 / 14.60 | +60.60 | +31,211 | 15,19,155 |
| 25 | Wed 25 Nov | 17.96 | Bull | 25750 PE 1 Dec @ 217.80 | 25550 PE @ 135.60 | 82.20 | Tue 1 Dec 15:10 | 0.35 / 0.15 | +82.00 | +42,297 | 15,61,452 |
| 26 | Wed 2 Dec | 16.08 | Bull | 25600 PE 8 Dec @ 175.10 | 25400 PE @ 100.80 | 74.30 | Target, Tue 8 Dec 10:15 | 2.30 / 1.65 | +73.65 | +38,004 | 15,99,456 |

**Notes on the trades:**
- **The four losses** all reached the Tuesday 15:10 exit with Nifty beyond the sold strike:
  - two bullish weeks in June, when Nifty fell;
  - two bearish weeks (29 July and 19 August), when it rose.
- **Week 9 sat exactly on the cutoff:** VIX was 12.50, so the week stayed bullish, because the PDF's rule turns
  bearish only *below* 12.5.
- **Weeks 22 and 24 had Monday expiries** (9 and 23 November; there was no trading on the Tuesday). Both hit the futures target
  first, so neither reached expiry settlement.

## 4. How to read this result
- **The same rule, same real prices, does not look like this over a longer period.** In the 76 weeks before this
  window (December 2024 to early June 2026), the same VIX rule on real traded prices lost ₹36,672, despite winning
  59.2 % of weeks.
- **The market helped.** In these 6 months the market rose 11.7 % and VIX was 12.5 or higher in 19 of 26 weeks. The
  rule was therefore mostly selling put spreads into a rising market.
- **Fixed direction rules on the same prices:**
  - always bullish: +₹2,37,647;
  - always bearish: −₹2,23,135.
- **26 trades is a small sample.** Four losing weeks out of 26 is far better than the 2-year record. A repeat of the
  June stretch (two losses for −₹1,04,985 in two weeks) is the realistic risk.
- **This is not the provider's track record.** Their direction also depends on the order book, so their weeks can
  differ from these.

## 5. Reproduce
```bash
python research/nifty_alpha_edge/study_real.py 6m
```

```bash
python research/nifty_alpha_edge/charts_real.py 6m
```
`study_real.py` needs `UPSTOX_ACCESS_TOKEN` (read-only market data) for the fresh VIX pull. The option, futures and spot
candles come from `data_nae.py`.

The downloadable PDF of this report is `Nifty_Alpha_Edge_VIX_6M_Backtest.pdf`, built by `python research/nifty_alpha_edge/pdf_real.py 6m`. The same report for the last 2 years is `Nifty_Alpha_Edge_VIX_2Y_Backtest.pdf` (`study_real.py 2y`, `charts_real.py 2y`, `pdf_real.py 2y`).
