"""VIX-sized weekly iron condor: primary run, sensitivities, tests and context (PREREGISTRATION.md).

    python research/iron_condor/study_ic.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_ic as I  # noqa: E402

E = I.E
RES = HERE / "results"
CASH = 0.065
VARIANTS = {"primary": (1.0, None), "closer 0.75 SD": (0.75, None), "further 1.25 SD": (1.25, None),
            "stop at 2x credit": (1.0, 2.0)}
SLIPS = {"real prices": 0.0, "slippage 0.25": 0.25}


def spot_series() -> E.Series1m:
    return E.Series1m.of(pd.read_parquet(E.DD / "spot_1m.parquet"))


def breach_share(sel: pd.DataFrame, spot: E.Series1m) -> float:
    out = []
    for r in sel.itertuples(index=False):
        s = r.settle_px if r.exit == "settle" else spot.ltp(np.datetime64(r.exit_t, "ns"))[0]
        out.append(s > r.k_sc or s < r.k_sp)
    return float(np.mean(out))


def moves(sel: pd.DataFrame, spot: E.Series1m) -> pd.Series:
    """Nifty's move from entry to exit, in units of the implied standard deviation used for the strikes."""
    out = []
    for r in sel.itertuples(index=False):
        s1 = r.settle_px if r.exit == "settle" else spot.ltp(np.datetime64(r.exit_t, "ns"))[0]
        out.append((s1 - r.spot) / r.sd)
    return pd.Series(out, index=sel.index)


def main() -> None:
    RES.mkdir(exist_ok=True)
    D = I.load()
    spot = spot_series()
    sessions = pd.DatetimeIndex(np.unique(spot.ts.astype("datetime64[D]")))
    rows, monthly, keep = [], [], {}
    for vname, (mult, stop) in VARIANTS.items():
        for sname, slip in SLIPS.items():
            t = I.all_trades(D, mult, slip, stop, mark_days=True)
            sel = I.select(t)
            days = sessions[(sessions >= sel.entry_t.min().normalize()) & (sessions <= sel.exit_t.max().normalize())]
            eq = E.daily_equity(sel, days)
            m = E.metrics(sel, eq)
            wins = sel.net[sel.net > 0].sum()
            worst5 = -sel.net.nsmallest(5).sum()
            m.update(variant=vname, fills=sname, mult=mult, stop=stop, weeks=len(t), skipped=len(t) - len(sel),
                     stop_exits=float((sel.exit == "stop").mean()), breach_share=breach_share(sel, spot),
                     worst5_loss=worst5, win_profit=wins, worst5_share=worst5 / wins if wins > 0 else np.nan,
                     mean_gross_noslip=float((sel.pts_noslip * sel.qty).mean()), avg_sd=float(sel.sd.mean()),
                     avg_short_dist=float(((sel.k_sc - sel.spot) + (sel.spot - sel.k_sp)).mean() / 2))
            # descriptive for every run (the pre-registered tests are on the primary run only)
            lo, hi = E.month_boot(sel.net.to_numpy(), sel.month.to_numpy())
            yr = sel.groupby("year").net.sum()
            m.update(ci_lo=lo, ci_hi=hi, year1=yr.get(1, np.nan), year2=yr.get(2, np.nan),
                     thu_net=sel.net[sel.era == "Thursday expiry"].sum(), tue_net=sel.net[sel.era == "Tuesday expiry"].sum())
            rows.append(m)
            tag = f"{vname.split()[0]}_{'real' if slip == 0 else 'slip'}"
            sel.drop(columns=["marks"]).to_csv(RES / f"trades_{tag}.csv", index=False)
            eq.rename("equity").to_frame().to_csv(RES / f"equity_{tag}.csv")
            keep[(vname, sname)] = sel
            mm = sel.groupby(sel.exit_t.dt.strftime("%Y-%m")).net.sum().rename("net").reset_index()
            monthly.append(mm.assign(variant=vname, fills=sname))
    S = pd.DataFrame(rows)
    S.to_csv(RES / "summary.csv", index=False)
    pd.concat(monthly).to_csv(RES / "monthly.csv", index=False)

    # tests on the primary run (real prices), plus the same statistics with slippage
    tests = []
    for sname in SLIPS:
        sel = keep[("primary", sname)]
        lo, hi = E.month_boot(sel.net.to_numpy(), sel.month.to_numpy())
        g = (sel.pts_noslip * sel.qty).to_numpy()
        glo, ghi = E.month_boot(g, sel.month.to_numpy())
        yr = sel.groupby("year").net.sum()
        era = sel.groupby("era").net.agg(["size", "sum", lambda x: (x > 0).mean()])
        tests.append(dict(fills=sname, trades=len(sel), mean_net=sel.net.mean(), ci_lo=lo, ci_hi=hi, P1=lo > 0,
                          mean_gross=g.mean(), gross_ci_lo=glo, gross_ci_hi=ghi, year1=yr.get(1, np.nan),
                          year2=yr.get(2, np.nan), P3=bool(yr.get(1, -1) > 0 and yr.get(2, -1) > 0),
                          thu_n=int(era.loc["Thursday expiry", "size"]), thu_net=era.loc["Thursday expiry", "sum"],
                          tue_n=int(era.loc["Tuesday expiry", "size"]), tue_net=era.loc["Tuesday expiry", "sum"]))
    TT = pd.DataFrame(tests)
    m0, m25 = TT.mean_net.iloc[0], TT.mean_net.iloc[1]
    TT["breakeven_slippage_pts"] = 0.25 * m0 / (m0 - m25) if m0 > 0 and m0 > m25 else np.nan
    TT.to_csv(RES / "tests.csv", index=False)

    # moves in standard deviations, for the payoff chart
    prim = keep[("primary", "real prices")].copy()
    prim["move_sd"] = moves(prim, spot).to_numpy()
    prim[["d", "spot", "sd", "move_sd", "credit", "pts", "net", "exit"]].to_csv(RES / "primary_moves.csv", index=False)

    # context: Nifty buy-and-hold and cash over the same span, and the VIX-direction credit spread on these weeks
    close = D.close
    first, last = prim.d.min(), prim.exit_t.max().normalize()
    yrs = (prim.exit_t.max() - prim.entry_t.min()).days / 365.0
    nae = pd.read_csv(I.RESEARCH / "nifty_alpha_edge" / "results" / "summary_2y_vix_real.csv", index_col=0)
    ctx = dict(first=first.date(), last=last.date(), years=yrs, nifty_ret=float(close.loc[last] / close.loc[first] - 1),
               cash_ret=(1 + CASH) ** yrs - 1, vix_spread_final=float(nae.loc["real", "final"]),
               excluded=", ".join(str(x.date()) for x in D.excluded.d))
    pd.Series(ctx).to_csv(RES / "context.csv", header=["value"])

    pd.set_option("display.width", 250)
    cols = ["variant", "fills", "trades", "final", "total_ret", "cagr", "max_dd_rs", "max_dd_pct", "sharpe",
            "win_rate", "avg_win", "avg_loss", "profit_factor", "expectancy", "worst", "best", "avg_credit_pts",
            "breach_share", "worst5_share", "stop_exits", "charges", "slippage"]
    print(S[[c for c in cols if c in S.columns]].to_string(index=False, float_format=lambda x: f"{x:,.3f}"))
    print(TT.to_string(index=False))
    print(ctx)


if __name__ == "__main__":
    main()
