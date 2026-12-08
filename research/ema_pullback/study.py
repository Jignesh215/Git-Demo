"""Run the pre-registered EMA 20/50/100 pullback study. Outputs CSV/markdown into ./results."""
import json, time, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from engine import load, signals, run, daily, perf, trade_stats, cluster_boot_ci, X1, X2, XTREND, _run

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
RES = HERE / "results"; RES.mkdir(exist_ok=True)
STOCKS = [s.replace("&", "_") for s in json.load(open(HERE / "stock_keys.json"))]
UNIV = {"IDX": ["NIFTY", "BANKNIFTY"], "STK": STOCKS}
COST = {"IDX": (0.0005, 0.0010), "STK": (0.0010, 0.0025)}
TMAX = {"1H": 35, "1D": 20}
ENTRIES, EXITS = ["ANY", "T20", "T50", "T100"], {"X1": X1, "X2": X2}
N_NULL = 1000


def load_u(u, tf):
    out = {}
    for s in UNIV[u]:
        f = HERE / "panel" / f"{s}_{tf}.parquet"
        if tf == "1D" and u == "STK":
            out[s] = load(str(f), tf, start="2010-01-01", min_px=10.0)
        else:
            out[s] = load(str(f), tf)
    return out


def calibrate_p(d, sg, mode, cost, tmax, target, seed):
    rng = np.random.default_rng(seed)
    p = min(0.5, max(1e-4, target / max(sg["stack"].sum(), 1) * 3))
    for _ in range(4):
        cnt = np.mean([len(run(d, sg["stack"], mode, cost, tmax=tmax, stack=sg["stack"], rnd=rng.random(len(d)), p=p)[0])
                       for _ in range(60)])
        if cnt == 0:
            p = min(0.9, p * 4); continue
        p = float(np.clip(p * target / cnt, 1e-5, 0.95))
    return p


def eval_cell(data, u, tf, entry, xname, cost, null=True, direction=1, seed=11):
    mode, tmax = EXITS[xname], TMAX[tf]
    trades, dr, null_means, null_sums, null_n = [], [], np.zeros(N_NULL), np.zeros(N_NULL), np.zeros(N_NULL)
    null_tr = [[] for _ in range(N_NULL)]
    exposure = []
    for k, (s, d) in enumerate(data.items()):
        sg = signals(d, direction)
        t, bar = run(d, sg[entry], mode, cost, direction=direction, tmax=tmax, stack=sg["stack"])
        t["sym"] = s; trades.append(t)
        start = d.date.iloc[300]
        b = bar[bar.index >= start]
        dr.append(daily(b).rename(s))
        exposure.append(t.bars.sum() / max((d.date >= start).sum(), 1))
        if null and len(t) > 0:
            p = calibrate_p(d, sg, mode, cost, tmax, len(t), seed + k)
            rng = np.random.default_rng(seed * 1000 + k)
            A = (d.open.values, d.high.values, d.low.values, d.close.values, d.e20.values, d.e50.values,
                 sg["stack"], d.atr.values, sg["stack"])
            for j in range(N_NULL):
                tn, _ = _run(*A, rng.random(len(d)), p, mode, direction, 2.0, 4.0, tmax, cost)
                null_tr[j].append(tn[:, 4])
    T = pd.concat(trades, ignore_index=True)
    port = pd.concat(dr, axis=1).fillna(0).mean(axis=1)   # equal-weight sleeves, flat sleeves earn 0
    res = dict(univ=u, tf=tf, entry=entry, exit=xname, cost=cost, **trade_stats(T), **perf(port),
               Exposure=float(np.mean(exposure)))
    lo, hi = cluster_boot_ci(T)
    res.update(CI_lo=lo, CI_hi=hi)
    if null:
        nm = np.array([np.concatenate(x).mean() if sum(len(y) for y in x) else np.nan for x in null_tr])
        nn = np.array([sum(len(y) for y in x) for x in null_tr])
        res.update(Null_mean=np.nanmean(nm), Null_p95=np.nanpercentile(nm, 95), Null_N=nn.mean(),
                   Pctile_vs_null=(nm < T.ret.mean()).mean())
    return res, T, port


def baselines(data, u, tf, cost):
    bh, tro = [], []
    for s, d in data.items():
        start = d.date.iloc[300]
        dd = d[d.date >= start]
        r = dd.groupby("date").close.last().pct_change().fillna(0)
        bh.append(r.rename(s))
        sg = signals(d)
        _, bar = run(d, sg["stack"], XTREND, cost, stack=sg["stack"])
        tro.append(daily(bar[bar.index >= start]).rename(s))
    BH = pd.concat(bh, axis=1).fillna(0).mean(axis=1)
    TO = pd.concat(tro, axis=1).fillna(0).mean(axis=1)
    return BH, TO


if __name__ == "__main__":
    t0 = time.time()
    rows, keep = [], {}
    for tf in ["1H", "1D"]:
        for u in ["IDX", "STK"]:
            data = load_u(u, tf)
            base, stress = COST[u]
            BH, TO = baselines(data, u, tf, base)
            keep[(u, tf, "BH")] = BH; keep[(u, tf, "TrendOnly")] = TO
            rows.append(dict(univ=u, tf=tf, entry="B&H", exit="-", cost=0, **perf(BH), Exposure=1.0))
            rows.append(dict(univ=u, tf=tf, entry="TrendOnly", exit="stack", cost=base, **perf(TO)))
            for entry in ENTRIES:
                for x in EXITS:
                    r, T, port = eval_cell(data, u, tf, entry, x, base, null=True)
                    rows.append(r); keep[(u, tf, entry, x)] = port
                    T.to_parquet(RES / f"trades_{u}_{tf}_{entry}_{x}.parquet")
                    rs, _, _ = eval_cell(data, u, tf, entry, x, stress, null=False)
                    rs["entry"] = entry + "@stress"; rows.append(rs)
                    print(f"{tf} {u} {entry} {x}: N={r['N']} exp={r['Expectancy']:.4%} CI=({r['CI_lo']:.4%},{r['CI_hi']:.4%}) "
                          f"pct_vs_null={r.get('Pctile_vs_null', np.nan):.2f} Sharpe={r['Sharpe']:.2f} [{time.time()-t0:.0f}s]", flush=True)
            # mirrored short diagnostic on the primary spec
            r, T, port = eval_cell(data, u, tf, "ANY", "X1", base, null=True, direction=-1)
            r["entry"] = "ANY-MirrorShort"; rows.append(r); keep[(u, tf, "MirrorShort")] = port
            print(f"{tf} {u} MIRROR SHORT: N={r['N']} exp={r['Expectancy']:.4%} pct_vs_null={r['Pctile_vs_null']:.2f}", flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(RES / "grid.csv", index=False)
    pd.to_pickle(keep, RES / "daily_returns.pkl")
    print("done in", round(time.time() - t0), "s")
