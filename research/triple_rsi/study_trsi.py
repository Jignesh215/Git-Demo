"""Triple RSI study. Sections 6-7 of PREREGISTRATION.md, then the labelled exploratory section 8."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_trsi as E

RES = HERE / "results"
RES.mkdir(exist_ok=True)
N_NULL, N_BOOT = 1000, 10000
STOCKS = E.stock_list()
DATA = {s: E.load_daily(s) for s in list(E.INDICES) + STOCKS}
pct = lambda x: f"{100 * x:+.3f}%"


def cost_of(sym, which=0):
    return E.COST["index" if sym in E.INDICES else "stock"][which]


def trades(sym, variant="A4_full", fill="close", entry_from=None, thr=30.0, falls=3, prior=60.0, exit_thr=50.0,
           time_stop=0, atr_stop=0.0, cost=None):
    d = DATA[sym]
    sig = E.signal(d, variant, thr=thr, falls=falls, prior=prior)
    tr = E.simulate(d, sig, fill=fill, exit_thr=exit_thr, cost=cost_of(sym) if cost is None else cost,
                    entry_from=entry_from, time_stop=time_stop, atr_stop=atr_stop)
    tr.insert(0, "sym", sym)
    return tr


def pooled(variant="A4_full", **kw):
    return pd.concat([trades(s, variant, **kw) for s in STOCKS], ignore_index=True)


def null_sums(sym, tr, rng, uptrend=True, entry_from=None):
    """Matched-holding random timing: random entry days (uptrend days if the rule has the trend filter),
    holding periods permuted from the strategy's own; gross close-to-close returns. Returns per-run sums."""
    d = DATA[sym]
    c = d.close.to_numpy(float)
    pool = d.ok.to_numpy(bool).copy()
    if uptrend:
        pool &= c > d.sma200.to_numpy(float)
    if entry_from is not None:
        pool &= (d.date >= entry_from).to_numpy()
    h = tr.hold.to_numpy(int)
    if len(h) == 0:
        return np.zeros(N_NULL), 0
    idx_pool = np.flatnonzero(pool)
    idx_pool = idx_pool[idx_pool + h.max() < len(c)]
    idx = rng.choice(idx_pool, size=(N_NULL, len(h)))
    hs = rng.permuted(np.tile(h, (N_NULL, 1)), axis=1)
    return (c[idx + hs] / c[idx] - 1).sum(axis=1), len(h)


def null_means(syms, tr_all, seed, uptrend=True, entry_from=None):
    rng = np.random.default_rng(seed)
    tot, n = np.zeros(N_NULL), 0
    for s in syms:
        sm, k = null_sums(s, tr_all[tr_all.sym == s], rng, uptrend, entry_from)
        tot += sm
        n += k
    return tot / max(n, 1)


def boot_ci(x, seed):
    rng = np.random.default_rng(seed)
    m = rng.choice(x, size=(N_BOOT, len(x))).mean(axis=1)
    return np.percentile(m, [2.5, 97.5])


def boot_ci_month(tr, col, seed):
    rng = np.random.default_rng(seed)
    g = tr.groupby(pd.to_datetime(tr.sig_date).dt.to_period("M"))[col]
    s, n = g.sum().to_numpy(), g.size().to_numpy()
    draws = rng.integers(0, len(s), size=(N_BOOT, len(s)))
    return np.percentile(s[draws].sum(axis=1) / n[draws].sum(axis=1), [2.5, 97.5])


def subperiods(tr, periods):
    out = []
    for a, b in periods:
        x = tr[(tr.year >= a) & (tr.year <= b)]
        out.append((f"{a}-{b}", len(x), x.net.mean() if len(x) else np.nan))
    return out


