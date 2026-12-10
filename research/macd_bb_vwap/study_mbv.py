"""The pre-registered 2-year study (PREREGISTRATION.md sections 5-7). Run from the repository root:
    python research/macd_bb_vwap/study_mbv.py > research/macd_bb_vwap/results/study_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_mbv as X  # noqa: E402

OUT = HERE / "results"
SIDE = {1: "long", -1: "short"}
COST = {"stocks": 0.001, "futures": 0.0005}
STRESS = {"stocks": 0.002, "futures": 0.001}
ARMS, MODES, ALPHA = ("A0", "A1", "A2", "A3", "A3e"), ("X1", "X2"), 0.025


def pct(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x * 100:+.{d}f}%"


def main():
    frames = {"stocks": {s: X.stock_frame(s) for s in X.VP.KEYS},
              "futures": {s: X.futures_frame(s) for s in ("NIFTY", "BANKNIFTY")}}
    caches = {u: {s: {} for s in fr} for u, fr in frames.items()}
    cells = {}
    for uv, fr in frames.items():
        for side in (1, -1):
            for arm in ARMS:
                for mode in MODES:
                    parts = [X.trades(d, side, arm, mode, COST[uv], s, caches[uv][s]) for s, d in fr.items()]
                    cells[(uv, side, arm, mode)] = pd.concat([p for p in parts if len(p)])
    pd.concat([t.assign(universe=k[0]) for k, t in cells.items()]).to_parquet(OUT / "trades_all.parquet", index=False)
    pd.concat([cells[(u, s, "A3", "X1")].assign(universe=u) for u in frames for s in (1, -1)]).to_csv(
        OUT / "trades_A3_X1.csv.gz", index=False)

    nulls = {(u, s): X.null_means(frames[u], caches[u], cells[(u, s, "A3", "X1")], s, "X1", COST[u])
             for u in frames for s in (1, -1)}
    pd.DataFrame({f"{u}_{SIDE[s]}": v for (u, s), v in nulls.items()}).to_csv(OUT / "null_means.csv", index=False)

    sessions = {u: len(set().union(*[set(d.day[d.ts >= X.WIN_START]) for d in fr.values()])) for u, fr in frames.items()}
    rows = []
    for (uv, side, arm, mode), t in cells.items():
        lo, hi = X.month_boot(t.net.to_numpy(), t.month.to_numpy())
        w, l_ = t.net[t.net > 0], t.net[t.net <= 0]
        r = dict(universe=uv, side=SIDE[side], arm=arm, mode=mode, trades=len(t),
                 per_day=len(t) / sessions[uv] / len(frames[uv]), win=(t.net > 0).mean(), mean_gross=t.gross.mean(),
                 mean_net=t.net.mean(), median_net=t.net.median(), ci_lo=lo, ci_hi=hi, avg_win=w.mean(),
                 avg_loss=l_.mean(), pf=w.sum() / -l_.sum() if l_.sum() < 0 else np.inf,
                 median_bars=t.bars.median(), time_share=(t.reason == "time").mean(),
                 y1_net=t.net[t.year == 1].mean(), y2_net=t.net[t.year == 2].mean(), y1_n=int((t.year == 1).sum()),
                 y2_n=int((t.year == 2).sum()), mean_net_stress=(t.gross - STRESS[uv]).mean())
        if arm == "A3" and mode == "X1":
            nm = nulls[(uv, side)]
            p = float((nm >= r["mean_net"]).mean())
            r.update(null_median=float(np.median(nm)), null_p05=float(np.percentile(nm, 5)),
                     null_p95=float(np.percentile(nm, 95)), p_null=p, P1=bool(r["mean_net"] > 0 and lo > 0),
                     P2=bool(p < ALPHA), P3=bool(r["y1_net"] > 0 and r["y2_net"] > 0))
            r["verdict"] = "pass" if r["P1"] and r["P2"] and r["P3"] else "not validated"
        rows.append(r)
    summ = pd.DataFrame(rows)
    summ.to_csv(OUT / "summary.csv", index=False)

    info = []
    for uv in frames:
        for side in (1, -1):
            for b in ("A0", "A1", "A2"):
                d_, lo, hi = X.diff_boot(cells[(uv, side, "A3", "X1")], cells[(uv, side, b, "X1")])
                info.append(dict(universe=uv, side=SIDE[side], comparison=f"A3 - {b}", diff=d_, ci_lo=lo, ci_hi=hi))
    info = pd.DataFrame(info)
    info.to_csv(OUT / "info_tests.csv", index=False)

    # equal slices, A3 X1 (all trades end the same session)
    days = pd.DatetimeIndex(sorted(set(frames["stocks"]["RELIANCE"].day[frames["stocks"]["RELIANCE"].ts >= X.WIN_START])))
    paths, pst = {}, []
    for uv in frames:
        for side in (1, -1):
            t = cells[(uv, side, "A3", "X1")]
            t = t.assign(day=pd.to_datetime(t.exit_ts).dt.normalize())
            g = t.groupby(["sym", "day"]).net.apply(lambda r: np.prod(1 + r)).unstack(0)
            g = g.reindex(index=days, columns=list(frames[uv])).fillna(1.0).cumprod()
            eq = g.mean(axis=1)
            paths[f"{uv}_{SIDE[side]}"] = eq
            path = np.r_[1.0, eq.to_numpy()]
            pst.append(dict(path=f"{uv}_{SIDE[side]}", total=eq.iloc[-1] - 1,
                            maxdd=(path / np.maximum.accumulate(path) - 1).min()))
    nf = frames["futures"]["NIFTY"]
    nf = nf[nf.ts >= X.WIN_START]
    paths["NIFTY_FUT_BH"] = (nf.groupby("day").close.last() / nf.open.iloc[0]).reindex(days).ffill()
    pd.DataFrame(paths).to_csv(OUT / "paths.csv", index_label="date")
    pst = pd.DataFrame(pst)
    pst.to_csv(OUT / "portfolio.csv", index=False)

    print(f"MACD + Bollinger + VWAP study, 5-minute bars, {X.WIN_START.date()} to {X.WIN_END.date()}.\n"
          f"Stocks: {len(frames['stocks'])} large caps, {sessions['stocks']} sessions, cost 0.10 % (stress 0.20 %). "
          f"Index futures: front-month Nifty and Bank Nifty, {sessions['futures']} sessions, cost 0.05 % (stress 0.10 %).\n")
    for uv in frames:
        for mode in MODES:
            print(f"== {uv}, exit {mode}")
            for r in summ[(summ.universe == uv) & (summ["mode"] == mode)].itertuples():
                print(f"  {r.side:5s} {r.arm:3s} trades {r.trades:6d} ({r.per_day:.2f} per instrument-day)  win {r.win:.0%}  "
                      f"gross {pct(r.mean_gross)}  net {pct(r.mean_net)} [{pct(r.ci_lo)}, {pct(r.ci_hi)}]  avg win "
                      f"{pct(r.avg_win)} loss {pct(r.avg_loss)}  PF {r.pf:.2f}  held {r.median_bars:.0f} bars  time-exit "
                      f"{r.time_share:.0%}  y1 {pct(r.y1_net)} y2 {pct(r.y2_net)}  stress {pct(r.mean_net_stress)}")
            print()
    print("Pre-registered verdicts (A3, exit X1; primary = long):")
    for r in summ[(summ.arm == "A3") & (summ["mode"] == "X1")].itertuples():
        print(f"  {r.universe:7s} {r.side:5s} net {pct(r.mean_net)}; random entries in the same state: median "
              f"{pct(r.null_median)}, 5-95 % {pct(r.null_p05)}..{pct(r.null_p95)}, p = {r.p_null:.3f} | P1 {r.P1} "
              f"P2 {r.P2} P3 {r.P3} -> {r.verdict}")
    print("\nInformation tests (X1; difference in mean net per trade, month-resampled 95 % interval):")
    for r in info.itertuples():
        print(f"  {r.universe:7s} {r.side:5s} {r.comparison}: {pct(r.diff)} [{pct(r.ci_lo)}, {pct(r.ci_hi)}]")
    print("\nEqual-slice portfolios, A3 X1:")
    for r in pst.itertuples():
        print(f"  {r.path:15s} total {pct(r.total, 1)}  max drawdown {pct(r.maxdd, 1)}")
    print(f"  Nifty futures buy and hold (front month, first open to last close, rolls ignored): "
          f"{pct(paths['NIFTY_FUT_BH'].iloc[-1] - 1, 1)}")


if __name__ == "__main__":
    main()
