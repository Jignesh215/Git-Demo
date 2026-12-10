# Oversold-40F: runbook

A daily **paper-trading** system for the oversold-reversal rules:
- RSI5 < 20 above the 200-day average, in liquid F&O stocks, with Nifty above its own 200-day average;
- 40 positions of 2.5 %;
- exit after RSI5 > 50 or 10 sessions.

It reads market data, writes an order sheet and keeps a paper ledger. **It never sends an order to any broker**, and
the code has no order endpoint.

- Design, frozen rules and the paper-test protocol: [`DESIGN.md`](DESIGN.md)
- Checks, backtest and first run: [`REPORT.md`](REPORT.md)

## Once
1. Install Python 3.11 or later with `pandas`, `numpy`, `requests`, `pyarrow` and `matplotlib`.
2. Put your Upstox token in the environment, never in a file inside the repository:

```bash
export UPSTOX_ACCESS_TOKEN='your token'
```

All commands below run from the repository root.

## Every trading day
First get the latest ledger, in case the cycle was run from another machine or session. A run on a copy without the
latest ledger would start a second, conflicting one:

```bash
git pull
```

Then run the cycle once, ideally before 09:00 IST:

```bash
python research/oversold40/run_daily.py
```

**What it does:**
1. Fetches about three years of daily candles for the 218 stocks and Nifty 50: 219 read-only requests, about 35
   seconds.
2. Checks the data. If any check fails, it stops and writes nothing.
3. Processes every session since the last run, in order.
4. Writes the order sheet `research/oversold40/paper/orders/after_<date>.md` for the next open.

**Timing:**
- Upstox's historical daily candle carries the official close. In the checks so far, it is published overnight: the
  9 December candle was missing at 01:24 IST on 10 December and present at 08:21 IST. So run the cycle in the
  morning, not the evening.
- If the latest candle is not there yet, the runner says so and changes nothing. Run it again later.
- Decisions do not depend on when you run, only on the data up to each close. A run after the 09:00 deadline is
  flagged "late" in the ledger.

Then save the ledger:

```bash
git add research/oversold40/paper
```

```bash
git commit -m "paper: daily run"
```

```bash
git push
```

**Reading the order sheet.** Each track has three lists, plus data checks and the kill-switch status:
- **SELL at the open:** positions to close.
- **BUY at the open:** signals, lowest RSI5 first, with whole-share quantities. Rows marked "skip" do not fit (no free
  slot, or a price above the 2.5 % allocation).
- **Held and staying.**

It is a paper record. My recommendation is not to trade it with real money before the 24-month verdict in
`DESIGN.md` section 11.

## Every week: corporate actions
- **The problem.** Upstox adjusts its prices for splits and bonuses, but not for demergers. A demerger makes a stock
  look as if it crashed.
- **What to check.** Look at the corporate-action announcements (NSE, or your broker) for stocks you hold and for any
  stock the order sheet lists under "check for a corporate action".
- **For a confirmed demerger or similar break:**
  1. Add its ex-date (the first session of the new series) to `breaks` in `universe.json`, for example
     `"TMPV": ["2025-10-14"]`.
  2. Commit the change with a short note.
  3. On the next run, the system closes any open paper position in that stock at the last close before the break, and
     the stock cannot signal again until 200 new sessions exist. This is exactly what the backtest did.

## Every month
Run the evaluation:

```bash
python research/oversold40/evaluate.py
```

**What it reports, for both tracks:**
- the paper return over cash;
- the mean net return per trade at 0.30 % and 0.10 %, with a month-clustered confidence interval;
- the kill switches.

Before 24 months these figures are descriptive only. Do not change any rule because of them.

**Optional F2 check:** the random-timing comparison is computed with `--null`, which fetches data.

## Kill switches (`DESIGN.md` section 11)

| Switch | Trigger | Action |
|---|---|---|
| K1 | Main-track drawdown worse than −10 % | The test has failed. Stop it. |
| K2 | Rolling 12-month excess return below −3.24 % (the backtest's 5th percentile) | The test has failed. Stop it. |
| K3 | Data checks failing 3 runs in a row, or a data revision that changed a past decision | Pause, find the cause and note it below. |

Every order sheet shows their status.

## Checks
Run the checks after any code change:

```bash
python research/oversold40/checks.py
```

This needs only the stored data. Adding `--live` also compares live data with the stored history, using the token.

## Files

| Path | What it is |
|---|---|
| `config.json` | Frozen parameters. Each run records its hash. |
| `universe.json` | The 218 stocks and the recorded breaks. |
| `core.py` | Rules and the portfolio book (shared by the replay and the paper ledger). |
| `data.py` | Read-only data fetch and data checks. |
| `run_daily.py` | The daily cycle. |
| `evaluate.py` | Paper-test evaluation and kill switches. |
| `replay.py` | Historical replay. |
| `checks.py` | Checks V1–V8. |
| `backtest.py` | Post-hoc backtests and charts. |
| `paper/` | The paper ledger, described below. |
| `results/` | Check and backtest outputs. |

**Inside `paper/`:**

| Path | What it is |
|---|---|
| `state_<track>.json` | Current positions, cash and pending orders. |
| `equity_<track>.csv` | Daily equity, exposure and positions. |
| `trades_<track>.csv` | Closed trades. |
| `fills_<track>.csv` | Every paper fill. |
| `events_<track>.csv` | Skipped signals and corporate-action exits. |
| `inputs/<date>.csv` | Each stock's decision inputs at that close. |
| `orders/after_<date>.md` and `.csv` | The order sheet. |
| `runs.csv` | One row per run that processed a session or failed its data check. A run that finds no new candle writes nothing. |
| `revisions.csv` | Changes the vendor made to already-processed data. |

The tracks are `main` (Oversold-40F, with the market filter) and `shadow` (Oversold-40, without it).

**Edits.** Do not edit the ledger files by hand. If something must be corrected, add a dated note in the log below.

## Troubleshooting
- **`DATA CHECK FAILED ... only N of 218 stocks have a candle`:** usually the latest session is not fully published
  yet. Run again later. After three failures in a row, K3 asks you to find the cause.
- **HTTP 401 or 403 from Upstox:** the token has expired or is wrong. Set a new one.
- **"(uncommitted changes!)" on the order sheet:** the code or config differs from the last commit. Commit or revert
  before relying on the run.

## Log of changes during the paper test
- 2026-12-09: system built and checked; paper start set to the 9 December 2026 close.
- 2026-12-10: first session (9 December close) processed at 08:23 IST, before the deadline. No signals; both tracks
  flat. Corrected the note on the intraday endpoint's close in `DESIGN.md`, `REPORT.md` and `data.py`.