def evaluate(name, tr, nm, ci, stress, periods):
    g, nmean = tr.gross.mean(), tr.net.mean()
    p = (nm < g).mean() * 100
    sp = subperiods(tr, periods)
    c1 = nmean > 0 and ci[0] > 0
    c2 = p >= 95
    c3 = g - stress > 0
    c4 = sum(1 for _, k, m in sp if k and m > 0) >= 2 and sp[-1][2] > 0
    st = E.trade_stats(tr, "net")
    print(f"\n=== {name} ===")
    print(f"Trades {st['N']}, win rate {st['WinRate']:.1%} (net), {(tr.gross > 0).mean():.1%} (gross); "
          f"avg win {pct(st['AvgWin'])}, avg loss {pct(st['AvgLoss'])}, payoff {st['Payoff']:.2f}, PF {st['PF']:.2f}")
    print(f"Gross mean {pct(g)}, net mean {pct(nmean)}, CI ({pct(ci[0])}, {pct(ci[1])}); median {pct(st['Median'])}")
    print(f"Null (matched holding, {N_NULL} runs): mean {pct(nm.mean())}, 95th pct {pct(np.percentile(nm, 95))}; "
          f"strategy at {p:.1f}th percentile")
    print(f"Stress ({stress:.2%}) net mean {pct(g - stress)}")
    print("Sub-periods (N, net mean): " + "; ".join(f"{a}: {k}, {pct(m) if k else 'n/a'}" for a, k, m in sp))
    print(f"Worst {pct(st['Worst'])}, 5th pct {pct(st['P5'])}, best {pct(st['Best'])}, worst MAE {pct(st['WorstMAE'])}, "
          f"median hold {st['MedHold']:.0f} d, max hold {st['MaxHold']:.0f} d; worst 5% of trades erase "
          f"{st['Worst5pctShareOfGrossProfit']:.0%} of gross profit")
    print(f"CRITERIA: 1 CI>0 {'PASS' if c1 else 'FAIL'} | 2 null>=95th {'PASS' if c2 else 'FAIL'} | "
          f"3 stress>0 {'PASS' if c3 else 'FAIL'} | 4 sub-periods {'PASS' if c4 else 'FAIL'} -> "
          f"{'ALL PASS' if c1 and c2 and c3 and c4 else 'FAIL'}")
    return dict(name=name, N=st["N"], WinRate=st["WinRate"], AvgWin=st["AvgWin"], AvgLoss=st["AvgLoss"],
                Payoff=st["Payoff"], PF=st["PF"], Gross=g, Net=nmean, CI_lo=ci[0], CI_hi=ci[1],
                NullMean=nm.mean(), Null95=np.percentile(nm, 95), NullPct=p, StressNet=g - stress,
                **{f"SP_{a}": m for a, _, m in sp}, Worst=st["Worst"], P5=st["P5"], WorstMAE=st["WorstMAE"],
                MedHold=st["MedHold"], Worst5Share=st["Worst5pctShareOfGrossProfit"],
                C1=c1, C2=c2, C3=c3, C4=c4, Pass=c1 and c2 and c3 and c4)


def index_daily(sym, tr, fill, cost, start):
    d = DATA[sym]
    dr, pos = E.daily_returns(d, tr, fill, cost)
    keep = dr.index >= start
    bh = d.set_index("date").close.pct_change().reindex(dr.index).fillna(0.0)
    return dr[keep], pos[keep], bh[keep]


def stock_daily(tr, fill="close", cost=None):
    cal = DATA["NIFTY"].date
    cal = pd.DatetimeIndex(cal[cal >= E.STOCK_START])
    port = pd.Series(0.0, index=cal)
    expo = pd.Series(0.0, index=cal)
    bh = []
    for s in STOCKS:
        d = DATA[s]
        dr, pos = E.daily_returns(d, tr[tr.sym == s], fill, cost_of(s) if cost is None else cost)
        port += dr.reindex(cal).fillna(0.0) / len(STOCKS)
        expo += pos.reindex(cal).fillna(False).astype(float) / len(STOCKS)
        bh.append(d.set_index("date").close.pct_change().reindex(cal))
    bh = pd.concat(bh, axis=1).mean(axis=1).fillna(0.0)
    return port, expo, bh


