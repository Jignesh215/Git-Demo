"""Oversold-40F over the last 2 years on the fresh Upstox pull (PLAN.md). Descriptive; the rules are frozen.

    python research/oversold40_2y/study_2y.py   -> results/*.csv and results/study_output.txt
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OS40 = HERE.parent / "oversold40"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(OS40))
sys.path.insert(0, str(HERE.parent / "oversold_system"))
import core  # noqa: E402
import evaluate  # noqa: E402
import replay  # noqa: E402
import engine_os as O  # noqa: E402
from check_2y import PX, WIN, load  # noqa: E402

RES = HERE / "results"
CAP = 1_000_000.0
COST = 0.003
SEED = 20261212
OUT = []


def p(*a):
    s = " ".join(str(x) for x in a)
    OUT.append(s)
    print(s)


def series_from_fresh(cfg, uni):
    """Indicator frames per series segment from the fresh pull, named as replay.load_series names them."""
    nifty, raw = load()
    n = nifty[~(nifty[PX] <= 0).any(axis=1)].reset_index(drop=True)
    cal = pd.DatetimeIndex(n.date)
    up = core.market_up(n, cfg)
    out = {}
    for s in uni["stocks"]:
        sym = s["sym"]
        d = core.clean(raw[sym], cal, cfg["restart_gap"], uni["drop_before"].get(sym))
        brk = uni["breaks"].get(sym, [])
        for k, seg in enumerate(core.split(d, brk)):
            if len(seg):
                out[sym if not brk else f"{sym}#{k}"] = core.indicators(seg, cal, up, cfg)
    return out, cal, up, n


def equivalence(cfg, uni, ser, cal):
    """E1: the fresh pull and the stored research panel give the same trades over the overlap (to 4 Dec 2026)."""
    old, cal_o, _ = replay.load_series(cfg, uni)
    per = (WIN[0], replay.END)
    res = {}
    for track, mf in (("main", True), ("shadow", False)):
        eo, to, _ = replay.run(old, cal_o, per, cfg, market_filter=mf, cost=COST, capital=CAP, integer=True)
        en, tn, _ = replay.run(ser, cal, per, cfg, market_filter=mf, cost=COST, capital=CAP, integer=True)
        cols = ["sym", "sig_date", "entry_date", "exit_date", "entry", "exit", "units", "why"]
        same_trades = len(to) == len(tn) and to[cols].reset_index(drop=True).equals(tn[cols].reset_index(drop=True))
        eq_diff = float(np.max(np.abs(eo.to_numpy() - en.to_numpy()))) if len(eo) == len(en) else np.inf
        res[track] = dict(trades_old=len(to), trades_new=len(tn), identical_trades=same_trades, max_equity_diff=eq_diff)
    return res


def trade_rupees(tr, cost):
    tr = tr.copy()
    tr["pnl_rs"] = tr.units * tr.exit * (1 - cost / 2) - tr.alloc
    tr["cost_rs"] = (tr.alloc - tr.units * tr.entry) + tr.units * tr.exit * cost / 2
    tr["ret_net"] = tr.pnl_rs / tr.alloc
    return tr


def streak(x):
    best = cur = 0
    for v in x:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    return best


def metrics(daily, tr, rf, info, sig_count):
    eq = daily.equity
    e1 = eq / CAP
    st = O.port_stats(e1, rf, daily.exposure)
    ret = e1.pct_change().fillna(e1.iloc[0] - 1.0)
    gaps = np.r_[1, np.diff(e1.index.values) / np.timedelta64(1, "D")]
    ex = ret.to_numpy() - ((1 + rf) ** (gaps / 365) - 1)
    down = ex[ex < 0]
    sortino = ex.mean() / np.sqrt((down ** 2).sum() / len(ex)) * np.sqrt(252) if len(down) else np.nan
    dd = eq / eq.cummax() - 1
    trough = dd.idxmin()
    peak = eq[:trough].idxmax()
    rec = eq[trough:][eq[trough:] >= eq[peak]]
    under = (dd < 0).to_numpy()
    mo = (1 + ret).resample("ME").prod() - 1
    wins, losses = tr.pnl_rs[tr.pnl_rs > 0], tr.pnl_rs[tr.pnl_rs <= 0]
    trading = tr.pnl_rs.sum()
    net = eq.iloc[-1] - CAP
    lo, hi = O.boot_ci_month(tr, "net_x", SEED) if len(tr) > 1 else (np.nan, np.nan)
    by_day = tr.groupby("sig_date").pnl_rs.sum().sort_values(ascending=False)
    ev = info["events"]
    return dict(
        final=eq.iloc[-1], net_profit=net, trading_profit=trading, interest=net - trading, total_ret=net / CAP,
        cagr=st["CAGR"], excess_cagr=st["ExcessCAGR"], vol=ret.std() * np.sqrt(252), sharpe_ex=st["ExSharpe"],
        sortino_ex=sortino, max_dd=st["MaxDD"], max_dd_rs=float((eq - eq.cummax()).min()),
        calmar=st["CAGR"] / abs(st["MaxDD"]) if st["MaxDD"] < 0 else np.nan,
        dd_peak=peak.date(), dd_trough=trough.date(), dd_recovered=rec.index[0].date() if len(rec) else "not yet",
        longest_underwater_sessions=streak(under), worst_month=mo.min(), worst_month_at=mo.idxmin().strftime("%b %Y"),
        best_month=mo.max(), best_month_at=mo.idxmax().strftime("%b %Y"), positive_months=(mo > 0).mean(),
        months=len(mo), avg_exposure=daily.exposure.mean(), max_exposure=daily.exposure.max(),
        max_exposure_at=daily.exposure.idxmax().date(), max_positions=int(daily.positions.max()),
        days_invested=(daily.positions > 0).mean(), max_new_in_day=int(daily.new.max()),
        trades=len(tr), trades_per_year=len(tr) / ((WIN[1] - WIN[0]).days / 365.25), signals=sig_count,
        skipped_full=int((ev.event == "skip_full").sum()) if len(ev) else 0,
        unaffordable=int((ev.event == "unaffordable").sum()) if len(ev) else 0,
        unaffordable_syms=", ".join(sorted(set(ev[ev.event == "unaffordable"].sym))) if len(ev) else "",
        win_rate=(tr.pnl_rs > 0).mean(), avg_win_rs=wins.mean(), avg_loss_rs=losses.mean(),
        avg_win_pct=tr.ret_net[tr.pnl_rs > 0].mean(), avg_loss_pct=tr.ret_net[tr.pnl_rs <= 0].mean(),
        payoff=wins.mean() / -losses.mean() if len(losses) and losses.mean() < 0 else np.nan,
        profit_factor=wins.sum() / -losses.sum() if losses.sum() < 0 else np.nan,
        expectancy_rs=tr.pnl_rs.mean(), mean_net_pct=tr.ret_net.mean(), median_net_pct=tr.ret_net.median(),
        mean_gross_pct=tr.gross.mean(), mean_net_x=tr.net_x.mean(), net_x_ci_lo=lo, net_x_ci_hi=hi,
        best_trade_rs=tr.pnl_rs.max(), worst_trade_rs=tr.pnl_rs.min(), best_trade_pct=tr.ret_net.max(),
        worst_trade_pct=tr.ret_net.min(), avg_hold_sessions=tr.hold.mean(),
        avg_position_rs=tr.alloc.mean(), max_losing_streak=streak((tr.sort_values(["exit_date", "sym"]).pnl_rs <= 0)),
        exits_rsi=int((tr.why == "exit_rsi").sum()), exits_time=int((tr.why == "exit_time").sum()),
        exits_period_end=int((tr.why == "period_end").sum()), exits_other=int((~tr.why.isin(
            ["exit_rsi", "exit_time", "period_end"])).sum()),
        costs_rs=tr.cost_rs.sum(), signal_days=len(by_day),
        best5_days_share=by_day.head(5).sum() / trading if trading > 0 else np.nan,
    )


def run_track(ser, cal, cfg, mf, cost=COST, integer=True):
    eq, tr, info = replay.run(ser, cal, WIN, cfg, market_filter=mf, cost=cost, capital=CAP if integer else 1.0,
                              integer=integer)
    daily = info["daily"].copy()
    if not integer:
        daily[["equity", "cash", "invested"]] *= CAP
        tr = tr.assign(alloc=tr.alloc * CAP, units=tr.units * CAP)
    return daily, trade_rupees(tr, cost), info


def main():
    RES.mkdir(exist_ok=True)
    cfg, uni = core.load_config(), core.load_universe()
    rf = cfg["cash_rate"]
    ser, cal, up, nifty = series_from_fresh(cfg, uni)
    p(f"Oversold-40F, frozen config {cfg['_hash']}, fresh Upstox pull; window {WIN[0].date()} to {WIN[1].date()}")
    eqv = equivalence(cfg, uni, ser, cal)
    p("E1 fresh pull vs stored research panel, 12 Dec 2024 to 4 Dec 2026:", eqv)

    w = cal[(cal >= WIN[0]) & (cal <= WIN[1])]
    sig = {k: int(sum(((d.date >= WIN[0]) & (d.date <= WIN[1]) & (d[k] == 1)).sum() for d in ser.values()))
           for k in ("signal", "setup")}
    runs = {
        "Oversold-40F (filter), primary": dict(mf=True, cfg=cfg, cost=COST, integer=True, sig=sig["signal"]),
        "Oversold-40 (no filter)": dict(mf=False, cfg=cfg, cost=COST, integer=True, sig=sig["setup"]),
        "Oversold-40F, idle cash earns nothing": dict(mf=True, cfg=dict(cfg, cash_rate=0.0), cost=COST, integer=True,
                                                     sig=sig["signal"]),
        "Oversold-40F, 0.10 % cost, fractional": dict(mf=True, cfg=cfg, cost=0.001, integer=False, sig=sig["signal"]),
    }
    rows, keep = {}, {}
    for name, r in runs.items():
        daily, tr, info = run_track(ser, cal, r["cfg"], r["mf"], r["cost"], r["integer"])
        m = metrics(daily, tr, r["cfg"]["cash_rate"], info, r["sig"])
        rows[name] = m
        keep[name] = (daily, tr, info)
    S = pd.DataFrame(rows)
    S.to_csv(RES / "summary.csv")

    # Nifty buy-and-hold and cash over the same closes
    nc = pd.Series(nifty.close.to_numpy(), index=pd.DatetimeIndex(nifty.date))
    nw = nc[(nc.index >= WIN[0]) & (nc.index <= WIN[1])]
    bh = O.bh_stats(nc, WIN, rf)
    bh_eq = CAP * nw / nw.iloc[0]
    bdd = bh_eq / bh_eq.cummax() - 1
    yrs = (WIN[1] - WIN[0]).days / 365
    nmo = (nw / nw.iloc[0]).resample("ME").last().pct_change()
    nmo.iloc[0] = (nw / nw.iloc[0]).resample("ME").last().iloc[0] - 1
    ctx = dict(nifty_start=nw.iloc[0], nifty_end=nw.iloc[-1], nifty_final_rs=bh_eq.iloc[-1], nifty_ret=nw.iloc[-1] / nw.iloc[0] - 1,
               nifty_cagr=bh["CAGR"], nifty_sharpe_ex=bh["ExSharpe"], nifty_max_dd=bh["MaxDD"],
               nifty_max_dd_trough=bdd.idxmin().date(), nifty_worst_month=nmo.min(),
               nifty_vol=(nw.pct_change().std() * np.sqrt(252)),
               cash_final_rs=CAP * (1 + rf) ** yrs, filter_on_share=float(up[(up.index >= WIN[0]) & (up.index <= WIN[1])].mean()),
               sessions=len(w), signals_filter=sig["signal"], signals_no_filter=sig["setup"])
    pd.Series(ctx).to_csv(RES / "context.csv", header=["value"])
    bh_eq.rename("equity").to_frame().to_csv(RES / "equity_nifty.csv")

    # per-run outputs
    tags = {"Oversold-40F (filter), primary": "main", "Oversold-40 (no filter)": "shadow",
            "Oversold-40F, idle cash earns nothing": "main_nocash", "Oversold-40F, 0.10 % cost, fractional": "main_010"}
    for name, (daily, tr, info) in keep.items():
        t = tags[name]
        daily.to_csv(RES / f"equity_{t}.csv")
        if t in ("main", "shadow"):
            tr.to_csv(RES / f"trades_{t}.csv", index=False)
            if len(info["events"]):
                info["events"].to_csv(RES / f"events_{t}.csv", index=False)

    # by period
    per_rows = []
    for name in ("Oversold-40F (filter), primary", "Oversold-40 (no filter)"):
        daily, tr, _ = keep[name]
        e = daily.equity
        for lab, (a, b) in {"Year 1 (12 Dec 2024 - 11 Dec 2025)": (WIN[0], pd.Timestamp("2025-12-11")),
                            "Year 2 (12 Dec 2025 - 11 Dec 2026)": (pd.Timestamp("2025-12-12"), WIN[1]),
                            "2025 (calendar)": (pd.Timestamp("2025-01-01"), pd.Timestamp("2025-12-31")),
                            "2026 to 11 Dec": (pd.Timestamp("2026-01-01"), WIN[1])}.items():
            prev = e[e.index < a]
            base = prev.iloc[-1] if len(prev) else CAP
            start = prev.index[-1] if len(prev) else e.index[0]
            g = e[(e.index >= a) & (e.index <= b)]
            r = g.iloc[-1] / base - 1
            days = (g.index[-1] - start).days
            tt = tr[(tr.exit_date >= a) & (tr.exit_date <= b)]
            nb = nc[(nc.index >= start) & (nc.index <= g.index[-1])]
            per_rows.append(dict(track=name, period=lab, ret=r, excess=(1 + r) / (1 + rf) ** (days / 365) - 1,
                                 profit_rs=g.iloc[-1] - base, trades=len(tt), win_rate=(tt.pnl_rs > 0).mean(),
                                 trade_pnl_rs=tt.pnl_rs.sum(), nifty_ret=nb.iloc[-1] / nb.iloc[0] - 1))
    P = pd.DataFrame(per_rows)
    P.to_csv(RES / "by_period.csv", index=False)

    # monthly table (main and shadow) with Nifty
    mrows = {}
    for name, t in (("Oversold-40F (filter), primary", "40F"), ("Oversold-40 (no filter)", "40 no filter")):
        e = keep[name][0].equity / CAP
        r = e.pct_change().fillna(e.iloc[0] - 1.0)
        mrows[t] = (1 + r).resample("ME").prod() - 1
    mrows["Nifty"] = nmo
    M = pd.DataFrame(mrows)
    M.index = M.index.strftime("%Y-%m")
    M.to_csv(RES / "monthly.csv")

    # design yardsticks and kill switches, descriptive
    daily, tr, _ = keep["Oversold-40F (filter), primary"]
    m = rows["Oversold-40F (filter), primary"]
    r12 = evaluate.rolling12_excess(daily.equity, rf)
    k2 = cfg["kill"]["rolling12_excess_p5"]
    yard = dict(F1=bool(m["mean_net_x"] > 0 and m["net_x_ci_lo"] > 0), F3=bool(m["excess_cagr"] > 0 and m["max_dd"] > -0.10),
                K1_breached=bool(m["max_dd"] <= cfg["kill"]["max_drawdown"]),
                K2_min_rolling12=float(r12.min()) if len(r12) else np.nan,
                K2_min_at=str(r12.idxmin().date()) if len(r12) else "",
                K2_sessions_below=int((r12 < k2).sum()), K2_threshold=k2)
    pd.Series(yard).to_csv(RES / "yardsticks.csv", header=["value"])

    pd.set_option("display.width", 250, "display.max_columns", 20, "display.max_rows", 200)
    p("\n== Summary (all runs)")
    p(S.to_string())
    p("\n== Context")
    p(ctx)
    p("\n== By period")
    p(P.to_string(index=False))
    p("\n== Monthly returns")
    p(M.to_string(float_format=lambda v: f"{v:+.2%}"))
    p("\n== Design yardsticks (descriptive)")
    p(yard)
    (RES / "study_output.txt").write_text("\n".join(OUT) + "\n")


if __name__ == "__main__":
    main()
