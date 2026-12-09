"""Volume Profile + VWAP study (pre-registered, PREREGISTRATION.md). Usage: python3 study_vp.py [n_null]

Sections: primary + ablation ladder with nulls (6, 9) · HVN information test (6) · IS/OOS search (7) · diagnostics (8).
"""
from __future__ import annotations

import json
import sys
import time

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import engine_vp as V
from engine import perf, trade_stats, cluster_boot_ci          # ema_pullback/engine.py (on the path via engine_rvol)

RES = V.HERE / "results"; RES.mkdir(exist_ok=True)
BASE, STRESS = 0.0010, 0.0020
N_NULL = 1000
N_BOOT = 10000
SYMS = [s.replace("&", "_") for s in json.load(open(V.DATA / "stock_keys.json"))]
IS_END = pd.Timestamp("2024-12-31")
SIDE = {1: "Long", -1: "Short"}


def load_all():
    nifty = V.load_nifty()
    data = {s: V.load_vp(s, nifty) for s in SYMS}
    sigs = {(s, dr): V.signals_vp(d, dr) for s, d in data.items() for dr in (1, -1)}
    return data, sigs


def trades_for(data, sigs, dr, key, ex, cost):
    out = []
    for s, d in data.items():
        sg = sigs[(s, dr)]
        t = V.run_vp(d, sg, sg[key], ex, cost)
        t["sym"] = s
        t["sig_hhmm"] = d.hhmm.values[t.a.values - 1]
        t["nifty_al"] = dr * d.nret.values[t.a.values - 1] > 0
        out.append(t)
    T = pd.concat(out, ignore_index=True)
    T["side"] = dr
    return T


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
    r["CI_lo"], r["CI_hi"] = cluster_boot_ci(T, n_boot=N_BOOT)
    yr = T.groupby(pd.to_datetime(T.entry_date).dt.year).ret.mean()
    r["YearsPositive"], r["Years"] = int((yr > 0).sum()), int(len(yr))
    if data is not None:
        r.update(perf(portfolio(T, data)))
    return r


def calibrate(A, X, n, target, cost, seed):
    rng = np.random.default_rng(seed)
    elig = (A[7] & A[8]).sum()
    p = min(0.5, max(1e-5, 3 * target / max(elig, 1)))
    for _ in range(5):
        cnt = np.mean([len(V._run_r(*A, rng.random(n), p, *X, cost)) for _ in range(40)])
        p = float(np.clip(p * target / cnt, 1e-6, 0.95)) if cnt > 0 else min(0.9, p * 4)
    return p


def null_means(data, sigs, dr, T, ex, cost, seed=11, n_null=N_NULL):
    """Pooled mean net return of each random-entry run (trade count matched per stock)."""
    sums = np.zeros(n_null); cnts = np.zeros(n_null)
    counts = T.groupby("sym").size()
    for k, (s, d) in enumerate(data.items()):
        if counts.get(s, 0) == 0:
            continue
        sg = sigs[(s, dr)]
        A, X = V.arrays(d, sg, np.zeros(len(d), dtype=bool), ex)
        p = calibrate(A, X, len(d), counts[s], cost, seed + k)
        rng = np.random.default_rng(seed * 1000 + k)
        for j in range(n_null):
            tn = V._run_r(*A, rng.random(len(d)), p, *X, cost)
            sums[j] += tn[:, 4].sum(); cnts[j] += len(tn)
    return sums / np.maximum(cnts, 1), cnts


def fmt(r):
    return (f"N={r['N']} win={r['WinRate']:.3f} gross={r['Gross']:+.4%} net={r['Expectancy']:+.4%} "
            f"CI=({r['CI_lo']:+.4%},{r['CI_hi']:+.4%}) yrs+={r['YearsPositive']}/{r['Years']} "
            f"avgwin={r['AvgWin']:+.3%} avgloss={r['AvgLoss']:+.3%} bars={r['AvgBars']:.1f}")


def boot_diff(e, col, n_boot=N_BOOT, seed=7):
    g = pd.to_datetime(e.entry_date).dt.to_period("M")
    agg = e.groupby([g, e.hvn])[col].agg(["sum", "count"]).unstack(fill_value=0)
    sH, cH = agg[("sum", True)].values, agg[("count", True)].values
    sN, cN = agg[("sum", False)].values, agg[("count", False)].values
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(agg), size=(n_boot, len(agg)))
    diff = sH[idx].sum(1) / cH[idx].sum(1) - sN[idx].sum(1) / cN[idx].sum(1)
    point = sH.sum() / cH.sum() - sN.sum() / cN.sum()
    return point, np.percentile(diff, 2.5), np.percentile(diff, 97.5)