def show_perf(label, dr, expo, bh, bh_label):
    a, b = E.perf(dr), E.perf(bh)
    print(f"{label}: CAGR {a['CAGR']:.2%}, Sharpe {a['Sharpe']:.2f}, MaxDD {a['MaxDD']:.1%}, final x{a['Final']:.2f}, "
          f"exposure {expo.mean():.1%} | {bh_label}: CAGR {b['CAGR']:.2%}, Sharpe {b['Sharpe']:.2f}, "
          f"MaxDD {b['MaxDD']:.1%}, final x{b['Final']:.2f}")
    return a, b


rows, extra = [], {}
lines = []

# ---------------------------------------------------------------- 6. Primary and secondary tests (E1)
print("############ SECTION 6: PRE-REGISTERED TESTS ############")
nifty = trades("NIFTY")
nm_nifty = null_means(["NIFTY"], nifty, seed=101)
rows.append(evaluate("PRIMARY Nifty 50, E1, base 0.05%", nifty, nm_nifty, boot_ci(nifty.net.to_numpy(), 1),
                     E.COST["index"][1], E.SUBPERIODS["NIFTY"]))
dr_n, pos_n, bh_n = index_daily("NIFTY", nifty, "close", E.COST["index"][0], E.START["NIFTY"])
pa, pb = show_perf("Nifty strategy (net)", dr_n, pos_n.astype(float), bh_n, "Nifty buy-and-hold")
print(f"Open position at data end: {DATA['NIFTY'].attrs['open_trade']}")
print(f"Return per invested day: strategy {pct(dr_n[pos_n].mean())} vs buy-and-hold all days {pct(bh_n.mean())}")

bank = trades("BANKNIFTY")
nm_bank = null_means(["BANKNIFTY"], bank, seed=102)
rows.append(evaluate("Bank Nifty, E1, base 0.05%", bank, nm_bank, boot_ci(bank.net.to_numpy(), 2),
                     E.COST["index"][1], E.SUBPERIODS["BANKNIFTY"]))
dr_b, pos_b, bh_b = index_daily("BANKNIFTY", bank, "close", E.COST["index"][0], E.START["BANKNIFTY"])
show_perf("Bank Nifty strategy (net)", dr_b, pos_b.astype(float), bh_b, "Bank Nifty buy-and-hold")

stk = pooled()
nm_stk = null_means(STOCKS, stk, seed=103)
rows.append(evaluate("40 stocks pooled, E1, base 0.30%", stk, nm_stk, boot_ci_month(stk, "net", 3),
                     E.COST["stock"][1], E.SUBPERIODS["stocks"]))
dr_s, ex_s, bh_s = stock_daily(stk)
show_perf("Stocks, equal capital per stock (net)", dr_s, ex_s, bh_s, "Equal-weight buy-and-hold of the same 40")
per = stk.groupby("sym").agg(N=("net", "size"), gross=("gross", "mean"), net=("net", "mean"))
print(f"Per stock: {(per.net > 0).sum()}/{len(per)} positive net, {(per.gross > 0).sum()}/{len(per)} positive gross")
extra["per_stock"] = per

# E2: next-open fills (indices 2011+, stocks full period) and E1 on 2011+ for comparison
print("\n--- Execution: E1 (close) vs E2 (next open), indices 2011-2026 ---")
for s in E.INDICES:
    t1 = trades(s, entry_from=E.E2_INDEX_START)
    t2 = trades(s, fill="open", entry_from=E.E2_INDEX_START)
    print(f"{s}: E1 N {len(t1)}, gross {pct(t1.gross.mean())}, net {pct(t1.net.mean())}, win {(t1.net > 0).mean():.0%} | "
          f"E2 N {len(t2)}, gross {pct(t2.gross.mean())}, net {pct(t2.net.mean())}, win {(t2.net > 0).mean():.0%}, "
          f"CI ({pct(boot_ci(t2.net.to_numpy(), 4)[0])}, {pct(boot_ci(t2.net.to_numpy(), 4)[1])})")
    extra[f"e1e2_{s}"] = (t1, t2)

# ---------------------------------------------------------------- 7. Descriptive analyses
print("\n############ SECTION 7: DESCRIPTIVE ############")
print("\n--- Year by year, Nifty (signal year) ---")
yr = nifty.groupby("year").agg(N=("net", "size"), win=("net", lambda x: (x > 0).mean()), net=("net", "mean"),
                               worst=("net", "min"))
