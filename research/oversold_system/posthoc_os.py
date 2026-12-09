"""POST-HOC checks (not pre-registered; run after reading study_output.txt). None of these changes the verdict.
P1 survivorship probe: stocks already liquid at the end of 2018 vs stocks that became liquid later.
P2 alpha: daily excess returns of the validation portfolio regressed on an equal-weight index of the same eligible
   stocks (exposure to these surviving stocks) and on Nifty.
P3 concentration: by year and by stock.
P4 market filter (M1) outside the validation set and by sub-period."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_os as O  # noqa: E402
import study_os as S  # noqa: E402

RES = HERE / "results"
SEL = ("E1", "M0", "X2")


def main():
    dev = {s: O.load(s) for s in O.dev_syms()}
    val = {s: O.load(s) for s in O.val_syms()}
    nc = S.nifty_close()

    # P1 ----------------------------------------------------------------------------------------------------------
    early = {s for s, d in val.items() if d.loc[d.date <= "2018-12-31", "liquid"].tail(1).any()}
    rows = {}
    for name, keep in {"liquid by end-2018": early, "liquid only later": set(val) - early}.items():
        sub = {s: d for s, d in val.items() if s in keep}
        t, _, _ = S.trade_block(sub, SEL, O.VAL)
        p, _, _ = S.port_block(sub, SEL, O.VAL)
        t.update({f"port_{k}": v for k, v in p.items() if k in ("ExSharpe", "ExcessCAGR", "MaxDD")})
        t["series"] = len(sub)
        rows[name] = t
    S.show("P1: validation set split by when the stock became liquid (selected version)", rows,
           S.TPCT | {"port_ExcessCAGR", "port_MaxDD"})
    pd.DataFrame(rows).T.to_csv(RES / "posthoc_p1_early_late.csv")

    # P2 ----------------------------------------------------------------------------------------------------------
    eq = pd.read_parquet(RES / "val_equity.parquet").equity
    cal = eq.index
    rets = []
    for s, d in val.items():
        c = d.set_index("date").close
        r = c.pct_change()
        member = pd.Series((d.ok & d.liquid).to_numpy(), index=d.date).shift(1).fillna(False).astype(bool)
        rets.append(r.where(member).reindex(cal))
    ew = pd.concat(rets, axis=1).mean(axis=1).fillna(0.0)
    gaps = np.r_[1, np.diff(cal.values) / np.timedelta64(1, "D")]
    rf_d = pd.Series((1 + O.RF) ** (gaps / 365) - 1, index=cal)
    y = (eq.pct_change().fillna(0.0) - rf_d).iloc[1:]
    out = {}
    for name, x in {"equal-weight index of the same eligible stocks": ew - rf_d,
                    "Nifty": nc.reindex(cal).pct_change().fillna(0.0) - rf_d}.items():
        X = sm.add_constant(x.iloc[1:].to_numpy())
        fit = sm.OLS(y.to_numpy(), X).fit(cov_type="HAC", cov_kwds={"maxlags": 5})
        out[name] = dict(alpha_pa=fit.params[0] * 252, t_alpha=fit.tvalues[0], beta=fit.params[1], r2=fit.rsquared)
    # same regression for the market-filter versions (portfolio re-run; post-hoc comparison only)
    for cfg in [("E1", "M1", "X2"), ("E2", "M1", "X2")]:
        _, eqm, _ = S.port_block(val, cfg, O.VAL)
        ym = (eqm.pct_change().fillna(0.0) - rf_d).iloc[1:]
        fit = sm.OLS(ym.to_numpy(), sm.add_constant((ew - rf_d).iloc[1:].to_numpy())).fit(
            cov_type="HAC", cov_kwds={"maxlags": 5})
        out[f"{'_'.join(cfg)} on the equal-weight index"] = dict(alpha_pa=fit.params[0] * 252, t_alpha=fit.tvalues[0],
                                                               beta=fit.params[1], r2=fit.rsquared)
    ew_eq = (1 + ew).cumprod()
    ewst = O.port_stats(ew_eq)
    print("\n== P2: daily excess returns of the validation portfolio regressed on (HAC, 5 lags)")
    print(pd.DataFrame(out).T.to_string(float_format=lambda v: f"{v:.3f}"))
    print(f"equal-weight index of the eligible stocks, 2019-2026: CAGR {ewst['CAGR']:+.1%}, excess Sharpe "
          f"{ewst['ExSharpe']:.2f}, max drawdown {ewst['MaxDD']:+.1%}")
    ew_eq.to_frame("ew").to_parquet(RES / "val_ew_index.parquet")

    # P3 ----------------------------------------------------------------------------------------------------------
    t, tr, _ = S.trade_block(val, SEL, O.VAL, null=False)
    tr["yr"] = pd.to_datetime(tr.sig_date).dt.year
    rng = np.random.default_rng(S.SEED_NULL)
    nulls = []
    for s, d in val.items():
        x = tr[tr.sym == s]
        if len(x):
            # per-trade null draws (one run) to attach a random-timing mean by year
            for yr, xy in x.groupby("yr"):
                per = (pd.Timestamp(f"{yr}-01-01"), pd.Timestamp(f"{yr}-12-31"))
                sums, k = O.null_sums(d, xy, SEL, per, rng, 200)
                nulls.append((yr, sums.mean(), k))
    nl = pd.DataFrame(nulls, columns=["yr", "sum", "k"]).groupby("yr").sum()
    by = tr.groupby("yr").agg(trades=("gross", "size"), gross=("gross", "mean"), net_x=("net_x", "mean"),
                              win=("net", lambda v: (v > 0).mean()))
    by["null_mean"] = nl["sum"] / nl["k"]
    by["timing_excess"] = by.gross - by.null_mean
    print("\n== P3a: validation per-stock trades by signal year (null: 200 runs per stock-year)")
    print(by.to_string(formatters={c: "{:+.2%}".format for c in ["gross", "net_x", "null_mean", "timing_excess"]}
                       | {"win": "{:.0%}".format}))
    ps = tr.groupby(tr.sym.str.split("#").str[0]).net_x.agg(["size", "sum"]).sort_values("sum", ascending=False)
    tot = ps["sum"].sum()
    print(f"\n== P3b: concentration: {len(ps)} stocks; total net excess {tot:+.1f} (sum of per-trade %, x100)")
    for k in (5, 10, 20):
        print(f"top {k} stocks contribute {ps['sum'].head(k).sum() / tot:.0%} of the total; without them the mean "
              f"per trade is {(tot - ps['sum'].head(k).sum()) / (ps['size'].sum() - ps['size'].head(k).sum()):+.2%}")
    print("top 10:", ", ".join(f"{s} ({n} trades, {v:+.2f})" for s, (n, v) in ps.head(10).iterrows()))
    print(f"stocks with positive total: {(ps['sum'] > 0).mean():.0%}")
    by.to_csv(RES / "posthoc_p3_by_year.csv")

    # P4 ----------------------------------------------------------------------------------------------------------
    rows_t, rows_p = {}, {}
    sets = {"DEV 40, 2005-2018": (dev, O.DEV), "S1 178, 2005-2018": (val, O.DEV), "S2 40, 2019-2026": (dev, O.VAL),
            "VAL 2019-2022": (val, (pd.Timestamp("2019-01-01"), pd.Timestamp("2022-12-31"))),
            "VAL 2023-2026": (val, (pd.Timestamp("2023-01-01"), O.VAL[1])),
            "VAL 2019-2026": (val, O.VAL)}
    for name, (data, per) in sets.items():
        for cfg in [("E1", "M0", "X2"), ("E1", "M1", "X2")]:
            key = f"{name} | {'_'.join(cfg)}"
            tt, _, _ = S.trade_block(data, cfg, per, null=False)
            pp, _, _ = S.port_block(data, cfg, per)
            rows_t[key] = {k: tt[k] for k in ("trades", "net_x", "ci_lo", "ci_hi", "worst")}
            rows_p[key] = {k: pp[k] for k in ("ExcessCAGR", "ExSharpe", "MaxDD", "WorstMonth", "Exposure")}
    S.show("P4: market filter M1 vs none (X2 exit, E1 signal): per-stock trades", rows_t, S.TPCT)
    S.show("P4: market filter M1 vs none: slot portfolio", rows_p, S.PPCT)
    pd.concat([pd.DataFrame(rows_t).T, pd.DataFrame(rows_p).T], axis=1).to_csv(RES / "posthoc_p4_market_filter.csv")



def p5():
    """P5 (post-hoc): why the slot portfolio does not capture the per-trade edge."""
    val = {s: O.load(s) for s in O.val_syms()}
    _, tr, _ = S.trade_block(val, SEL, O.VAL, null=False)
    ptr = pd.read_parquet(RES / "val_portfolio_trades.parquet")
    taken = set(zip(ptr.sym, pd.to_datetime(ptr.sig_date)))
    tr["taken"] = [(s, pd.Timestamp(d)) in taken for s, d in zip(tr.sym, tr.sig_date)]
    print("\n== P5a: per-stock trades of the selected version, taken by the 10-slot portfolio or not")
    print(tr.groupby("taken").agg(trades=("gross", "size"), gross=("gross", "mean"), net_x=("net_x", "mean"),
                                  worst=("gross", "min")).to_string(float_format=lambda v: f"{v:+.4f}"))
    # same-day crowding: number of signals on the signal day across the universe
    nsig = tr.groupby("sig_date").size()
    tr["crowd"] = tr.sig_date.map(nsig)
    tr["crowd_bin"] = pd.cut(tr.crowd, [0, 1, 3, 10, 1000], labels=["1", "2-3", "4-10", ">10"])
    print("\n== P5b: per-stock trades by the number of signals on the same day (all stocks)")
    print(tr.groupby("crowd_bin", observed=True).agg(trades=("gross", "size"), gross=("gross", "mean"),
                                                     net_x=("net_x", "mean"), worst=("gross", "min"))
          .to_string(float_format=lambda v: f"{v:+.4f}"))
    rows = {}
    for name, kw in {"10 slots x 10%, lowest RSI first (pre-registered)": {},
                     "10 slots x 10%, random order": dict(order="random", seed=1),
                     "20 slots x 5%, lowest RSI first": dict(slots=20, weight=0.05, max_new=20),
                     "40 slots x 2.5%, lowest RSI first": dict(slots=40, weight=0.025, max_new=40),
                     "40 slots x 2.5%, market filter": dict(slots=40, weight=0.025, max_new=40, cfg=("E1", "M1", "X2"))
                     }.items():
        cfg = kw.pop("cfg", SEL)
        eq, ptr2, info = O.portfolio(val, cfg, O.VAL, **kw)
        st = O.port_stats(eq, expo=info["expo"])
        st.update(trades=len(ptr2), mean_gross=ptr2.gross.mean(), skipped=info["skipped"])
        rows[name] = st
    S.show("P5c: portfolio construction variants on the validation set (exploratory)", rows,
           S.PPCT | {"mean_gross"})
    pd.DataFrame(rows).T.to_csv(RES / "posthoc_p5_construction.csv")



def p6():
    """P6 (post-hoc): how much of the per-trade edge comes from a few signal days."""
    val = {s: O.load(s) for s in O.val_syms()}
    _, tr, _ = S.trade_block(val, SEL, O.VAL, null=False)
    g = tr.groupby("sig_date").agg(n=("net_x", "size"), sum=("net_x", "sum")).sort_values("sum", ascending=False)
    tot = g["sum"].sum()
    print(f"\n== P6: concentration in time: {len(g)} signal days")
    for k in (1, 5, 10, 20):
        rest = (tot - g["sum"].head(k).sum()) / (g.n.sum() - g.n.head(k).sum())
        print(f"top {k} signal days: {g['sum'].head(k).sum() / tot:.0%} of the total net excess; mean per trade "
              f"without them {rest:+.2%}")
    print("best days:", ", ".join(f"{pd.Timestamp(d).date()} ({int(r["n"])} trades, {r["sum"] / r["n"]:+.1%})"
                                  for d, r in g.head(8).iterrows()))
    print("worst days:", ", ".join(f"{pd.Timestamp(d).date()} ({int(r["n"])} trades, {r["sum"] / r["n"]:+.1%})"
                                   for d, r in g.tail(5).iloc[::-1].iterrows()))


def p7():
    """P7 (post-hoc): 10 slots x 10 % vs 40 slots x 2.5 % in every set; 40-slot costs; oversold entries by market state."""
    dev = {s: O.load(s) for s in O.dev_syms()}
    val = {s: O.load(s) for s in O.val_syms()}
    sets = {"DEV 40, 2005-2018": (dev, O.DEV), "S1 178, 2005-2018": (val, O.DEV), "S2 40, 2019-2026": (dev, O.VAL),
            "VAL 178, 2019-2026": (val, O.VAL)}
    rows = {}
    for name, (data, per) in sets.items():
        for cfg in [("E1", "M0", "X2"), ("E1", "M1", "X2")]:
            for slots, w in [(10, 0.10), (40, 0.025)]:
                eq, tr, info = O.portfolio(data, cfg, per, slots=slots, weight=w, max_new=3 if slots == 10 else slots)
                st = O.port_stats(eq, expo=info["expo"])
                st.update(trades=len(tr), skipped=info["skipped"])
                rows[f"{name} | {'_'.join(cfg)} | {slots}x{w:.1%}"] = st
    for cfg in [("E1", "M0", "X2"), ("E1", "M1", "X2")]:
        for cost in (O.COST_STRESS, O.COST_CASH):
            eq, tr, info = O.portfolio(val, cfg, O.VAL, cost=cost, slots=40, weight=0.025, max_new=40)
            st = O.port_stats(eq, expo=info["expo"])
            st.update(trades=len(tr), skipped=info["skipped"])
            rows[f"VAL 178, 2019-2026 | {'_'.join(cfg)} | 40x2.5% at {cost:.2%}"] = st
    S.show("P7: 10 slots x 10 % vs 40 slots x 2.5 % (exploratory)", rows, S.PPCT)
    pd.DataFrame(rows).T.to_csv(RES / "posthoc_p7_slots_all_sets.csv")
    print("\n== P7b: oversold uptrend entries (RSI5<20, stock above SMA200), next-10-session return by market state")
    out = {}
    for name, (data, per) in sets.items():
        parts = []
        for d in data.values():
            o = d.open.to_numpy(float)
            i = np.flatnonzero((d.ok & d.liquid).to_numpy() & (d.date >= per[0]).to_numpy()
                               & (d.date <= per[1]).to_numpy() & (d.close > d.sma200).to_numpy()
                               & (d.rsi5 < 20).to_numpy())
            i = i[i + 11 < len(o)]
            if len(i):
                parts.append(pd.DataFrame({"yr": d.date.dt.year.to_numpy()[i], "mkt": d.mkt_up.to_numpy()[i],
                                           "f": o[i + 11] / o[i + 1] - 1}))
        m = pd.concat(parts)
        y = m.groupby(["yr", "mkt"]).f.mean().unstack("mkt").dropna()
        out[name] = {"days Nifty below": int((~m.mkt).sum()), "mean Nifty below": m.f[~m.mkt].mean(),
                     "mean Nifty above": m.f[m.mkt].mean(), "<=-10% Nifty below": (m.f[~m.mkt] <= -0.10).mean(),
                     "<=-10% Nifty above": (m.f[m.mkt] <= -0.10).mean(),
                     "years below worse": f"{int((y[False] < y[True]).sum())} of {len(y)}"}
    print(pd.DataFrame(out).T.to_string(formatters={k: "{:+.2%}".format for k in
                                                    ["mean Nifty below", "mean Nifty above", "<=-10% Nifty below",
                                                     "<=-10% Nifty above"]}))


if __name__ == "__main__":
    main()
    p5()
    p6()
    p7()
