"""Pre-registered 15-minute intraday study (see PREREGISTRATION_15M_INTRADAY.md)."""
import json, sys, time, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from engine_intraday import load15, load5, signals15, run15, _run_id, X1, X2, XTREND, XDRIFT
from engine import daily, perf, trade_stats, cluster_boot_ci

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
TF = sys.argv[sys.argv.index("--tf") + 1] if "--tf" in sys.argv else "15m"      # "15m" (default) or "5m"
LOADER = {"15m": load15, "5m": load5}[TF]
RES = HERE / f"results_{TF}"; RES.mkdir(exist_ok=True)
STOCKS = [s.replace("&", "_") for s in json.load(open(HERE / "stock_keys.json"))]
UNIV = {"IDX": ["NIFTY", "BANKNIFTY"], "STK": STOCKS}
COST = {"IDX": (0.0005, 0.0010), "STK": (0.0010, 0.0020)}
ENTRIES, EXITS = ["ANY", "T20", "T50", "T100"], {"X1": X1, "X2": X2}
N_NULL = 1000


def load_u(u):
    return {s: LOADER(str(HERE / "panel" / f"{s}_{TF}.parquet")) for s in UNIV[u]}


def args(d, sg, sig):
    return (d.open.values, d.high.values, d.low.values, d.close.values, d.e20.values, d.e50.values, sg["stack"],
            d.atr.values, sig, d.entry_ok.values, d.eod.values)


def calibrate(d, sg, mode, cost, direction, target, seed):
    rng = np.random.default_rng(seed)
    elig = (sg["stack"] & d.entry_ok.values).sum()
    p = min(0.5, max(1e-4, 3 * target / max(elig, 1)))
    A = args(d, sg, sg["stack"])
    for _ in range(4):
        cnt = np.mean([len(_run_id(*A, rng.random(len(d)), p, mode, direction, 2.0, 4.0, cost)[0]) for _ in range(60)])
        p = float(np.clip(p * target / cnt, 1e-5, 0.95)) if cnt > 0 else min(0.9, p * 4)
    return p


def eval_cell(data, entry, mode, cost, direction=1, null=True, seed=11):
    trades, dr = [], []
    null_tr = [[] for _ in range(N_NULL)]
    for k, (s, d) in enumerate(data.items()):
        sg = signals15(d, direction)
        t, bar = run15(d, sg[entry], mode, cost, direction=direction, stack=sg["stack"])
        t["sym"] = s; trades.append(t)
        start = d.date.iloc[300]
        dr.append(daily(bar[bar.index >= start]).rename(s))
        if null and len(t):
            p = calibrate(d, sg, mode, cost, direction, len(t), seed + k)
            rng = np.random.default_rng(seed * 1000 + k)
            A = args(d, sg, sg["stack"])
            for j in range(N_NULL):
                tn, _ = _run_id(*A, rng.random(len(d)), p, mode, direction, 2.0, 4.0, cost)
                null_tr[j].append(tn[:, 4])
    T = pd.concat(trades, ignore_index=True)
    port = pd.concat(dr, axis=1).fillna(0).mean(axis=1)
    res = dict(**trade_stats(T), **perf(port))
    res["CI_lo"], res["CI_hi"] = cluster_boot_ci(T)
    res["TradesPerDay"] = len(T) / port.shape[0] / len(data)
    if null:
        nm = np.array([np.concatenate(x).mean() for x in null_tr])
        res.update(Null_mean=nm.mean(), Pctile_vs_null=(nm < T.ret.mean()).mean())
    return res, T, port, (nm if null else None)


if __name__ == "__main__":
    t0 = time.time(); rows, keep, nulls = [], {}, {}
    for u in ["IDX", "STK"]:
        data = load_u(u); base, stress = COST[u]
        # baselines
        for name, mode, key in [("TrendOnly-intraday", XTREND, "stack"), ("AlwaysLong-intraday", XDRIFT, "open_bar")]:
            r, T, port, _ = eval_cell(data, key, mode, base, null=False)
            rows.append(dict(univ=u, entry=name, exit="-", cost=base, **r)); keep[(u, name)] = port
            T.to_parquet(RES / f"trades_{u}_{name}.parquet")
        for direction, dname in [(1, ""), (-1, "-MirrorShort")]:
            entries = ENTRIES if direction == 1 else ["ANY"]
            exits = EXITS if direction == 1 else {"X1": X1}
            for entry in entries:
                for x, mode in exits.items():
                    r, T, port, nm = eval_cell(data, entry, mode, base, direction=direction, null=True)
                    rows.append(dict(univ=u, entry=entry + dname, exit=x, cost=base, **r))
                    keep[(u, entry + dname, x)] = port; nulls[(u, entry + dname, x)] = nm
                    T.to_parquet(RES / f"trades_{u}_{entry}{dname}_{x}.parquet")
                    rs, _, ports, _ = eval_cell(data, entry, mode, stress, direction=direction, null=False)
                    rows.append(dict(univ=u, entry=entry + dname + "@stress", exit=x, cost=stress, **rs))
                    keep[(u, entry + dname + "@stress", x)] = ports
                    print(f"{u} {entry}{dname} {x}: N={r['N']} exp={r['Expectancy']:.4%} CI=({r['CI_lo']:.4%},{r['CI_hi']:.4%}) "
                          f"pct_vs_null={r['Pctile_vs_null']:.2f} stress_exp={rs['Expectancy']:.4%} Sharpe={r['Sharpe']:.2f} [{time.time()-t0:.0f}s]", flush=True)
    pd.DataFrame(rows).to_csv(RES / f"grid_{TF}.csv", index=False)
    pd.to_pickle(keep, RES / f"daily_returns_{TF}.pkl"); pd.to_pickle(nulls, RES / f"nulls_{TF}.pkl")
    print(f"STUDY {TF} DONE in", round(time.time() - t0), "s")