print(yr.assign(net=lambda x: (100 * x.net).round(2), worst=lambda x: (100 * x.worst).round(2),
                win=lambda x: (100 * x.win).round(0)).to_string())
print(f"Years with trades: {len(yr)}, positive: {(yr.net > 0).sum()}")
yr.to_csv(RES / "yearly_nifty.csv")
ys = stk.groupby("year").agg(N=("net", "size"), gross=("gross", "mean"), net=("net", "mean"))
print("\n--- Year by year, stocks pooled ---")
print((ys.assign(gross=100 * ys.gross, net=100 * ys.net)).round(3).to_string())
ys.to_csv(RES / "yearly_stocks.csv")

print("\n--- Worst 10 Nifty trades ---")
print(nifty.nsmallest(10, "net")[["sig_date", "exit_date", "hold", "gross", "mae"]].assign(
    gross=lambda x: (100 * x.gross).round(2), mae=lambda x: (100 * x.mae).round(2)).to_string(index=False))

print("\n--- Ablation (E1, base cost; null pool = uptrend days if the variant has the trend filter, else all days) ---")
abl = []
for v in E.VARIANTS:
    has_trend = v not in ("A1_rsi", "D_no_trend")
    tn = trades("NIFTY", v)
    nmn = null_means(["NIFTY"], tn, seed=200 + E.VARIANTS.index(v), uptrend=has_trend)
    ts = pooled(v)
    nms = null_means(STOCKS, ts, seed=300 + E.VARIANTS.index(v), uptrend=has_trend)
    abl.append(dict(variant=v, nifty_N=len(tn), nifty_win=(tn.net > 0).mean(), nifty_gross=tn.gross.mean(),
                    nifty_net=tn.net.mean(), nifty_nullpct=(nmn < tn.gross.mean()).mean() * 100,
                    stocks_N=len(ts), stocks_win=(ts.net > 0).mean(), stocks_gross=ts.gross.mean(),
                    stocks_net=ts.net.mean(), stocks_nullpct=(nms < ts.gross.mean()).mean() * 100))
abl = pd.DataFrame(abl)
print(abl.assign(**{c: (100 * abl[c]).round(3) for c in ["nifty_gross", "nifty_net", "stocks_gross", "stocks_net"]},
                 **{c: (100 * abl[c]).round(1) for c in ["nifty_win", "stocks_win"]}).to_string(index=False))
abl.to_csv(RES / "ablation.csv", index=False)

print("\n--- Pattern map: mean forward return (%) by RSI5 bucket x trend ---")
bins = [0, 20, 30, 40, 50, 60, 70, 80, 100.0001]
labels = ["<20", "20-30", "30-40", "40-50", "50-60", "60-70", "70-80", ">=80"]


def fwd_frame(syms):
    out = []
    for s in syms:
        d = DATA[s]
        c, o = d.close.to_numpy(float), d.open.to_numpy(float)
        f = {f"f{k}": np.r_[c[k:] / c[:-k] - 1, np.full(k, np.nan)] for k in (1, 3, 5, 10)}
        df = pd.DataFrame(dict(sym=s, date=d.date, rsi=d.rsi5, up=(d.close > d.sma200).to_numpy(), **f,
                               on=np.r_[o[1:] / c[:-1] - 1, np.nan], day=np.r_[c[1:] / o[1:] - 1, np.nan]))
        out.append(df[d.ok.to_numpy()])
    df = pd.concat(out, ignore_index=True)
    df["bucket"] = pd.cut(df.rsi, bins, right=False, labels=labels)
    return df


def contrast(df, seed):
    up = df[df.up & df.f5.notna()]
    a = up[up.rsi < 30]
    mo_u, mo_a = up.date.dt.to_period("M"), a.date.dt.to_period("M")
    gu = up.groupby(mo_u).f5.agg(["sum", "count"])
    ga = a.groupby(mo_a).f5.agg(["sum", "count"]).reindex(gu.index).fillna(0)
    rng = np.random.default_rng(seed)
    dr = rng.integers(0, len(gu), size=(N_BOOT, len(gu)))
    diff = (ga["sum"].to_numpy()[dr].sum(1) / ga["count"].to_numpy()[dr].sum(1)
            - gu["sum"].to_numpy()[dr].sum(1) / gu["count"].to_numpy()[dr].sum(1))
    return a.f5.mean() - up.f5.mean(), np.percentile(diff, [2.5, 97.5]), a.f5.mean(), up.f5.mean(), len(a)


