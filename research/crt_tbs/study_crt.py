"""The pre-registered 2-year study (PREREGISTRATION.md sections 5-7). Run from the repository root:
    python research/crt_tbs/study_crt.py > research/crt_tbs/results/study_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_crt as X  # noqa: E402

OUT = HERE / "results"
SIDE = {1: "long", -1: "short"}
COST = {("T1", "stocks"): 0.003, ("T1", "indices"): 0.0005, ("T2", "stocks"): 0.001, ("T2", "indices"): 0.0005}
COST2 = {("T1", "stocks"): 0.001, ("T1", "indices"): 0.001, ("T2", "stocks"): 0.002, ("T2", "indices"): 0.001}
ALPHA = 0.0125


def pct(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x * 100:+.{d}f}%"


def main():
    cal, uni = X.EM.calendar(), X.EM.core.load_universe()
    cal_w = X.EM.window(cal)
    frames = {
        ("T1", "stocks"): {s["sym"]: f for s in uni["stocks"] if (f := X.daily_frame(s["sym"], cal, uni)) is not None},
        ("T1", "indices"): {s: X.daily_frame(s, cal, uni) for s in ("NIFTY", "BANKNIFTY")},
        ("T2", "stocks"): {s: X.hourly_frame(s) for s in X.VP.KEYS},
        ("T2", "indices"): {s: X.hourly_frame(s) for s in ("NIFTY", "BANKNIFTY")},
    }
    cells = {}
    for (tf, uv), fr in frames.items():
        for side in (1, -1):
            for arm in ("CRT", "TBS"):
                for mode in ("X1", "X2"):
                    parts, sk = [], 0
                    for sym, d in fr.items():
                        t, s_ = X.trades(d, tf, side, arm, mode, COST[(tf, uv)], sym)
                        sk += s_
                        if len(t):
                            parts.append(t)
                    t = pd.concat(parts) if parts else pd.DataFrame()
                    cells[(tf, uv, side, arm, mode)] = (t, sk)
    allt = pd.concat([t.assign(universe=k[1]) for k, (t, _) in cells.items() if len(t)])
    allt.to_parquet(OUT / "trades_all.parquet", index=False)
    pd.concat([cells[(tf, "stocks", s, "TBS", "X1")][0] for tf in ("T1", "T2") for s in (1, -1)]).to_csv(
        OUT / "trades_TBS_X1_stocks.csv", index=False)

    nulls = {}
    for tf in ("T1", "T2"):
        for side in (1, -1):
            t = cells[(tf, "stocks", side, "TBS", "X1")][0]
            nulls[(tf, side)] = X.null_means(frames[(tf, "stocks")], t, tf, "X1", COST[(tf, "stocks")])
    pd.DataFrame({f"{tf}_{SIDE[s]}": v for (tf, s), v in nulls.items()}).to_csv(OUT / "null_means.csv", index=False)

    rows = []
    for (tf, uv, side, arm, mode), (t, sk) in cells.items():
        r = dict(tf=tf, universe=uv, side=SIDE[side], arm=arm, mode=mode, trades=len(t), skipped=sk)
        if len(t):
            lo, hi = X.month_boot(t.net.to_numpy(), t.month.to_numpy())
            w, l_ = t.net[t.net > 0], t.net[t.net <= 0]
            r.update(win=(t.net > 0).mean(), mean_gross=t.gross.mean(), mean_net=t.net.mean(),
                     median_net=t.net.median(), ci_lo=lo, ci_hi=hi, avg_win=w.mean(), avg_loss=l_.mean(),
                     pf=w.sum() / -l_.sum() if l_.sum() < 0 else np.inf,
                     target_share=(t.reason == "target").mean(), stop_share=(t.reason == "stop").mean(),
                     time_share=(t.reason == "time").mean(), y1_net=t.net[t.year == 1].mean(),
                     y2_net=t.net[t.year == 2].mean(), y1_n=int((t.year == 1).sum()), y2_n=int((t.year == 2).sum()),
                     mean_net_cost2=(t.gross - COST2[(tf, uv)]).mean(), risk_pct=t.risk_pct.mean(),
                     reward_pct=t.reward_pct.mean(), instruments=t.sym.nunique())
        if uv == "stocks" and arm == "TBS" and mode == "X1":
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
    for tf in ("T1", "T2"):
        for side in (1, -1):
            for mode in ("X1", "X2"):
                a, b = cells[(tf, "stocks", side, "TBS", mode)][0], cells[(tf, "stocks", side, "CRT", mode)][0]
                d_, lo, hi = X.diff_boot(a, b)
                info.append(dict(tf=tf, side=SIDE[side], mode=mode, diff=d_, ci_lo=lo, ci_hi=hi, tbs=len(a), crt=len(b)))
    info = pd.DataFrame(info)
    info.to_csv(OUT / "info_tests.csv", index=False)

    # equal-slice portfolios, X1 (every X1 trade opens and closes inside one candle of one session)
    paths, pst = {}, []
    for tf in ("T1", "T2"):
        syms = list(frames[(tf, "stocks")])
        for side in (1, -1):
            t = cells[(tf, "stocks", side, "TBS", "X1")][0]
            t = t.assign(day=pd.to_datetime(t.exit_ts).dt.normalize())
            g = t.groupby(["sym", "day"]).net.apply(lambda r: np.prod(1 + r)).unstack(0)
            g = g.reindex(index=cal_w, columns=syms).fillna(1.0).cumprod()
            eq = g.mean(axis=1)
            paths[f"{tf}_stocks_{SIDE[side]}"] = eq
            path = np.r_[1.0, eq.to_numpy()]
            pst.append(dict(path=f"{tf}_stocks_{SIDE[side]}", total=eq.iloc[-1] - 1,
                            maxdd=(path / np.maximum.accumulate(path) - 1).min()))
    for name, syms in (("BH_210", list(frames[("T1", "stocks")])), ("BH_40", list(frames[("T2", "stocks")]))):
        insts = [i for i in (X.EM.instrument(X.VP.fname(s), cal, uni) for s in syms) if i is not None]
        eq = X.EM.run(insts, "BH", 0.003, cal_w)["equity"]
        paths[name] = eq
        path = np.r_[1.0, eq.to_numpy()]
        pst.append(dict(path=name, total=eq.iloc[-1] - 1, maxdd=(path / np.maximum.accumulate(path) - 1).min()))
    pd.DataFrame(paths).to_csv(OUT / "paths.csv", index_label="date")
    pst = pd.DataFrame(pst)
    pst.to_csv(OUT / "portfolio.csv", index=False)

    print(f"CRT + TBS study. Window {X.WIN_START.date()} to {X.WIN_END.date()}. Daily: "
          f"{len(frames[('T1', 'stocks')])} stocks + Nifty, Bank Nifty; hourly: {len(frames[('T2', 'stocks')])} stocks + "
          f"Nifty, Bank Nifty.\nCosts: daily stocks 0.30 % (futures 0.10 %), hourly stocks 0.10 % (stress 0.20 %), indices "
          f"0.05 % (stress 0.10 %).\n")
    for tf in ("T1", "T2"):
        for uv in ("stocks", "indices"):
            print(f"== {tf} {'daily' if tf == 'T1' else 'hourly'}, {uv}")
            for r in summ[(summ.tf == tf) & (summ.universe == uv)].itertuples():
                if not r.trades:
                    continue
                print(f"  {r.side:5s} {r.arm} {r.mode} trades {r.trades:6d}  win {r.win:.0%}  gross {pct(r.mean_gross)}  net "
                      f"{pct(r.mean_net)} [{pct(r.ci_lo)}, {pct(r.ci_hi)}]  avg win {pct(r.avg_win, 2)} loss "
                      f"{pct(r.avg_loss, 2)}  PF {r.pf:.2f}  target/stop/time {r.target_share:.0%}/{r.stop_share:.0%}/"
                      f"{r.time_share:.0%}  y1 {pct(r.y1_net)} ({r.y1_n}) y2 {pct(r.y2_net)} ({r.y2_n})  alt cost "
                      f"{pct(r.mean_net_cost2)}  risk {pct(r.risk_pct, 2)} reward {pct(r.reward_pct, 2)}  skipped {r.skipped}")
            print()
    print("Pre-registered verdicts (TBS, X1, stocks):")
    for r in summ[(summ.universe == "stocks") & (summ.arm == "TBS") & (summ["mode"] == "X1")].itertuples():
        print(f"  {r.tf} {r.side:5s} net {pct(r.mean_net)}; random entries with the same stop and target: median "
              f"{pct(r.null_median)}, 5-95 % {pct(r.null_p05)}..{pct(r.null_p95)}, p = {r.p_null:.3f} (needs < {ALPHA}) "
              f"| P1 {r.P1} P2 {r.P2} P3 {r.P3} -> {r.verdict}")
    print("\nTBS minus CRT (stocks; difference in mean net per trade, month-resampled 95 % interval):")
    for r in info.itertuples():
        print(f"  {r.tf} {r.side:5s} {r.mode}: {pct(r.diff)} [{pct(r.ci_lo)}, {pct(r.ci_hi)}]  (TBS {r.tbs} vs CRT {r.crt} trades)")
    print("\nEqual-slice portfolios, TBS X1 (idle money earns nothing):")
    for r in pst.itertuples():
        print(f"  {r.path:16s} total {pct(r.total, 1)}  max drawdown {pct(r.maxdd, 1)}")


if __name__ == "__main__":
    main()
