"""The pre-registered 2-year study (PREREGISTRATION.md sections 5-7). Run from the repository root:
    python research/vp_fvg/study_vpfvg.py > research/vp_fvg/results/study_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_vpfvg as E  # noqa: E402

OUT = HERE / "results"
ARMS, SIDES, TFS = ("A0", "A1b", "A1"), (1, -1), ("T1", "T2")
COST = {"T1": 0.001, "T2": 0.003}
COST2 = {"T1": 0.002, "T2": 0.001}  # T1 stress, T2 futures sensitivity
SIDE = {1: "long", -1: "short"}
ALPHA = {1: 0.025, -1: 0.0125}


def pct(x, d=2):
    return "n/a" if x is None or not np.isfinite(x) else f"{x * 100:+.{d}f}%"


def main():
    trades, counts, books, d5s = {}, {}, {"T1": {}, "T2": {}}, {}
    for sym in E.KEYS:
        d5 = E.load5(sym)
        d5s[sym] = d5
        books["T1"][sym], books["T2"][sym] = E.bars15(d5), E.bars_daily(sym, d5)
        for tf in TFS:
            b, cache = books[tf][sym], {}
            for side in SIDES:
                for arm in ARMS:
                    tr, c = E.simulate(b, E.setups(b, d5, tf, side, arm, cache), tf, side, COST[tf], sym)
                    trades.setdefault((tf, side, arm), []).extend(tr)
                    agg = counts.setdefault((tf, side, arm), {})
                    for k, v in c.items():
                        agg[k] = agg.get(k, 0) + v
    frames = {}
    for key, tr in trades.items():
        t = pd.DataFrame(tr)
        t["month"] = pd.to_datetime(t.fill_ts).dt.to_period("M").astype(str)
        t["year"] = E.year_of(t.fill_ts)
        frames[key] = t
    allt = pd.concat([f.assign(arm=k[2]) for k, f in frames.items()])
    allt.to_parquet(OUT / "trades_all.parquet", index=False)
    pd.concat([frames[(tf, s, "A1")].assign(arm="A1") for tf in TFS for s in SIDES]).to_csv(OUT / "trades_A1.csv",
                                                                                           index=False)

    # nulls for A1
    nulls = {}
    for tf in TFS:
        for side in SIDES:
            t = frames[(tf, side, "A1")]
            nulls[(tf, side)] = E.null_means(books[tf], t, tf, COST[tf])
    pd.DataFrame({f"{tf}_{SIDE[s]}": v for (tf, s), v in nulls.items()}).to_csv(OUT / "null_means.csv", index=False)

    rows = []
    for (tf, side, arm), t in frames.items():
        c = counts[(tf, side, arm)]
        lo, hi = E.month_boot(t.net.to_numpy(), t.month.to_numpy())
        w, l_ = t.net[t.net > 0], t.net[t.net <= 0]
        r = dict(tf=tf, side=SIDE[side], arm=arm, setups=c["setups"], filled=c["filled"],
                 fill_rate=c["filled"] / max(c["setups"], 1), cancel_target=c["cancel_target"], trades=len(t),
                 win=(t.net > 0).mean(), mean_gross=t.gross.mean(), mean_net=t.net.mean(), median_net=t.net.median(),
                 ci_lo=lo, ci_hi=hi, avg_R=t.R.mean(), pf=w.sum() / -l_.sum() if l_.sum() < 0 else np.inf,
                 stop_share=(t.reason == "stop").mean(), target_share=(t.reason == "target").mean(),
                 time_share=(t.reason == "time").mean(), y1_net=t.net[t.year == 1].mean(), y2_net=t.net[t.year == 2].mean(),
                 y1_n=int((t.year == 1).sum()), y2_n=int((t.year == 2).sum()),
                 mean_net_cost2=(t.gross - COST2[tf]).mean(), risk_pct=t.risk_pct.mean(),
                 reward_pct=t.reward_pct.mean(), stocks=t.sym.nunique())
        if arm == "A1":
            nm = nulls[(tf, side)]
            r.update(null_median=float(np.median(nm)), null_p05=float(np.percentile(nm, 5)),
                     null_p95=float(np.percentile(nm, 95)), p_null=float((nm >= r["mean_net"]).mean()),
                     P1=bool(r["mean_net"] > 0 and lo > 0), P2=bool((nm >= r["mean_net"]).mean() < ALPHA[side]),
                     P3=bool(r["y1_net"] > 0 and r["y2_net"] > 0))
            r["verdict"] = "pass" if r["P1"] and r["P2"] and r["P3"] else "not validated"
        rows.append(r)
    summ = pd.DataFrame(rows).sort_values(["tf", "side", "arm"], ascending=[True, True, True])
    summ.to_csv(OUT / "summary.csv", index=False)

    info = []
    for tf in TFS:
        for side in SIDES:
            for a, b_, q in (("A1b", "A0", "profile filter"), ("A1", "A1b", "profile target")):
                d, lo, hi = E.diff_boot(frames[(tf, side, a)], frames[(tf, side, b_)])
                info.append(dict(tf=tf, side=SIDE[side], comparison=f"{a} - {b_}", question=q, diff=d, ci_lo=lo, ci_hi=hi))
    info = pd.DataFrame(info)
    info.to_csv(OUT / "info_tests.csv", index=False)

    # equal-slice portfolios (A1 and A0) and buy-and-hold for T2
    paths, pstats = {}, []
    days = pd.DatetimeIndex(sorted(set(books["T2"]["RELIANCE"].day[(books["T2"]["RELIANCE"].day >= E.WIN_START)])))
    for tf in TFS:
        for side in SIDES:
            for arm in ("A0", "A1"):
                t = frames[(tf, side, arm)]
                slices = []
                for sym in E.KEYS:
                    ts_ = t[t.sym == sym].sort_values("fill_ts")
                    v = pd.Series(1.0, index=days)
                    b2 = books["T2"][sym].set_index("day").close
                    level = 1.0
                    for x in ts_.itertuples():
                        f_day, x_day = pd.Timestamp(x.fill_ts).normalize(), pd.Timestamp(x.exit_ts).normalize()
                        if tf == "T2":
                            held = days[(days >= f_day) & (days < x_day)]
                            v.loc[held] = level * (1 + side * (b2.reindex(held).to_numpy() - x.fill) / x.fill)
                        level *= 1 + x.net
                        v.loc[days >= x_day] = level
                    slices.append(v.to_numpy())
                eq = pd.Series(np.mean(slices, 0), index=days)
                paths[f"{tf}_{SIDE[side]}_{arm}"] = eq
                path = np.r_[1.0, eq.to_numpy()]
                pstats.append(dict(path=f"{tf}_{SIDE[side]}_{arm}", total=eq.iloc[-1] - 1,
                                   maxdd=(path / np.maximum.accumulate(path) - 1).min()))
    bh = []
    for sym in E.KEYS:
        b2 = books["T2"][sym].set_index("day")
        w = b2.loc[days]
        v = w.close / w.open.iloc[0] * (1 - COST["T2"] / 2)
        v.iloc[-1] *= 1 - COST["T2"] / 2
        bh.append(v.to_numpy())
    eq = pd.Series(np.mean(bh, 0), index=days)
    paths["BH_40"] = eq
    path = np.r_[1.0, eq.to_numpy()]
    pstats.append(dict(path="BH_40", total=eq.iloc[-1] - 1, maxdd=(path / np.maximum.accumulate(path) - 1).min()))
    pd.DataFrame(paths).to_csv(OUT / "paths.csv", index_label="date")
    pstats = pd.DataFrame(pstats)
    pstats.to_csv(OUT / "portfolio.csv", index=False)

    # print
    print(f"Volume Profile + FVG study. Window {E.WIN_START.date()} to {E.WIN_END.date()}, {len(E.KEYS)} stocks.\n"
          f"Costs: T1 intraday {COST['T1']:.2%} (stress {COST2['T1']:.2%}); T2 swing {COST['T2']:.2%} "
          f"(futures {COST2['T2']:.2%}).\n")
    for tf in TFS:
        print(f"== {tf} {'intraday, 15-minute bars' if tf == 'T1' else 'swing, daily bars'}")
        for r in summ[summ.tf == tf].itertuples():
            print(f"  {r.side:5s} {r.arm:3s} setups {r.setups:6d} filled {r.filled:5d} ({r.fill_rate:.0%})  trades "
                  f"{r.trades:5d} in {r.stocks} stocks  win {r.win:.0%}  gross {pct(r.mean_gross, 3)}  net "
                  f"{pct(r.mean_net, 3)} [{pct(r.ci_lo, 3)}, {pct(r.ci_hi, 3)}]  median {pct(r.median_net, 3)}  "
                  f"avg R {r.avg_R:+.3f}  PF {r.pf:.2f}  exits stop/target/time {r.stop_share:.0%}/{r.target_share:.0%}/"
                  f"{r.time_share:.0%}  year1 {pct(r.y1_net, 3)} ({r.y1_n})  year2 {pct(r.y2_net, 3)} ({r.y2_n})  "
                  f"at {COST2[tf]:.2%} cost {pct(r.mean_net_cost2, 3)}  risk {pct(r.risk_pct)} reward {pct(r.reward_pct)}")
        print()
    print("Pre-registered verdicts (A1):")
    for r in summ[summ.arm == "A1"].itertuples():
        print(f"  {r.tf} {r.side:5s} net {pct(r.mean_net, 3)}; random entries with the same bracket: median "
              f"{pct(r.null_median, 3)}, 5-95 % {pct(r.null_p05, 3)}..{pct(r.null_p95, 3)}, p = {r.p_null:.3f} "
              f"(needs < {ALPHA[1 if r.side == 'long' else -1]}) | P1 {r.P1} P2 {r.P2} P3 {r.P3} -> {r.verdict}")
    print("\nInformation tests (difference in mean net per trade, month-resampled 95 % interval):")
    for r in info.itertuples():
        print(f"  {r.tf} {r.side:5s} {r.comparison:9s} ({r.question}): {pct(r.diff, 3)} [{pct(r.ci_lo, 3)}, {pct(r.ci_hi, 3)}]")
    print("\nEqual-slice portfolios (40 stocks, each slice fully in its trade; idle money earns nothing):")
    for r in pstats.itertuples():
        print(f"  {r.path:15s} total {pct(r.total, 1)}  max drawdown {pct(r.maxdd, 1)}")


if __name__ == "__main__":
    main()