pm = []
for label, syms in (("Nifty", ["NIFTY"]), ("Stocks", STOCKS)):
    df = fwd_frame(syms)
    t = df.groupby(["up", "bucket"], observed=True)[["f1", "f3", "f5", "f10"]].mean() * 100
    t["N"] = df.groupby(["up", "bucket"], observed=True).size()
    t = t.reset_index().assign(market=label)
    pm.append(t)
    print(f"\n{label} (up = close above SMA200); unconditional f5 {100 * df.f5.mean():+.3f}%")
    print(t.round(3).to_string(index=False))
    pt, ci, am, um, na = contrast(df, seed=400 + len(pm))
    print(f"{label} key contrast f5(RSI5<30 & up) - f5(all up): {pct(pt)} CI ({pct(ci[0])}, {pct(ci[1])}); "
          f"{pct(am)} vs {pct(um)}, N {na}")
    dd = df if label == "Stocks" else df[df.date >= E.E2_INDEX_START]
    sel = dd[dd.up & (dd.rsi < 30)]
    allup = dd[dd.up]
    print(f"{label} next-day split for RSI5<30 & up ({'2011+' if label == 'Nifty' else 'full'}): overnight "
          f"{pct(sel.on.mean())} vs all-up {pct(allup.on.mean())}; day session {pct(sel.day.mean())} vs all-up "
          f"{pct(allup.day.mean())}")
    extra[f"contrast_{label}"] = (pt, ci)
pd.concat(pm).to_csv(RES / "pattern_map.csv", index=False)

print("\n--- Diversification claim (Nifty, E1 net) ---")
d = DATA["NIFTY"]
c = d.set_index("date").close
r = c.pct_change()
sma = d.set_index("date").sma200
posT = (c > sma).shift(1, fill_value=False)
trend = (r * posT).fillna(0.0)
switch = posT.astype(int).diff().abs().fillna(0) > 0
trend -= switch * E.COST["index"][0] / 2
trend = trend[trend.index >= E.START["NIFTY"]]
mo = lambda x: (1 + x).resample("ME").prod() - 1
m_s, m_b, m_t = mo(dr_n), mo(bh_n), mo(trend)
print(f"Monthly correlation: strategy vs buy-and-hold {m_s.corr(m_b):.2f}; strategy vs 200-day trend {m_s.corr(m_t):.2f}")
show_perf("200-day trend benchmark", trend, posT[posT.index >= E.START["NIFTY"]].astype(float), bh_n, "Nifty buy-and-hold")
worst = m_b <= m_b.quantile(0.10)
print(f"Worst 10% Nifty months ({worst.sum()}): Nifty mean {pct(m_b[worst].mean())}, trend {pct(m_t[worst].mean())}, "
      f"strategy mean {pct(m_s[worst].mean())}, strategy positive in {(m_s[worst] > 0).mean():.0%}, "
      f"negative in {(m_s[worst] < 0).mean():.0%}, flat in {(m_s[worst] == 0).mean():.0%}")
eq = (1 + bh_n).cumprod()
dd_ = eq / eq.cummax() - 1
episodes = []
in_dd, start = False, None
for t_, v in dd_.items():
    if v < 0 and not in_dd:
        in_dd, start = True, t_
    elif v == 0 and in_dd:
        seg = dd_[start:t_]
        episodes.append((seg.idxmin(), seg.min(), start))
        in_dd = False
if in_dd:
    seg = dd_[start:]
    episodes.append((seg.idxmin(), seg.min(), start))
