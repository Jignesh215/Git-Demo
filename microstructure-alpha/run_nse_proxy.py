"""12-month NIFTY 50 test of MICRO-ALPHA on real NSE data -- 1-minute bar PROXY.

    python run_nse_proxy.py        # downloads (cached) Upstox candles, ~20-30 min
                                   # writes reports/nse_proxy_results.md

Tick-by-tick data was not available, so the strategy runs on 1-minute candles
with bar-level estimators for order flow and spreads (see microalpha/bars.py).
This is a test of the strategy's IDEA on real Indian data, not of the exact
tick-level strategy.
"""
from __future__ import annotations

import dataclasses
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from microalpha import HasbrouckVAR, StrategyConfig, regime_path, walk_forward
from microalpha.bars import bar_liquidity_features, bars_to_events
from microalpha.config import (
    FRICTIONLESS, INDIA_EQ_INTRADAY_PROP, INDIA_EQ_INTRADAY_RETAIL, RiskConfig, SignalConfig,
    VARConfig,
)
from microalpha.report import md
from microalpha.upstox import NIFTY50, download_universe

START, END = "2025-12-01", "2026-11-30"
DEV_SYMBOL = "ADANIENT"           # specification was chosen on this stock only
N_JOBS = 4
ROOT = Path(__file__).parent
CACHE = ROOT / "data" / "upstox_1m"
OUT = Path(os.environ.get("MICRO_OUT", ROOT / "reports" / "nse_proxy_results.md"))

VAR_PAPER = VARConfig(x_mode="signed_volume", duration_interaction=True)
VAR_MAIN = VARConfig(x_mode="signed_volume", duration_interaction=False)


def cfg_for(var: VARConfig, H: int) -> StrategyConfig:
    base = StrategyConfig()
    return dataclasses.replace(
        base, var=var,
        signal=dataclasses.replace(SignalConfig(), train_days=20, min_train_events=2_000,
                                   horizon_events=H, max_hold_seconds=H * 60 + 60),
        # order <= 2% of the median 1-minute traded value (and <= Rs 5 lakh)
        risk=dataclasses.replace(RiskConfig(), max_trade_value_multiple=0.02),
    )


def _build(args):
    sym, spread_mode = args
    path = CACHE / f"{sym}_{START}_{END}.csv.gz"
    bars = pd.read_csv(path, parse_dates=["ts"])
    return bars_to_events(bars, sym, spread_mode=spread_mode), int(bars["ts"].dt.normalize().nunique())


def build_all(symbols, spread_mode):
    with ProcessPoolExecutor(N_JOBS) as pool:
        out = list(pool.map(_build, [(s, spread_mode) for s in symbols]))
    ev = pd.concat([o[0] for o in out], ignore_index=True)
    ev["symbol"] = ev["symbol"].astype("category")
    raw_days = {s: o[1] for s, o in zip(symbols, out)}
    return ev, raw_days


def _features(g):
    return bar_liquidity_features(g, VAR_MAIN)


def _full_fit(g):
    sym = g["symbol"].iloc[0]
    f = HasbrouckVAR(VAR_MAIN).fit(g)
    irf = f.irf_table(12)                     # one-s.d. order-flow shock
    return {"symbol": sym, "obs": f.n_obs,
            "impact_1sd_bps": float(irf["r"].iloc[0]),
            "cum_12_bps": float(irf["cum_r"].iloc[-1]),
            "post_shock_drift_bps": float(irf["cum_r"].iloc[-1] - irf["r"].iloc[0]),
            "info_share": f.information_share(),
            "r2_flow_eq": f.r2_x}


def shuffle_flow(ev: pd.DataFrame, seed: int = 0) -> pd.DataFrame:
    """Placebo: permute (flow, volume) within each symbol-day, keep returns."""
    rng = np.random.default_rng(seed)
    out = ev.copy()
    idx = out.groupby(["symbol", "day"], observed=True).indices
    sign, size = out["sign"].to_numpy().copy(), out["size"].to_numpy().copy()
    for rows in idx.values():
        perm = rng.permutation(rows)
        sign[rows], size[rows] = sign[perm], size[perm]
    out["sign"], out["size"] = sign, size
    out["log_duration"] = np.log(60.0 / out["size"])
    return out


