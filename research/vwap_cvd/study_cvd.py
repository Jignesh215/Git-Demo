"""VWAP + estimated-CVD breakout study (pre-registered). Usage: python3 study_cvd.py [n_null]"""
from __future__ import annotations

import json, sys, time
import numpy as np
import pandas as pd
import statsmodels.api as sm

from engine_cvd import HERE, DATA, OOS_START, load_cvd, signals_cvd, run_c, breakout_events, _run_r
from study_rvol import calibrate, stats, portfolio            # validated helpers from ../vwap_rvol

RES = HERE / "results"; RES.mkdir(exist_ok=True)
BASE, STRESS = 0.0010, 0.0020
SYMS = [s.replace("&", "_") for s in json.load(open(DATA / "stock_keys.json"))]


def null_means(data, sigs, dr, T, arm, ex, cost, n_null, seed=11):
    sums = np.zeros(n_null); cnts = np.zeros(n_null)
    counts = T.groupby("sym").size()
    for k, (s, d) in enumerate(data.items()):
        if counts.get(s, 0) == 0:
            continue
        sg = sigs[(s, dr)]
        _, A, X = run_c(d, sg, sg[arm], ex, cost)
        p = calibrate(A, X, len(d), counts[s], cost, seed + k)
        rng = np.random.default_rng(seed * 1000 + k)
        for j in range(n_null):
            tn = _run_r(*A, rng.random(len(d)), p, *X, cost)
            sums[j] += tn[:, 4].sum(); cnts[j] += len(tn)
    return sums / np.maximum(cnts, 1)


def clustered_ols(df, y, xs):
    x = df[xs].copy()
    x = (x - x.mean()) / x.std()                                    # standardised: coefficient = effect of 1 sd
    X = sm.add_constant(x)
    groups = pd.factorize(pd.to_datetime(df.date).dt.to_period("M"))[0]
    return sm.OLS(df[y], X).fit(cov_type="cluster", cov_kwds={"groups": groups})


if __name__ == "__main__":
    n_null = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    t0 = time.time()
    data = {s: load_cvd(s) for s in SYMS}
    sigs = {(s, dr): signals_cvd(d, dr) for s, d in data.items() for dr in (1, -1)}
    print(f"{len(data)} stocks [{time.time()-t0:.0f}s]", flush=True)
    rows, nulls, keep = [], {}, {}
    plan = [(dr, arm, ex) for dr in (1, -1) for arm in ("C0", "C1", "C1clv", "C1opp") for ex in ("X1", "X2", "X4")
            if ex == "X1" or arm == "C1"]
    for dr, arm, ex in plan:
        name = f"{'Long' if dr == 1 else 'Short'} {arm} {ex}"
        parts = []
        for s, d in data.items():
            t, _, _ = run_c(d, sigs[(s, dr)], sigs[(s, dr)][arm], ex, BASE); t["sym"] = s; parts.append(t)
        T = pd.concat(parts, ignore_index=True)
        r = stats(T, data)
        nm = null_means(data, sigs, dr, T, arm, ex, BASE, n_null)
        r.update(Null_mean=nm.mean(), Pctile_vs_null=(nm < T.ret.mean()).mean()); nulls[name] = nm
        isx = pd.to_datetime(T.entry_date) < OOS_START
        r.update(IS_net=T.ret[isx].mean(), OOS_net=T.ret[~isx].mean(), IS_gross=T.gross[isx].mean(), OOS_gross=T.gross[~isx].mean())
        stress_net = r["Expectancy"] - (STRESS - BASE)                  # fixed per-trade cost: same trades, +0.10 %
        rows.append(dict(cell=name, cost=BASE, Stress_net=stress_net, **r))
        keep[name] = portfolio(T, data); T.to_parquet(RES / f"trades_{name.replace(' ', '_')}.parquet")
        print(f"{name}: N={r['N']} win={r['WinRate']:.3f} gross={r['Gross']:.4%} net={r['Expectancy']:.4%} "
              f"CI=({r['CI_lo']:.4%},{r['CI_hi']:.4%}) pct_vs_null={r['Pctile_vs_null']:.3f} null={r['Null_mean']:.4%} "
              f"stress={stress_net:.4%} yrs+={r['YearsPositive']}/{r['Years']} IS/OOS gross={r['IS_gross']:.4%}/{r['OOS_gross']:.4%} "
              f"[{time.time()-t0:.0f}s]", flush=True)
    pd.DataFrame(rows).to_csv(RES / "grid_cvd.csv", index=False)
    pd.to_pickle(nulls, RES / "nulls_cvd.pkl"); pd.to_pickle(keep, RES / "daily_returns_cvd.pkl")
    # ---- information test --------------------------------------------------------------------------------------
    ev = pd.concat([breakout_events(d, sigs[(s, dr)], dr).assign(sym=s) for s, d in data.items() for dr in (1, -1)],
                   ignore_index=True).dropna(subset=["ret3", "imb_bvc", "imb_clv", "fwd_close", "fwd_x1"])
    ev.to_parquet(RES / "breakout_events.parquet")
    print(f"\n=== Information test: {len(ev)} breakout events ===")
    out = []
    for side, sname in [(1, "Long"), (-1, "Short")]:
        e = ev[ev.side == side]
        for p in ("bvc", "clv"):
            q = pd.qcut(e[f"imb_{p}"], 5, labels=False) + 1
            for per, mask in [("all", np.ones(len(e), bool)), ("2022-24", pd.to_datetime(e.date) < OOS_START),
                              ("2025-26", pd.to_datetime(e.date) >= OOS_START)]:
                g = e[mask].groupby(q[mask])
                for qi, x in g:
                    out.append(dict(side=sname, proxy=p, period=per, quintile=int(qi), n=len(x),
                                    imb_mean=x[f"imb_{p}"].mean(), fwd_close=x.fwd_close.mean(), fwd_x1=x.fwd_x1.mean(),
                                    se_close=x.fwd_close.std() / np.sqrt(len(x)), ret3=x.ret3.mean()))
            m = clustered_ols(e, "fwd_close", ["ret3", f"imb_{p}"])
            m1 = clustered_ols(e, "fwd_close", [f"imb_{p}"])
            print(f"{sname} {p.upper()}: fwd_close ~ ret3 + imb: imb coef {m.params[f'imb_{p}']*1e4:+.2f} bp per sd "
                  f"(t={m.tvalues[f'imb_{p}']:.2f}), ret3 coef {m.params['ret3']*1e4:+.2f} bp (t={m.tvalues['ret3']:.2f}); "
                  f"imb alone {m1.params[f'imb_{p}']*1e4:+.2f} bp (t={m1.tvalues[f'imb_{p}']:.2f}); "
                  f"corr(ret3, imb)={e.ret3.corr(e[f'imb_{p}']):.2f}; N={len(e)}")
    Q = pd.DataFrame(out); Q.to_csv(RES / "info_quintiles.csv", index=False)
    print(Q[Q.period == "all"].to_string(index=False, float_format=lambda x: f"{x:.5f}"))
    print("STUDY CVD DONE in", round(time.time() - t0), "s")
