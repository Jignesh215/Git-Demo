# Can next week's Nifty direction be predicted? Pre-registered test of 37 signals, and the forecast for 14–18 Dec 2026

*Written 11 December 2026 (21:30 IST, after the close), before any feature was compared with a following week's
return. The data was fetched and checked first (section 3). Nothing below changes after results are seen; any
deviation is logged in the report.*

## 1. Question and what can be tested
- **Question:** given everything known at a Friday close, is the next week's Nifty 50 close-to-close return more likely
  to be up or down? Which of the usual inputs carry information about it: calendar, trend, momentum, oscillators,
  volatility, VIX, volume, OI, intraday speed?
- **Can be tested on long history:**
  - Nifty 50 daily since 1995;
  - India VIX daily since March 2009;
  - NIFTYBEES ETF daily volume since 2002, as a volume proxy (the index has no volume).
- **Exploratory only (too short to confirm):**
  - intraday Nifty since 2022;
  - option OI and PCR, and futures OI, since December 2024 (about 100 weeks).
- **Cannot be tested:** bid/ask and order-book history. Upstox keeps candles only; a live snapshot is reported as
  context, not as evidence.

## 2. A-priori assessment
- Weekly index returns are close to unpredictable in most markets.
- Effects that survive in the literature are weak at this horizon:
  - time-series momentum is mainly a multi-month effect;
  - short-term reversal is mainly in single stocks;
  - high-VIX periods tend to precede higher returns over months, not weeks.
- With 37 signals, about 2 will look "significant" at 5 % by chance. Hence the discovery/holdout split and the
  false-discovery control below.
- **Earlier work in this repository:** Nifty index rules built on EMA, RSI, MACD, VWAP, Supertrend and IBS found no
  edge after costs. A daily oversold rule on F&O stocks found a weak effect. No weekly Nifty feature had been tested
  before this plan.
- **Hypotheses:**
  - H1: at most 2 of the 37 signals pass both discovery and holdout.
  - H2: neither composite model beats the historical up-week rate (climatology) on the holdout in Brier score.
  - H3: VIX overstates the typical realised weekly move: the realised-to-implied ratio is below 1.

## 3. Data (fetched and checked before this plan; `data_nw.py`, `features_nw.py`)
- **Upstox, read-only, 11 December 2026.**
  - Nifty 50 daily: 1 January 1995 to 11 December 2026.
  - India VIX daily: 2 March 2009 to 11 December 2026.
  - NIFTYBEES daily: January 2002 to 11 December 2026.
  - Nifty 15-minute bars: January 2022 to 11 December 2026.
  - The live option chain for the 15 December 2026 expiry, after today's close.
- **Today's official daily candle is not yet published** (it appears overnight). Friday 11 December is built from the
  1-minute candles; this choice was made before any signal was tested:
  - Nifty close = the post-close bar, **25,921.80**. On 9 and 10 December that bar equalled the official close
    exactly; on 8 December it was 4 points off. The 15:29 bar was up to 52 points off.
  - VIX = the 15:29 bar, **14.85**.
  - Both are replaced by official values when published. Only the forecast's inputs can change.
- **Data defects handled:**
  - In 1995 (197 days) and on one 1996 day, open = high = low = close (close-only data). **All tests start in 1998**,
    after the range indicators' warm-up.
  - India VIX has two conflicting rows on 29 Jun, 2 Jul and 10 Aug 2015; NIFTYBEES has one duplicated day. In each
    case the last row is kept.
  - No NIFTYBEES split was detected.
- **Weeks:** trading days grouped by ISO week; the week's close is its last trading day.
  - 1,668 weeks. Days per week: 5 (1,257), 4 (328), 3 (46), 6 (32, special sessions), 2 or fewer (5).
- **Samples:**
  - **Discovery:** feature weeks ending 1998-01-02 to 2018-12-28, **1,096 weeks**.
  - **Holdout:** feature weeks ending 2019-01-04 to 2026-12-04, **414 weeks**. The last target week ends
    11 December 2026.
  - VIX features begin in 2009–2010 (about 460 discovery weeks); volume features begin in 2002.

## 4. Target
- R(w+1) = close of week w+1 ÷ close of week w − 1, using last-trading-day closes. "Up" means R > 0.
- Results are given in % and in Nifty points.