def run(ev, var, H, cost, regime, keep_pairs=False):
    t0 = time.time()
    res = walk_forward(ev, cfg_for(var, H), cost, regime, n_jobs=N_JOBS, keep_fits=False,
                       keep_pairs=keep_pairs)
    print(f"  walk_forward H={H} {cost.name} dur={var.duration_interaction}: "
          f"{time.time() - t0:.0f}s, IC {res.summary['mean_daily_ic']:+.4f}, trades {res.summary['n_trades']}",
          flush=True)
    return res


def ic_stats(ic_df: pd.DataFrame) -> dict:
    daily = ic_df.groupby("day")["ic"].mean().dropna()
    t = daily.mean() / (daily.std(ddof=1) / np.sqrt(len(daily))) if len(daily) > 1 else np.nan
    half = len(daily) // 2
    return {"mean_IC": float(daily.mean()), "t_daily": float(t),
            "pct_days_IC_pos": float((daily > 0).mean()),
            "IC_1st_half": float(daily.iloc[:half].mean()), "IC_2nd_half": float(daily.iloc[half:].mean()),
            "symbol_days": int(ic_df["ic"].notna().sum())}


def trade_row(label, res):
    s = res.summary
    t = res.trades
    by_sym = t.groupby("symbol", observed=True)["pnl"].sum().sort_values(ascending=False) if len(t) else pd.Series(dtype=float)
    top3 = float(by_sym.head(3).sum() / by_sym.sum()) if len(by_sym) and by_sym.sum() > 0 else np.nan
    return {"scenario": label, "fees_rt_bps": s["round_trip_fees_bps"], "trades": s["n_trades"],
            "hit_rate": s.get("hit_rate", np.nan), "avg_gross_bps": s.get("avg_gross_bps_after_spread", np.nan),
            "avg_net_bps": s.get("avg_net_bps", np.nan), "total_pnl_rs": s["total_pnl"],
            "sharpe": s["sharpe_annualised"], "max_dd_rs": s["max_drawdown"],
            "top3_stock_share_of_profit": top3}


