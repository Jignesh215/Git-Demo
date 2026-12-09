"""POST-HOC diagnostics (not pre-registered), run after study_trsi.py because the 40-stock secondary test passed.
Questions: is the stock edge stable over time relative to random timing; how clustered are the signals; what would a
realistic slot-limited portfolio have earned; are the worst trades real?"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_trsi as E

RES = HERE / "results"
STOCKS = E.stock_list()
DATA = {s: E.load_daily(s) for s in ["NIFTY"] + STOCKS}
COST = E.COST["stock"][0]
pct = lambda x: f"{100 * x:+.3f}%"
stk = pd.read_parquet(RES / "trades_stocks.parquet")

# 1. Gross mean vs matched-holding null within each sub-period (same construction as the pre-registered null)
print("=== 1. Stocks: gross mean vs matched-holding null, by sub-period (1,000 runs each) ===")
rng = np.random.default_rng(900)
sub_rows = []
for a, b in E.SUBPERIODS["stocks"]:
    tr = stk[(stk.year >= a) & (stk.year <= b)]
    tot, n = np.zeros(1000), 0
    for s in STOCKS:
        t = tr[tr.sym == s]
        if not len(t):
            continue
        d = DATA[s]
        c = d.close.to_numpy(float)
        yrs = d.year.to_numpy()
        pool = np.flatnonzero(d.ok.to_numpy() & (c > d.sma200.to_numpy(float)) & (yrs >= a) & (yrs <= b))
        h = t.hold.to_numpy(int)
        pool = pool[pool + h.max() < len(c)]
        idx = rng.choice(pool, size=(1000, len(h)))
        hs = rng.permuted(np.tile(h, (1000, 1)), axis=1)
        tot += (c[idx + hs] / c[idx] - 1).sum(axis=1)
        n += len(h)
    nm = tot / n
    g = tr.gross.mean()
    sub_rows.append(dict(period=f"{a}-{b}", N=len(tr), gross=g, null_mean=nm.mean(), excess=g - nm.mean(),
                         null_pct=(nm < g).mean() * 100, net=tr.net.mean()))
    print(f"{a}-{b}: N {len(tr)}, gross {pct(g)}, null {pct(nm.mean())}, excess {pct(g - nm.mean())}, "
          f"percentile {(nm < g).mean() * 100:.1f}, net {pct(tr.net.mean())}")
pd.DataFrame(sub_rows).to_csv(RES / "posthoc_subperiod_null.csv", index=False)

# 2. Signal clustering: open positions across the 40 stocks on each day
print("\n=== 2. Concurrency of open positions (E1, all 40 stocks) ===")
cal = pd.DatetimeIndex(DATA["NIFTY"].date)
cal = cal[cal >= E.STOCK_START]
openpos = pd.Series(0, index=cal)
for r in stk.itertuples():
    d = DATA[r.sym]
    openpos[(cal > d.date[r.a]) & (cal <= d.date[r.b])] += 1
inv = openpos[openpos > 0]
print(f"Days with any position: {len(inv) / len(cal):.1%}; open positions on those days: median {inv.median():.0f}, "
      f"90th pct {inv.quantile(0.9):.0f}, max {inv.max()} on {inv.idxmax().date()}")
print("Ten busiest days:", ", ".join(f"{t.date()} ({v})" for t, v in openpos.nlargest(10).items()))
same_day = stk.groupby("sig_date").size()
print(f"Signals per signal day: median {same_day.median():.0f}, max {same_day.max()} on {same_day.idxmax().date()}")

# 3. Slot-limited portfolio: 10 slots of 10 % of equity at entry; extra signals skipped (lowest RSI first)
print("\n=== 3. Slot portfolio: 10 positions x 10% of equity, base cost 0.30%, E1 ===")
sig_rsi = {(r.sym, r.t): DATA[r.sym].rsi5.iloc[r.t] for r in stk.itertuples()}
stk = stk.assign(rsi=[sig_rsi[(r.sym, r.t)] for r in stk.itertuples()]).sort_values(["sig_date", "rsi"])
closes = pd.concat({s: DATA[s].set_index("date").close for s in STOCKS}, axis=1).reindex(cal).ffill()
by_day = {k: g for k, g in stk.groupby("sig_date")}
equity, cash = 1.0, 1.0
holding = {}       # sym -> (units, exit_date)
curve, expo, taken = [], [], []
for day in cal:
    # exits at today's close
    for s in [s for s, (_, x) in holding.items() if x == day]:
        units, _ = holding.pop(s)
        cash += units * closes.at[day, s] * (1 - COST / 2)
    mv = sum(u * closes.at[day, s] for s, (u, _) in holding.items())
    equity = cash + mv
    for r in by_day.get(day, pd.DataFrame()).itertuples():
        if len(holding) >= 10 or r.sym in holding:
            continue
        alloc = min(0.10 * equity, cash)
        if alloc <= 0:
            continue
        units = alloc * (1 - COST / 2) / r.entry
        cash -= alloc
        holding[r.sym] = (units, cal[min(cal.searchsorted(r.exit_date), len(cal) - 1)])
        taken.append(r)
    mv = sum(u * closes.at[day, s] for s, (u, _) in holding.items())
    curve.append(cash + mv)
    expo.append(mv / (cash + mv))
curve = pd.Series(curve, index=cal)
expo = pd.Series(expo, index=cal)
dr = curve.pct_change().fillna(0.0)
p = E.perf(dr)
nifty_bh = DATA["NIFTY"].set_index("date").close.pct_change().reindex(cal).fillna(0.0)
q = E.perf(nifty_bh)
tk = pd.DataFrame(taken)
print(f"Trades taken {len(tk)} of {len(stk)}; CAGR {p['CAGR']:.2%}, Sharpe {p['Sharpe']:.2f}, MaxDD {p['MaxDD']:.1%}, "
      f"final x{p['Final']:.2f}, average exposure {expo.mean():.0%} | Nifty buy-and-hold: CAGR {q['CAGR']:.2%}, "
      f"Sharpe {q['Sharpe']:.2f}, MaxDD {q['MaxDD']:.1%}")
for a, b in E.SUBPERIODS["stocks"]:
    m = (cal.year >= a) & (cal.year <= b)
    pa, pb = E.perf(dr[m]), E.perf(nifty_bh[m])
    print(f"  {a}-{b}: slot portfolio CAGR {pa['CAGR']:.2%}, MaxDD {pa['MaxDD']:.1%} | Nifty CAGR {pb['CAGR']:.2%}, "
          f"MaxDD {pb['MaxDD']:.1%}")
eq = curve
dd = eq / eq.cummax() - 1
print(f"Worst drawdown trough {dd.idxmin().date()}, from peak {eq[:dd.idxmin()].idxmax().date()}")
pd.DataFrame({"equity": curve, "exposure": expo, "nifty": (1 + nifty_bh).cumprod()}).to_parquet(
    RES / "slot_portfolio.parquet")

# 4. The worst stock trades: are they real market events?
print("\n=== 4. Ten worst stock trades (E1) ===")
w = stk.nsmallest(10, "net")[["sym", "sig_date", "exit_date", "hold", "gross", "mae"]]
print(w.assign(gross=(100 * w.gross).round(2), mae=(100 * w.mae).round(2)).to_string(index=False))

# 5. Did the oversold-in-uptrend pattern itself fade? 5-day forward return by sub-period
print("\n=== 5. Pattern by sub-period: 5-day forward return, RSI5 buckets inside the uptrend ===")
DATA["BANKNIFTY"] = E.load_daily("BANKNIFTY")
pat = []
for label, syms, periods in (("Nifty", ["NIFTY"], E.SUBPERIODS["NIFTY"]), ("Stocks", STOCKS, E.SUBPERIODS["stocks"])):
    fr = []
    for s in syms:
        d = DATA[s]
        c = d.close.to_numpy(float)
        f5 = np.r_[c[5:] / c[:-5] - 1, np.full(5, np.nan)]
        fr.append(pd.DataFrame(dict(year=d.year, rsi=d.rsi5, up=(d.close > d.sma200).to_numpy(), f5=f5))[d.ok.to_numpy()])
    fr = pd.concat(fr).dropna(subset=["f5"])
    fr = fr[fr.up]
    for a, b in periods:
        x = fr[(fr.year >= a) & (fr.year <= b)]
        lo, mid = x[x.rsi < 20], x[(x.rsi >= 20) & (x.rsi < 30)]
        pat.append(dict(market=label, period=f"{a}-{b}", all_up=x.f5.mean(), rsi_lt20=lo.f5.mean(), n_lt20=len(lo),
                        rsi_20_30=mid.f5.mean(), n_20_30=len(mid)))
pat = pd.DataFrame(pat)
pat = pat.assign(excess_lt20=pat.rsi_lt20 - pat.all_up, excess_20_30=pat.rsi_20_30 - pat.all_up)
print(pat.assign(**{c: (100 * pat[c]).round(3) for c in ["all_up", "rsi_lt20", "rsi_20_30", "excess_lt20",
                                                           "excess_20_30"]}).to_string(index=False))
pat.to_csv(RES / "posthoc_pattern_by_period.csv", index=False)
