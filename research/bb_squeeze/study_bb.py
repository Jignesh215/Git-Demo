"""Study (PLAN.md section 5): baseline, in-sample selection, out-of-sample test, Monte Carlo checks.

    python research/bb_squeeze/study_bb.py      (after search_bb.py)
        -> results/study.json, results/top10.csv, results/equity_*.csv, results/trades_*.csv, results/nulls.csv,
           results/params.csv
"""
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_bb as E  # noqa: E402

OUT, CACHE = HERE / "results", HERE.parent / "data_cache" / "bb_squeeze"
SEED, N_BOOT, BLOCK, N_NULL, BLOCKS = 20261217, 10_000, 20, 500, 16
STRESS = 0.0025                                   # 0.50 % per round trip
SHOW = ["net", "final", "cagr", "maxdd", "maxdd_rs", "sharpe6", "sharpe0", "trades", "win", "pf", "avg_trade_pct",
        "hold", "exposure", "long_net", "short_net", "n_long", "n_short", "stops"]


def version_of(row):
    v = {k: row[k] for k in E.KEYS}
    v = {k: (type(E.SPACE[k][0])(v[k]) if k != "q" else float(v[k])) for k in E.KEYS}
    v["stop"] = str(row["stop"])
    return v


def pick(metrics):
    return {k: (float(metrics[k]) if k in metrics else None) for k in SHOW}


