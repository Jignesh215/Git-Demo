"""The pre-registered 2-year study (PREREGISTRATION.md sections 5-7). Run from the repository root:
    python research/vwap_ema_breakout/study_veb.py > research/vwap_ema_breakout/results/study_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_veb as X  # noqa: E402

OUT = HERE / "results"
SIDE = {1: "long (call)", -1: "short (put)"}
COST = {"F": 0.0005, "O": 0.005}
STRESS = {"F": 0.001, "O": 0.01}
MODES, ALPHA = ("X1", "X2"), 0.025


def pct(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x * 100:+.{d}f}%"


def stats(t, inst):
    lo, hi = X.month_boot(t.net.to_numpy(), t.month.to_numpy())
    w, l_ = t.net[t.net > 0], t.net[t.net <= 0]
    return dict(trades=len(t), win=(t.net > 0).mean(), mean_gross=t.gross.mean(), mean_net=t.net.mean(),
                median_net=t.net.median(), ci_lo=lo, ci_hi=hi, avg_win=w.mean(), avg_loss=l_.mean(),
                pf=w.sum() / -l_.sum() if l_.sum() < 0 else np.inf, median_bars=t.bars.median(),
                y1_net=t.net[t.year == 1].mean(), y2_net=t.net[t.year == 2].mean(), y1_n=int((t.year == 1).sum()),
                y2_n=int((t.year == 2).sum()), mean_net_stress=(t.gross - STRESS[inst]).mean(),
                stop_share=(t.reason == "stop").mean(), target_share=(t.reason == "target").mean(),
                signal_share=(t.reason == "signal").mean(), time_share=(t.reason == "time").mean())


def main():
    d = X.futures_frame()
    dl = X.day_last(d)
    opt = X.Options()
    sessions = d.day[d.ts >= X.WIN_START].nunique()
    cells = {}
    for side in (1, -1):
        for arm in X.ARMS:
            for mode in MODES:
                f, fsk = X.trades(d, side, arm, mode, COST["F"], dl)
                o, osk = X.option_trades(f, opt, COST["O"])
                cells[("F", side, arm, mode)] = (f, fsk)
                cells[("O", side, arm, mode)] = (o, osk)
    pd.concat([t.assign(inst=k[0]) for k, (t, _) in cells.items() if len(t)]).to_parquet(OUT / "trades_all.parquet",
                                                                                           index=False)
    for inst in ("F", "O"):
        pd.concat([cells[(inst, s, "A2", m)][0] for s in (1, -1) for m in MODES]).to_csv(
            OUT / f"trades_A2_{'futures' if inst == 'F' else 'options'}.csv", index=False)

    tables = {1: X.option_tables(d, opt, "CE", dl), -1: X.option_tables(d, opt, "PE", dl)}
    nulls = {}
    for side in (1, -1):
        nulls[("F", side)] = X.null_futures(d, cells[("F", side, "A2", "X1")][0], COST["F"], dl=dl)
        nulls[("O", side)] = X.null_options(d, cells[("O", side, "A2", "X1")][0], tables, COST["O"], dl=dl)
    pd.DataFrame({f"{i}_{'long' if s == 1 else 'short'}": v for (i, s), v in nulls.items()}).to_csv(
        OUT / "null_means.csv", index=False)

    rows = []
    for (inst, side, arm, mode), (t, sk) in cells.items():
        r = dict(inst=inst, side=SIDE[side], arm=arm, mode=mode, skipped=sk if inst == "F" else sum(sk.values()),
                 per_session=len(t) / sessions)
        if len(t):
            r.update(stats(t, inst))
            r["median_risk"] = t.risk_pct.median() if inst == "F" else np.nan
            if inst == "O":
                r.update(median_premium=t.premium.median(), median_dte=t.dte.median())
        if arm == "A2" and mode == "X1":
            nm = nulls[(inst, side)]
            p = float((nm >= r["mean_net"]).mean())
            r.update(null_median=float(np.median(nm)), null_p05=float(np.percentile(nm, 5)),
                     null_p95=float(np.percentile(nm, 95)), p_null=p, P1=bool(r["mean_net"] > 0 and r["ci_lo"] > 0),
                     P2=bool(p < ALPHA), P3=bool(r["y1_net"] > 0 and r["y2_net"] > 0))
            r["verdict"] = ("pass" if r["P1"] and r["P2"] and r["P3"] else "not validated") if side == 1 else "mirror"
        rows.append(r)
    summ = pd.DataFrame(rows)
    summ.to_csv(OUT / "summary.csv", index=False)

    info = []
    for inst in ("F", "O"):
        for side in (1, -1):
            for a, b in (("A1", "A0"), ("A2", "A1"), ("A2", "A2n"), ("A3", "A2")):
                ta, tb = cells[(inst, side, a, "X1")][0], cells[(inst, side, b, "X1")][0]
                d_, lo, hi = X.diff_boot(ta, tb)
                info.append(dict(inst=inst, side=SIDE[side], comparison=f"{a} - {b}", diff=d_, ci_lo=lo, ci_hi=hi,
                                 n_a=len(ta), n_b=len(tb)))
    info = pd.DataFrame(info)
    info.to_csv(OUT / "info_tests.csv", index=False)

    # the option-exit approximation, measured on futures: exiting at the close of the candle where the stop or target
    # was touched, instead of at the level
    C = d.close.to_numpy()
    approx = []
    for side in (1, -1):
        f = cells[("F", side, "A2", "X1")][0]
        intra = f[~f.at_open & f.reason.isin(["stop", "target"])]
        alt = side * (C[intra.exit_i.to_numpy()] - intra.entry.to_numpy()) / intra.entry.to_numpy()
        approx.append(dict(side=SIDE[side], intrabar_exits=len(intra), share=len(intra) / len(f),
                           mean_at_level=intra.gross.mean(), mean_at_close=alt.mean(),
                           effect_per_trade=(alt - intra.gross.to_numpy()).sum() / len(f)))
    approx = pd.DataFrame(approx)
    approx.to_csv(OUT / "exit_approximation.csv", index=False)

    # option details (A2, X1)
    diag = []
    for side in (1, -1):
        o = cells[("O", side, "A2", "X1")][0]
        slope, icpt = np.polyfit(o.fut_gross, o.gross, 1)
        flat = o[o.fut_gross.abs() < 0.0002]
        row = dict(side=SIDE[side], trades=len(o), median_premium=o.premium.median(), median_dte=o.dte.median(),
                   median_bars=o.bars.median(), slope=slope, intercept=icpt, flat_n=len(flat),
                   flat_mean_gross=flat.gross.mean())
        for lo_, hi_, name in ((1, 2, "dte_1_2"), (3, 5, "dte_3_5"), (6, 99, "dte_6_plus")):
            g = o[(o.dte >= lo_) & (o.dte <= hi_)]
            row[f"{name}_n"], row[f"{name}_net"] = len(g), g.net.mean()
        diag.append(row)
    diag = pd.DataFrame(diag)
    diag.to_csv(OUT / "option_details.csv", index=False)

    # money: futures compounded at 1 x notional; options as Rs 10,000 of premium per trade
    days = pd.DatetimeIndex(sorted(d.day[d.ts >= X.WIN_START].unique()))
    spot = pd.read_parquet(X.OPT_DIR / "NIFTY_5m.parquet")
    spot["ts"] = spot.ts.dt.tz_localize(None)
    spot = spot[(spot.ts >= X.WIN_START) & (spot.ts < pd.Timestamp(X.WIN_END_X))]
    paths = {"NIFTY_BH": spot.groupby(spot.ts.dt.normalize()).close.last().reindex(days) / spot.open.iloc[0]}
    money = []
    for side in (1, -1):
        f = cells[("F", side, "A2", "X1")][0]
        g = f.assign(day=pd.to_datetime(f.exit_ts).dt.normalize()).groupby("day").net.apply(lambda x: np.prod(1 + x))
        eq = g.reindex(days).fillna(1.0).cumprod()
        path = np.r_[1.0, eq.to_numpy()]
        paths[f"F_{'long' if side == 1 else 'short'}"] = eq
        money.append(dict(path=f"futures {SIDE[side]}", total=eq.iloc[-1] - 1,
                          maxdd=(path / np.maximum.accumulate(path) - 1).min()))
        o = cells[("O", side, "A2", "X1")][0]
        pnl = o.assign(day=pd.to_datetime(o.exit_ts).dt.normalize()).groupby("day").net.sum().reindex(days).fillna(0)
        cum = (pnl * 10_000).cumsum()
        paths[f"O_{'long' if side == 1 else 'short'}_rs"] = cum
        money.append(dict(path=f"options {SIDE[side]} (Rs 10,000 premium a trade)", total=cum.iloc[-1],
                          maxdd=(cum - np.maximum.accumulate(np.r_[0.0, cum.to_numpy()])[1:]).min(),
                          premium_spent=10_000 * len(o)))
    pd.DataFrame(paths).to_csv(OUT / "paths.csv", index_label="date")
    money = pd.DataFrame(money)
    money.to_csv(OUT / "money.csv", index=False)

    print(f"Nifty VWAP + EMA 9/20 breakout study, 5-minute bars, {X.WIN_START.date()} to {X.WIN_END.date()} "
          f"({sessions} sessions).\nSignals on front-month Nifty futures. Futures cost 0.05 % (stress 0.10 %); "
          f"at-the-money weekly options cost 0.5 % of premium (stress 1.0 %).\n")
    for inst in ("F", "O"):
        for mode in MODES:
            print(f"== {'futures' if inst == 'F' else 'options (ATM weekly)'}, exit {mode}")
            for r in summ[(summ.inst == inst) & (summ["mode"] == mode)].itertuples():
                if not r.trades:
                    continue
                extra = (f"risk {pct(r.median_risk, 3)}" if inst == "F" else
                         f"premium {r.median_premium:.0f}, {r.median_dte:.0f} days to expiry")
                print(f"  {r.side:12s} {r.arm:3s} trades {r.trades:4d} ({r.per_session:.2f}/session)  win {r.win:.0%}  "
                      f"gross {pct(r.mean_gross)}  net {pct(r.mean_net)} [{pct(r.ci_lo)}, {pct(r.ci_hi)}]  avg win "
                      f"{pct(r.avg_win, 2)} loss {pct(r.avg_loss, 2)}  PF {r.pf:.2f}  stop/target/signal/time "
                      f"{r.stop_share:.0%}/{r.target_share:.0%}/{r.signal_share:.0%}/{r.time_share:.0%}  held "
                      f"{r.median_bars:.0f}  y1 {pct(r.y1_net)} ({r.y1_n}) y2 {pct(r.y2_net)} ({r.y2_n})  stress "
                      f"{pct(r.mean_net_stress)}  {extra}  skipped {r.skipped}")
            print()
    print("Pre-registered verdicts (A2 = the image, exit X1; primary = long, short = mirror):")
    for r in summ[(summ.arm == "A2") & (summ["mode"] == "X1")].itertuples():
        print(f"  {'futures' if r.inst == 'F' else 'options'} {r.side:12s} net {pct(r.mean_net)}; random entries: median "
              f"{pct(r.null_median)}, 5-95 % {pct(r.null_p05)}..{pct(r.null_p95)}, p = {r.p_null:.3f} (needs < {ALPHA}) "
              f"| P1 {r.P1} P2 {r.P2} P3 {r.P3} -> {r.verdict}")
    print("\nArm comparisons (X1; difference in mean net per trade, month-resampled 95 % interval):")
    for r in info.itertuples():
        print(f"  {'futures' if r.inst == 'F' else 'options'} {r.side:12s} {r.comparison:9s}: {pct(r.diff)} "
              f"[{pct(r.ci_lo)}, {pct(r.ci_hi)}]  ({r.n_a} vs {r.n_b} trades)")
    print("\nOption-exit approximation, measured on futures (A2, X1): exit at the close of the touching candle "
          "instead of at the level:")
    for r in approx.itertuples():
        print(f"  {r.side:12s} {r.intrabar_exits} intrabar exits ({r.share:.0%} of trades): mean {pct(r.mean_at_level)} "
              f"at the level vs {pct(r.mean_at_close)} at the close; effect on the mean per trade {pct(r.effect_per_trade)}")
    print("\nOption details (A2, X1):")
    for r in diag.itertuples():
        print(f"  {r.side:12s} {r.trades} trades, median premium {r.median_premium:.0f}, median {r.median_dte:.0f} days to "
              f"expiry, held {r.median_bars:.0f} candles; option return = {r.slope:.0f} x futures return "
              f"{'+' if r.intercept >= 0 else '-'} {abs(r.intercept) * 100:.2f}% ; trades where futures moved under "
              f"0.02 %: {r.flat_n}, option mean {pct(r.flat_mean_gross, 2)} before costs; net by days to expiry: 1-2 "
              f"{pct(r.dte_1_2_net, 2)} ({r.dte_1_2_n}), 3-5 {pct(r.dte_3_5_net, 2)} ({r.dte_3_5_n}), 6+ "
              f"{pct(r.dte_6_plus_net, 2)} ({r.dte_6_plus_n})")
    print("\nMoney (A2, X1):")
    for r in money.itertuples():
        if r.path.startswith("futures"):
            print(f"  {r.path:44s} total {pct(r.total, 1)}  max drawdown {pct(r.maxdd, 1)}")
        else:
            print(f"  {r.path:44s} total Rs {r.total:,.0f} on Rs {r.premium_spent:,.0f} of premium bought; worst "
                  f"drawdown Rs {r.maxdd:,.0f}")
    print(f"  Nifty 50 index, price only, first open to last close: {pct(paths['NIFTY_BH'].iloc[-1] - 1, 1)}")


if __name__ == "__main__":
    main()
