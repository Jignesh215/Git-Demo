"""Study (PLAN.md): primary and the 14 one-change versions, breakdowns, random-entry check, costs stress, account
results and the reel's claims.

    python research/xau_ema9_vwap/study_ev.py XAU|MCX   -> results/<market>_*.csv, results/<market>_summary.json
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_ev as E  # noqa: E402

OUT = HERE / "results"
FILES = {"MCX": "goldm_1m.parquet", "XAU": "xauusd_1m.parquet"}


def sessions_in(P, lo=None, hi=None):
    d = pd.to_datetime(pd.Series(P["sess_day"])).drop_duplicates()
    if lo is not None:
        d = d[d >= lo]
    if hi is not None:
        d = d[d < hi]
    return len(d)


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else float(x)
    return x


def bucket_table(t, key, order=None):
    g = t.groupby(key, observed=True).R
    tab = pd.DataFrame(dict(trades=g.size(), win=g.apply(lambda r: (r > 0).mean()), avg_R=g.mean(), total_R=g.sum()))
    return tab.reindex(order).dropna(how="all") if order is not None else tab


def main(market):
    OUT.mkdir(exist_ok=True)
    df = pd.read_parquet(E.CACHE / FILES[market])
    P = E.prepare(df, market)
    res = dict(market=market, bars=int(len(P["c"])), sessions=sessions_in(P),
               first=str(pd.to_datetime(P["ts"][0], utc=True)), last=str(pd.to_datetime(P["ts"][-1], utc=True)))
    periods = {"full": (None, None)}
    if market == "XAU":
        # PLAN.md addendum: the halves are the two halves (by session) of the downloaded unbroken span
        days = pd.to_datetime(pd.Series(P["sess_day"])).drop_duplicates().sort_values().reset_index(drop=True)
        split = days.iloc[len(days) // 2]
        res["split"] = str(split.date())
        periods.update(first_half=(None, split), second_half=(split, None))

    # ---- all versions --------------------------------------------------------------------------------------------
    rows, trades = [], {}
    for code, (_, label) in E.VARIANTS.items():
        t = E.run(P, code)
        trades[code] = t
        for per, (lo, hi) in periods.items():
            sel = t[(t.day >= lo) if lo is not None else np.ones(len(t), bool)]
            sel = sel[(sel.day < hi) if hi is not None else np.ones(len(sel), bool)]
            s = E.summary(sel, sessions_in(P, lo, hi)) if len(sel) else dict(trades=0)
            rows.append(dict(code=code, label=label, period=per, **s))
    var = pd.DataFrame(rows)
    var.to_csv(OUT / f"{market}_variants.csv", index=False, float_format="%.5g")

    t = trades["A"]
    res["primary"] = {per: clean(var[(var.code == "A") & (var.period == per)].iloc[0].drop(["code", "label", "period"])
                                 .to_dict()) for per in periods}
    keep = ["ts_in", "ts_out", "side", "fill", "stop", "target", "exit", "why", "risk", "atr", "gross", "cost", "net",
            "R", "minutes"]
    out_t = t[keep].copy()
    out_t["why"] = out_t.why.map(E.REASONS)
    out_t.round({c: 5 for c in out_t.columns if c not in ("ts_in", "ts_out", "why")}).to_csv(
        OUT / f"{market}_trades_A.csv", index=False)

    # ---- breakdowns of the primary ---------------------------------------------------------------------------------
    tz = E.MARKETS[market]["tz"]
    hours = t.ts_in.dt.tz_convert("UTC").dt.hour
    if market == "XAU":
        t["window"] = np.select([(hours >= 22) | (hours < 7), hours < 13], ["Asia (22-07 UTC)", "London (07-13 UTC)"],
                                "New York (13-22 UTC)")
        edges, unit = [0, 1, 2, 4, 8, np.inf], "$"
    else:
        ih = t.ts_in.dt.tz_convert(tz).dt.hour
        t["window"] = np.select([ih < 15, ih < 19], ["09-15 IST", "15-19 IST"], "19-24 IST")
        edges, unit = [0, 50, 100, 200, 400, np.inf], "Rs"
    t["risk_bucket"] = pd.cut(t.risk, edges, right=False,
                              labels=[f"{unit}{a:g}-{b:g}" if np.isfinite(b) else f"{unit}{a:g}+" for a, b in
                                      zip(edges[:-1], edges[1:])])
    t["year"] = t.day.dt.year
    t["side_name"] = t.side.map({1: "long", -1: "short"})
    t["exit_reason"] = t.why.map(E.REASONS)
    res["by"] = {k: clean(bucket_table(t, k).to_dict("index")) for k in
                 ("year", "side_name", "window", "risk_bucket", "exit_reason")}
    res["risk"] = clean(dict(median=t.risk.median(), q25=t.risk.quantile(0.25), q75=t.risk.quantile(0.75),
                             median_atr=(t.risk / t.atr).median(), share_le_5=(t.risk <= 5).mean() if market == "XAU"
                             else None, median_minutes=t.minutes.median(), cost_R_median=(t.cost / t.risk).median()))

    # ---- random-entry check ------------------------------------------------------------------------------------------
    means = E.null_means(P, t, rr=2.0, reps=1000)
    pd.Series(means, name="avg_R").to_csv(OUT / f"{market}_null.csv", index=False)
    res["null"] = clean(dict(mean=means.mean(), p5=np.percentile(means, 5), p50=np.percentile(means, 50),
                             p95=np.percentile(means, 95), actual=t.R.mean(),
                             actual_percentile=(means < t.R.mean()).mean()))

    # ---- money -----------------------------------------------------------------------------------------------------
    if market == "XAU":
        res["account"] = {}
        eq_frames = []
        for per, (lo, hi) in periods.items():
            mask = np.ones(len(t), bool)
            if lo is not None:
                mask &= (t.day >= lo).to_numpy()
            if hi is not None:
                mask &= (t.day < hi).to_numpy()
            sel = t[mask]
            path, capped = E.account(sel)
            start_d = sel.day.min() if lo is None else lo
            end_d = sel.ts_out.max().tz_convert(None)
            yrs = max((end_d - pd.Timestamp(start_d)).days / 365.25, 1e-9)
            full = np.r_[10_000.0, path]
            dd = (full / np.maximum.accumulate(full) - 1).min()
            res["account"][per] = clean(dict(final=path[-1], net=path[-1] - 10_000, cagr=(path[-1] / 1e4) ** (1 / yrs) - 1,
                                             maxdd=dd, capped_trades=capped, years=yrs))
            if per == "full":
                eq_frames.append(pd.DataFrame(dict(ts=sel.ts_out.values, equity=path)))
        pd.concat(eq_frames).to_csv(OUT / "XAU_equity.csv", index=False, float_format="%.2f")
        st = E.run(P, "A", stress=0.10)
        res["stress"] = clean(E.summary(st, res["sessions"]))
        # diagnostic (not one of the 15 versions): the same rules on a market with no spread and no commission
        z = df.copy()
        for k in ("o", "h", "l", "c"):
            z["a" + k] = z[k]
        saved = E.MARKETS["XAU"]["commission"]
        E.MARKETS["XAU"]["commission"] = 0.0
        try:
            Pz = E.prepare(z, "XAU")
            res["zero_cost"] = {code: clean(E.summary(E.run(Pz, code), res["sessions"])) for code in ("A", "N")}
            E.run(Pz, "A")[["ts_out", "R"]].to_csv(OUT / "XAU_trades_A_zero_cost.csv", index=False,
                                                   float_format="%.5f")
        finally:
            E.MARKETS["XAU"]["commission"] = saved
        sp = (P["ao"] - P["o"])[t.i_in.to_numpy()]
        res["spread_at_entry"] = clean(dict(median=np.median(sp), median_R=np.median(sp / t.risk.to_numpy())))
    else:
        rs = t.net * E.MARKETS["MCX"]["unit_value"]
        cum = rs.cumsum()
        res["one_lot"] = clean(dict(net=rs.sum(), gross=(t.gross * 10).sum(), charges=(t.cost * 10).sum(),
                                    maxdd=(cum - np.maximum.accumulate(np.r_[0, cum])[1:]).min(), trades=len(t),
                                    avg_per_trade=rs.mean()))
        pd.DataFrame(dict(ts=t.ts_out.values, pnl_one_lot=cum.values)).to_csv(OUT / "MCX_equity.csv", index=False,
                                                                               float_format="%.2f")

    # ---- the reel's claims (XAUUSD) --------------------------------------------------------------------------------
    if market == "XAU":
        ts = pd.to_datetime(P["ts"], utc=True)
        w = (ts >= pd.Timestamp("2026-09-06 21:00", tz="UTC")) & (ts < pd.Timestamp("2026-09-08 00:00", tz="UTC"))
        claim = dict(bars=int(w.sum()))
        if w.sum():
            claim.update(low_bid=float(P["l"][w].min()), high_bid=float(P["h"][w].max()))
            for px, name in ((4468.21, "sell_price"), (4416.83, "buy_back_price")):
                hit = np.flatnonzero(w & (P["l"] <= px) & (P["h"] >= px))
                claim[name] = [str(ts[i]) for i in hit[:3]] + (["..."] if len(hit) > 3 else [])
            # the screenshot shows only the close time: find the last minute before it with 4468.21 inside the range
            before = np.flatnonzero((ts < pd.Timestamp("2026-09-07 12:00", tz="UTC")) &
                                    (np.minimum(P["l"], P["al"]) <= 4468.21) & (np.maximum(P["h"], P["ah"]) >= 4468.21))
            if len(before):
                k = before[-1]
                claim["last_time_at_4468_21_before_close"] = str(ts[k])
                after = np.flatnonzero((np.arange(len(ts)) > k) & (np.minimum(P["l"], P["al"]) <= 4416.83) &
                                       (np.maximum(P["h"], P["ah"]) >= 4416.83))
                claim["first_time_at_4416_83_after_that"] = str(ts[after[0]]) if len(after) else None
                claim["move_low_between"] = float(P["l"][k:after[0] + 1].min()) if len(after) else None
            day_t = t[(t.ts_in >= pd.Timestamp("2026-09-06 21:00", tz="UTC")) &
                      (t.ts_in < pd.Timestamp("2026-09-08 00:00", tz="UTC"))]
            claim["strategy_trades"] = clean(day_t[["ts_in", "side", "fill", "stop", "target", "exit", "why", "R"]]
                                             .astype({"ts_in": str}).to_dict("records"))
        res["claim_trade_2026_09_07"] = claim

    # ---- verdict (XAUUSD primary) --------------------------------------------------------------------------------------
    if market == "XAU":
        pf, h1, h2 = res["primary"]["full"], res["primary"]["first_half"], res["primary"]["second_half"]
        tests = dict(ci_above_zero=pf["ci_lo"] > 0, both_halves_positive=h1["avg_R"] > 0 and h2["avg_R"] > 0,
                     beats_null_p95=pf["avg_R"] > res["null"]["p95"])
        res["verdict"] = dict(tests=tests, works=all(tests.values()))
    with open(OUT / f"{market}_summary.json", "w") as f:
        json.dump(clean(res), f, indent=1)
    cols = ["code", "label", "period", "trades", "per_day", "win", "breakeven_win", "avg_R", "ci_lo", "ci_hi", "pf",
            "total_R", "maxdd_R"]
    pd.set_option("display.width", 250)
    print(var[cols].round(3).to_string(index=False))
    print(json.dumps({k: clean(res[k]) for k in res if k not in ("primary",)}, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main(sys.argv[1])
