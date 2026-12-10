"""The pre-registered 2-year study (PREREGISTRATION.md sections 5-6). Run from the repository root:
    python research/linreg_scalp/study_lrs.py > research/linreg_scalp/results/study_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_lrs as X  # noqa: E402

OUT = HERE / "results"
COST, STRESS, ALPHA = 0.0005, 0.001, 0.05
SIDE = {1: "long", -1: "short", 0: "both"}


def pct(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x * 100:+.{d}f}%"


def stats(t):
    lo, hi = X.month_boot(t.net.to_numpy(), t.month.to_numpy())
    w, l_ = t.net[t.net > 0], t.net[t.net <= 0]
    return dict(trades=len(t), win=(t.net > 0).mean(), win_gross=(t.gross > 0).mean(), mean_gross=t.gross.mean(),
                mean_net=t.net.mean(), ci_lo=lo, ci_hi=hi, avg_win=w.mean(), avg_loss=l_.mean(),
                pf=w.sum() / -l_.sum() if l_.sum() < 0 else np.inf, median_bars=t.bars.median(),
                median_risk=t.risk_pct.median(), y1_net=t.net[t.year == 1].mean(), y2_net=t.net[t.year == 2].mean(),
                y1_n=int((t.year == 1).sum()), y2_n=int((t.year == 2).sum()),
                net_stress=(t.gross - STRESS).mean(), stop_share=(t.reason == "stop").mean(),
                target_share=(t.reason == "target").mean(), signal_share=(t.reason == "signal").mean(),
                time_share=(t.reason == "time").mean())


def main():
    d = X.load()
    dl = X.day_last(d)
    sessions = d.day[d.ts >= X.WIN_START].nunique()
    cells = {}
    for side in (1, -1):
        for arm in X.ARMS:
            for mode in ("X1", "X2"):
                cells[(side, arm, mode)] = X.trades(d, side, arm, mode, COST, dl)
    for arm in X.ARMS:
        for mode in ("X1", "X2"):
            cells[(0, arm, mode)] = (pd.concat([cells[(1, arm, mode)][0], cells[(-1, arm, mode)][0]],
                                               ignore_index=True), cells[(1, arm, mode)][1] + cells[(-1, arm, mode)][1])
    pd.concat([t.assign(cell_side=SIDE[k[0]]) for k, (t, _) in cells.items() if k[0] != 0]).to_csv(
        OUT / "trades_all.csv.gz", index=False)

    nulls = {s: X.null_means(d, cells[(s, "A2", "X1")][0], COST, dl=dl) for s in (0, 1, -1)}
    pd.DataFrame({SIDE[s]: v for s, v in nulls.items()}).to_csv(OUT / "null_means.csv", index=False)

    rows = []
    for (side, arm, mode), (t, sk) in cells.items():
        r = dict(side=SIDE[side], arm=arm, mode=mode, skipped=sk, per_session=len(t) / sessions)
        r.update(stats(t))
        if arm == "A2" and mode == "X1":
            nm = nulls[side]
            p = float((nm >= r["mean_net"]).mean())
            r.update(null_median=float(np.median(nm)), null_p05=float(np.percentile(nm, 5)),
                     null_p95=float(np.percentile(nm, 95)), p_null=p)
            if side == 0:
                r.update(P1=bool(r["mean_net"] > 0 and r["ci_lo"] > 0), P2=bool(p < ALPHA),
                         P3=bool(r["y1_net"] > 0 and r["y2_net"] > 0))
                r["verdict"] = "pass" if r["P1"] and r["P2"] and r["P3"] else "not validated"
        rows.append(r)
    summ = pd.DataFrame(rows)
    summ.to_csv(OUT / "summary.csv", index=False)

    info = []
    for side in (0, 1, -1):
        for a, b in (("A1", "A0"), ("A2", "A1"), ("A2b", "A2")):
            ta, tb = cells[(side, a, "X1")][0], cells[(side, b, "X1")][0]
            d_, lo, hi = X.diff_boot(ta, tb)
            info.append(dict(side=SIDE[side], comparison=f"{a} - {b}", diff=d_, ci_lo=lo, ci_hi=hi, n_a=len(ta),
                             n_b=len(tb)))
    info = pd.DataFrame(info)
    info.to_csv(OUT / "info_tests.csv", index=False)

    # money: each side compounded at 1 x notional; both sides with half the capital each
    days = pd.DatetimeIndex(sorted(d.day[d.ts >= X.WIN_START].unique()))
    paths, money = {}, []
    for side in (1, -1):
        t = cells[(side, "A2", "X1")][0]
        g = t.assign(day=pd.to_datetime(t.exit_ts).dt.normalize()).groupby("day").net.apply(lambda x: np.prod(1 + x))
        paths[SIDE[side]] = g.reindex(days).fillna(1.0).cumprod()
    paths["both"] = (paths["long"] + paths["short"]) / 2
    c = d[d.ts >= X.WIN_START].groupby("day").close.last()
    paths["NIFTY_BH"] = c / d[d.ts >= X.WIN_START].open.iloc[0]
    for k, eq in paths.items():
        path = np.r_[1.0, eq.to_numpy()]
        money.append(dict(path=k, total=eq.iloc[-1] - 1, maxdd=(path / np.maximum.accumulate(path) - 1).min()))
    pd.DataFrame(paths).to_csv(OUT / "paths.csv", index_label="date")
    money = pd.DataFrame(money)
    money.to_csv(OUT / "money.csv", index=False)

    print(f"EMA 9/20 + LinReg candles + ADX scalping study: Nifty 50 index, 3-minute candles, {X.WIN_START.date()} to "
          f"{X.WIN_END.date()} ({sessions} sessions). Cost 0.05 % (stress 0.10 %).\n")
    for mode in ("X1", "X2"):
        print(f"== exit {mode}")
        for r in summ[summ["mode"] == mode].itertuples():
            print(f"  {r.side:5s} {r.arm:3s} trades {r.trades:5d} ({r.per_session:.2f}/session)  win {r.win:.0%} (before costs "
                  f"{r.win_gross:.0%})  gross {pct(r.mean_gross)}  net {pct(r.mean_net)} [{pct(r.ci_lo)}, {pct(r.ci_hi)}]  "
                  f"avg win {pct(r.avg_win)} loss {pct(r.avg_loss)}  PF {r.pf:.2f}  stop/target/signal/time "
                  f"{r.stop_share:.0%}/{r.target_share:.0%}/{r.signal_share:.0%}/{r.time_share:.0%}  held {r.median_bars:.0f}  "
                  f"y1 {pct(r.y1_net)} ({r.y1_n}) y2 {pct(r.y2_net)} ({r.y2_n})  stress {pct(r.net_stress)}  risk "
                  f"{pct(r.median_risk)}")
        print()
    print(f"Pre-registered verdict (A2, X1, both sides; alpha {ALPHA}) and each side:")
    for r in summ[(summ.arm == "A2") & (summ["mode"] == "X1")].itertuples():
        v = f" | P1 {r.P1} P2 {r.P2} P3 {r.P3} -> {r.verdict}" if r.side == "both" else ""
        print(f"  {r.side:5s} net {pct(r.mean_net)} [{pct(r.ci_lo)}, {pct(r.ci_hi)}]; random entries: median "
              f"{pct(r.null_median)}, 5-95 % {pct(r.null_p05)}..{pct(r.null_p95)}, p = {r.p_null:.3f}{v}")
    print("\nArm comparisons (X1; difference in mean net per trade, month-resampled 95 % interval):")
    for r in info.itertuples():
        print(f"  {r.side:5s} {r.comparison:8s}: {pct(r.diff)} [{pct(r.ci_lo)}, {pct(r.ci_hi)}]  ({r.n_a} vs {r.n_b} trades)")
    print("\nMoney (A2, X1, compounded at 1 x notional; 'both' = half the capital on each side):")
    for r in money.itertuples():
        print(f"  {r.path:9s} total {pct(r.total, 1)}  max drawdown {pct(r.maxdd, 1)}")


if __name__ == "__main__":
    main()
