"""Robustness checks on the only cells that looked better than random (shallow pullbacks, daily stocks),
plus NIFTY-alone headline metrics."""
import warnings
import numpy as np
import pandas as pd
from scipy.stats import binomtest
from engine import load, signals, run, daily, perf, X1, X2, XTREND, _run
from study import load_u, COST, TMAX, calibrate_p, HERE

warnings.filterwarnings("ignore")
N = 1000


def cell_null(data, entry, mode, cost, tf, period=None, seed=5):
    """Returns pooled real mean, pooled null means, and per-stock (real mean, null percentile)."""
    real_all, null_all, per = [], [[] for _ in range(N)], []
    for k, (s, d) in enumerate(data.items()):
        sg = signals(d)
        if period:
            m = ((d.date >= period[0]) & (d.date <= period[1])).values
            sg = {kk: v & m for kk, v in sg.items()}
        t, _ = run(d, sg[entry], mode, cost, tmax=TMAX[tf], stack=sg["stack"])
        if len(t) < 3:
            continue
        real_all.append(t.ret.values)
        p = calibrate_p(d, sg, mode, cost, TMAX[tf], len(t), seed + k)
        rng = np.random.default_rng(seed * 997 + k)
        A = (d.open.values, d.high.values, d.low.values, d.close.values, d.e20.values, d.e50.values, sg["stack"], d.atr.values, sg["stack"])
        sm = np.empty(N)
        for j in range(N):
            tn, _ = _run(*A, rng.random(len(d)), p, mode, 1, 2.0, 4.0, TMAX[tf], cost)
            null_all[j].append(tn[:, 4]); sm[j] = tn[:, 4].mean() if len(tn) else np.nan
        per.append((s, t.ret.mean(), np.nanmean(sm < t.ret.mean())))
    real = np.concatenate(real_all).mean()
    nm = np.array([np.concatenate(x).mean() for x in null_all])
    return real, nm, pd.DataFrame(per, columns=["sym", "mean", "pct"])


stk = load_u("STK", "1D")
c = COST["STK"][0]
print("=== Daily stocks: split-half and per-stock sign test (null = random entries in same uptrend, same exits/costs) ===")
for entry, mode, mname in [("T20", X1, "X1"), ("T20", X2, "X2"), ("ANY", X2, "X2"), ("T100", X1, "X1")]:
    for lab, per in [("2011-2018", ("2010-01-01", "2018-12-31")), ("2019-2026", ("2019-01-01", "2026-12-31")), ("full", None)]:
        real, nm, ps = cell_null(stk, entry, mode, c, "1D", per)
        k = int((ps.pct > 0.5).sum()); n = len(ps)
        pv = binomtest(k, n, 0.5, alternative="greater").pvalue
        print(f"{entry}x{mname} {lab}: pooled {real:.2%} vs null median {np.median(nm):.2%} -> pctile {np.mean(nm < real):.2f} | "
              f"stocks above own-null median {k}/{n} (sign-test p={pv:.3f})")

print("\n=== NIFTY 50 alone: headline metrics ===")
for tf in ["1D", "1H"]:
    d = load(str(HERE / "panel" / f"NIFTY_{tf}.parquet"), tf)
    sg = signals(d); start = d.date.iloc[300]
    ts, bs = run(d, sg["ANY"], X1, COST["IDX"][0], tmax=TMAX[tf], stack=sg["stack"])
    tt, bt = run(d, sg["stack"], XTREND, COST["IDX"][0], stack=sg["stack"])
    bh = d[d.date >= start].groupby("date").close.last().pct_change().fillna(0)
    nbars = (d.date >= start).sum()
    for name, r, expo, ntr in [("Buy & hold", bh, 1.0, 1), ("Trend filter only", daily(bt[bt.index >= start]), tt.bars.sum() / nbars, len(tt)),
                                ("EMA pullback ANYxX1", daily(bs[bs.index >= start]), ts.bars.sum() / nbars, len(ts))]:
        p = perf(r)
        print(f"{tf} {start.date()}->{d.date.iloc[-1].date()} {name:20s} CAGR={p['CAGR']:.1%} Vol={p['Vol']:.1%} Sharpe={p['Sharpe']:.2f} "
              f"MaxDD={p['MaxDD']:.1%} Exposure={expo:.0%} Trades={ntr}")