## 5. The 37 confirmatory signals (value at the close of week w)
| Family | Signals |
|---|---|
| **Calendar** (of the next week, known in advance) | C1 next week holds a month's first trading day · C2 next week has fewer than 5 trading days · C3 next week holds the monthly F&O expiry (last Thursday until Aug 2025, last Tuesday from Sep 2025, earlier if a holiday) · C4 month of the year |
| **Trend / momentum** | T1–T5 past 1, 4, 13, 26, 52-week return · T6 close vs 50-day SMA · T7 close vs 200-day SMA · T8 EMA 20 ÷ EMA 50 (daily) · T9 weekly MACD(12,26,9) histogram ÷ close · T10 weekly ADX(14) signed by +DI − −DI · T11 weekly Supertrend(10,3) direction · T12 distance from the 52-week high · T13 run of consecutive up (+) or down (−) weeks |
| **Oscillators** | O1 RSI(14) daily · O2 RSI(14) weekly · O3 RSI(2) daily · O4 Bollinger %B(20,2) daily · O5 %B weekly · O6 past week's return ÷ the standard deviation of the previous 52 weekly returns |
| **Volatility / speed** | V1 ATR(14) ÷ close · V2 20-day realised volatility · V3 5-day ÷ 20-day realised volatility · V4 past week's high-low range ÷ close · V5 where the week closed in its range, (C−L)/(H−L) · V6 the last day's return · V7 India VIX · V8 VIX 1-week log change · V9 VIX − 20-day realised volatility · V10 VIX percentile over the past year |
| **Volume (NIFTYBEES proxy)** | U1 4-week OBV change ÷ (20-day average volume × 20) · U2 MFI(14) daily · U3 week's volume ÷ previous 20-week average · U4 ETF close vs the week's VWAP |

Indicators use Wilder smoothing for RSI, ATR and ADX, and standard EMAs. Exact code: `features_nw.py`.

## 6. Tests
- **Each continuous or binary signal:**
  - regress R(w+1) (in %) on the signal, as its rank scaled to mean 0 and SD 1 (binary signals as 0/1);
  - Newey–West standard errors, 4 lags;
  - report the slope, its two-sided p-value and Spearman's ρ.
- **C4, month of year:** Kruskal–Wallis across months, permutation p (5,000).
- **Effect size:** mean next-week return and up-rate in the bottom, middle and top third of each signal (binary: 0
  vs 1), in discovery and holdout.
- **Multiple testing:** Benjamini–Hochberg false-discovery rate at q = 0.10 over the 37 discovery p-values.
- **A signal is confirmed only if:**
  - it passes the false-discovery control in discovery; and
  - in the holdout it has the same sign with a one-sided p below 0.05 (for C4: holdout p below 0.05).

## 7. Composite models (walk-forward over the holdout)
- **M0, climatology:** the up-week rate of all earlier weeks.
- **M1, price only:** logistic regression with L2 penalty (C = 0.5, fixed) on the 28 price and calendar signals
  (T1–T13, O1–O6, V1–V6, C1–C3).
- **M2, all:** M1 plus V7–V10 and U1–U4, trained from 2010.
- **Inputs:** each signal's percentile within the training data, centred; binary signals centred. No look-ahead.
- **Refitting:** every January on all earlier weeks; predict that year's weeks.
- **Holdout scores:**
  - accuracy, AUC, Brier score and Brier skill against M0, log loss;
  - a Diebold–Mariano test on squared errors (Newey–West, 4 lags);
  - a weekly long/short Nifty test on the sign of P(up) − 0.5, at 0.05 % cost per unit of position change, against
    buy-and-hold.

## 8. Exploratory (described only; no claims)
- **Intraday (2022 onward):**
  - Friday's last-hour return (14:30–15:30);
  - Friday's open-to-close move ÷ ATR;
  - the week's overnight-gap share of its move.
- **Options (December 2024 onward), at each Friday's last 5-minute bar, for the next weekly expiry, strikes within
  ±700 of spot:**
  - put-call OI ratio and its weekly change;
  - distance to the strike with the most call OI, and to the strike with the most put OI.
- **Futures (December 2024 onward):** weekly OI change and the four build-up states (long build-up, short build-up,
  short covering, long unwinding).
- Thirds and up-rates only, labelled as too short to confirm.

## 9. Forecast for 14–18 December 2026 (rules fixed now)
- **Inputs:** all signals as of Friday 11 December 2026 (provisional close 25,921.80, VIX 14.85).
- **Reported:**
  - the historical up-rate;
  - M0, M1 and M2 refitted on every week up to the one ending 11 December 2026;
  - each confirmed signal's current third and that third's historical up-rate.
- **Direction call:** made only if, on the holdout, at least one signal is confirmed or a model beats M0 (Diebold–
  Mariano p < 0.05), **and** the forecast probability differs from the base rate by at least 5 points. Otherwise the
  report says "no edge" and gives the base-rate probability.
- **Expected range:**
  - weekly standard deviation = VIX × √(5/252), applied to the close;
  - calibrated by the realised ÷ implied ratio of weekly moves, 2010–2026;
  - with the share of weeks that stayed inside the 1- and 2-standard-deviation bands.
- **Option OI context:** the 15 December expiry's largest call-OI and put-OI strikes from the live chain, labelled as
  untested context.
