"""The pre-registered 2-year study (PREREGISTRATION.md sections 5-6). Run from the repository root:
    python research/ibs_supertrend/study_ist.py > research/ibs_supertrend/results/study_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_ist as X  # noqa: E402

OUT = HERE / "results"
COST = {"NIFTY": 0.0005, "BANKNIFTY": 0.0005, "stocks": 0.001}
STRESS = {"NIFTY": 0.001, "BANKNIFTY": 0.001, "stocks": 0.003}
CELLS = [("IBS", "D"), ("ST", "D"), ("ST", "W")]
PRIMARY = {("IBS", "D", "NIFTY"), ("IBS", "D", "stocks"), ("ST", "W", "stocks")}
ALPHA = 0.05 / 3
NAME = {("IBS", "D"): "IBS, daily", ("ST", "D"): "Supertrend, daily", ("ST", "W"): "Supertrend, weekly"}


def pct(x, d=2):
    return "n/a" if x is None or not np.isfinite(x) else f"{x * 100:+.{d}f}%"


def dd_of(eq):
    path = np.r_[1.0, eq.to_numpy()]
    return (path / np.maximum.accumulate(path) - 1).min()


def main():
    cal, uni = X.EM.calendar(), X.EM.core.load_universe()
    cal_w = X.EM.window(cal)
    daily = {s["sym"]: d for s in uni["stocks"] if (d := X.daily(s["sym"], cal, uni)) is not None}
    idx = {s: X.daily(s, cal, uni) for s in ("NIFTY", "BANKNIFTY")}
    frames = {"D": {**idx, **daily}}
    frames["W"] = {s: X.weekly(d) for s, d in frames["D"].items()}
    universes = {"NIFTY": ["NIFTY"], "BANKNIFTY": ["BANKNIFTY"], "stocks": list(daily)}

    cells = {}
    for strat, tf in CELLS:
        for uv, syms in universes.items():
            for mode in ("E1", "E2"):
                parts = [X.trades(frames[tf][s], strat, mode, COST[uv], s, tf) for s in syms]
                cells[(strat, tf, uv, mode)] = pd.concat([p for p in parts if len(p)], ignore_index=True)
    allt = pd.concat([t.assign(universe=k[2]) for k, t in cells.items()], ignore_index=True)
    allt.to_parquet(OUT / "trades_all.parquet", index=False)
    allt[allt.universe != "stocks"].to_csv(OUT / "trades_indices.csv", index=False)
    pd.concat([cells[(s, tf, "stocks", "E1")] for s, tf in (("IBS", "D"), ("ST", "W"))]).to_csv(
        OUT / "trades_stocks_E1.csv.gz", index=False)

    nulls = {}
    for strat, tf in CELLS:
        for uv, syms in universes.items():
            t = cells[(strat, tf, uv, "E1")]
            if len(t):
                nulls[(strat, tf, uv)] = X.null_means({s: frames[tf][s] for s in syms}, t, COST[uv])
    pd.DataFrame({f"{s}_{tf}_{uv}": v for (s, tf, uv), v in nulls.items()}).to_csv(OUT / "null_means.csv", index=False)

    # money: indices fully invested while in a position; stocks as equal slices, never rebalanced
    paths, money = {}, []
    for uv, syms in universes.items():
        if uv == "stocks":
            insts = [i for i in (X.EM.instrument(X.VP.fname(s), cal, uni) for s in syms) if i is not None]
            bh = X.EM.run(insts, "BH", COST[uv], cal_w)["equity"]
        else:
            c = idx[uv].set_index("ts").close
            bh = (c / c[c.index >= X.WIN_START].iloc[0]).reindex(cal_w)
        paths[f"BH_{uv}"] = bh
        money.append(dict(universe=uv, path="buy and hold", total=bh.iloc[-1] - 1, maxdd=dd_of(bh), exposure=1.0))
        for strat, tf in CELLS:
            t = cells[(strat, tf, uv, "E1")]
            vals, expo = [], []
            for s in syms:
                ts_ = t[t.sym == s]
                vals.append(X.slice_value(frames["D"][s], ts_, cal_w))
                expo.append(X.exposure(frames["D"][s], ts_, cal_w))
            eq = pd.concat(vals, axis=1).mean(axis=1)
            ex = float(pd.concat(expo, axis=1).mean(axis=1).mean())
            mix = ex * bh + (1 - ex)
            paths[f"{strat}_{tf}_{uv}"] = eq
            money.append(dict(universe=uv, path=NAME[(strat, tf)], total=eq.iloc[-1] - 1, maxdd=dd_of(eq), exposure=ex,
                              mix_total=mix.iloc[-1] - 1, mix_maxdd=dd_of(mix)))
    pd.DataFrame(paths).to_csv(OUT / "paths.csv", index_label="date")
    money = pd.DataFrame(money)
    money.to_csv(OUT / "money.csv", index=False)

    rows = []
    for (strat, tf, uv, mode), t in cells.items():
        n_inst = len(universes[uv])
        r = dict(strat=strat, tf=tf, universe=uv, mode=mode, trades=len(t), per_inst_year=len(t) / n_inst / 2)
        if len(t):
            lo, hi = X.month_boot(t.net.to_numpy(), t.month.to_numpy()) if t.month.nunique() > 1 else (np.nan, np.nan)
            w, l_ = t.net[t.net > 0], t.net[t.net <= 0]
            r.update(win=(t.net > 0).mean(), mean_gross=t.gross.mean(), mean_net=t.net.mean(), median_net=t.net.median(),
                     ci_lo=lo, ci_hi=hi, avg_win=w.mean() if len(w) else np.nan,
                     avg_loss=l_.mean() if len(l_) else np.nan, median_bars=t.bars.median(), mean_bars=t.bars.mean(),
                     y1_net=t.net[t.year == 1].mean(), y2_net=t.net[t.year == 2].mean(),
                     y1_n=int((t.year == 1).sum()), y2_n=int((t.year == 2).sum()),
                     net_stress=(t.gross - STRESS[uv]).mean(), end_share=(t.reason == "end").mean())
            if mode == "E1" and (strat, tf, uv) in nulls:
                nm = nulls[(strat, tf, uv)]
                p = float((nm >= r["mean_net"]).mean())
                r.update(null_median=float(np.median(nm)), null_p05=float(np.percentile(nm, 5)),
                         null_p95=float(np.percentile(nm, 95)), p_null=p)
                if (strat, tf, uv) in PRIMARY:
                    r.update(P1=bool(r["mean_net"] > 0 and lo > 0), P2=bool(p < ALPHA),
                             P3=bool(r["y1_net"] > 0 and r["y2_net"] > 0))
                    r["verdict"] = "pass" if r["P1"] and r["P2"] and r["P3"] else "not validated"
        rows.append(r)
    summ = pd.DataFrame(rows)
    summ.to_csv(OUT / "summary.csv", index=False)

    print(f"IBS and Supertrend(10, 3) study. Window {X.WIN_START.date()} to {X.WIN_END.date()}. Daily candles; weekly "
          f"built from them. Nifty 50, Nifty Bank and {len(daily)} F&O stocks.\nCosts: indices 0.05 % (stress 0.10 %), "
          f"stocks 0.10 % (stress 0.30 %, delivery). E1 = at the signal close (the images), E2 = next open.\n")
    for strat, tf in CELLS:
        print(f"== {NAME[(strat, tf)]}")
        for r in summ[(summ.strat == strat) & (summ.tf == tf)].itertuples():
            if not r.trades:
                print(f"  {r.universe:9s} {r.mode} no trades")
                continue
            nul = (f"  random: median {pct(r.null_median, 3)}, p = {r.p_null:.3f}" if r.mode == "E1" and
                   np.isfinite(getattr(r, "p_null", np.nan)) else "")
            print(f"  {r.universe:9s} {r.mode} trades {r.trades:5d} ({r.per_inst_year:.1f}/instrument-year)  win {r.win:.0%}  "
                  f"gross {pct(r.mean_gross, 3)}  net {pct(r.mean_net, 3)} [{pct(r.ci_lo, 3)}, {pct(r.ci_hi, 3)}]  avg win "
                  f"{pct(r.avg_win)} loss {pct(r.avg_loss)}  held {r.median_bars:.0f} (mean {r.mean_bars:.1f}) bars  y1 "
                  f"{pct(r.y1_net, 3)} ({r.y1_n}) y2 {pct(r.y2_net, 3)} ({r.y2_n})  stress {pct(r.net_stress, 3)}  "
                  f"open at end {r.end_share:.0%}{nul}")
        print()
    print(f"Pre-registered verdicts (E1; alpha {ALPHA:.4f}):")
    for r in summ[summ.verdict.notna()].itertuples() if "verdict" in summ else []:
        print(f"  {NAME[(r.strat, r.tf)]:20s} {r.universe:7s} net {pct(r.mean_net, 3)} [{pct(r.ci_lo, 3)}, {pct(r.ci_hi, 3)}]; "
              f"random timing: median {pct(r.null_median, 3)}, 5-95 % {pct(r.null_p05, 3)}..{pct(r.null_p95, 3)}, "
              f"p = {r.p_null:.3f} | P1 {r.P1} P2 {r.P2} P3 {r.P3} -> {r.verdict}")
    print("\nMoney over two years (E1; indices fully invested in a position; stocks as equal slices):")
    for r in money.itertuples():
        extra = (f"  time in market {r.exposure:.0%}; same time in buy and hold: {pct(r.mix_total, 1)} (drawdown "
                 f"{pct(r.mix_maxdd, 1)})" if r.path != "buy and hold" else "")
        print(f"  {r.universe:9s} {r.path:20s} total {pct(r.total, 1)}  max drawdown {pct(r.maxdd, 1)}{extra}")


if __name__ == "__main__":
    main()
