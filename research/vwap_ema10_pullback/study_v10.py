"""Primary run, variants, tests P1-P3 and the video's claims (PREREGISTRATION.md sections 4-6).

    python study_v10.py      -> results/*.csv, results/study_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_v10 as E  # noqa: E402

RES = HERE / "results"
SEED = 20261212
OUT = []
LAST2 = (pd.Timestamp("2024-12-12"), pd.Timestamp("2026-12-11"))


def p(*a):
    s = " ".join(str(x) for x in a)
    OUT.append(s)
    print(s, flush=True)


VARIANTS = {
    "A primary": {},
    "B no structure filter": dict(structure=False),
    "C no sector filter or breadth sizing": dict(sector=False, breadth=False),
    "D no structure, no sector": dict(structure=False, sector=False, breadth=False),
    "E no EMA touch needed": dict(touch=False),
    "F stop always at engulfing candle, full size": dict(stop_mode="engulf"),
    "G stop always at VWAP, full size": dict(stop_mode="vwap"),
    "H skip trades with VWAP over 0.5% away": dict(far="skip"),
    "I no VWAP side rule": dict(vwap_side=False),
    "J target 3R": dict(target=3.0),
    "K half out at 2R, rest at 3R": dict(scale=True),
    "L signals 09:30-11:30 only": dict(sig_to=1125),
    "M core list of 8 only": dict(stocks=E.CORE),
    "N daily screen: previous close >= Rs 200 and volume >= 3 lakh": dict(screen=True),
}


def boot_mean(x: pd.Series, groups: pd.Series, reps=10_000, seed=SEED):
    g = pd.DataFrame(dict(x=x.to_numpy(), g=groups.to_numpy())).groupby("g").x
    sums, cnts = g.sum().to_numpy(), g.size().to_numpy()
    idx = np.random.default_rng(seed).integers(0, len(sums), size=(reps, len(sums)))
    m = sums[idx].sum(1) / cnts[idx].sum(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def account(T: pd.DataFrame, daily: pd.Series, capital: float, sessions: pd.DatetimeIndex, fixed: bool = True) -> dict:
    """fixed=True: positions sized from the starting capital every day, so returns are daily P&L / capital and the
    drawdown is measured in units of the starting capital. fixed=False: the compounding account."""
    d = daily.reindex(sessions, fill_value=0.0)
    eq = capital + d.cumsum()
    peak = eq.cummax().clip(lower=capital)
    if fixed:
        ret = d / capital
        dd = ((eq - peak) / capital).min()
    else:
        ret = eq.pct_change().fillna(eq.iloc[0] / capital - 1)
        dd = (eq / peak - 1).min()
    dd_rs = (eq - peak).min()
    yrs = (sessions[-1] - sessions[0]).days / 365.25
    final = float(eq.iloc[-1])
    mo = d.groupby(d.index.to_period("M")).sum()
    streak = cur = 0
    for x in T.sort_values("entry_ts").net.to_numpy():
        cur = cur + 1 if x <= 0 else 0
        streak = max(streak, cur)
    wins, losses = T.net[T.net > 0], T.net[T.net <= 0]
    gross_profit = T.gross[T.gross > 0].sum()
    return dict(trades=len(T), trades_per_year=len(T) / yrs, final=final, total_ret=final / capital - 1,
                cagr=(final / capital) ** (1 / yrs) - 1 if final > 0 else np.nan, max_dd=float(dd), max_dd_rs=float(dd_rs),
                sharpe=float(ret.mean() / ret.std() * np.sqrt(252)) if ret.std() > 0 else np.nan,
                worst_day=float(d.min()), worst_month=float(mo.min()), positive_months=float((mo > 0).mean()),
                win_rate=float((T.net > 0).mean()), avg_win_rs=float(wins.mean()), avg_loss_rs=float(losses.mean()),
                avg_win_r=float(T.net_r[T.net > 0].mean()), avg_loss_r=float(T.net_r[T.net <= 0].mean()),
                payoff=float(wins.mean() / -losses.mean()) if len(losses) and losses.mean() < 0 else np.nan,
                profit_factor=float(wins.sum() / -losses.sum()) if losses.sum() < 0 else np.nan,
                expectancy_rs=float(T.net.mean()), mean_net_r=float(T.net_r.mean()), mean_gross_r=float(T.gross_r.mean()),
                mean_ret_pct=float(T.ret_pct.mean()), costs=float(T.cost.sum()),
                costs_share_of_gross_profit=float(T.cost.sum() / gross_profit) if gross_profit > 0 else np.nan,
                exits_target=float(T.kind.str.contains("target").mean()), exits_stop=float((T.kind == "stop").mean()),
                exits_eod=float(T.kind.str.contains("eod").mean()), longs=int((T.side == 1).sum()),
                shorts=int((T.side == -1).sum()), half_size=float(T.half_final.mean()), longest_losing_streak=streak,
                top10pct_profit_share=float(T.net.nlargest(max(1, len(T) // 10)).sum() / T.net.sum())
                if T.net.sum() > 0 else np.nan)


def random_null(S, T, P, draws=1000, seed=SEED):
    """Same stock, day, direction and VWAP side; random entry candle; the trade's own stop distance and size."""
    rng = np.random.default_rng(seed)
    pools = []
    for r in T.itertuples():
        g = S[r.sym]
        A = E.arrays(g)
        dayid = A["dayid"][int(r.i)]
        m = (A["dayid"] == dayid) & (A["hm"] >= E.SIG_FROM) & (A["hm"] <= P["sig_to"])
        m &= (A["c"] > A["vw"]) if r.side == 1 else (A["c"] < A["vw"])
        cand = np.flatnonzero(m)
        cand = cand[cand + 1 < A["n"]]
        cand = cand[A["dayid"][cand + 1] == dayid]
        pools.append((g, cand, r))
    means = np.empty(draws)
    for k in range(draws):
        vals = []
        for g, cand, r in pools:
            if not len(cand):
                continue
            i = int(cand[rng.integers(len(cand))])
            t = E.simulate(g, i, int(r.side), P, stop_pct=float(r.risk / r.entry), half=bool(r.half_final))
            if t is None:
                continue
            q = int(r.qty)
            buy = (t["entry"] if r.side == 1 else t["exit"]) * q
            sell = (t["exit"] if r.side == 1 else t["entry"]) * q
            net = sell - buy - E.charges(buy, sell, 2)
            vals.append(net / (t["risk"] * q))
        means[k] = np.mean(vals)
    return means