def main():
    global N_NULL
    N_NULL = int(sys.argv[1]) if len(sys.argv) > 1 else N_NULL
    t0 = time.time()
    data, sigs = load_all()
    print(f"{len(data)} stocks loaded, {sum(len(d) for d in data.values()):,} bars "
          f"[{time.time()-t0:.0f}s]", flush=True)

    # ---------------------------------------------------------------- 1. primary, ablation ladder, nulls
    print("\n=== 1. Primary and ablation ladder (exit X1 unless stated; costs 0.10 % base, 0.20 % stress)")
    rows, nulls, keep = [], {}, {}
    plan = [(dr, key, "X1") for dr in (1, -1) for key in ("A0", "A1", "A2", "A2c", "B1")] + \
           [(dr, "A2", "X2") for dr in (1, -1)]
    for dr, key, ex in plan:
        name = f"{SIDE[dr]} {key} {ex}"
        T = trades_for(data, sigs, dr, key, ex, BASE)
        r = stats(T, data)
        Ts = T.copy(); Ts["ret"] = Ts.gross - STRESS
        rs = stats(Ts)
        r["Stress"] = rs["Expectancy"]
        if key in ("A1", "A2") and ex == "X1":
            nm, cn = null_means(data, sigs, dr, T, ex, BASE)
            r.update(Null_mean=nm.mean(), Null_p95=np.percentile(nm, 95), Null_n=cn.mean(),
                     Pctile_vs_null=(nm < T.ret.mean()).mean())
            nulls[name] = nm
        rows.append(dict(cell=name, side=dr, arm=key, exit=ex, **r))
        keep[name] = portfolio(T, data)
        T.to_parquet(RES / f"trades_{name.replace(' ', '_')}.parquet")
        pv = (f" | null mean={r['Null_mean']:+.4%} p95={r['Null_p95']:+.4%} pct={r['Pctile_vs_null']:.3f}"
              if "Null_mean" in r else "")
        print(f"{name:16s} {fmt(r)} stress={r['Stress']:+.4%} Sharpe={r['Sharpe']:.2f} MaxDD={r['MaxDD']:.1%}{pv} "
              f"[{time.time()-t0:.0f}s]", flush=True)
    grid = pd.DataFrame(rows)
    grid.to_csv(RES / "ladder_vp.csv", index=False)
    pd.to_pickle(nulls, RES / "nulls_vp.pkl"); pd.to_pickle(keep, RES / "daily_returns_vp.pkl")

    print("\n--- Pre-registered criteria, primary cell (Long A2 X1) and its mirror")
    for name in ("Long A2 X1", "Short A2 X1"):
        r = grid.set_index("cell").loc[name]
        c1 = r.Expectancy > 0 and r.CI_lo > 0
        c2 = r.Pctile_vs_null >= 0.95
        c3 = r.Stress > 0
        c4 = r.YearsPositive >= 3
        print(f"{name}: C1 net>0 & CI>0: {'PASS' if c1 else 'FAIL'} ({r.Expectancy:+.4%}, CI {r.CI_lo:+.4%}..{r.CI_hi:+.4%})"
              f" | C2 >=95th pct of null: {'PASS' if c2 else 'FAIL'} ({r.Pctile_vs_null:.3f})"
              f" | C3 stress>0: {'PASS' if c3 else 'FAIL'} ({r.Stress:+.4%})"
              f" | C4 >=3/5 years: {'PASS' if c4 else 'FAIL'} ({r.YearsPositive}/{r.Years})"
              f" => {'PASS' if (c1 and c2 and c3 and c4) else 'FAIL'}")

    # ---------------------------------------------------------------- 2. HVN information test (event level)
    print("\n=== 2. HVN information test: every VWAP rejection (A1) event, HVN at VWAP vs not (gross, no blocking)")
    info_rows = []
    for dr in (1, -1):
        ev = []
        for s, d in data.items():
            e = V.events(d, sigs[(s, dr)], "A1"); e["sym"] = s; ev.append(e)
        E = pd.concat(ev, ignore_index=True)
        E.to_parquet(RES / f"events_A1_{SIDE[dr]}.parquet")
        share = E.hvn.mean()
        for col, lab in (("out_i", "(i) to X1 exit"), ("out_ii", "(ii) to 15:15")):
            pt, lo, hi = boot_diff(E, col)
            mH, mN = E.loc[E.hvn, col].mean(), E.loc[~E.hvn, col].mean()
            info_rows.append(dict(side=SIDE[dr], outcome=col, n=len(E), share_hvn=share, mean_hvn=mH, mean_non=mN,
                                  diff=pt, ci_lo=lo, ci_hi=hi))
            print(f"{SIDE[dr]:5s} {lab:15s}: events={len(E):,} share at HVN={share:.1%} | HVN {mH:+.4%} vs non-HVN "
                  f"{mN:+.4%} | diff {pt:+.4%} CI ({lo:+.4%}, {hi:+.4%}) -> "
                  f"{'HVN adds information' if lo > 0 else ('HVN worse' if hi < 0 else 'no difference')}")
        ok = E.ratio.notna()
        rho, pval = spearmanr(E.ratio[ok], E.out_ii[ok])
        print(f"{SIDE[dr]:5s} Spearman(ratio, outcome ii) = {rho:+.4f} (p={pval:.3f}, n={ok.sum():,})")
        E["bucket"] = pd.cut(E.ratio, [-0.001, 0.2, 0.4, 0.6, 0.7, 0.8, 0.999, 1.0],
                             labels=["0-0.2", "0.2-0.4", "0.4-0.6", "0.6-0.7", "0.7-0.8", "0.8-<1", "1 (POC)"])
        b = E.groupby("bucket", observed=False).agg(n=("out_i", "size"), out_i=("out_i", "mean"),
                                                    out_ii=("out_ii", "mean"))
        print(b.to_string(float_format=lambda x: f"{x:+.4%}"))
    pd.DataFrame(info_rows).to_csv(RES / "information_test.csv", index=False)

    # ---------------------------------------------------------------- 3. IS/OOS search
    print("\n=== 3. IS/OOS search: profile {S,P,C} x HVN rule {H70,POC1} x exit {X1,X2} x side (24 configurations)")
    cfg_rows, cfg_trades = [], {}
    for dr in (1, -1):
        for prof in ("S", "P", "C"):
            for rule in ("H70", "POC1"):
                sgs = {s: V.signals_vp(d, dr, prof, rule) for s, d in data.items()}
                for ex in ("X1", "X2"):
                    out = []
                    for s, d in data.items():
                        t = V.run_vp(d, sgs[s], sgs[s]["A2"], ex, BASE); t["sym"] = s; out.append(t)
                    T = pd.concat(out, ignore_index=True)
                    name = f"{SIDE[dr]} {prof} {rule} {ex}"
                    cfg_trades[name] = T
                    ins = T[T.entry_date <= IS_END]; oos = T[T.entry_date > IS_END]
                    tst = ins.ret.mean() / (ins.ret.std(ddof=1) / np.sqrt(len(ins))) if len(ins) > 1 else np.nan
                    cfg_rows.append(dict(cfg=name, side=dr, prof=prof, rule=rule, exit=ex, IS_N=len(ins),
                                         IS_net=ins.ret.mean(), IS_gross=ins.gross.mean(), IS_t=tst, OOS_N=len(oos),
                                         OOS_net=oos.ret.mean(), OOS_gross=oos.gross.mean()))
    cfg = pd.DataFrame(cfg_rows)
    print(cfg.to_string(index=False, float_format=lambda x: f"{x:+.4f}"))
    rho, pval = spearmanr(cfg.IS_net, cfg.OOS_net)
    print(f"Persistence: Spearman(IS net, OOS net) across 24 = {rho:+.3f} (p={pval:.3f})")
    sel_rows = []
    for dr in (1, -1):
        c = cfg[(cfg.side == dr) & (cfg.IS_N >= 200)].sort_values("IS_t", ascending=False)
        best = c.iloc[0]
        T = cfg_trades[best.cfg]
        oos = T[T.entry_date > IS_END].copy()
        lo, hi = cluster_boot_ci(oos, n_boot=N_BOOT)
        stress = (oos.gross - STRESS).mean()
        yr = oos.groupby(pd.to_datetime(oos.entry_date).dt.year).ret.mean()
        ok = lo > 0 and stress > 0 and (yr.reindex([2025, 2026]) > 0).all()
        sel_rows.append(dict(cfg=best.cfg, IS_t=best.IS_t, IS_net=best.IS_net, OOS_N=len(oos), OOS_net=oos.ret.mean(),
                             OOS_gross=oos.gross.mean(), OOS_CI_lo=lo, OOS_CI_hi=hi, OOS_stress=stress,
                             OOS_2025=yr.get(2025, np.nan), OOS_2026=yr.get(2026, np.nan), passed=ok))
        print(f"Selected {SIDE[dr]}: {best.cfg} (IS t={best.IS_t:+.2f}, IS net={best.IS_net:+.4%}) -> OOS N={len(oos)} "
              f"net={oos.ret.mean():+.4%} CI=({lo:+.4%},{hi:+.4%}) stress={stress:+.4%} "
              f"2025={yr.get(2025, np.nan):+.4%} 2026={yr.get(2026, np.nan):+.4%} => {'PASS' if ok else 'FAIL'}")
    cfg.to_csv(RES / "isoos_grid.csv", index=False)
    pd.DataFrame(sel_rows).to_csv(RES / "isoos_selected.csv", index=False)

    # ---------------------------------------------------------------- 4. diagnostics
    print("\n=== 4. Diagnostics (descriptive)")
    for name in ("Long A2 X1", "Short A2 X1"):
        T = pd.read_parquet(RES / f"trades_{name.replace(' ', '_')}.parquet")
        print(f"\n-- {name}")
        yr = T.groupby(pd.to_datetime(T.entry_date).dt.year).agg(N=("ret", "size"), gross=("gross", "mean"),
                                                                 net=("ret", "mean"))
        print("per year:\n" + yr.to_string(float_format=lambda x: f"{x:+.4%}"))
        ps = T.groupby("sym").ret.mean()
        print(f"per stock: {int((ps > 0).sum())} of {len(ps)} net positive; gross positive in "
              f"{int((T.groupby('sym').gross.mean() > 0).sum())}")
        tod = pd.cut(T.sig_hhmm, [1014, 1125, 1255, 1440], labels=["10:15-11:25", "11:30-12:55", "13:00-14:40"])
        print("time of day:\n" + T.groupby(tod, observed=False).agg(N=("ret", "size"), gross=("gross", "mean"),
                                                                   net=("ret", "mean")).to_string(
            float_format=lambda x: f"{x:+.4%}"))
        print("Nifty aligned:\n" + T.groupby("nifty_al").agg(N=("ret", "size"), gross=("gross", "mean"),
                                                             net=("ret", "mean")).to_string(
            float_format=lambda x: f"{x:+.4%}"))
        why = T.groupby("why").agg(N=("ret", "size"), share_pct=("ret", lambda x: 100 * len(x) / len(T)),
                                   gross_pct=("gross", lambda x: 100 * x.mean()), bars=("bars", "mean"))
        why.index = why.index.map({1: "stop", 3: "close beyond VWAP", 4: "15:15 square-off"})
        print("exit reasons:\n" + why.to_string(float_format=lambda x: f"{x:.3f}"))
    print("\n-- Sensitivity of the primary (A2, X1): bin width and HVN threshold")
    sens = []
    for lab, w, thr in [("bin 0.05%", 0.0005, 0.7), ("bin 0.10% (primary)", 0.001, 0.7), ("bin 0.20%", 0.002, 0.7),
                        ("thr 0.6", 0.001, 0.6), ("thr 0.8", 0.001, 0.8)]:
        for dr in (1, -1):
            out = []
            for s, d in data.items():
                F = V.features(d, w) if w != V.W_BIN else None
                sg = V.signals_vp(d, dr, thr=thr, F=F)
                t = V.run_vp(d, sg, sg["A2"], "X1", BASE); t["sym"] = s; out.append(t)
            T = pd.concat(out, ignore_index=True)
            lo, hi = cluster_boot_ci(T, n_boot=2000)
            sens.append(dict(variant=lab, side=SIDE[dr], N=len(T), gross=T.gross.mean(), net=T.ret.mean(), ci_lo=lo,
                             ci_hi=hi))
            print(f"{lab:20s} {SIDE[dr]:5s} N={len(T):6d} gross={T.gross.mean():+.4%} net={T.ret.mean():+.4%} "
                  f"CI=({lo:+.4%},{hi:+.4%})", flush=True)
    pd.DataFrame(sens).to_csv(RES / "sensitivity_vp.csv", index=False)
    print("\nSTUDY VP DONE in", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
