"""The pre-registered 2-year study (PREREGISTRATION.md sections 5-6). Run from the repository root:
    python research/rsi_adx/study_ra.py > research/rsi_adx/results/study_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_ra as X  # noqa: E402

OUT = HERE / "results"
SIDE = {1: "long", -1: "short"}
COST = {("T1", "stocks"): 0.001, ("T1", "indices"): 0.0005, ("T2", "stocks"): 0.001, ("T2", "indices"): 0.0005}
STRESS = {("T1", "stocks"): 0.002, ("T1", "indices"): 0.001, ("T2", "stocks"): 0.002, ("T2", "indices"): 0.001}
ARMS, MODES, ALPHA = ("R0", "R1", "R2"), ("X1", "X2"), 0.025


def pct(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x * 100:+.{d}f}%"


def slice_value(d, tr, dates):
    """Daily value of one instrument's slice (starting at 1): finished trades compound, an open trade is marked at
    each close, and idle money earns nothing."""
    C = d.close.to_numpy(float)
    v = np.full(len(d), np.nan)
    level, nxt = 1.0, 0
    for r in tr.sort_values("entry_i").itertuples():
        j0, xi = int(r.entry_i), int(r.exit_i)
        v[nxt:j0] = level
        v[j0:xi] = level * (1 + r.side * (C[j0:xi] - r.entry) / r.entry)
        level *= 1 + r.net
        v[xi] = level
        nxt = xi + 1
    v[nxt:] = level
    return pd.Series(v, index=pd.DatetimeIndex(d.ts)).reindex(dates).ffill().fillna(1.0)


def stats_of(eq):
    path = np.r_[1.0, eq.to_numpy()]
    return eq.iloc[-1] - 1, (path / np.maximum.accumulate(path) - 1).min()


def main():
    cal, uni = X.EM.calendar(), X.EM.core.load_universe()
    cal_w = X.EM.window(cal)
    frames = {
        ("T1", "stocks"): {s["sym"]: f for s in uni["stocks"] if (f := X.frame("T1", s["sym"], cal, uni)) is not None},
        ("T1", "indices"): {s: X.frame("T1", s, cal, uni) for s in ("NIFTY", "BANKNIFTY")},
        ("T2", "stocks"): {s: X.frame("T2", s) for s in X.VP.KEYS},
        ("T2", "indices"): {s: X.frame("T2", s) for s in ("NIFTY", "BANKNIFTY")},
    }
    cells = {}
    for (tf, uv), fr in frames.items():
        for side in (-1, 1):
            for arm in ARMS:
                for mode in MODES:
                    parts, sk = [], 0
                    for sym, d in fr.items():
                        t, s_ = X.trades(d, tf, side, arm, mode, COST[(tf, uv)], sym)
                        sk += s_
                        if len(t):
                            parts.append(t)
                    cells[(tf, uv, side, arm, mode)] = (pd.concat(parts) if parts else pd.DataFrame(), sk)
    allt = pd.concat([t.assign(universe=k[1]) for k, (t, _) in cells.items() if len(t)])
    allt.to_parquet(OUT / "trades_all.parquet", index=False)
    pd.concat([cells[(tf, "stocks", s, "R1", "X1")][0] for tf in ("T1", "T2") for s in (-1, 1)]).to_csv(
        OUT / "trades_R1_X1_stocks.csv.gz", index=False)

    nulls = {}
    for tf in ("T1", "T2"):
        for side in (-1, 1):
            t = cells[(tf, "stocks", side, "R1", "X1")][0]
            nulls[(tf, side)] = X.null_means(frames[(tf, "stocks")], t, tf, COST[(tf, "stocks")])
    pd.DataFrame({f"{tf}_{SIDE[s]}": v for (tf, s), v in nulls.items()}).to_csv(OUT / "null_means.csv", index=False)

    rows = []
    for (tf, uv, side, arm, mode), (t, sk) in cells.items():
        r = dict(tf=tf, universe=uv, side=SIDE[side], arm=arm, mode=mode, trades=len(t), skipped=sk)
        if len(t):
            lo, hi = X.month_boot(t.net.to_numpy(), t.month.to_numpy())
            w, l_ = t.net[t.net > 0], t.net[t.net <= 0]
            r.update(instruments=t.sym.nunique(), per_inst_year=len(t) / len(frames[(tf, uv)]) / 2,
                     win=(t.net > 0).mean(), mean_gross=t.gross.mean(), mean_net=t.net.mean(),
                     median_net=t.net.median(), ci_lo=lo, ci_hi=hi, avg_win=w.mean(), avg_loss=l_.mean(),
                     pf=w.sum() / -l_.sum() if l_.sum() < 0 else np.inf,
                     target_share=(t.reason == "target").mean(), stop_share=(t.reason == "stop").mean(),
                     rsi_share=(t.reason == "rsi").mean(), time_share=(t.reason == "time").mean(),
                     median_bars=t.bars.median(), y1_net=t.net[t.year == 1].mean(), y2_net=t.net[t.year == 2].mean(),
                     y1_n=int((t.year == 1).sum()), y2_n=int((t.year == 2).sum()),
                     mean_net_stress=(t.gross - STRESS[(tf, uv)]).mean(), median_risk=t.risk_pct.median(),
                     risk_below_cost=(t.risk_pct < COST[(tf, uv)]).mean())
        if uv == "stocks" and arm == "R1" and mode == "X1":
            nm = nulls[(tf, side)]
            p = float((nm >= r["mean_net"]).mean())
            r.update(null_median=float(np.median(nm)), null_p05=float(np.percentile(nm, 5)),
                     null_p95=float(np.percentile(nm, 95)), p_null=p, P1=bool(r["mean_net"] > 0 and r["ci_lo"] > 0),
                     P2=bool(p < ALPHA), P3=bool(r["y1_net"] > 0 and r["y2_net"] > 0))
            r["verdict"] = ("pass" if r["P1"] and r["P2"] and r["P3"] else "not validated") if side == -1 else "mirror"
        rows.append(r)
    summ = pd.DataFrame(rows)
    summ.to_csv(OUT / "summary.csv", index=False)

    info = []
    for tf in ("T1", "T2"):
        for side in (-1, 1):
            for mode in MODES:
                for a, b in (("R1", "R0"), ("R2", "R1")):
                    ta, tb = cells[(tf, "stocks", side, a, mode)][0], cells[(tf, "stocks", side, b, mode)][0]
                    d_, lo, hi = X.diff_boot(ta, tb)
                    info.append(dict(tf=tf, side=SIDE[side], mode=mode, comparison=f"{a} - {b}", diff=d_, ci_lo=lo,
                                     ci_hi=hi, n_a=len(ta), n_b=len(tb)))
    info = pd.DataFrame(info)
    info.to_csv(OUT / "info_tests.csv", index=False)

    # equal slices, R1 X1: one slice per stock, never rebalanced
    paths, pst = {}, []
    for tf in ("T1", "T2"):
        fr = frames[(tf, "stocks")]
        for side in (-1, 1):
            t = cells[(tf, "stocks", side, "R1", "X1")][0]
            if tf == "T1":
                vals = [slice_value(d, t[t.sym == s], cal_w) for s, d in fr.items()]
                eq = pd.concat(vals, axis=1).mean(axis=1)
            else:  # every hourly trade ends the session it starts in
                t = t.assign(day=pd.to_datetime(t.exit_ts).dt.normalize())
                g = t.groupby(["sym", "day"]).net.apply(lambda x: np.prod(1 + x)).unstack(0)
                eq = g.reindex(index=cal_w, columns=list(fr)).fillna(1.0).cumprod().mean(axis=1)
            name = f"{tf}_stocks_{SIDE[side]}"
            paths[name] = eq
            tot, dd = stats_of(eq)
            pst.append(dict(path=name, total=tot, maxdd=dd))
    for name, syms in (("BH_210", list(frames[("T1", "stocks")])), ("BH_40", list(frames[("T2", "stocks")]))):
        insts = [i for i in (X.EM.instrument(X.VP.fname(s), cal, uni) for s in syms) if i is not None]
        eq = X.EM.run(insts, "BH", 0.003, cal_w)["equity"]
        paths[name] = eq
        tot, dd = stats_of(eq)
        pst.append(dict(path=name, total=tot, maxdd=dd))
    pd.DataFrame(paths).to_csv(OUT / "paths.csv", index_label="date")
    pst = pd.DataFrame(pst)
    pst.to_csv(OUT / "portfolio.csv", index=False)

    print(f"RSI & ADX study. Window {X.WIN_START.date()} to {X.WIN_END.date()}. Daily: "
          f"{len(frames[('T1', 'stocks')])} stocks + Nifty, Bank Nifty; hourly: {len(frames[('T2', 'stocks')])} stocks + "
          f"Nifty, Bank Nifty.\nCosts: stocks 0.10 % (stress 0.20 %), indices 0.05 % (stress 0.10 %).\n")
    for tf in ("T1", "T2"):
        for uv in ("stocks", "indices"):
            print(f"== {tf} {'daily' if tf == 'T1' else 'hourly'}, {uv}")
            for r in summ[(summ.tf == tf) & (summ.universe == uv)].itertuples():
                if not r.trades:
                    print(f"  {r.side:5s} {r.arm} {r.mode} no trades")
                    continue
                print(f"  {r.side:5s} {r.arm} {r.mode} trades {r.trades:5d} ({r.per_inst_year:.1f}/instrument-year)  win "
                      f"{r.win:.0%}  gross {pct(r.mean_gross)}  net {pct(r.mean_net)} [{pct(r.ci_lo)}, {pct(r.ci_hi)}]  "
                      f"avg win {pct(r.avg_win, 2)} loss {pct(r.avg_loss, 2)}  PF {r.pf:.2f}  target/stop/rsi/time "
                      f"{r.target_share:.0%}/{r.stop_share:.0%}/{r.rsi_share:.0%}/{r.time_share:.0%}  held "
                      f"{r.median_bars:.0f}  y1 {pct(r.y1_net)} ({r.y1_n}) y2 {pct(r.y2_net)} ({r.y2_n})  stress "
                      f"{pct(r.mean_net_stress)}  risk med {pct(r.median_risk, 2)} (<cost {r.risk_below_cost:.0%})  "
                      f"skipped {r.skipped}")
            print()
    print("Pre-registered verdicts (R1, exit X1, stocks; primary = short, long = mirror):")
    for r in summ[(summ.universe == "stocks") & (summ.arm == "R1") & (summ["mode"] == "X1")].itertuples():
        print(f"  {r.tf} {r.side:5s} net {pct(r.mean_net)}; random entries with the same stop and target: median "
              f"{pct(r.null_median)}, 5-95 % {pct(r.null_p05)}..{pct(r.null_p95)}, p = {r.p_null:.3f} (needs < {ALPHA}) "
              f"| P1 {r.P1} P2 {r.P2} P3 {r.P3} -> {r.verdict}")
    print("\nArm comparisons (stocks; difference in mean net per trade, month-resampled 95 % interval):")
    for r in info.itertuples():
        print(f"  {r.tf} {r.side:5s} {r.mode} {r.comparison}: {pct(r.diff)} [{pct(r.ci_lo)}, {pct(r.ci_hi)}]  "
              f"({r.n_a} vs {r.n_b} trades)")
    print("\nEqual-slice portfolios, R1 X1 (idle money earns nothing; daily trades marked at each close):")
    for r in pst.itertuples():
        print(f"  {r.path:16s} total {pct(r.total, 1)}  max drawdown {pct(r.maxdd, 1)}")


if __name__ == "__main__":
    main()