def gap_study(S) -> pd.DataFrame:
    rows = []
    for s, g in S.items():
        d = g.groupby("date").agg(o=("open", "first"), c=("close", "last"), jump=("jump", "first"))
        d["prev_c"] = d.c.shift(1)
        d["gap"] = d.o / d.prev_c - 1
        d["oc"] = d.c / d.o - 1
        d["day_ret"] = d.c / d.prev_c - 1
        d["next_cc"] = d.c.shift(-1) / d.c - 1
        d["next_oc"] = (d.c.shift(-1) / d.o.shift(-1) - 1)
        d["next_jump"] = d.jump.shift(-1).fillna(False).astype(bool)
        d = d[~d.jump & d.prev_c.notna()]
        rows.append(d.assign(sym=s))
    D = pd.concat(rows).reset_index()
    out = []
    tests = [("all days: open to close", D, "oc"),
             ("gap-up above 0.5 %: same day open to close", D[D.gap > 0.005], "oc"),
             ("gap-up above 1 %: same day open to close", D[D.gap > 0.01], "oc"),
             ("all days: next day close to close", D[~D.next_jump], "next_cc"),
             ("up-day above 2 %: next day close to close", D[(D.day_ret > 0.02) & ~D.next_jump], "next_cc"),
             ("up-day above 2 %: next day open to close", D[(D.day_ret > 0.02) & ~D.next_jump], "next_oc"),
             ("gap-up above 1 %: next day close to close", D[(D.gap > 0.01) & ~D.next_jump], "next_cc")]
    for name, x, col in tests:
        x = x[x[col].notna()]
        lo, hi = boot_mean(x[col], x.date)
        out.append(dict(test=name, n=len(x), mean=float(x[col].mean()), ci_lo=lo, ci_hi=hi,
                        share_up=float((x[col] > 0).mean())))
    return pd.DataFrame(out)