def pbo(R, S=BLOCKS):
    """CSCV probability of backtest overfitting on daily log returns R (versions x days)."""
    V, D = R.shape
    bs = D // S
    R = R[:, D - bs * S:]
    blk = R.reshape(V, S, bs)
    mu, sq = blk.sum(2), (blk ** 2).sum(2)
    combos = np.array(list(itertools.combinations(range(S), S // 2)))
    M = np.zeros((len(combos), S))
    M[np.arange(len(combos))[:, None], combos] = 1
    half = bs * S / 2
    out = {}
    for name in ("mean log return", "Sharpe"):
        is_m, oos_m = (M @ mu.T) / half, ((1 - M) @ mu.T) / half
        if name == "Sharpe":
            is_s = np.sqrt(np.maximum((M @ sq.T) / half - is_m ** 2, 1e-18))
            oos_s = np.sqrt(np.maximum(((1 - M) @ sq.T) / half - oos_m ** 2, 1e-18))
            is_p, oos_p = is_m / is_s, oos_m / oos_s
        else:
            is_p, oos_p = is_m, oos_m
        best = is_p.argmax(1)
        ob = oos_p[np.arange(len(best)), best]
        rank = (oos_p < ob[:, None]).sum(1) + 1
        w = rank / (V + 1)
        lam = np.log(w / (1 - w))
        out[name] = dict(pbo=float((lam <= 0).mean()), median_oos_percentile=float(np.median(w)),
                         prob_oos_loss=float((oos_m[np.arange(len(best)), best] < 0).mean()),
                         splits=int(len(combos)), block_sessions=int(bs))
    return out


def stationary_bootstrap(r, n=N_BOOT, mean_block=BLOCK, seed=SEED):
    """Politis-Romano stationary bootstrap of daily simple returns -> final net profit and max drawdown per path."""
    rng = np.random.default_rng(seed)
    T, p = len(r), 1 / mean_block
    nets, dds = [], []
    for c0 in range(0, n, 1000):
        m = min(1000, n - c0)
        idx = np.empty((m, T), np.int64)
        idx[:, 0] = rng.integers(0, T, m)
        jump, fresh = rng.random((m, T)) < p, rng.integers(0, T, (m, T))
        for t in range(1, T):
            idx[:, t] = np.where(jump[:, t], fresh[:, t], (idx[:, t - 1] + 1) % T)
        path = E.CAPITAL * np.cumprod(1 + r[idx], axis=1)
        full = np.hstack([np.full((m, 1), E.CAPITAL), path])
        nets.append(path[:, -1] - E.CAPITAL)
        dds.append((full / np.maximum.accumulate(full, axis=1) - 1).min(1))
    nets, dds = np.concatenate(nets), np.concatenate(dds)
    q = [5, 25, 50, 75, 95]
    return dict(net_pct=dict(zip(q, np.percentile(nets, q).tolist())), maxdd_pct=dict(zip(q, np.percentile(dds, q)
                .tolist())), prob_loss=float((nets < 0).mean()), prob_dd_worse_30=float((dds < -0.30).mean()),
                paths=n, mean_block=mean_block), nets, dds


def null_runs(cache, v, real, start, end, strict, n=N_NULL):
    T = len(cache.cal)
    nl, ns = np.zeros(T, np.int64), np.zeros(T, np.int64)
    np.add.at(nl, real.entry_row[real.side == 1].to_numpy(), 1)
    np.add.at(ns, real.entry_row[real.side == -1].to_numpy(), 1)
    has = ~np.isnan(cache.C)
    liq = cache.unpack(cache.liq.astype(float), fill=0.0).astype(bool)
    el = es = liq & has
    if strict:
        mid = cache.midcal[v["n"]]
        with np.errstate(invalid="ignore"):
            el, es = el & (cache.C > mid), es & (cache.C < mid)
    out = []
    for s in range(1, n + 1):
        r = E.run(cache, v, start, end, null=dict(n_long=nl, n_short=ns, elig_long=el, elig_short=es, seed=s))
        out.append((r["eq"][-1] - E.CAPITAL, E.max_drawdown(r["eq"])[0], len(r["trades"])))
    return np.array(out)


def equal_weight(cache, start, end):
    """Context benchmark (not pre-registered): equal weight in every liquid stock, rebalanced daily, no costs."""
    C = cache.C
    liq = cache.unpack(cache.liq.astype(float), fill=0.0).astype(bool)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = C[1:] / C[:-1] - 1
    ok = liq[:-1] & ~np.isnan(r)
    daily = np.where(ok, r, 0).sum(1) / np.maximum(ok.sum(1), 1)
    eq = E.CAPITAL * np.cumprod(1 + daily[start - 1:end])
    years = (cache.cal[end] - cache.cal[start - 1]).days / 365.25
    dd, dd_rs = E.max_drawdown(eq)
    return dict(net=float(eq[-1] - E.CAPITAL), cagr=float((eq[-1] / E.CAPITAL) ** (1 / years) - 1), maxdd=float(dd),
                maxdd_rs=float(dd_rs)), eq


def main():
    cache = E.Cache()
    pr = E.periods(cache)
    pr["FULL"] = (pr["IS"][0], pr["OOS"][1])
    df = pd.read_csv(OUT / "search.csv")
    base_row, srch = df[df.id == -1].iloc[0], df[df.id != -1].reset_index(drop=True)
    res = dict(grid_size=E.GRID_SIZE, versions=len(srch), periods={k: [str(cache.cal[a].date()), str(cache.cal[b]
                                                                                                      .date())]
                                                                  for k, (a, b) in pr.items()})

    # ---- selection -------------------------------------------------------------------------------------------------
    ok = (srch.IS_maxdd > -0.30) & (srch.IS_trades >= 200) & (srch.IS_pf > 1)
    elig = srch[ok].sort_values("IS_cagr", ascending=False)
    best_row = elig.iloc[0]
    hind_row = srch.sort_values("OOS_cagr", ascending=False).iloc[0]
    res["eligible"] = int(ok.sum())
    versions = {"baseline": E.BASELINE, "best": version_of(best_row), "hindsight": version_of(hind_row)}
    res["labels"] = {k: E.label(v) for k, v in versions.items()}
    res["ids"] = {"best": int(best_row.id), "hindsight": int(hind_row.id)}

    # ---- full runs for the three named versions --------------------------------------------------------------------
    eqs = {}
    for name, v in versions.items():
        cands = E.candidates(cache, v)
        for per, (a, b) in pr.items():
            for cost, tag in ((E.COST, ""), (STRESS, "_stress")):
                if tag and (per not in ("IS", "OOS") or name == "hindsight"):
                    continue
                r = E.run(cache, v, a, b, cost=cost, cands=cands)
                res.setdefault(name, {})[per + tag] = pick(E.metrics(cache, r))
                if not tag:
                    eqs[(name, per)] = r
                    if per in ("OOS", "FULL") and name != "hindsight":
                        t = r["trades"].copy()
                        t.insert(0, "stock", cache.names[t.col])
                        t["side"] = t.side.map({1: "long", -1: "short"})
                        t["signal_date"] = cache.cal[t.entry_row - 1].date
                        t["entry_date"], t["exit_date"] = cache.cal[t.entry_row].date, cache.cal[t.exit_row].date
                        t["exit_reason"] = t.why.map(E.REASONS)
                        t["ret_pct"] = 100 * t.pnl / (t.qty * t.entry)
                        t[["stock", "side", "signal_date", "entry_date", "entry", "exit_date", "exit", "qty", "pnl",
                           "ret_pct", "exit_reason"]].round(4).to_csv(OUT / f"trades_{name}_{per}.csv", index=False)
    for per, (a, b) in pr.items():
        nb = E.nifty_bh(cache, a, b)
        res.setdefault("nifty", {})[per] = {k: float(nb[k]) for k in ("net", "final", "cagr", "maxdd", "maxdd_rs",
                                                                       "sharpe0")}
        eqs[("nifty", per)] = dict(eq=nb["eq"])
        ew, eq_ew = equal_weight(cache, a, b)
        res.setdefault("equal_weight_universe", {})[per] = ew
        eqs[("ew", per)] = dict(eq=eq_ew)
    for per in ("IS", "OOS", "FULL"):
        a, b = pr[per]
        frame = pd.DataFrame({"date": cache.cal[a:b + 1].date})
        for name in ("best", "baseline", "hindsight", "nifty", "ew"):
            frame[name] = eqs[(name, per)]["eq"]
        frame.round(2).to_csv(OUT / f"equity_{per}.csv", index=False)

    # ---- top 10 in-sample and the whole search -----------------------------------------------------------------------
    cols = ["id", *E.KEYS, "IS_cagr", "IS_maxdd", "IS_trades", "IS_pf", "OOS_net", "OOS_cagr", "OOS_maxdd",
            "OOS_maxdd_rs", "OOS_trades", "OOS_pf", "OOS_win", "LAST2_net", "LAST2_maxdd"]
    elig.head(10)[cols].to_csv(OUT / "top10.csv", index=False, float_format="%.6g")
    top = elig.head(10)
    res["top10"] = dict(oos_net_median=float(top.OOS_net.median()), oos_profitable=int((top.OOS_net > 0).sum()),
                        oos_cagr_median=float(top.OOS_cagr.median()), last2_profitable=int((top.LAST2_net > 0).sum()))
    res["search"] = dict(
        oos_profitable_share=float((srch.OOS_net > 0).mean()), oos_cagr_median=float(srch.OOS_cagr.median()),
        is_profitable_share=float((srch.IS_net > 0).mean()), is_cagr_median=float(srch.IS_cagr.median()),
        spearman_is_oos=float(srch[["IS_cagr", "OOS_cagr"]].corr("spearman").iloc[0, 1]),
        beat_nifty_oos_share=float((srch.OOS_cagr > res["nifty"]["OOS"]["cagr"]).mean()),
        best_rank_oos=int((srch.OOS_cagr > best_row.OOS_cagr).sum()) + 1,
        by_side={s: dict(n=int((g := srch[srch.side == s]).shape[0]), oos_profitable=float((g.OOS_net > 0).mean()),
                         oos_cagr_median=float(g.OOS_cagr.median()), is_cagr_median=float(g.IS_cagr.median()))
                 for s in E.SPACE["side"]})
    prm = []
    for k in E.KEYS:
        for val, g in srch.groupby(k):
            prm.append(dict(param=k, value=str(val), n=len(g), is_cagr_median=g.IS_cagr.median(),
                            oos_cagr_median=g.OOS_cagr.median(), oos_profitable=(g.OOS_net > 0).mean()))
    pd.DataFrame(prm).to_csv(OUT / "params.csv", index=False, float_format="%.5g")

    # ---- Monte Carlo checks on the chosen version --------------------------------------------------------------------
    z = np.load(CACHE / "returns.npz")
    R = z["rets"][z["ids"] != -1]
    res["pbo"] = pbo(R)
    r_oos = eqs[("best", "OOS")]["eq"]
    r_oos = np.concatenate([[E.CAPITAL], r_oos])
    r_oos = r_oos[1:] / r_oos[:-1] - 1
    res["bootstrap_best_oos"], b_net, b_dd = stationary_bootstrap(r_oos)
    rb = np.concatenate([[E.CAPITAL], eqs[("baseline", "OOS")]["eq"]])
    res["bootstrap_baseline_oos"], bb_net, bb_dd = stationary_bootstrap(rb[1:] / rb[:-1] - 1)
    nulls = {}
    for name in ("best", "baseline"):
        v, real = versions[name], eqs[(name, "OOS")]["trades"]
        actual = res[name]["OOS"]["net"]
        for strict in (False, True):
            arr = null_runs(cache, v, real, *pr["OOS"], strict)
            key = f"{name}_{'strict' if strict else 'preregistered'}"
            nulls[key] = arr
            res.setdefault("nulls", {})[key] = dict(
                runs=len(arr), net_mean=float(arr[:, 0].mean()), net_p5=float(np.percentile(arr[:, 0], 5)),
                net_p50=float(np.percentile(arr[:, 0], 50)), net_p95=float(np.percentile(arr[:, 0], 95)),
                maxdd_median=float(np.median(arr[:, 1])), trades_median=float(np.median(arr[:, 2])),
                actual=actual, actual_percentile=float((arr[:, 0] < actual).mean()))
    pd.DataFrame({k: v[:, 0] for k, v in nulls.items()}).round(2).to_csv(OUT / "nulls.csv", index=False)
    pd.DataFrame(dict(best_net=b_net, best_maxdd=b_dd, baseline_net=bb_net, baseline_maxdd=bb_dd)).round(5).to_csv(
        OUT / "bootstrap.csv", index=False)

    # ---- verdict (PLAN.md section 5) ---------------------------------------------------------------------------------
    nb = res["nulls"]["best_preregistered"]
    tests = dict(oos_profit=res["best"]["OOS"]["net"] > 0,
                 bootstrap_p5_positive=res["bootstrap_best_oos"]["net_pct"][5] > 0,
                 beats_null_p95=res["best"]["OOS"]["net"] > nb["net_p95"],
                 pbo_below_half=res["pbo"]["mean log return"]["pbo"] < 0.5)
    res["verdict"] = dict(tests={k: bool(v) for k, v in tests.items()}, works_out_of_sample=bool(all(tests.values())))
    res["verdict"]["beats_strict_null_p95"] = bool(res["best"]["OOS"]["net"] > res["nulls"]["best_strict"]["net_p95"])
    res["verdict"]["beats_nifty_oos"] = bool(res["best"]["OOS"]["cagr"] > res["nifty"]["OOS"]["cagr"])
    with open(OUT / "study.json", "w") as f:
        json.dump(res, f, indent=1, default=float)
    print(json.dumps({k: res[k] for k in ("labels", "verdict", "pbo", "bootstrap_best_oos", "nulls", "top10")},
                     indent=1, default=float))
    for name in ("baseline", "best", "hindsight", "nifty", "equal_weight_universe"):
        print(name, {p: {k: round(v, 4) if isinstance(v, float) else v for k, v in m.items() if k in
                         ("net", "cagr", "maxdd", "maxdd_rs", "trades", "win", "pf", "sharpe6")}
                     for p, m in res[name].items()})


if __name__ == "__main__":
    main()
