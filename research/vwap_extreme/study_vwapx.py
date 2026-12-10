"""The pre-registered 2-year study (PREREGISTRATION.md sections 5-7). Run from the repository root:
    python research/vwap_extreme/study_vwapx.py > research/vwap_extreme/results/study_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_vwapx as X  # noqa: E402

OUT = HERE / "results"
ARMS, SIDES, TFS = ("B0", "B1", "B2"), (1, -1), ("T1", "T2")
COST = {"T1": 0.001, "T2": 0.003}
COST2 = {"T1": 0.002, "T2": 0.001}
SIDE = {1: "long", -1: "short"}
ALPHA = 0.0125


def pct(x, d=2):
    return "n/a" if x is None or not np.isfinite(x) else f"{x * 100:+.{d}f}%"


def stats(t, cost2):
    lo, hi = X.month_boot(t.net.to_numpy(), t.month.to_numpy())
    w, l_ = t.net[t.net > 0], t.net[t.net <= 0]
    return dict(trades=len(t), stocks=t.sym.nunique(), win=(t.net > 0).mean(), mean_gross=t.gross.mean(),
                mean_net=t.net.mean(), median_net=t.net.median(), ci_lo=lo, ci_hi=hi,
                pf=w.sum() / -l_.sum() if l_.sum() < 0 else np.inf, avg_R=t.R.mean(),
                stop_share=(t.reason == "stop").mean(), target_share=(t.reason == "target").mean(),
                time_share=(t.reason == "time").mean(), y1_net=t.net[t.year == 1].mean(),
                y2_net=t.net[t.year == 2].mean(), y1_n=int((t.year == 1).sum()), y2_n=int((t.year == 2).sum()),
                mean_net_cost2=(t.gross - cost2).mean(), risk_pct=t.risk_pct.mean(), reward_pct=t.reward_pct.mean(),
                target_gross=t.gross[t.reason == "target"].mean())


def main():
    cal, uni = X.EM.calendar(), X.EM.core.load_universe()
    cal_w = X.EM.window(cal)
    frames = {"T1": {s: X.t1_frame(s) for s in X.VP.KEYS},
              "T2": {s["sym"]: f for s in uni["stocks"] if (f := X.t2_frame(s["sym"], cal, uni)) is not None}}
    res, skips = {}, {}
    for tf in TFS:
        for side in SIDES:
            for arm, band in (("B0", 2.0), ("B1", 2.0), ("B2", 2.0), ("B2_3s", 3.0)):
                rows, sk = [], dict(gap_stop=0, at_target=0, no_bar=0)
                for sym, d in frames[tf].items():
                    tr, s_ = X.trades(d, tf, side, "B2" if arm == "B2_3s" else arm, COST[tf], sym, band)
                    rows += tr
                    for k, v in s_.items():
                        sk[k] += v
                t = pd.DataFrame(rows)
                t["arm"] = arm
                t["month"] = pd.to_datetime(t.entry_ts).dt.to_period("M").astype(str)
                t["year"] = X.year_of(t.entry_ts)
                res[(tf, side, arm)], skips[(tf, side, arm)] = t, sk
    pd.concat(res.values()).to_parquet(OUT / "trades_all.parquet", index=False)
    pd.concat([res[(tf, s, "B2")] for tf in TFS for s in SIDES]).to_csv(OUT / "trades_B2.csv", index=False)

    nulls = {(tf, s): X.null_means(frames[tf], res[(tf, s, "B2")], tf, COST[tf]) for tf in TFS for s in SIDES}
    pd.DataFrame({f"{tf}_{SIDE[s]}": v for (tf, s), v in nulls.items()}).to_csv(OUT / "null_means.csv", index=False)

    rows = []
    for (tf, side, arm), t in res.items():
        r = dict(tf=tf, side=SIDE[side], arm=arm, **stats(t, COST2[tf]), **{f"skip_{k}": v for k, v in skips[(tf, side, arm)].items()})
        if arm == "B2":
            nm = nulls[(tf, side)]
            p = float((nm >= r["mean_net"]).mean())
            r.update(null_median=float(np.median(nm)), null_p05=float(np.percentile(nm, 5)),
                     null_p95=float(np.percentile(nm, 95)), p_null=p, P1=bool(r["mean_net"] > 0 and r["ci_lo"] > 0),
                     P2=bool(p < ALPHA), P3=bool(r["y1_net"] > 0 and r["y2_net"] > 0))
            r["verdict"] = "pass" if r["P1"] and r["P2"] and r["P3"] else "not validated"
        rows.append(r)
    summ = pd.DataFrame(rows)
    summ.to_csv(OUT / "summary.csv", index=False)

    info = []
    for tf in TFS:
        for side in SIDES:
            for a, b, q in (("B1", "B0", "reversal candle"), ("B2", "B1", "high volume")):
                d_, lo, hi = X.diff_boot(res[(tf, side, a)], res[(tf, side, b)])
                info.append(dict(tf=tf, side=SIDE[side], comparison=f"{a} - {b}", question=q, diff=d_, ci_lo=lo, ci_hi=hi))
    info = pd.DataFrame(info)
    info.to_csv(OUT / "info_tests.csv", index=False)

    # equal-slice portfolios
    paths, pst = {}, []
    for tf in TFS:
        for side in SIDES:
            for arm in ("B0", "B2"):
                t = res[(tf, side, arm)]
                slices = []
                for sym, d in frames[tf].items():
                    v = pd.Series(1.0, index=cal_w)
                    level = 1.0
                    closes = d.set_index("ts").close if tf == "T2" else None
                    for x in t[t.sym == sym].sort_values("entry_ts").itertuples():
                        e_day, x_day = pd.Timestamp(x.entry_ts).normalize(), pd.Timestamp(x.exit_ts).normalize()
                        if tf == "T2":
                            held = cal_w[(cal_w >= e_day) & (cal_w < x_day)]
                            v.loc[held] = level * (1 + side * (closes.reindex(held).to_numpy() - x.entry) / x.entry)
                        level *= 1 + x.net
                        v.loc[cal_w >= x_day] = level
                    slices.append(v.to_numpy())
                eq = pd.Series(np.mean(slices, 0), index=cal_w)
                paths[f"{tf}_{SIDE[side]}_{arm}"] = eq
                path = np.r_[1.0, eq.to_numpy()]
                pst.append(dict(path=f"{tf}_{SIDE[side]}_{arm}", total=eq.iloc[-1] - 1,
                                maxdd=(path / np.maximum.accumulate(path) - 1).min()))
    for name, syms in (("BH_210", list(frames["T2"])), ("BH_40", [s for s in X.VP.KEYS])):
        insts = [i for i in (X.EM.instrument(X.VP.fname(s) if s == "M&M" else s, cal, uni) for s in syms) if i is not None]
        eq = X.EM.run(insts, "BH", COST["T2"], cal_w)["equity"]
        paths[name] = eq
        path = np.r_[1.0, eq.to_numpy()]
        pst.append(dict(path=name, total=eq.iloc[-1] - 1, maxdd=(path / np.maximum.accumulate(path) - 1).min()))
    pd.DataFrame(paths).to_csv(OUT / "paths.csv", index_label="date")
    pst = pd.DataFrame(pst)
    pst.to_csv(OUT / "portfolio.csv", index=False)

    print(f"Extreme distance from VWAP study. Window {X.WIN_START.date()} to {X.WIN_END.date()}. Intraday: "
          f"{len(frames['T1'])} stocks, 5-minute bars; positional: {len(frames['T2'])} stocks, daily bars.\n"
          f"Costs: T1 {COST['T1']:.2%} (stress {COST2['T1']:.2%}); T2 {COST['T2']:.2%} (futures {COST2['T2']:.2%}).\n")
    for tf in TFS:
        print(f"== {tf} {'intraday, session VWAP' if tf == 'T1' else 'positional, 20-day VWAP'}")
        for r in summ[summ.tf == tf].itertuples():
            print(f"  {r.side:5s} {r.arm:5s} trades {r.trades:5d} in {r.stocks:3d} stocks  win {r.win:.0%}  gross "
                  f"{pct(r.mean_gross, 3)}  net {pct(r.mean_net, 3)} [{pct(r.ci_lo, 3)}, {pct(r.ci_hi, 3)}]  median "
                  f"{pct(r.median_net, 3)}  PF {r.pf:.2f}  R {r.avg_R:+.3f}  exits stop/target/time "
                  f"{r.stop_share:.0%}/{r.target_share:.0%}/{r.time_share:.0%}  target trades gross {pct(r.target_gross, 3)}"
                  f"  y1 {pct(r.y1_net, 3)} ({r.y1_n})  y2 {pct(r.y2_net, 3)} ({r.y2_n})  at {COST2[tf]:.2%} "
                  f"{pct(r.mean_net_cost2, 3)}  risk {pct(r.risk_pct)} to VWAP {pct(r.reward_pct)}")
        print()
    print("Pre-registered verdicts (B2):")
    for r in summ[summ.arm == "B2"].itertuples():
        print(f"  {r.tf} {r.side:5s} net {pct(r.mean_net, 3)}; random entries: median {pct(r.null_median, 3)}, 5-95 % "
              f"{pct(r.null_p05, 3)}..{pct(r.null_p95, 3)}, p = {r.p_null:.3f} (needs < {ALPHA}) | P1 {r.P1} P2 {r.P2} "
              f"P3 {r.P3} -> {r.verdict}")
    print("\nInformation tests (difference in mean net per trade, month-resampled 95 % interval):")
    for r in info.itertuples():
        print(f"  {r.tf} {r.side:5s} {r.comparison} ({r.question}): {pct(r.diff, 3)} [{pct(r.ci_lo, 3)}, {pct(r.ci_hi, 3)}]")
    print("\nEqual-slice portfolios (idle money earns nothing):")
    for r in pst.itertuples():
        print(f"  {r.path:15s} total {pct(r.total, 1)}  max drawdown {pct(r.maxdd, 1)}")


if __name__ == "__main__":
    main()
