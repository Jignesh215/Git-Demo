"""The pre-registered 2-year study (PREREGISTRATION.md sections 5-7), plus one labelled post-hoc check.
Run from the repository root:  python research/oi_cpr/study_oicpr.py > research/oi_cpr/results/study_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_oicpr as X  # noqa: E402

OUT = HERE / "results"
COST, STRESS, ALPHA = 0.0005, 0.001, 0.025
ARMS, SIDES, MODES = ("C0", "C1", "C1r", "C1tc"), (1, -1), ("X1", "X2")
SIDE = {1: "long", -1: "short"}


def pct(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x * 100:+.{d}f}%"


def main(end=None):
    b, info = X.build(end)
    info.to_csv(OUT / "session_info.csv", index=False)
    cells, skips = {}, {}
    for arm in ARMS:
        for side in SIDES:
            for mode in MODES:
                t, sk = X.trades(b, side, arm, mode, COST)
                cells[(arm, side, mode)], skips[(arm, side, mode)] = t, sk
    allt = pd.concat([t for t in cells.values() if len(t)])
    allt.to_csv(OUT / "trades_all.csv", index=False)

    nulls = {s: X.null_means(b, cells[("C1", s, "X1")], COST) for s in SIDES}
    pd.DataFrame({SIDE[s]: v for s, v in nulls.items()}).to_csv(OUT / "null_means.csv", index=False)

    rows = []
    for (arm, side, mode), t in cells.items():
        if not len(t):
            rows.append(dict(arm=arm, side=SIDE[side], mode=mode, trades=0))
            continue
        lo, hi = X.month_boot(t.net.to_numpy(), t.month.to_numpy())
        w, l_ = t.net[t.net > 0], t.net[t.net <= 0]
        r = dict(arm=arm, side=SIDE[side], mode=mode, trades=len(t), days_share=len(t) / b.day.nunique(),
                 win=(t.net > 0).mean(), mean_gross=t.gross.mean(), mean_net=t.net.mean(), median_net=t.net.median(),
                 ci_lo=lo, ci_hi=hi, pf=w.sum() / -l_.sum() if l_.sum() < 0 else np.inf,
                 avg_win=w.mean(), avg_loss=l_.mean(), stop_share=(t.reason == "stop").mean(),
                 ema_share=(t.reason == "ema").mean(), target_share=(t.reason == "target").mean(),
                 time_share=(t.reason == "time").mean(), y1_net=t.net[t.year == 1].mean(), y2_net=t.net[t.year == 2].mean(),
                 y1_n=int((t.year == 1).sum()), y2_n=int((t.year == 2).sum()), mean_net_stress=(t.gross - STRESS).mean(),
                 risk_pct=t.risk_pct.mean(), total=float(np.prod(1 + t.net) - 1), skipped=skips[(arm, side, mode)])
        if arm == "C1" and mode == "X1":
            nm = nulls[side]
            p = float((nm >= r["mean_net"]).mean())
            r.update(null_median=float(np.median(nm)), null_p05=float(np.percentile(nm, 5)),
                     null_p95=float(np.percentile(nm, 95)), p_null=p, P1=bool(r["mean_net"] > 0 and lo > 0),
                     P2=bool(p < ALPHA), P3=bool(r["y1_net"] > 0 and r["y2_net"] > 0))
            r["verdict"] = "pass" if r["P1"] and r["P2"] and r["P3"] else "not validated"
        rows.append(r)
    summ = pd.DataFrame(rows)
    summ.to_csv(OUT / "summary.csv", index=False)

    info_t = []
    for side in SIDES:
        for mode in MODES:
            for a, c, q in (("C1", "C0", "OI condition"), ("C1", "C1r", "image vs opposite OI reading")):
                ta, tc = cells[(a, side, mode)], cells[(c, side, mode)]
                if len(ta) and len(tc):
                    d, lo, hi = X.diff_boot(ta, tc)
                    info_t.append(dict(side=SIDE[side], mode=mode, comparison=f"{a} - {c}", question=q, diff=d,
                                       ci_lo=lo, ci_hi=hi))
    info_t = pd.DataFrame(info_t)
    info_t.to_csv(OUT / "info_tests.csv", index=False)

    # equity (long and short together, X1) and Nifty buy-and-hold
    days = pd.DatetimeIndex(sorted(b.day.unique()))
    paths = {}
    for arm in ("C0", "C1", "C1r"):
        t = pd.concat([cells[(arm, s, "X1")] for s in SIDES]).sort_values("exit_ts")
        daily = t.groupby(pd.to_datetime(t.exit_ts).dt.normalize()).net.apply(lambda r: np.prod(1 + r))
        paths[arm] = daily.reindex(days, fill_value=1.0).cumprod()
    last = b.groupby("day").close.last()
    first_open = b[b.day == days[0]].open.iloc[0]
    paths["NIFTY"] = last.reindex(days) / first_open
    pd.DataFrame(paths).to_csv(OUT / "paths.csv", index_label="date")

    # post-hoc (not pre-registered): OI balance at 10:30 vs the rest of the session
    rows_p = []
    for d, g in b.groupby("day"):
        at = g[g.hm == 1030]
        after = g[g.hm >= 1035]
        if len(at) and len(after) and np.isfinite(at.dCE.iloc[0]) and np.isfinite(at.dPE.iloc[0]):
            rows_p.append(dict(day=d, balance=at.dCE.iloc[0] - at.dPE.iloc[0],
                               rest=after.close.iloc[-1] / after.open.iloc[0] - 1))
    ph = pd.DataFrame(rows_p)
    ph["bucket"] = pd.qcut(ph.balance, 5, labels=["Q1 puts building most", "Q2", "Q3", "Q4", "Q5 calls building most"])
    posthoc = ph.groupby("bucket", observed=True).rest.agg(["mean", "count"])
    posthoc.to_csv(OUT / "posthoc_oi_balance.csv")
    rho = ph[["balance", "rest"]].corr(method="spearman").iloc[0, 1]

    # print
    print(f"OI + CPR + EMA 20 study, Nifty 50, 5-minute bars. Window {days[0].date()} to {days[-1].date()} "
          f"({len(days)} sessions). Cost {COST:.2%} round trip (stress {STRESS:.2%}).")
    print(f"Option OI: {info.expiry.nunique()} expiries, median {int(info.contracts.median())} contracts per session "
          f"(min {info.contracts.min()}).")
    cb = ((b.dCE > 0) & (b.dCE > b.dPE)).mean()
    pb = ((b.dPE > 0) & (b.dPE > b.dCE)).mean()
    print(f"Bars with call build-up {cb:.0%}, put build-up {pb:.0%} (09:15-15:10, all sessions).\n")
    for mode in MODES:
        print(f"== Exit {mode} ({'stop at P, close against EMA 20, 15:15' if mode == 'X1' else 'stop at P, target R2/S2, 15:15'})")
        for r in summ[summ["mode"] == mode].itertuples():
            if not r.trades:
                print(f"  {r.side:5s} {r.arm:4s} no trades")
                continue
            print(f"  {r.side:5s} {r.arm:4s} trades {r.trades:4d} ({r.days_share:.0%} of sessions)  win {r.win:.0%}  gross "
                  f"{pct(r.mean_gross)}  net {pct(r.mean_net)} [{pct(r.ci_lo)}, {pct(r.ci_hi)}]  median {pct(r.median_net)}"
                  f"  avg win {pct(r.avg_win)} loss {pct(r.avg_loss)}  PF {r.pf:.2f}  exits stop/ema/target/time "
                  f"{r.stop_share:.0%}/{r.ema_share:.0%}/{r.target_share:.0%}/{r.time_share:.0%}  y1 {pct(r.y1_net)} "
                  f"({r.y1_n}) y2 {pct(r.y2_net)} ({r.y2_n})  stress {pct(r.mean_net_stress)}  total {pct(r.total, 1)}  "
                  f"risk {pct(r.risk_pct, 2)}  skipped {r.skipped}")
        print()
    print("Pre-registered verdicts (C1, exit X1):")
    for r in summ[(summ.arm == "C1") & (summ["mode"] == "X1")].itertuples():
        print(f"  {r.side:5s} net {pct(r.mean_net)}; random entries on the same side of EMA 20: median "
              f"{pct(r.null_median)}, 5-95 % {pct(r.null_p05)}..{pct(r.null_p95)}, p = {r.p_null:.3f} (needs < {ALPHA}) "
              f"| P1 {r.P1} P2 {r.P2} P3 {r.P3} -> {r.verdict}")
    print("\nInformation tests (difference in mean net per trade, month-resampled 95 % interval):")
    for r in info_t.itertuples():
        print(f"  {r.side:5s} {r.mode} {r.comparison} ({r.question}): {pct(r.diff)} [{pct(r.ci_lo)}, {pct(r.ci_hi)}]")
    print("\nCompounded over the window, long and short together, exit X1 (cost 0.05 %):")
    for k, v in paths.items():
        print(f"  {k:5s} {v.iloc[-1] - 1:+.1%}")
    print(f"\nPost-hoc (not pre-registered): OI balance at 10:30 (call change minus put change) vs the Nifty return "
          f"from 10:35 to 15:15, {len(ph)} sessions; Spearman correlation {rho:+.3f}")
    for k, r in posthoc.iterrows():
        print(f"  {k:24s} mean {r['mean'] * 100:+.3f}% ({int(r['count'])} sessions)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