episodes = sorted(episodes, key=lambda x: x[1])[:5]
print("Five largest Nifty drawdowns (peak -> trough): Nifty / trend / strategy return over the same window")
for trough, depth, s0 in episodes:
    peak = eq[:s0].index[-2] if len(eq[:s0]) > 1 else s0
    w = lambda x: (1 + x[(x.index > peak) & (x.index <= trough)]).prod() - 1
    print(f"  {peak.date()} -> {trough.date()}: Nifty {w(bh_n):+.1%}, trend {w(trend):+.1%}, strategy {w(dr_n):+.1%}")

# ---------------------------------------------------------------- 8. Exploratory
print("\n############ SECTION 8: EXPLORATORY (not used to select anything) ############")
grid = []
for thr in (20, 25, 30, 35):
    for ex in (40, 50, 60, 70):
        tn = trades("NIFTY", thr=thr, exit_thr=ex)
        ts = pooled(thr=thr, exit_thr=ex)
        grid.append(dict(entry=thr, exit=ex, nifty_N=len(tn), nifty_win=(tn.net > 0).mean(),
                         nifty_net=tn.net.mean(), stocks_N=len(ts), stocks_win=(ts.net > 0).mean(),
                         stocks_gross=ts.gross.mean(), stocks_net=ts.net.mean()))
grid = pd.DataFrame(grid)
print(grid.assign(**{c: (100 * grid[c]).round(3) for c in ["nifty_net", "stocks_gross", "stocks_net"]},
                  **{c: (100 * grid[c]).round(1) for c in ["nifty_win", "stocks_win"]}).to_string(index=False))
grid.to_csv(RES / "param_grid.csv", index=False)

print("\n--- Downside controls and variants (E1 unless stated) ---")
var = []
for label, kw in (("faithful", {}), ("10-day time stop", dict(time_stop=10)), ("3xATR close stop", dict(atr_stop=3.0)),
                  ("two declines", dict(falls=2))):
    tn = trades("NIFTY", **kw)
    ts = pooled(**kw)
    drn, _, _ = index_daily("NIFTY", tn, "close", E.COST["index"][0], E.START["NIFTY"])
    var.append(dict(variant=label, nifty_N=len(tn), nifty_net=tn.net.mean(), nifty_worst=tn.net.min(),
                    nifty_maxdd=E.perf(drn)["MaxDD"], stocks_N=len(ts), stocks_net=ts.net.mean(),
                    stocks_worst=ts.net.min(), stocks_p5=np.percentile(ts.net, 5)))
t2s = pooled(fill="open")
var.append(dict(variant="stocks E2 next open", stocks_N=len(t2s), stocks_net=t2s.net.mean(), stocks_worst=t2s.net.min(),
                stocks_p5=np.percentile(t2s.net, 5)))
var = pd.DataFrame(var)
print(var.assign(**{c: (100 * var[c]).round(3) for c in var.columns if c not in ("variant", "nifty_N", "stocks_N")})
      .to_string(index=False))
print(f"Stocks at 0.10% (futures route): net mean {pct(stk.gross.mean() - 0.0010)}, "
      f"CI ({pct(boot_ci_month(stk.assign(n2=stk.gross - 0.001), 'n2', 5)[0])}, "
      f"{pct(boot_ci_month(stk.assign(n2=stk.gross - 0.001), 'n2', 5)[1])})")
var.to_csv(RES / "variants.csv", index=False)

# ---------------------------------------------------------------- save
pd.DataFrame(rows).to_csv(RES / "summary.csv", index=False)
per.to_csv(RES / "per_stock.csv")
nifty.to_parquet(RES / "trades_nifty.parquet")
stk.to_parquet(RES / "trades_stocks.parquet")
pd.DataFrame({"strategy": dr_n, "buyhold": bh_n, "trend": trend.reindex(dr_n.index), "pos": pos_n}).to_parquet(
    RES / "daily_nifty.parquet")
pd.DataFrame({"strategy": dr_s, "buyhold_ew": bh_s, "exposure": ex_s}).to_parquet(RES / "daily_stocks.parquet")
np.save(RES / "null_nifty.npy", nm_nifty)
np.save(RES / "null_stocks.npy", nm_stk)
print("\nSTUDY TRSI DONE")
