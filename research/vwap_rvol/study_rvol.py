"""VWAP + RVOL base study (pre-registered): 40 stocks, 5-minute, intraday. Usage: python3 study_rvol.py [n_null]"""
from __future__ import annotations

import json, sys, time

import numpy as np
import pandas as pd

from engine_rvol import HERE, DATA, OOS_START, load_nifty, load_rvol, signals_rvol, run_r, arrays, _run_r
from engine import perf, trade_stats, cluster_boot_ci        # ema_pullback/engine.py (path set by engine_rvol)

RES = HERE / "results"; RES.mkdir(exist_ok=True)
BASE, STRESS = 0.0010, 0.0020
N_NULL = 1000
SYMS = [s.replace("&", "_") for s in json.load(open(DATA / "stock_keys.json"))]


def load_all():
    nifty = load_nifty()
    data = {s: load_rvol(s, nifty) for s in SYMS}
    sigs = {(s, dr): signals_rvol(d, dr) for s, d in data.items() for dr in (1, -1)}
    return data, sigs


def calibrate(A, X, n, target, cost, seed):
    rng = np.random.default_rng(seed)
    elig = (A[7] & A[8]).sum()
    p = min(0.5, max(1e-5, 3 * target / max(elig, 1)))
    for _ in range(5):
        cnt = np.mean([len(_run_r(*A, rng.random(n), p, *X, cost)) for _ in range(40)])
        p = float(np.clip(p * target / cnt, 1e-6, 0.95)) if cnt > 0 else min(0.9, p * 4)
    return p


def portfolio(T, data):
    cols = []
    for s, d in data.items():
        dates = pd.Index(d.date[d.warm].unique())
        x = T[T.sym == s].groupby("entry_date").ret.sum() if len(T) else pd.Series(dtype=float)
        cols.append(x.reindex(dates).fillna(0).rename(s))
    return pd.concat(cols, axis=1).fillna(0).mean(axis=1)


def stats(T, data=None):
    r = dict(**trade_stats(T))
    if len(T) == 0:
        return r
    r["Gross"] = T.gross.mean()
    r["CI_lo"], r["CI_hi"] = cluster_boot_ci(T)
    yr = T.groupby(pd.to_datetime(T.entry_date).dt.year).ret.mean()
    r["YearsPositive"], r["Years"] = int((yr > 0).sum()), int(len(yr))
    if data is not None:
        r.update(perf(portfolio(T, data)))
    return r


def trades_for(data, sigs, dr, sig_fn, ex, cost):
    out = []
    for s, d in data.items():
        sg = sigs[(s, dr)]
        t = run_r(d, sg, sig_fn(sg), ex, cost); t["sym"] = s; out.append(t)
    return pd.concat(out, ignore_index=True)


def null_means(data, sigs, dr, T, ex, cost, elig_fn, seed=11, n_null=N_NULL, oos_only=False):
    """Pooled mean net return of each random-entry run (trade count matched per stock on the full sample)."""
    sums = np.zeros(n_null); cnts = np.zeros(n_null)
    counts = T.groupby("sym").size()
    for k, (s, d) in enumerate(data.items()):
        if counts.get(s, 0) == 0:
            continue
        sg = sigs[(s, dr)]
        A, X = arrays(d, sg, np.zeros(len(d), dtype=bool), ex, elig=elig_fn(sg))
        p = calibrate(A, X, len(d), counts[s], cost, seed + k)
        rng = np.random.default_rng(seed * 1000 + k)
        oos = (d.date >= OOS_START).values
        for j in range(n_null):
            tn = _run_r(*A, rng.random(len(d)), p, *X, cost)
            if oos_only:
                tn = tn[oos[tn[:, 0].astype(np.int64)]]
            sums[j] += tn[:, 4].sum(); cnts[j] += len(tn)
    return sums / np.maximum(cnts, 1)


if __name__ == "__main__":
    N_NULL = int(sys.argv[1]) if len(sys.argv) > 1 else N_NULL
    t0 = time.time()
    data, sigs = load_all()
    print(f"{len(data)} stocks loaded [{time.time()-t0:.0f}s]", flush=True)
    rows, nulls, keep = [], {}, {}
    plan = [(dr, arm, ex, ex == "X1") for dr in (1, -1) for arm in ("R0", "R1", "R1low") for ex in ("X1", "X2", "X3")
            if ex == "X1" or arm == "R1"]
    for dr, arm, ex, do_null in plan:
        name = f"{'Long' if dr == 1 else 'Short'} {arm} {ex}"
        T = trades_for(data, sigs, dr, lambda sg: sg[arm], ex, BASE); T["side"] = dr
        r = stats(T, data)
        if do_null:
            nm = null_means(data, sigs, dr, T, ex, BASE, lambda sg: sg["state"], n_null=N_NULL)
            r.update(Null_mean=nm.mean(), Pctile_vs_null=(nm < T.ret.mean()).mean()); nulls[name] = nm
        Ts = trades_for(data, sigs, dr, lambda sg: sg[arm], ex, STRESS)
        rs = stats(Ts)
        rows.append(dict(cell=name, cost=BASE, **r)); rows.append(dict(cell=name + " @stress", cost=STRESS, **rs))
        keep[name] = portfolio(T, data)
        T.to_parquet(RES / f"trades_{name.replace(' ', '_')}.parquet")
        pv = f" pct_vs_null={r['Pctile_vs_null']:.3f} null={r['Null_mean']:.4%}" if do_null else ""
        print(f"{name}: N={r['N']} win={r['WinRate']:.3f} gross={r['Gross']:.4%} net={r['Expectancy']:.4%} "
              f"CI=({r['CI_lo']:.4%},{r['CI_hi']:.4%}){pv} stress={rs['Expectancy']:.4%} yrs+={r['YearsPositive']}/{r['Years']} "
              f"Sharpe={r['Sharpe']:.2f} [{time.time()-t0:.0f}s]", flush=True)
    pd.DataFrame(rows).to_csv(RES / "grid_rvol.csv", index=False)
    pd.to_pickle(nulls, RES / "nulls_rvol.pkl"); pd.to_pickle(keep, RES / "daily_returns_rvol.pkl")
    print("STUDY RVOL DONE in", round(time.time() - t0), "s")
