"""VWAP + Keltner pullback study (pre-registered in vwap_keltner/PREREGISTRATION.md). 40 stocks, 5-min, intraday."""
from __future__ import annotations

import json, sys, time
from pathlib import Path

import numpy as np
import pandas as pd
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent / "ema_pullback"))  # shared engine + data panel

from engine import perf, trade_stats, cluster_boot_ci
from engine_vwap import load_vwap, signals_vwap, run_v, _run_v, always_long, A0, A1, A2, A3

HERE = Path(__file__).parent
DATA = HERE.parent / "ema_pullback"   # panel/ (5-minute parquet, not committed) and stock_keys.json
RES = HERE / "results"; RES.mkdir(exist_ok=True)
BASE, STRESS = 0.0010, 0.0020
N_NULL = int(sys.argv[1]) if __name__ == "__main__" and len(sys.argv) > 1 else 1000
SYMS = [s.replace("&", "_") for s in json.load(open(DATA / "stock_keys.json"))]


def load_all():
    data = {}
    for s in SYMS:
        p = DATA / "panel" / f"{s}_5m.parquet"
        if p.exists():
            data[s] = load_vwap(str(p))
    return data


def null_args(d, sg):
    n = len(d)
    return (sg["o"], sg["l"], sg["c"], sg["xline"], np.zeros(n, dtype=np.bool_), np.full(n, -1e18), sg["elig"],
            d.entry_ok.values, d.eod.values)


def calibrate(A, n, target, cost, seed):
    rng = np.random.default_rng(seed)
    elig = (A[6] & A[7]).sum()
    p = min(0.5, max(1e-5, 3 * target / max(elig, 1)))
    for _ in range(5):
        cnt = np.mean([len(_run_v(*A, rng.random(n), p, False, cost)) for _ in range(40)])
        p = float(np.clip(p * target / cnt, 1e-6, 0.95)) if cnt > 0 else min(0.9, p * 4)
    return p


def portfolio(T, dates_by_sym):
    """Equal capital per stock; a stock's daily return = sum of its trade returns that day (one position at a time)."""
    cols = []
    for s, dates in dates_by_sym.items():
        x = T[T.sym == s].groupby("entry_date").ret.sum()
        cols.append(x.reindex(dates).fillna(0).rename(s))
    return pd.concat(cols, axis=1).fillna(0).mean(axis=1)


def eval_cell(data, sigs, entry, direction, cost, use_stop=False, null=True, seed=11):
    trades = []
    sums = np.zeros((len(data), N_NULL)); cnts = np.zeros((len(data), N_NULL))
    for k, (s, d) in enumerate(data.items()):
        sg = sigs[(s, direction)]
        t = run_v(d, sg, entry, cost, use_stop=use_stop)
        t["sym"] = s; trades.append(t)
        if null and len(t):
            A = null_args(d, sg)
            p = calibrate(A, len(d), len(t), cost, seed + k)
            rng = np.random.default_rng(seed * 1000 + k)
            for j in range(N_NULL):
                tn = _run_v(*A, rng.random(len(d)), p, False, cost)
                sums[k, j] = tn[:, 4].sum(); cnts[k, j] = len(tn)
    T = pd.concat(trades, ignore_index=True)
    dates = {s: pd.Index(d.date[d.warm].unique()) for s, d in data.items()}
    port = portfolio(T, dates)
    res = dict(**trade_stats(T), **perf(port))
    res["Gross"] = T.gross.mean()
    res["CI_lo"], res["CI_hi"] = cluster_boot_ci(T)
    res["TradesPerStockDay"] = len(T) / sum(len(v) for v in dates.values())
    yr = T.groupby(pd.to_datetime(T.entry_date).dt.year).ret.mean()
    res["YearsPositive"] = int((yr > 0).sum()); res["Years"] = int(len(yr))
    nulls = None
    if null:
        nm = sums.sum(0) / np.maximum(cnts.sum(0), 1)
        res.update(Null_mean=nm.mean(), Null_p95=np.percentile(nm, 95), Pctile_vs_null=(nm < T.ret.mean()).mean(),
                   Null_trades=cnts.sum(0).mean())
        nulls = dict(pooled=nm, sums=sums, cnts=cnts, syms=list(data))
    return res, T, port, nulls


if __name__ == "__main__":
    t0 = time.time()
    data = load_all()
    print(f"{len(data)} stocks loaded [{time.time()-t0:.0f}s]", flush=True)
    sigs = {(s, dr): signals_vwap(d, dr) for s, d in data.items() for dr in (1, -1)}
    rows, keep, nulls = [], {}, {}
    # baseline: always long 09:30 -> 15:15
    for cost in (BASE, STRESS):
        AL = []
        for s, d in data.items():
            t = always_long(d, cost); t["sym"] = s; AL.append(t)
        T = pd.concat(AL, ignore_index=True)
        port = portfolio(T, {s: pd.Index(d.date[d.warm].unique()) for s, d in data.items()})
        r = dict(**trade_stats(T), **perf(port)); r["Gross"] = T.gross.mean(); r["CI_lo"], r["CI_hi"] = cluster_boot_ci(T)
        rows.append(dict(cell="AlwaysLong 09:30-15:15", direction=1, stop=False, cost=cost, **r)); keep[("AlwaysLong", cost)] = port
        if cost == BASE:
            T.to_parquet(RES / "trades_AlwaysLong.parquet")
    print(f"AlwaysLong: exp={rows[0]['Expectancy']:.4%} gross={rows[0]['Gross']:.4%} [{time.time()-t0:.0f}s]", flush=True)
    plan = [(dr, e, False, True) for dr in (1, -1) for e in (A0, A1, A2, A3)] + [(1, A3, True, False), (1, A2, True, False),
                                                                                  (-1, A3, True, False)]
    for dr, e, st, do_null in plan:
        name = f"{'Long' if dr == 1 else 'Short'} {e}{' +Stop' if st else ''}"
        r, T, port, nm = eval_cell(data, sigs, e, dr, BASE, use_stop=st, null=do_null)
        rows.append(dict(cell=name, direction=dr, stop=st, cost=BASE, **r)); keep[(name, BASE)] = port
        if nm is not None:
            nulls[name] = nm
        T.to_parquet(RES / f"trades_{name.replace(' ', '_').replace('+', '')}.parquet")
        rs, _, ports, _ = eval_cell(data, sigs, e, dr, STRESS, use_stop=st, null=False)
        rows.append(dict(cell=name + " @stress", direction=dr, stop=st, cost=STRESS, **rs)); keep[(name, STRESS)] = ports
        pv = f" pct_vs_null={r['Pctile_vs_null']:.3f} null={r['Null_mean']:.4%}" if do_null else ""
        print(f"{name}: N={r['N']} exp={r['Expectancy']:.4%} gross={r['Gross']:.4%} CI=({r['CI_lo']:.4%},{r['CI_hi']:.4%})"
              f"{pv} stress={rs['Expectancy']:.4%} yrs+={r['YearsPositive']}/{r['Years']} Sharpe={r['Sharpe']:.2f} "
              f"[{time.time()-t0:.0f}s]", flush=True)
    pd.DataFrame(rows).to_csv(RES / "grid_vwap.csv", index=False)
    pd.to_pickle(keep, RES / "daily_returns_vwap.pkl"); pd.to_pickle(nulls, RES / "nulls_vwap.pkl")
    print("STUDY VWAP DONE in", round(time.time() - t0), "s")
