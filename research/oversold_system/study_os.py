"""Oversold reversal system: development selection, primary validation, secondary and tip analyses exactly as in
PREREGISTRATION.md. Writes results/ (text, CSV; parquet files are gitignored)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_os as O  # noqa: E402

RES = HERE / "results"
RES.mkdir(exist_ok=True)
N_NULL = 1000
SEED_NULL, SEED_BOOT = 20261209, 11
pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 40)


def years(period):
    return (period[1] - period[0]).days / 365.25


def trade_block(data, cfg, period, cost=O.COST_BASE, thr=O.THR, null=True):
    rng = np.random.default_rng(SEED_NULL)
    trs, sums, n_null = [], np.zeros(N_NULL), 0
    for s, d in data.items():
        tr = O.stock_trades(d, cfg, period, cost=cost, thr=thr)
        if len(tr):
            tr.insert(0, "sym", s)
            trs.append(tr)
            if null:
                ss, k = O.null_sums(d, tr, cfg, period, rng, N_NULL)
                sums += ss
                n_null += k
    tr = pd.concat(trs, ignore_index=True)
    lo, hi = O.boot_ci_month(tr, "net_x", SEED_BOOT)
    stress = tr.gross - O.COST_STRESS - tr.fin
    r = dict(trades=len(tr), per_year=len(tr) / years(period), stocks=tr.sym.nunique(), win=(tr.net > 0).mean(),
             gross=tr.gross.mean(), net=tr.net.mean(), net_x=tr.net_x.mean(), ci_lo=lo, ci_hi=hi,
             net_x_stress=stress.mean(), hold_med=tr.hold.median(), worst=tr.gross.min(), best=tr.gross.max(),
             p5=tr.gross.quantile(0.05))
    if null:
        nm = sums / n_null
        r.update(null_mean=nm.mean(), null_p95=np.percentile(nm, 95), pctile=(nm < tr.gross.mean()).mean() * 100,
                 n_null=n_null)
    return r, tr, (sums / n_null if null else None)


def port_block(data, cfg, period, cost=O.COST_BASE, **kw):
    eq, tr, info = O.portfolio(data, cfg, period, cost=cost, **kw)
    st = O.port_stats(eq, expo=info["expo"])
    st.update(trades=len(tr), avg_pos=info["npos"].mean(), max_pos=info["npos"].max(), skipped=info["skipped"])
    return st, eq, tr


def nifty_close():
    n = O.nifty()
    return pd.Series(n.close.to_numpy(), index=n.date)


def monthly(eq):
    return eq.resample("ME").last().pct_change().dropna()


def fmt(d, pct=(), num=()):
    out = {}
    for k, v in d.items():
        if isinstance(v, (float, np.floating)):
            out[k] = f"{v * 100:+.3f}%" if k in pct else f"{v:.2f}"
        else:
            out[k] = v
    return out


TPCT = {"win", "gross", "net", "net_x", "ci_lo", "ci_hi", "net_x_stress", "worst", "best", "p5", "null_mean", "null_p95"}
PPCT = {"CAGR", "ExcessCAGR", "MaxDD", "WorstMonth", "Exposure"}


def show(title, rows, pct):
    print(f"\n== {title}")
    print(pd.DataFrame({k: fmt(v, pct) for k, v in rows.items()}).T.to_string())


def criteria(t, p):
    c = {"C1": t["net_x"] > 0 and t["ci_lo"] > 0, "C2": t["gross"] >= t["null_p95"], "C3": t["net_x_stress"] > 0,
         "C4": p["ExSharpe"] >= 0.5}
    if all(c.values()):
        v = "PAPER-TRADE CANDIDATE"
    elif c["C1"] and c["C2"] and c["C3"]:
        v = "REAL BUT WEAK (not a stand-alone system)"
    else:
        v = "NO TRADEABLE EDGE"
    return c, v


def main():
    dev = {s: O.load(s) for s in O.dev_syms()}
    val = {s: O.load(s) for s in O.val_syms()}
    nc = nifty_close()
    print(f"series: development {len(dev)}, validation {len(val)}")

    # ---- 1. development selection --------------------------------------------------------------------------
    sel_rows, tr_rows = {}, {}
    for cfg in O.CONFIGS:
        p, _, _ = port_block(dev, cfg, O.DEV)
        t, _, _ = trade_block(dev, cfg, O.DEV, null=False)
        sel_rows["_".join(cfg)] = p
        tr_rows["_".join(cfg)] = t
    show("DEVELOPMENT (40 stocks, 2005-2018): slot portfolio at 0.10 %", sel_rows, PPCT)
    show("DEVELOPMENT: per-stock trades at 0.10 % (info only)", tr_rows, TPCT)
    order = list(sel_rows)
    best = max(order, key=lambda k: (sel_rows[k]["ExSharpe"], -order.index(k)))
    cfg = tuple(best.split("_"))
    print(f"\nSELECTED VERSION: {best}  (development excess Sharpe {sel_rows[best]['ExSharpe']:.2f})")
    pd.DataFrame(sel_rows).T.to_csv(RES / "dev_portfolio.csv")
    pd.DataFrame(tr_rows).T.to_csv(RES / "dev_trades.csv")
    bh_dev = O.bh_stats(nc, O.DEV)

    # ---- 2. primary validation --------------------------------------------------------------------------------
    t, trv, null_means = trade_block(val, cfg, O.VAL)
    p, eqv, ptrv = port_block(val, cfg, O.VAL)
    c, verdict = criteria(t, p)
    bh_val = O.bh_stats(nc, O.VAL)
    show("PRIMARY VALIDATION (178 new stocks, 2019-2026): per-stock trades", {best: t}, TPCT)
    show("PRIMARY VALIDATION: slot portfolio at 0.10 %, and Nifty buy-and-hold", {best: p, "NIFTY B&H": bh_val}, PPCT)
    print("\nCriteria:", {k: ("PASS" if v else "FAIL") for k, v in c.items()})
    print("VERDICT:", verdict)
    trv.to_parquet(RES / "val_trades.parquet")
    ptrv.to_parquet(RES / "val_portfolio_trades.parquet")
    eqv.to_frame("equity").to_parquet(RES / "val_equity.parquet")
    np.save(RES / "val_null_means.npy", null_means)

    # ---- 3. secondary sets --------------------------------------------------------------------------------------
    sec_t, sec_p = {}, {}
    sec = {"S1: 178 stocks, 2005-2018": (val, O.DEV), "S2: 40 stocks, 2019-2026": (dev, O.VAL),
           "DEV: 40 stocks, 2005-2018": (dev, O.DEV), "PRIMARY: 178 stocks, 2019-2026": (val, O.VAL)}
    eqs = {}
    for name, (data, per) in sec.items():
        tt, _, _ = trade_block(data, cfg, per)
        pp, eq, _ = port_block(data, cfg, per)
        cc, vv = criteria(tt, pp)
        tt["criteria"] = "".join(k[1] if v else "-" for k, v in cc.items())
        sec_t[name], sec_p[name] = tt, pp
        eqs[name] = eq
    sec_p["NIFTY B&H 2005-2018"] = bh_dev
    sec_p["NIFTY B&H 2019-2026"] = bh_val
    show("SECONDARY: per-stock trades (criteria digits = passed)", sec_t, TPCT)
    show("SECONDARY: slot portfolio at 0.10 %", sec_p, PPCT)
    pd.DataFrame(sec_t).T.to_csv(RES / "sets_trades.csv")
    pd.DataFrame(sec_p).T.to_csv(RES / "sets_portfolio.csv")
    pd.DataFrame(eqs).to_parquet(RES / "sets_equity.parquet")

    # ---- 4. S3: all 8 versions on validation ------------------------------------------------------------------
    all_t, all_p = {}, {}
    for cf in O.CONFIGS:
        tt, _, _ = trade_block(val, cf, O.VAL)
        pp, _, _ = port_block(val, cf, O.VAL)
        cc, vv = criteria(tt, pp)
        tt["criteria"] = "".join(k[1] if v else "-" for k, v in cc.items())
        all_t["_".join(cf)], all_p["_".join(cf)] = tt, pp
    show("S3: all 8 versions on the validation set: per-stock trades", all_t, TPCT)
    show("S3: all 8 versions on the validation set: slot portfolio", all_p, PPCT)
    pd.DataFrame(all_t).T.to_csv(RES / "val_all_versions_trades.csv")
    pd.DataFrame(all_p).T.to_csv(RES / "val_all_versions_portfolio.csv")

    # ---- 5. S4: sub-periods --------------------------------------------------------------------------------------
    sub_t, sub_p = {}, {}
    for name, per in {"2019-2022": (pd.Timestamp("2019-01-01"), pd.Timestamp("2022-12-31")),
                      "2023-2026": (pd.Timestamp("2023-01-01"), O.VAL[1])}.items():
        tt, _, _ = trade_block(val, cfg, per)
        pp, _, _ = port_block(val, cfg, per)
        sub_t[name], sub_p[name] = tt, pp
        sub_p[f"NIFTY {name}"] = O.bh_stats(nc, per)
    show("S4: validation sub-periods: per-stock trades", sub_t, TPCT)
    show("S4: validation sub-periods: slot portfolio", sub_p, PPCT)
    pd.DataFrame(sub_t).T.to_csv(RES / "val_subperiod_trades.csv")
    pd.DataFrame(sub_p).T.to_csv(RES / "val_subperiod_portfolio.csv")

    # ---- 6. S5: crashes and correlation -----------------------------------------------------------------------
    n20 = nc.loc["2020-01-01":"2020-03-31"]
    pk = n20.loc[:"2020-01-31"].idxmax()
    tr_ = n20.loc["2020-03-01":].idxmin()
    crash = dict(peak=str(pk.date()), trough=str(tr_.date()), nifty=nc[tr_] / nc[pk] - 1,
                 portfolio=eqv[tr_] / eqv[pk] - 1)
    mv, mn = monthly(eqv), monthly(nc.loc[O.VAL[0]:O.VAL[1]])
    j = mv.index.intersection(mn.index)
    corr = np.corrcoef(mv[j], mn[j])[0, 1]
    worst_n = mn[j].nsmallest(max(1, len(j) // 10)).index
    print(f"\n== S5: crash and correlation (validation portfolio)")
    print(f"Nifty peak {crash['peak']} -> trough {crash['trough']}: Nifty {crash['nifty']:+.1%}, "
          f"portfolio {crash['portfolio']:+.1%}")
    print(f"monthly correlation with Nifty {corr:.2f}; in Nifty's worst 10 % of months (avg {mn[worst_n].mean():+.1%}) "
          f"the portfolio averaged {mv[worst_n].mean():+.1%}, positive in {(mv[worst_n] > 0).mean():.0%} of them")

    # ---- 7. S7: hygiene sensitivity -------------------------------------------------------------------------------
    O.USE_BREAKS = False
    val_nb = {s: O.load(s) for s in O.val_syms()}
    O.USE_BREAKS = True
    tt, _, _ = trade_block(val_nb, cfg, O.VAL)
    pp, _, _ = port_block(val_nb, cfg, O.VAL)
    cc, vv = criteria(tt, pp)
    show(f"S7: without series breaks ({len(val_nb)} series)", {best: tt}, TPCT)
    show("S7: without series breaks: slot portfolio", {best: pp}, PPCT)
    print("S7 criteria:", {k: ("PASS" if v else "FAIL") for k, v in cc.items()}, "->", vv)

    # ---- 8. S8: survivorship break-even ------------------------------------------------------------------------
    ex = p["ExcessCAGR"]
    print(f"\n== S8: survivorship break-even: portfolio excess return {ex:+.2%} a year = "
          f"{ex / O.WEIGHT:+.2f} positions per year at {O.WEIGHT:.0%} weight going to zero"
          + (" (already negative: nothing to absorb)" if ex <= 0 else ""))

    # ---- 9. tips -------------------------------------------------------------------------------------------------------
    tips_t, tips_p = {}, {}
    tips_t["selected (RSI<20, cap 3/day)"], _, _ = trade_block(val, cfg, O.VAL)
    tips_p["selected (RSI<20, cap 3/day)"] = p
    tips_p["T2: no daily entry cap"], _, _ = port_block(val, cfg, O.VAL, max_new=O.SLOTS)
    tips_t["T3: RSI<30"], _, _ = trade_block(val, cfg, O.VAL, thr=30.0)
    tips_p["T3: RSI<30"], _, _ = port_block(val, cfg, O.VAL, thr=30.0)
    tc, _, _ = trade_block(val, cfg, O.VAL, cost=O.COST_CASH, null=False)
    tips_t["cash route 0.30 %"] = tc
    tips_p["cash route 0.30 %"], _, _ = port_block(val, cfg, O.VAL, cost=O.COST_CASH)
    show("TIPS (validation set): per-stock trades", tips_t, TPCT)
    show("TIPS (validation set): slot portfolio", tips_p, PPCT)
    pd.DataFrame(tips_t).T.to_csv(RES / "tips_trades.csv")
    pd.DataFrame(tips_p).T.to_csv(RES / "tips_portfolio.csv")

    # T1 dangerous-entry map
    rows = []
    for s, d in val.items():
        o = d.open.to_numpy(float)
        i = np.flatnonzero((d.ok & d.liquid).to_numpy() & (d.date >= O.VAL[0]).to_numpy()
                           & (d.date <= O.VAL[1]).to_numpy())
        i = i[i + 11 < len(o)]
        if len(i) == 0:
            continue
        rows.append(pd.DataFrame({
            "stock_trend": np.where(d.close.to_numpy()[i] > d.sma200.to_numpy()[i], "stock up", "stock down"),
            "market": np.where(d.mkt_up.to_numpy()[i], "Nifty up", "Nifty down"),
            "rsi": np.where(d.rsi5.to_numpy()[i] < 20, "RSI5<20", "RSI5>=20"),
            "fwd10": o[i + 11] / o[i + 1] - 1}))
    m = pd.concat(rows, ignore_index=True)
    g = m.groupby(["stock_trend", "market", "rsi"]).fwd10
    dm = pd.DataFrame({"days": g.size(), "mean": g.mean(), "p5": g.quantile(0.05),
                       "share_le_-10%": g.apply(lambda x: (x <= -0.10).mean())})
    allrow = pd.DataFrame({"days": [len(m)], "mean": [m.fwd10.mean()], "p5": [m.fwd10.quantile(0.05)],
                           "share_le_-10%": [(m.fwd10 <= -0.10).mean()]}, index=[("all", "all", "all")])
    dm = pd.concat([dm, allrow])
    print("\n== T1: next-10-session return (next open to open 10 sessions later), all eligible liquid stock-days, "
          "2019-2026")
    print(dm.to_string(formatters={"mean": "{:+.2%}".format, "p5": "{:+.2%}".format,
                                   "share_le_-10%": "{:.1%}".format}))
    dm.to_csv(RES / "danger_map.csv")


if __name__ == "__main__":
    main()