def main():
    RES.mkdir(exist_ok=True)
    S = E.prepare()
    sessions = pd.DatetimeIndex(sorted(d for d in S["RELIANCE"].date.unique() if d >= E.START))
    P = E.PRIMARY
    rows, keep = {}, {}
    for name, ch in VARIANTS.items():
        pv = dict(P, **ch)
        cand = E.candidates(S, pv)
        T, daily = E.portfolio(cand, pv, E.CAPITAL, compound=False)
        m = account(T, daily, E.CAPITAL, sessions)
        lo, hi = boot_mean(T.net_r, T.date)
        m.update(net_r_ci_lo=lo, net_r_ci_hi=hi, candidates=len(cand))
        rows[name] = m
        keep[name] = (T, daily, cand)
        p(f"{name}: {len(T)} trades, mean net R {m['mean_net_r']:+.3f} ({lo:+.3f} to {hi:+.3f}), final Rs "
          f"{m['final']:,.0f}, max DD {m['max_dd']:.1%}")
    SUM = pd.DataFrame(rows)
    SUM.to_csv(RES / "summary_variants.csv")
    T, daily, cand = keep["A primary"]
    cols = ["sym", "side", "date", "entry_ts", "exit_ts", "raw_entry", "entry", "stop", "target", "exit", "kind", "far",
            "half_final", "qty", "risk", "gross", "cost", "net", "net_r", "gross_r", "ret_pct"]
    T[cols].to_csv(RES / "trades_primary.csv", index=False)

    # the pre-registered compounding accounts, stress slippage and the Rs 20,000 account
    Tc, dc = E.portfolio(cand, P, E.CAPITAL, compound=True)
    accc = account(Tc, dc, E.CAPITAL, sessions, fixed=False)
    ps = dict(P, slip=0.0005)
    Ts, ds = E.portfolio(E.candidates(S, ps), ps, E.CAPITAL, compound=False)
    stress = account(Ts, ds, E.CAPITAL, sessions)
    T20, d20 = E.portfolio(cand, P, 20_000.0, compound=True)
    acc20 = account(T20, d20, 20_000.0, sessions, fixed=False)
    T20f, d20f = E.portfolio(cand, P, 20_000.0, compound=False)
    acc20f = account(T20f, d20f, 20_000.0, sessions)
    pd.DataFrame({"Rs 10 lakh, compounding (pre-registered)": accc, "Rs 10 lakh, fixed size": rows["A primary"],
                  "Rs 10 lakh, fixed size, 0.05% slippage": stress, "Rs 20,000, compounding": acc20,
                  "Rs 20,000, fixed size": acc20f}).to_csv(RES / "summary_primary_accounts.csv")
    T20[cols].to_csv(RES / "trades_primary_20k.csv", index=False)
    Tc[cols].to_csv(RES / "trades_primary_compounding.csv", index=False)
    dc.reindex(sessions, fill_value=0.0).cumsum().add(E.CAPITAL).rename("equity").to_frame().to_csv(
        RES / "equity_primary_compounding.csv")
    d20f.reindex(sessions, fill_value=0.0).cumsum().add(20_000).rename("equity").to_frame().to_csv(
        RES / "equity_primary_20k_fixed.csv")
    p(f"\nPrimary, compounding Rs 10 lakh: final Rs {accc['final']:,.0f}; fixed size: Rs {rows['A primary']['final']:,.0f}")
    p(f"Primary at 0.05% slippage (fixed size): final Rs {stress['final']:,.0f}, mean net R {stress['mean_net_r']:+.3f}")
    p(f"Primary with Rs 20,000: compounding final Rs {acc20['final']:,.0f}; fixed size Rs {acc20f['final']:,.0f}, "
      f"mean net R {acc20f['mean_net_r']:+.3f}, costs Rs {acc20f['costs']:,.0f}")

    # the setup before any friction: no slippage, and gross before charges
    p0 = dict(P, slip=0.0)
    T0, d0 = E.portfolio(E.candidates(S, p0), p0, E.CAPITAL, compound=False)
    lo0, hi0 = boot_mean(T0.gross_r, T0.date)
    notional0 = (T0.raw_entry * T0.qty).sum()
    fr = dict(trades=len(T0), mean_gross_r=float(T0.gross_r.mean()), gross_r_ci_lo=lo0, gross_r_ci_hi=hi0,
              win_rate_gross=float((T0.gross > 0).mean()), gross_rs=float(T0.gross.sum()), charges_rs=float(T0.cost.sum()),
              net_rs=float(T0.net.sum()), gross_pct_of_notional=float(T0.gross.sum() / notional0),
              charges_pct_of_notional=float(T0.cost.sum() / notional0))
    pd.Series(fr).to_csv(RES / "primary_no_slippage.csv", header=["value"])
    T0[cols].to_csv(RES / "trades_primary_noslip.csv", index=False)
    p(f"\nBefore slippage and charges: mean gross R {fr['mean_gross_r']:+.3f} ({lo0:+.3f} to {hi0:+.3f}); gross "
      f"Rs {fr['gross_rs']:,.0f} = {fr['gross_pct_of_notional']:.4%} of notional; charges {fr['charges_pct_of_notional']:.4%}")

    # tests
    lo, hi = rows["A primary"]["net_r_ci_lo"], rows["A primary"]["net_r_ci_hi"]
    yr = T.groupby(T.date.dt.year).net.sum()
    null = random_null(S, T, P)
    np.save(RES / "null_means.npy", null)
    actual = float(T.net_r.mean())
    pct = float((null < actual).mean())
    tests = dict(P1=bool(actual > 0 and lo > 0), P1_mean=actual, P1_ci=(lo, hi),
                 P2=bool((yr > 0).sum() >= 4), P2_years=yr.round(0).to_dict(),
                 P3=bool(actual > np.percentile(null, 95)), P3_percentile=pct, null_p95=float(np.percentile(null, 95)),
                 null_mean=float(null.mean()), rs20k_profitable=bool(acc20["final"] > 20_000),
                 rs20k_fixed_profitable=bool(acc20f["final"] > 20_000))
    pd.Series({k: str(v) for k, v in tests.items()}).to_csv(RES / "tests.csv", header=["value"])
    p("\nTests:", tests)

    # breakdowns
    by_year = T.groupby(T.date.dt.year).agg(trades=("net", "size"), net=("net", "sum"), mean_r=("net_r", "mean"),
                                           win=("net", lambda x: (x > 0).mean()))
    by_side = T.groupby("side").agg(trades=("net", "size"), net=("net", "sum"), mean_r=("net_r", "mean"),
                                   win=("net", lambda x: (x > 0).mean()))
    by_stop = T.groupby("far").agg(trades=("net", "size"), net=("net", "sum"), mean_r=("net_r", "mean"),
                                  win=("net", lambda x: (x > 0).mean()))
    rows_s = []
    for s, g in T.groupby("sym"):
        lo_s, hi_s = boot_mean(g.net_r, g.date) if len(g) > 2 else (np.nan, np.nan)
        rows_s.append(dict(sym=s, trades=len(g), net=g.net.sum(), mean_r=g.net_r.mean(), ci_lo=lo_s, ci_hi=hi_s,
                           win=(g.net > 0).mean()))
    by_stock = pd.DataFrame(rows_s).sort_values("net")
    l2 = T[(T.date >= LAST2[0]) & (T.date <= LAST2[1])]
    s2 = sessions[(sessions >= LAST2[0]) & (sessions <= LAST2[1])]
    # last two years as their own account from Rs 10 lakh (same trades re-booked from a flat start)
    c2 = cand[(cand.date >= LAST2[0]) & (cand.date <= LAST2[1])]
    T2, d2 = E.portfolio(c2, P, E.CAPITAL, compound=False)
    acc2 = account(T2, d2, E.CAPITAL, s2)
    lo2, hi2 = boot_mean(T2.net_r, T2.date)
    acc2.update(net_r_ci_lo=lo2, net_r_ci_hi=hi2)
    pd.Series(acc2).to_csv(RES / "summary_last2y.csv", header=["value"])
    by_year.to_csv(RES / "by_year.csv")
    by_side.to_csv(RES / "by_side.csv")
    by_stop.to_csv(RES / "by_stop_type.csv")
    by_stock.to_csv(RES / "by_stock.csv", index=False)
    daily.reindex(sessions, fill_value=0.0).cumsum().add(E.CAPITAL).rename("equity").to_frame().to_csv(
        RES / "equity_primary.csv")
    d20.reindex(sessions, fill_value=0.0).cumsum().add(20_000).rename("equity").to_frame().to_csv(
        RES / "equity_primary_20k.csv")
    T2c, d2c = E.portfolio(c2, P, E.CAPITAL, compound=True)
    pd.Series(account(T2c, d2c, E.CAPITAL, s2, fixed=False)).to_csv(RES / "summary_last2y_compounding.csv", header=["value"])
    G = gap_study(S)
    G.to_csv(RES / "gap_claim.csv", index=False)
    # screen pass rate (V12)
    scr = {s: float(g.groupby("date").screen.first().mean()) for s, g in S.items()}
    pd.Series(scr).to_csv(RES / "screen_pass_rate.csv", header=["share_of_days"])

    pd.set_option("display.width", 250, "display.max_columns", 30)
    p("\n== Variants (Rs 10 lakh)")
    p(SUM.T[["trades", "final", "total_ret", "max_dd", "win_rate", "payoff", "profit_factor", "mean_net_r",
             "net_r_ci_lo", "net_r_ci_hi", "mean_gross_r", "costs"]].to_string(float_format=lambda v: f"{v:,.3f}"))
    p("\n== Primary accounts")
    p(pd.read_csv(RES / "summary_primary_accounts.csv", index_col=0).to_string())
    p("\n== Last two years (12 Dec 2024 - 11 Dec 2026), Rs 10 lakh flat start")
    p(pd.Series(acc2).to_string())
    p("\n== By year\n" + by_year.to_string())
    p("\n== By side\n" + by_side.to_string())
    p("\n== By stop type (far = VWAP more than 0.5% away, engulfing stop, half size)\n" + by_stop.to_string())
    p("\n== By stock\n" + by_stock.to_string(index=False))
    p("\n== Gap and momentum claim (V9)\n" + G.to_string(index=False))
    p("\n== Screen pass rate\n" + str({k: round(v, 3) for k, v in scr.items()}))
    (RES / "study_output.txt").write_text("\n".join(OUT) + "\n")


if __name__ == "__main__":
    main()