def main():
    t_start = time.time()
    log = []
    w = log.append

    print("1/6 data", flush=True)
    download_universe(os.environ.get("MICRO_SYMBOLS", "").split() or NIFTY50, START, END, CACHE,
                      log=lambda m: None)
    universe = os.environ.get("MICRO_SYMBOLS", "").split() or NIFTY50   # subset for quick checks
    syms = [s for s in universe if (CACHE / f"{s}_{START}_{END}.csv.gz").exists()]
    ev_tick, raw_days = build_all(syms, "tick")
    ev_ar, _ = build_all(syms, "ar")

    print("2/6 regime features", flush=True)
    groups = [g for _, g in ev_tick.groupby("symbol", observed=True)]
    with ProcessPoolExecutor(N_JOBS) as pool:
        feats = pd.concat(list(pool.map(_features, groups)), ignore_index=True)
        full = pd.DataFrame(list(pool.map(_full_fit, groups)))
    reg = regime_path(feats)

    print("3/6 forecast quality", flush=True)
    res = {}
    res["H1"] = run(ev_tick, VAR_MAIN, 1, FRICTIONLESS, reg)
    res["H5"] = run(ev_tick, VAR_MAIN, 5, FRICTIONLESS, reg, keep_pairs=True)
    res["H15"] = run(ev_tick, VAR_MAIN, 15, FRICTIONLESS, reg)
    res["paper"] = run(ev_tick, VAR_PAPER, 5, FRICTIONLESS, reg)
    res["placebo"] = run(shuffle_flow(ev_tick), VAR_MAIN, 5, FRICTIONLESS, reg)

    print("4/6 trading under costs", flush=True)
    trade_res = {}
    for H in (5, 15):
        trade_res[(H, "spread only (1 tick)")] = res[f"H{H}"]
        trade_res[(H, "India prop, 1-tick spread")] = run(ev_tick, VAR_MAIN, H, INDIA_EQ_INTRADAY_PROP, reg)
        trade_res[(H, "India prop, estimated spread")] = run(ev_ar, VAR_MAIN, H, INDIA_EQ_INTRADAY_PROP, reg)
        trade_res[(H, "India retail, 1-tick spread")] = run(ev_tick, VAR_MAIN, H, INDIA_EQ_INTRADAY_RETAIL, reg)

    print("5/6 report", flush=True)
    n_days_used = ev_tick.groupby("symbol", observed=True)["day"].nunique()
    w("# MICRO-ALPHA on real NSE data: NIFTY 50, 12 months (1-minute bar proxy)\n")
    w("> **What this is.** A walk-forward test of the strategy's core idea, order-flow "
      "information that quotes absorb gradually, on real NIFTY 50 data from "
      f"{START} to {END}. **What it is not.** The exact tick-by-tick strategy: tick data "
      "(every trade with its bid/ask) was not available, so order flow is *estimated* from "
      "1-minute candles (bulk volume classification) and spreads are assumed (1 tick) or "
      "estimated (Abdi-Ranaldo). See `microalpha/bars.py`.\n")
    w(f"Generated by `python run_nse_proxy.py` in {(time.time() - t_start) / 60:.0f} min.\n")

    w("## 1. Data\n")
    tick_bps = (1e4 * ev_tick["ask"].sub(ev_tick["bid"]) / ev_tick["mid"]).groupby(ev_tick["symbol"], observed=True).median()
    ar_bps = feats.groupby("symbol")["eff_spread_bps"].median()
    w(f"- Source: Upstox historical 1-minute candles (public API), {len(syms)} stocks "
      "(NIFTY 50 composition of late 2025; index changes during 2026 not applied, so a mild "
      "survivorship bias).")
    w(f"- {int(np.median(list(raw_days.values())))} trading days per stock; days with < 300 one-minute "
      f"bars (special sessions) dropped -> {int(n_days_used.median())} days used; "
      f"{len(ev_tick):,} one-minute events in total.")
    w(f"- Spread assumptions (median across stocks): 1 tick = **{tick_bps.median():.2f} bps**, "
      f"Abdi-Ranaldo estimate = **{ar_bps.median():.2f} bps**. Large caps usually quote 1 tick "
      "wide for small orders, so the estimate is the conservative case.")
    w("- Walk-forward: the model for each day is fitted on the previous 20 trading days of that "
      "stock only; the first test day is the 21st. Decisions use data up to the close of minute t; "
      "fills are at the open of minute t+1 (+/- half the spread).")
    w(f"- Specification chosen on **{DEV_SYMBOL} only** (dropping the duration interaction, which "
      "is unstable on bar data); every other stock is untouched out-of-sample. The paper-faithful "
      "variant is reported alongside.\n")

    w("## 2. Does order flow move prices, and does the move persist? (in-sample, full year)\n")
    w("Hasbrouck impulse response to a one-standard-deviation order-flow shock, per stock. "
      "`post_shock_drift` = move in the 12 minutes *after* the shock minute: positive = "
      "continuation (information, the paper's finding xli-xlii), negative = reversal "
      "(liquidity/overreaction).\n")
    desc = full[["impact_1sd_bps", "post_shock_drift_bps", "info_share"]].describe(
        percentiles=[0.1, 0.5, 0.9]).T[["mean", "10%", "50%", "90%"]]
    desc.index.name = "across stocks"
    w(md(desc, "{:.3f}"))
    w(f"\nStocks with positive post-shock drift: **{int((full['post_shock_drift_bps'] > 0).sum())} of "
      f"{len(full)}**.\n")

    w("## 3. Out-of-sample forecast quality (the core test)\n")
    rows = []
    for label, key in (("H = 1 min", "H1"), ("H = 5 min", "H5"), ("H = 15 min", "H15"),
                       ("H = 5 min, paper-faithful (duration terms)", "paper"),
                       ("H = 5 min, PLACEBO: order flow shuffled", "placebo")):
        rows.append({"model": label, **ic_stats(res[key].ic)})
    ex = res["H5"].ic[res["H5"].ic["symbol"] != DEV_SYMBOL]
    rows.append({"model": f"H = 5 min, excluding {DEV_SYMBOL}", **ic_stats(ex)})
    w(md(pd.DataFrame(rows), "{:.4f}"))
    w("\nIC = correlation between the forecast and the realised move, per stock-day, averaged "
      "per day; t-stat on the daily series. STRATEGY.md section 11 requires mean IC > 0.03 "
      "with t > 3.\n")
    w("**Calibration (H = 5 min, all stocks, out-of-sample deciles)**\n")
    w(md(res["H5"].deciles, "{:.3f}"))
    w("")

    pairs = res["H5"].pairs
    bins = [555, 570, 630, 720, 810, 870, 931]
    names = ["09:15-09:30", "09:30-10:30", "10:30-12:00", "12:00-13:30", "13:30-14:30", "14:30-15:30"]
    pairs["bucket"] = pd.cut(pairs["minute"], bins, right=False, labels=names)
    tod = pairs.groupby("bucket", observed=True).apply(
        lambda g: pd.Series({"pooled_IC": np.corrcoef(g["forecast"], g["realized"])[0, 1],
                             "mean_abs_forecast_bps": g["forecast"].abs().mean(), "n": len(g)}),
        include_groups=False)
    w("**By time of day (H = 5)**\n")
    w(md(tod, "{:.4f}"))
    ic5 = res["H5"].ic.copy()
    ic5["month"] = pd.to_datetime(ic5["day"]).dt.to_period("M").astype(str)
    w("\n**By month (H = 5)**\n")
    w(md(ic5.groupby("month")["ic"].agg(["mean", "count"]).rename(columns={"mean": "mean_IC", "count": "stock_days"}), "{:.4f}"))
    by_sym = ic5.groupby("symbol", observed=True)["ic"].mean().sort_values()
    w("\n**By stock (H = 5): five weakest and five strongest mean IC**\n")
    pick = by_sym if len(by_sym) <= 10 else pd.concat([by_sym.head(5), by_sym.tail(5)])
    w(md(pick.rename("mean_IC").to_frame(), "{:.4f}"))
    w(f"\nStocks with positive mean IC: **{int((by_sym > 0).sum())} of {len(by_sym)}**.\n")

    w("## 4. Trading results under Indian costs (regime overlay on)\n")
    rows = [trade_row(f"H={H}: {name}", r) for (H, name), r in trade_res.items()]
    w(md(pd.DataFrame(rows), "{:.2f}"))
    w("\nCapital Rs 1 crore; each position <= min(Rs 5 lakh x regime multiplier, 2% of the "
      "stock's median 1-minute traded value). Entry only when |forecast| > 1.25 x (spread + fees).\n")

    w("## 5. Liquidity regime (market-level, from the 50 stocks)\n")
    reg_m = reg.copy()
    reg_m["month"] = reg_m.index.to_period("M").astype(str)
    w(md(pd.crosstab(reg_m["month"], reg_m["regime"])))
    hot = reg[reg["regime"].isin(["stressed", "crisis"])][["score", "regime"]]
    w(f"\nStressed/crisis days ({len(hot)}):\n")
    w(md(hot, "{:.2f}") if len(hot) else "_none_")
    w("")

    w("## 6. Verdict against the go-live criteria (STRATEGY.md section 11)\n")
    main_ic = ic_stats(res["H5"].ic)
    best = max(trade_res.items(), key=lambda kv: kv[1].summary.get("avg_net_bps", -np.inf)
               if "India prop" in kv[0][1] else -np.inf)
    bs = best[1].summary
    crit = [
        ("Mean daily IC > 0.03 (H=5)", f"{main_ic['mean_IC']:.4f}", main_ic["mean_IC"] > 0.03),
        ("IC t-stat > 3 (H=5)", f"{main_ic['t_daily']:.2f}", main_ic["t_daily"] > 3),
        ("Same IC sign in both halves", f"{main_ic['IC_1st_half']:.4f} / {main_ic['IC_2nd_half']:.4f}",
         np.sign(main_ic["IC_1st_half"]) == np.sign(main_ic["IC_2nd_half"]) and main_ic["IC_1st_half"] > 0),
        ("Order flow beats placebo (IC gap > 0.01)",
         f"{main_ic['mean_IC'] - ic_stats(res['placebo'].ic)['mean_IC']:.4f}",
         main_ic["mean_IC"] - ic_stats(res["placebo"].ic)["mean_IC"] > 0.01),
        (f">= 500 trades (best India-prop case: {best[0][1]}, H={best[0][0]})", f"{bs['n_trades']}", bs["n_trades"] >= 500),
        ("Net >= 1 bp per trade after costs (same case)", f"{bs.get('avg_net_bps', np.nan):.2f}",
         bs.get("avg_net_bps", -np.inf) >= 1.0),
    ]
    w(md(pd.DataFrame([{"criterion": c, "value": v, "pass": "PASS" if p else "FAIL"} for c, v, p in crit])))
    w("")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(log))
    feats.to_csv(ROOT / "data" / "nse_proxy_daily_features.csv.gz", index=False, compression="gzip")
    print("\n".join(log))
    print(f"6/6 written to {OUT} in {(time.time() - t_start) / 60:.1f} min")


if __name__ == "__main__":
    main()
