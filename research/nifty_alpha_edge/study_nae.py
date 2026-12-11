"""Nifty Alpha Edge structure benchmark: both windows, all arms, nulls, skill curve, tests and sensitivities."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_nae as E  # noqa: E402

RES = HERE / "results"
WINDOWS = {"W2": pd.Timestamp("2024-12-11"), "W6": pd.Timestamp("2026-06-10")}
CASH = 0.065
PRIMARY = (1430, 0.25)
SETTINGS = {"primary": (1430, 0.25), "S1 decision 10:15": (1015, 0.25), "S2 slippage 1.0": (1430, 1.0)}


def arm_sides(D: E.Data, t: pd.DataFrame, arm: str, hm: int) -> np.ndarray:
    weeks = t.d.drop_duplicates()
    if arm == "B":
        return np.full(len(weeks), -1)
    if arm == "L":
        return np.full(len(weeks), 1)
    return np.array([E.vix_side(D, d, hm)[0] for d in weeks])


def sessions(D: E.Data, start: pd.Timestamp, end: pd.Timestamp) -> pd.DatetimeIndex:
    days = pd.DatetimeIndex(np.unique(D.spot.ts.astype("datetime64[D]")))
    return days[(days >= start) & (days <= end)]


def null_paths(t: pd.DataFrame, runs: int, p_skill: float | None, seed: int) -> tuple[pd.DataFrame, np.ndarray]:
    """Random/skilled runs: summary per run and the weekly cumulative-P&L paths (weeks x runs)."""
    rng = np.random.default_rng(seed)
    weeks = t.d.drop_duplicates().to_numpy()
    piv = t.pivot(index="d", columns="side", values="net").loc[weeks]
    better = np.where(piv[1].to_numpy() >= piv[-1].to_numpy(), 1, -1)
    rows, paths = [], np.zeros((len(weeks), runs))
    wpos = {d: i for i, d in enumerate(weeks)}
    for j in range(runs):
        u = rng.random(len(weeks))
        sides = np.where(u < 0.5, 1, -1) if p_skill is None else np.where(u < p_skill, better, -better)
        sel = E.pick(t, sides)
        inc = np.zeros(len(weeks))
        for r in sel.itertuples(index=False):
            inc[wpos[r.d]] = r.net
        paths[:, j] = np.cumsum(inc)
        eq = E.CAPITAL + np.r_[0.0, np.cumsum(sel.net.to_numpy())]
        peak = np.maximum.accumulate(eq)
        rows.append(dict(mean_net=sel.net.mean(), total=sel.net.sum(), trades=len(sel),
                         max_dd_pct=float(((eq - peak) / peak).min()), win_rate=float((sel.net > 0).mean())))
    return pd.DataFrame(rows), paths


def main() -> None:
    RES.mkdir(exist_ok=True)
    D = E.load()
    T = {}
    for name, (hm, slip) in SETTINGS.items():
        T[name] = E.all_trades(D, hm, slip, mark_days=True)
        T[name].drop(columns=["marks"]).to_csv(RES / f"trades_{name.split()[0]}.csv", index=False)

    summary, monthly, tests, eras, nulls, skill, sel_out = [], [], [], [], [], [], []
    for wname, wstart in WINDOWS.items():
        for sname, (hm, slip) in SETTINGS.items():
            t = T[sname][T[sname].d >= wstart].reset_index(drop=True)
            last_exit = t.exit_t.max()
            days = sessions(D, wstart, last_exit.normalize())
            for arm in ("B", "L", "V"):
                sides = arm_sides(D, t, arm, hm)
                sel = E.pick(t, sides)
                eq = E.daily_equity(sel, days)
                m = E.metrics(sel, eq)
                m.update(window=wname, setting=sname, arm=arm, weeks=t.d.nunique(), skipped=t.d.nunique() - len(sel),
                         stale_fills=int((sel.age_entry > E.STALE_MIN).sum() + (sel.age_exit > E.STALE_MIN).sum()),
                         bear_weeks=int((sel.side == -1).sum()))
                summary.append(m)
                if sname == "primary":
                    eq.rename(f"{wname}_{arm}").to_frame().to_csv(RES / f"equity_{wname}_{arm}.csv")
                    s2 = sel.drop(columns=["marks"]).assign(window=wname, arm=arm)
                    sel_out.append(s2)
                    mm = sel.groupby(sel.exit_t.dt.strftime("%Y-%m")).net.sum().rename("net").reset_index()
                    monthly.append(mm.assign(window=wname, arm=arm))
                    if wname == "W2":
                        lo, hi = E.month_boot(sel.net.to_numpy(), sel.month.to_numpy())
                        yr = sel.groupby("year").net.sum()
                        tests.append(dict(arm=arm, mean_net=sel.net.mean(), ci_lo=lo, ci_hi=hi, P1=lo > 0,
                                          year1=yr.get(1, np.nan), year2=yr.get(2, np.nan),
                                          P3=bool(yr.get(1, -1) > 0 and yr.get(2, -1) > 0)))
                        for era, g in sel.groupby("era"):
                            eras.append(dict(arm=arm, era=era, trades=len(g), net=g.net.sum(), mean=g.net.mean(),
                                             win_rate=(g.net > 0).mean(), target_exits=(g.exit == "target").mean()))
            if sname == "primary":
                nr, paths = null_paths(t, 1000, None, E.SEED)
                nr.assign(window=wname).to_csv(RES / f"null_{wname}.csv", index=False)
                band = pd.DataFrame({"d": t.d.drop_duplicates().to_numpy(), "p05": np.percentile(paths, 5, axis=1),
                                     "p50": np.percentile(paths, 50, axis=1), "p95": np.percentile(paths, 95, axis=1)})
                band.to_csv(RES / f"null_band_{wname}.csv", index=False)
                nulls.append(dict(window=wname, mean_net_p50=nr.mean_net.median(), mean_net_p95=nr.mean_net.quantile(.95),
                                  total_p05=nr.total.quantile(.05), total_p50=nr.total.median(),
                                  total_p95=nr.total.quantile(.95), p_loss=(nr.total < 0).mean(),
                                  dd_p50=nr.max_dd_pct.median(), dd_p05=nr.max_dd_pct.quantile(.05)))
                yrs = (last_exit - t.entry_t.min()).days / 365.0
                for p in (0.50, 0.55, 0.60, 0.65, 0.70):
                    sr, _ = null_paths(t, 1000, p, E.SEED + int(p * 100))
                    skill.append(dict(window=wname, p=p, total_p05=sr.total.quantile(.05), total_p50=sr.total.median(),
                                      total_p95=sr.total.quantile(.95), p_loss=(sr.total < 0).mean(),
                                      p_beat_cash=(sr.total > E.CAPITAL * ((1 + CASH) ** yrs - 1)).mean(),
                                      dd_p50=sr.max_dd_pct.median(), win_rate_p50=sr.win_rate.median()))

    S = pd.DataFrame(summary)
    S.to_csv(RES / "summary.csv", index=False)
    pd.concat(monthly).to_csv(RES / "monthly.csv", index=False)
    pd.concat(sel_out).to_csv(RES / "selected_trades.csv", index=False)
    N = pd.DataFrame(nulls)
    N.to_csv(RES / "null_summary.csv", index=False)
    TT = pd.DataFrame(tests)
    p95 = float(N.set_index("window").loc["W2", "mean_net_p95"])
    TT["null_p95"] = p95
    TT["P2"] = TT.mean_net > p95
    TT.to_csv(RES / "tests.csv", index=False)
    pd.DataFrame(eras).to_csv(RES / "eras.csv", index=False)
    pd.DataFrame(skill).to_csv(RES / "skill.csv", index=False)

    # context: Nifty and cash over each window
    ctx = []
    for wname, wstart in WINDOWS.items():
        t = T["primary"][T["primary"].d >= wstart]
        c0 = float(D.close.loc[t.d.min()])
        c1 = float(D.close.loc[t.exit_t.max().normalize()])
        yrs = (t.exit_t.max() - t.entry_t.min()).days / 365.0
        ctx.append(dict(window=wname, start=t.d.min().date(), end=t.exit_t.max().date(), nifty_ret=c1 / c0 - 1,
                        cash_ret=(1 + CASH) ** yrs - 1, years=yrs))
    pd.DataFrame(ctx).to_csv(RES / "context.csv", index=False)

    pd.set_option("display.width", 250)
    cols = ["window", "setting", "arm", "trades", "final", "total_ret", "cagr", "max_dd_pct", "sharpe", "win_rate",
            "profit_factor", "expectancy", "target_exits", "charges", "slippage", "skipped", "stale_fills"]
    print(S[cols].to_string(index=False, float_format=lambda x: f"{x:,.3f}"))
    print(TT.to_string(index=False))
    print(N.to_string(index=False))
    print(pd.DataFrame(skill).to_string(index=False))
    print(pd.DataFrame(eras).to_string(index=False))
    print(pd.DataFrame(ctx).to_string(index=False))
    extras()


def extras() -> None:
    """Direction accuracy per arm (share of weeks on the side that did better) and capital-exhaustion dates."""
    t = pd.read_csv(RES / "trades_primary.csv", parse_dates=["d"])
    piv = t.pivot(index="d", columns="side", values="net")
    better = pd.Series(np.where(piv[1] >= piv[-1], 1, -1), index=piv.index)
    s = pd.read_csv(RES / "selected_trades.csv", parse_dates=["d"])
    rows = []
    for (w, arm), g in s.groupby(["window", "arm"]):
        eq = pd.read_csv(RES / f"equity_{w}_{arm}.csv", index_col=0, parse_dates=True).iloc[:, 0]
        below2 = eq[eq < 2e5].index.min() if (eq < 2e5).any() else pd.NaT
        below0 = eq[eq < 0].index.min() if (eq < 0).any() else pd.NaT
        rows.append(dict(window=w, arm=arm, trades=len(g), accuracy=(g.side.to_numpy() == better.loc[g.d].to_numpy()).mean(),
                         net=g.net.sum(), bear_weeks=int((g.side == -1).sum()), min_equity=eq.min(),
                         min_equity_day=eq.idxmin().date(), first_below_2L=below2, first_below_0=below0))
    pd.DataFrame(rows).to_csv(RES / "accuracy.csv", index=False)
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "extras":
        extras()
    else:
        main()
