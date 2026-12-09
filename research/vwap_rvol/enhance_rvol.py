"""Pre-registered enhancement protocol: choose on 2022-2024 (IS), test once on 2025-2026 (OOS).

Pass 1 uses IS trades only to rank the 192 configurations and pick one per side.
Pass 2 evaluates the two picks out of sample (stress cost, years, random-entry null with the same filters).
Pass 3 (diagnostic) computes OOS for all configurations to measure whether IS rank predicts OOS rank.
"""
from __future__ import annotations

import itertools, time

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from engine_rvol import OOS_START, FILTERS, EXITS
from study_rvol import RES, BASE, STRESS, load_all, trades_for, null_means, cluster_boot_ci

MIN_IS = 200


def sig_fn(mask):
    on = [f for f, b in zip(FILTERS, mask) if b]
    def f(sg):
        s = sg["R1"].copy()
        for k in on:
            s &= sg[k]
        return s
    return f


def elig_fn(mask):
    on = [f for f, b in zip(FILTERS, mask) if b]
    def f(sg):
        s = sg["state"].copy()
        for k in on:
            s &= sg[k]
        return s
    return f


def label(mask, ex):
    on = [f.split("_")[0] for f, b in zip(FILTERS, mask) if b]
    return ("+".join(on) if on else "base") + f" | {ex}"


def tstat(r):
    return r.mean() / (r.std(ddof=1) / np.sqrt(len(r))) if len(r) > 2 else np.nan


if __name__ == "__main__":
    t0 = time.time()
    data, sigs = load_all()
    configs = [(dr, mask, ex) for dr in (1, -1) for mask in itertools.product([0, 1], repeat=5) for ex in EXITS]
    # ---- pass 1: in-sample only -------------------------------------------------------------------------------
    rows, cache = [], {}
    for dr, mask, ex in configs:
        T = trades_for(data, sigs, dr, sig_fn(mask), ex, BASE)
        cache[(dr, mask, ex)] = T
        IS = T[pd.to_datetime(T.entry_date) < OOS_START]
        rows.append(dict(side="Long" if dr == 1 else "Short", config=label(mask, ex), dr=dr, mask="".join(map(str, mask)), exit=ex,
                         IS_N=len(IS), IS_gross=IS.gross.mean(), IS_net=IS.ret.mean(), IS_t=tstat(IS.ret)))
    C = pd.DataFrame(rows)
    print(f"pass 1: {len(C)} configs ranked on IS [{time.time()-t0:.0f}s]")
    picks = {}
    for side in ["Long", "Short"]:
        cand = C[(C.side == side) & (C.IS_N >= MIN_IS)].sort_values("IS_t", ascending=False)
        picks[side] = cand.iloc[0]
        print(f"\nTop 5 IS configs, {side}:\n" + cand.head(5)[["config", "IS_N", "IS_gross", "IS_net", "IS_t"]]
              .to_string(index=False, float_format=lambda x: f"{x:.5f}"))
    # ---- pass 2: one out-of-sample test of each pick -------------------------------------------------------------
    sel = []
    for side, pk in picks.items():
        dr, mask, ex = int(pk.dr), tuple(int(c) for c in pk["mask"]), pk.exit
        T = cache[(dr, mask, ex)]
        OOS = T[pd.to_datetime(T.entry_date) >= OOS_START]
        Ts = trades_for(data, sigs, dr, sig_fn(mask), ex, STRESS)
        Ts = Ts[pd.to_datetime(Ts.entry_date) >= OOS_START]
        lo, hi = cluster_boot_ci(OOS)
        yr = OOS.groupby(pd.to_datetime(OOS.entry_date).dt.year).ret.mean()
        nm = null_means(data, sigs, dr, T, ex, BASE, elig_fn(mask), oos_only=True)
        crit = [lo > 0, Ts.ret.mean() > 0, bool((yr > 0).all() and len(yr) == 2)]
        sel.append(dict(side=side, config=pk.config, IS_N=pk.IS_N, IS_net=pk.IS_net, IS_t=pk.IS_t, OOS_N=len(OOS),
                        OOS_win=(OOS.ret > 0).mean(), OOS_gross=OOS.gross.mean(), OOS_net=OOS.ret.mean(), OOS_CI_lo=lo,
                        OOS_CI_hi=hi, OOS_stress=Ts.ret.mean(), OOS_2025=yr.get(2025, np.nan), OOS_2026=yr.get(2026, np.nan),
                        OOS_null_mean=nm.mean(), OOS_pct_vs_null=(nm < OOS.ret.mean()).mean(),
                        VERDICT="PASS" if all(crit) else "FAIL"))
        OOS.to_parquet(RES / f"trades_enhanced_{side}_OOS.parquet")
    S = pd.DataFrame(sel)
    print("\n=== Selected configurations, out-of-sample 2025-01-01 -> 2026-12-04 ===")
    print(S.T.to_string())
    # ---- pass 3: diagnostic, does IS rank predict OOS rank? -----------------------------------------------------
    oos_rows = []
    for (dr, mask, ex), T in cache.items():
        OOS = T[pd.to_datetime(T.entry_date) >= OOS_START]
        oos_rows.append(dict(OOS_N=len(OOS), OOS_gross=OOS.gross.mean() if len(OOS) else np.nan,
                             OOS_net=OOS.ret.mean() if len(OOS) else np.nan))
    C = pd.concat([C, pd.DataFrame(oos_rows)], axis=1)
    ok = (C.IS_N >= MIN_IS) & (C.OOS_N >= 50)
    rho, pv = spearmanr(C.loc[ok, "IS_net"], C.loc[ok, "OOS_net"])
    print(f"\nIS vs OOS net expectancy across {ok.sum()} configs: Spearman rho={rho:.3f} (p={pv:.3f}); "
          f"configs positive IS: {(C.loc[ok,'IS_net']>0).sum()}, positive OOS: {(C.loc[ok,'OOS_net']>0).sum()}; "
          f"positive gross IS: {(C.loc[ok,'IS_gross']>0.001).sum()} beat cost")
    for side in ["Long", "Short"]:
        x = C[ok & (C.side == side)]
        r2, p2 = spearmanr(x.IS_net, x.OOS_net)
        print(f"  {side}: rho={r2:.3f} (p={p2:.3f}), best OOS config {x.loc[x.OOS_net.idxmax(),'config']} {x.OOS_net.max():.4%}")
    C.to_csv(RES / "enhance_all_configs.csv", index=False); S.to_csv(RES / "enhance_selected.csv", index=False)
    print("ENHANCE DONE in", round(time.time() - t0), "s")
