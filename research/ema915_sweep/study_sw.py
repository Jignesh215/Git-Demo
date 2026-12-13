"""6-month backtest of the 9/15 EMA + liquidity-sweep setup on Nifty options (PREREGISTRATION.md sections 3-4).

    python study_sw.py      -> results/*.csv, results/study_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_sw as W  # noqa: E402

RES = HERE / "results"
SEED = 20261213
OUT = []

VARIANTS = {
    "A primary (5-minute)": {},
    "B 3-minute candles": dict(tf=3),
    "C 15-minute candles": dict(tf=15),
    "D equal-low tolerance 0.02%": dict(tol=0.0002),
    "E equal-low tolerance 0.08%": dict(tol=0.0008),
    "F 9/15 crossover + retest, no sweep": dict(sweep=False),
    "G no retest: enter after MSS + crossover": dict(retest=False),
    "H target 2R": dict(target=2.0),
    "I target 3R": dict(target=3.0),
    "J same-day expiry on expiry days": dict(zero_dte=True),
    "K no slippage": dict(slip=0.0),
    "L slippage 0.5 point": dict(slip=0.5),
}


def p_(*a):
    s = " ".join(str(x) for x in a)
    OUT.append(s)
    print(s, flush=True)


def load_options() -> dict:
    o = pd.read_parquet(W.DD / "opt_1m.parquet")
    return {(pd.Timestamp(k[0]), pd.Timestamp(k[1]), float(k[2]), k[3]): g.sort_values("ts").reset_index(drop=True)
            for k, g in o.groupby(["day", "expiry", "strike", "type"])}


def boot_ci(x: pd.Series, groups: pd.Series, reps=10_000):
    g = pd.DataFrame(dict(x=x.to_numpy(), g=groups.to_numpy())).groupby("g").x
    s, n = g.sum().to_numpy(), g.size().to_numpy()
    if len(s) < 2:
        return np.nan, np.nan
    idx = np.random.default_rng(SEED).integers(0, len(s), size=(reps, len(s)))
    m = s[idx].sum(1) / n[idx].sum(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def metrics(T: pd.DataFrame, sessions: pd.DatetimeIndex) -> dict:
    T = T[~T.missing.astype(bool)] if "missing" in T else T
    if not len(T):
        return dict(trades=0)
    d = T.groupby("day").net.sum().reindex(sessions, fill_value=0.0)
    eq = W.CAPITAL + d.cumsum()
    peak = eq.cummax().clip(lower=W.CAPITAL)
    streak = cur = 0
    for x in T.sort_values("entry_ts").net:
        cur = cur + 1 if x <= 0 else 0
        streak = max(streak, cur)
    wins, losses = T.net[T.net > 0], T.net[T.net <= 0]
    lo, hi = boot_ci(T.net, T.day)
    mo = T.groupby(T.day.dt.to_period("M")).net.sum()
    hold = (T.exit_ts - T.entry_ts).dt.total_seconds() / 60
    return dict(
        trades=len(T), calls=int((T.side == 1).sum()), puts=int((T.side == -1).sum()),
        win_rate=float((T.net > 0).mean()), avg_win=float(wins.mean()) if len(wins) else np.nan,
        avg_loss=float(losses.mean()) if len(losses) else np.nan,
        payoff=float(wins.mean() / -losses.mean()) if len(wins) and len(losses) and losses.mean() < 0 else np.nan,
        profit_factor=float(wins.sum() / -losses.sum()) if losses.sum() < 0 else np.nan,
        expectancy=float(T.net.mean()), exp_ci_lo=lo, exp_ci_hi=hi, per_lot_expectancy=float(T.net_per_lot.mean()),
        net_total=float(T.net.sum()), gross_total=float(T.gross.sum()), charges=float(T.charges.sum()),
        return_on_capital=float(T.net.sum() / W.CAPITAL), final=float(eq.iloc[-1]),
        max_dd_rs=float((eq - peak).min()), max_dd_pct=float(((eq - peak) / peak).min()),
        sharpe=float(d.mean() / d.std() * np.sqrt(252)) if d.std() > 0 else np.nan, worst_day=float(d.min()),
        best_trade=float(T.net.max()), worst_trade=float(T.net.min()), longest_losing_streak=streak,
        exits_target=float((T.kind == "target").mean()), exits_stop=float((T.kind == "stop").mean()),
        exits_eod=float((T.kind == "eod").mean()), mean_r_index=float(T.r_idx.mean()), mean_mfe_r=float(T.mfe_r.mean()),
        median_risk_pts=float(T.risk.median()), avg_hold_min=float(hold.mean()),
        avg_premium=float(T.opt_entry.mean()), mean_prem_move=float(T.prem_move_pct.mean()),
        months_positive=f"{int((mo > 0).sum())} of {len(mo)}")


def index_null(T: pd.DataFrame, spot: W.Spot, target: float, draws=1000):
    """Random entry minute (09:30-14:30) on the same day and direction, same stop distance, same target multiple."""
    rng = np.random.default_rng(SEED)
    days = {}
    for d in T.day.unique():
        m = (spot.day == np.datetime64(d, "ns"))
        ts = spot.ts[m]
        hm = pd.DatetimeIndex(ts).hour * 100 + pd.DatetimeIndex(ts).minute
        days[d] = ts[(hm >= W.ENTRY_FROM) & (hm <= W.ENTRY_TO)]
    out = np.empty(draws)
    for k in range(draws):
        vals = []
        for r in T.itertuples(index=False):
            cand = days[r.day]
            t = pd.Timestamp(cand[rng.integers(len(cand))])
            e = spot.ltp(t)
            stop = e - r.side * r.risk
            tgt = e + r.side * target * r.risk
            px, _, _, _ = spot.walk(t, int(r.side), e, stop, tgt)
            vals.append(r.side * (px - e) / r.risk)
        out[k] = np.mean(vals)
    return out


def main():
    RES.mkdir(exist_ok=True)
    spot = W.load_spot()
    sp = W.Spot(spot)
    opt = load_options()
    exps = sorted({pd.Timestamp(e) for e in (W.DD / "expiries.txt").read_text().split()} | {pd.Timestamp("2026-12-15")})
    sessions = pd.DatetimeIndex(sorted(d for d in spot.day.unique() if W.WIN[0] <= d <= W.WIN[1]))
    rows, keep = {}, {}
    for name, ch in VARIANTS.items():
        p = dict(W.PRIMARY, **ch)
        S = W.setups(W.candles(spot, p["tf"]), p)
        T = W.index_trades(S, sp, p)
        TO = W.option_trades(T, opt, exps, p) if len(T) else T
        m = metrics(TO, sessions) if len(TO) else dict(trades=0)
        m.update(setups=len(S), missing_option=int(TO.missing.astype(bool).sum()) if len(TO) else 0)
        rows[name] = m
        keep[name] = TO
        p_(f"{name}: setups {len(S)}, trades {m.get('trades')}, net Rs {m.get('net_total', 0):,.0f}, "
           f"expectancy Rs {m.get('expectancy', np.nan):,.0f} ({m.get('exp_ci_lo', np.nan):,.0f} to "
           f"{m.get('exp_ci_hi', np.nan):,.0f}), win {m.get('win_rate', np.nan):.0%}, TP hit "
           f"{m.get('exits_target', np.nan):.0%}, mean index R {m.get('mean_r_index', np.nan):+.2f}")
    SUM = pd.DataFrame(rows)
    SUM.to_csv(RES / "summary_variants.csv")
    A = keep["A primary (5-minute)"]
    A = A[~A.missing.astype(bool)]
    A.to_csv(RES / "trades_primary.csv", index=False)
    for name, TO in keep.items():
        if name.startswith(("F", "G", "C", "B")) and len(TO):
            TO.to_csv(RES / f"trades_{name.split()[0]}.csv", index=False)

    # random-entry null on the Nifty chart (primary)
    null = index_null(A, sp, W.PRIMARY["target"])
    np.save(RES / "null_index_r.npy", null)
    act = float(A.r_idx.mean())
    tests = dict(expectancy=rows["A primary (5-minute)"]["expectancy"], ci=(rows["A primary (5-minute)"]["exp_ci_lo"],
                                                                         rows["A primary (5-minute)"]["exp_ci_hi"]),
                 effective=bool(rows["A primary (5-minute)"]["exp_ci_lo"] > 0),
                 months_positive=rows["A primary (5-minute)"]["months_positive"],
                 index_r=act, null_mean=float(null.mean()), null_p95=float(np.percentile(null, 95)),
                 percentile=float((null < act).mean()), beats_null=bool(act > np.percentile(null, 95)),
                 tp_rate=rows["A primary (5-minute)"]["exits_target"])
    pd.Series({k: str(v) for k, v in tests.items()}).to_csv(RES / "tests.csv", header=["value"])

    by_month = A.groupby(A.day.dt.to_period("M")).agg(trades=("net", "size"), net=("net", "sum"),
                                                     win=("net", lambda x: (x > 0).mean()), tp=("kind", lambda x: (x == "target").mean()))
    by_side = A.groupby("side").agg(trades=("net", "size"), net=("net", "sum"), win=("net", lambda x: (x > 0).mean()),
                                   mean_r=("r_idx", "mean"), tp=("kind", lambda x: (x == "target").mean()))
    by_exit = A.groupby("kind").agg(trades=("net", "size"), net=("net", "sum"), mean_r=("r_idx", "mean"),
                                   prem_move=("prem_move_pct", "mean"))
    by_month.to_csv(RES / "by_month.csv")
    by_side.to_csv(RES / "by_side.csv")
    by_exit.to_csv(RES / "by_exit.csv")
    d = A.groupby("day").net.sum().reindex(sessions, fill_value=0.0)
    (W.CAPITAL + d.cumsum()).rename("equity").to_frame().to_csv(RES / "equity_primary.csv")

    pd.set_option("display.width", 250, "display.max_columns", 40)
    p_("\n== Variants")
    p_(SUM.T[["setups", "trades", "win_rate", "payoff", "profit_factor", "expectancy", "exp_ci_lo", "exp_ci_hi",
              "net_total", "max_dd_rs", "exits_target", "mean_r_index", "mean_mfe_r", "charges"]].to_string())
    p_("\n== Primary, all metrics\n" + SUM["A primary (5-minute)"].to_string())
    p_("\n== Tests\n" + str(tests))
    p_("\n== By month\n" + by_month.to_string())
    p_("\n== By side\n" + by_side.to_string())
    p_("\n== By exit\n" + by_exit.to_string())
    p_("\n== Primary trades\n" + A[["entry_ts", "side", "setup", "entry", "stop", "target", "risk", "kind", "r_idx",
                                   "mfe_r", "strike", "expiry", "opt_entry", "opt_exit", "net"]].to_string(index=False))
    (RES / "study_output.txt").write_text("\n".join(OUT) + "\n")


if __name__ == "__main__":
    main()
