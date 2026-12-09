"""Walk-forward, event-time backtest of the order-flow information signal.

For every symbol and test day d:
  1. fit the VAR on the previous ``train_days`` days only (no look-ahead);
  2. after each trade t (once its quote revision is known) forecast the
     cumulative mid-quote move over the next H trades;
  3. enter only if |forecast| > cost_multiple x (current spread + fees), cross
     the spread at the quote prevailing before trade t+1, exit by crossing it
     again after H trades / the time stop / the square-off time;
  4. size = base notional x regime multiplier (decided at the close of d-1),
     capped at a multiple of the median trade value (so our own impact stays
     inside what the model was estimated on).
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import CostModel, StrategyConfig
from .risk import performance_summary
from .var_model import HasbrouckVAR, VARFit


@dataclass
class BacktestResult:
    trades: pd.DataFrame
    daily: pd.DataFrame
    ic: pd.DataFrame
    deciles: pd.DataFrame
    fits: dict
    summary: dict
    pairs: pd.DataFrame | None = None   # per-event forecast vs realized (keep_pairs=True)


def _hms(s: str) -> float:
    h, m, sec = (float(v) for v in s.split(":"))
    return h * 3600 + m * 60 + sec


def _run_day(test: pd.DataFrame, fit: VARFit, model: HasbrouckVAR, cfg: StrategyConfig,
             cost: CostModel, multiplier: float, train_median_spread: float,
             train_median_value: float):
    sc, rc, ss = cfg.signal, cfg.risk, cfg.session
    H = sc.horizon_events
    n = len(test)
    R, X, L, ldf = model.state(fit, test, sc.duration_ewm_halflife)
    fc = fit.forecast_cum(R, X, L, H, ldf)

    r = test["r"].to_numpy(float)
    cs = np.concatenate([[0.0], np.cumsum(r)])
    idx = np.arange(n)
    realized = np.full(n, np.nan)
    ok = idx + H <= n - 1
    realized[ok] = cs[idx[ok] + H + 1] - cs[idx[ok] + 1]

    bid = test["bid"].to_numpy(float)
    ask = test["ask"].to_numpy(float)
    mid = test["mid"].to_numpy(float)
    tod = (test["ts"] - test["ts"].dt.normalize()).dt.total_seconds().to_numpy()
    spread_bps = 1e4 * (ask - bid) / mid
    rt_fees = cost.round_trip_bps()

    # spread / hurdle measured at the quote we would trade at (row t+1)
    nxt = np.minimum(idx + 1, n - 1)
    hurdle = sc.cost_multiple * (spread_bps[nxt] + rt_fees)
    cand = (
        np.isfinite(fc)
        & (idx + H + 1 <= n - 1)
        & (tod >= _hms(ss.trade_start))
        & (tod <= _hms(ss.last_entry))
        & (spread_bps[nxt] <= sc.max_spread_multiple * train_median_spread)
        & (np.abs(fc) > hurdle)
    )
    if not sc.allow_short:
        cand &= fc > 0

    notional = min(rc.base_notional * multiplier, rc.max_trade_value_multiple * train_median_value)
    loss_limit = rc.daily_loss_limit_frac * rc.capital
    trades = []
    if multiplier > 0 and notional > 0:
        next_free, day_pnl = 0, 0.0
        square_off = _hms(ss.square_off)
        for t in np.flatnonzero(cand):
            if t < next_free:
                continue
            side = 1 if fc[t] > 0 else -1
            e_in = t + 1
            e_out = t + H + 1
            # time stop / square-off: first row past either limit
            limit = np.flatnonzero(
                (tod[e_in:e_out + 1] - tod[e_in] >= sc.max_hold_seconds)
                | (tod[e_in:e_out + 1] >= square_off)
            )
            if len(limit):
                e_out = e_in + int(limit[0])
            if e_out <= e_in:
                continue
            px_in = ask[e_in] if side > 0 else bid[e_in]
            px_out = bid[e_out] if side > 0 else ask[e_out]
            gross = side * (px_out / px_in - 1.0) * 1e4
            net = gross - rt_fees
            pnl = notional * net / 1e4
            day_pnl += pnl
            trades.append({
                "entry_ts": test["ts"].iloc[e_in], "exit_ts": test["ts"].iloc[e_out],
                "side": side, "forecast_bps": fc[t], "hurdle_bps": hurdle[t],
                "spread_bps": spread_bps[e_in],
                "mid_move_bps": side * 1e4 * np.log(mid[e_out] / mid[e_in]),
                "gross_bps": gross, "fees_bps": rt_fees, "net_bps": net,
                "notional": notional, "pnl": pnl, "events_held": e_out - e_in,
            })
            next_free = e_out
            if day_pnl <= -loss_limit:
                break
    return fc, realized, hurdle, trades


def _walk_symbol(sym, evs: pd.DataFrame, cfg: StrategyConfig, cost: CostModel, mult_by_day: dict):
    model = HasbrouckVAR(cfg.var)
    trades_out, ic_rows, fits, pairs, test_days = [], [], {}, [], set()
    sdays = sorted(evs["day"].unique())
    prev_ic = np.nan
    for k in range(cfg.signal.train_days, len(sdays)):
        day = sdays[k]
        train = evs[evs["day"].isin(sdays[k - cfg.signal.train_days:k])]
        if len(train) < cfg.signal.min_train_events:
            continue
        fit = model.fit(train)
        fits[(sym, day)] = fit
        test = evs[evs["day"] == day]
        mult = float(mult_by_day.get(day, 1.0))
        # STRATEGY.md 5.4: model acceptance + yesterday's out-of-sample IC > 0
        accept = fit.acceptance()
        tradeable = accept["passed"] and not (np.isfinite(prev_ic) and prev_ic <= 0)
        if not tradeable:
            mult = 0.0
        med_spread = float(np.median(1e4 * (train["ask"] - train["bid"]) / train["mid"]))
        med_value = float(np.median(train["value"]))
        fc, realized, hurdle, trades = _run_day(test, fit, model, cfg, cost, mult,
                                                med_spread, med_value)
        test_days.add(day)
        okm = np.isfinite(fc) & np.isfinite(realized)
        ic = float(np.corrcoef(fc[okm], realized[okm])[0, 1]) if okm.sum() > 50 else np.nan
        prev_ic = ic
        ic_rows.append({
            "symbol": sym, "day": day, "ic": ic, "n_events": int(okm.sum()),
            "model_accepted": bool(accept["passed"]), "tradeable": bool(tradeable),
            "pct_events_above_hurdle": float(np.mean(np.abs(fc[okm]) > hurdle[okm])),
            "mean_abs_forecast_bps": float(np.mean(np.abs(fc[okm]))),
            "multiplier": mult, "n_trades": len(trades),
        })
        tod = (test["ts"] - test["ts"].dt.normalize()).dt.total_seconds().to_numpy() / 60.0
        pairs.append(pd.DataFrame({"symbol": sym, "day": day, "minute": tod[okm],
                                   "forecast": fc[okm], "realized": realized[okm]}))
        for tr in trades:
            tr.update(symbol=sym, day=day)
        trades_out.extend(trades)
    return trades_out, ic_rows, fits, pairs, test_days


def walk_forward(events: pd.DataFrame, cfg: StrategyConfig | None = None,
                 cost: CostModel | None = None, regime: pd.DataFrame | None = None,
                 n_jobs: int = 1, keep_fits: bool = True, keep_pairs: bool = False
                 ) -> BacktestResult:
    from .config import FRICTIONLESS

    cfg = cfg or StrategyConfig()
    cost = cost or FRICTIONLESS
    ev = events.sort_values(["symbol", "day", "ts"], kind="stable").reset_index(drop=True)
    mult_by_day = {} if regime is None else regime["multiplier"].to_dict()
    jobs = [(sym, evs, cfg, cost, mult_by_day) for sym, evs in ev.groupby("symbol", sort=True)]
    if n_jobs > 1 and len(jobs) > 1:
        with ProcessPoolExecutor(max_workers=n_jobs) as pool:
            outs = list(pool.map(_walk_symbol, *zip(*jobs)))
    else:
        outs = [_walk_symbol(*j) for j in jobs]
    all_trades, ic_rows, fits, pairs, test_days = [], [], {}, [], set()
    for tr, ic, ft, pr, td in outs:
        all_trades.extend(tr)
        ic_rows.extend(ic)
        if keep_fits:
            fits.update(ft)
        pairs.extend(pr)
        test_days |= td

    trades_df = pd.DataFrame(all_trades)
    ic_df = pd.DataFrame(ic_rows)
    pf = pd.concat(pairs, ignore_index=True) if pairs else pd.DataFrame(columns=["forecast", "realized"])
    if len(pf) >= 10:
        pf["decile"] = pd.qcut(pf["forecast"].rank(method="first"), 10, labels=False) + 1
        deciles = pf.groupby("decile").agg(mean_forecast_bps=("forecast", "mean"),
                                           mean_realized_bps=("realized", "mean"),
                                           n=("forecast", "size")).reset_index()
    else:
        deciles = pd.DataFrame()

    idx = pd.Index(sorted(test_days), name="day")
    if len(trades_df):
        daily = trades_df.groupby("day").agg(pnl=("pnl", "sum"), n_trades=("pnl", "size"))
        daily = daily.reindex(idx).fillna({"pnl": 0.0, "n_trades": 0})
    else:
        daily = pd.DataFrame({"pnl": 0.0, "n_trades": 0}, index=idx)
    if regime is not None:
        daily = daily.join(regime[["regime_used", "multiplier"]], how="left")

    summary = {"cost_model": cost.name, "round_trip_fees_bps": cost.round_trip_bps()}
    summary["n_trades"] = int(len(trades_df))
    if len(trades_df):
        summary.update({
            "hit_rate": float((trades_df["net_bps"] > 0).mean()),
            "avg_mid_move_bps": float(trades_df["mid_move_bps"].mean()),
            "avg_gross_bps_after_spread": float(trades_df["gross_bps"].mean()),
            "avg_net_bps": float(trades_df["net_bps"].mean()),
        })
    summary["mean_daily_ic"] = float(ic_df["ic"].mean()) if len(ic_df) else np.nan
    summary["pct_symbol_days_tradeable"] = float(ic_df["tradeable"].mean()) if len(ic_df) else np.nan
    if len(ic_df) > 1:
        # t-stat on the time series of daily mean IC (symbols on the same day are
        # correlated, so pooling symbol-days would overstate significance)
        daily_ic = ic_df.groupby("day")["ic"].mean().dropna()
        if len(daily_ic) > 1 and daily_ic.std(ddof=1) > 0:
            summary["ic_t_stat"] = float(daily_ic.mean() / (daily_ic.std(ddof=1) / np.sqrt(len(daily_ic))))
        summary["pct_events_tradeable"] = float(ic_df["pct_events_above_hurdle"].mean())
    summary.update(performance_summary(daily["pnl"], cfg.risk.capital, cfg.risk.es_level))
    return BacktestResult(trades_df, daily, ic_df, deciles, fits, summary,
                          pf.drop(columns="decile", errors="ignore") if keep_pairs else None)
