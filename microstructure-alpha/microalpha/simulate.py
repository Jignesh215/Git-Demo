"""Synthetic TAQ generator with a KNOWN price-impact structure.

Used to validate the pipeline (does the estimator recover what was put in?)
before it touches real NSE / TAQ data. Results on this data prove that the
code works, NOT that the strategy makes money.

Structure per symbol-day (event time = trades):
  * durations: log-AR(1) (bursts of fast trading)
  * trade signs: Markov chain, P(same sign as last) = rho (order splitting)
  * efficient price: m_t = m_{t-1} + lambda_t * (x_t - E[x_t]) + public news,
    lambda_t larger when trades arrive fast (Dufour & Engle)
  * quotes: midpoint moves only part of the way to m_t each trade (permanent
    impact is not instantaneous, PAPER xxxiii) and is shaded against the
    market maker's inventory (PAPER iv-v); half-spread = order processing +
    adverse selection (PAPER i-iii); rounded to the tick.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd


@dataclass
class SymbolParams:
    start_price: float = 1500.0
    impact_bps: float = 2.0            # permanent impact of a unit trade surprise
    half_spread_bps: float = 0.5       # order-processing component
    mean_duration_s: float = 4.0
    median_size: float = 100.0


@dataclass
class SimParams:
    symbols: dict = field(default_factory=lambda: {
        "SYM_A": SymbolParams(1500.0, 1.5, 0.4, 3.0, 150.0),
        "SYM_B": SymbolParams(800.0, 3.0, 0.8, 4.0, 200.0),
        "SYM_C": SymbolParams(2400.0, 5.0, 1.5, 6.0, 40.0),
    })
    n_days: int = 20
    start_date: str = "2026-01-05"
    open_time: str = "09:15:00"
    close_time: str = "15:30:00"
    duration_ar: float = 0.6
    duration_sigma: float = 0.8
    sign_persistence: float = 0.7
    impact_duration_elasticity: float = 0.3
    public_vol_bps: float = 1.0
    adjust_speed: float = 0.4
    adverse_sel_coef: float = 0.25
    inventory_shade_bps: float = 0.3
    inventory_decay: float = 0.9
    mid_trade_prob: float = 0.05
    split_print_prob: float = 0.05
    tick_size: float | None = 0.05
    stress_days: dict = field(default_factory=dict)  # day index -> stress multiplier
    seed: int = 7


def _hms(s: str) -> float:
    h, m, sec = (float(v) for v in s.split(":"))
    return h * 3600 + m * 60 + sec


def _round_quotes(bid: float, ask: float, tick: float | None):
    if not tick:
        return bid, ask
    b = math.floor(bid / tick + 1e-9) * tick
    a = math.ceil(ask / tick - 1e-9) * tick
    if a - b < tick - 1e-12:
        a = b + tick
    return round(b, 6), round(a, 6)


def _simulate_day(sp: SymbolParams, prm: SimParams, rng: np.random.Generator, day: pd.Timestamp,
                  log_m0: float, stress: float):
    t_open, t_close = _hms(prm.open_time), _hms(prm.close_time)
    session = t_close - t_open - 1.0
    mean_dur = sp.mean_duration_s / math.sqrt(stress)   # stress = faster trading
    s2 = prm.duration_sigma**2 / (1 - prm.duration_ar**2)
    mu = math.log(mean_dur) - 0.5 * s2
    n_max = int(session / mean_dur * 3) + 200
    eps = rng.standard_normal(n_max)
    logd = np.empty(n_max)
    logd[0] = mu + math.sqrt(s2) * eps[0]
    for i in range(1, n_max):
        logd[i] = mu + prm.duration_ar * (logd[i - 1] - mu) + prm.duration_sigma * eps[i]
    dur = np.maximum(np.exp(logd), 1e-3)
    tau = np.cumsum(dur)
    n = int(np.searchsorted(tau, session))
    dur, tau, logd = dur[:n], tau[:n], np.log(dur[:n])

    u_sign = rng.random(n)
    u_mid = rng.random(n)
    u_split = rng.random(n)
    news = rng.standard_normal(n)
    sizes = np.maximum(1, np.round(sp.median_size * np.exp(0.8 * rng.standard_normal(n))))

    rho = prm.sign_persistence
    m = q = log_m0
    inv = 0.0
    hs0 = (sp.half_spread_bps + prm.adverse_sel_coef * sp.impact_bps) * stress / 1e4
    bid, ask = _round_quotes(math.exp(q - hs0), math.exp(q + hs0), prm.tick_size)
    tr_ts, tr_px, tr_sz, tr_sg = [], [], [], []
    qt_ts, qt_bid, qt_ask = [t_open], [bid], [ask]
    x_prev = 0.0
    for t in range(n):
        if t == 0:
            x = 1.0 if u_sign[t] < 0.5 else -1.0
            expected = 0.0
        else:
            x = x_prev if u_sign[t] < rho else -x_prev
            expected = (2 * rho - 1) * x_prev
        if u_mid[t] < prm.mid_trade_prob:
            price = round((bid + ask) / 2, 6)
        else:
            price = ask if x > 0 else bid
        ts = t_open + tau[t]
        if u_split[t] < prm.split_print_prob and sizes[t] > 1:
            first = max(1.0, math.floor(sizes[t] / 2))
            for part in (first, sizes[t] - first):
                tr_ts.append(ts), tr_px.append(price), tr_sz.append(part), tr_sg.append(x)
        else:
            tr_ts.append(ts), tr_px.append(price), tr_sz.append(sizes[t]), tr_sg.append(x)

        ld = logd[t] - mu
        lam = sp.impact_bps * min(4.0, max(0.25, math.exp(-prm.impact_duration_elasticity * ld))) * stress
        vol = prm.public_vol_bps * math.sqrt(dur[t] / mean_dur) * stress
        m += (lam * (x - expected) + vol * news[t]) / 1e4
        inv = prm.inventory_decay * inv - x
        q += prm.adjust_speed * (m - q)
        centre = q - prm.inventory_shade_bps * inv / 1e4
        hs = (sp.half_spread_bps + prm.adverse_sel_coef * lam) * stress / 1e4
        bid, ask = _round_quotes(math.exp(centre - hs), math.exp(centre + hs), prm.tick_size)
        delay = min(0.05, 0.5 * dur[t + 1]) if t + 1 < n else 0.05
        qt_ts.append(ts + delay), qt_bid.append(bid), qt_ask.append(ask)
        x_prev = x

    to_ts = lambda secs: day + pd.to_timedelta(np.asarray(secs), unit="s")  # noqa: E731
    trades = pd.DataFrame({"ts": to_ts(tr_ts), "price": tr_px, "size": tr_sz,
                           "true_sign": np.asarray(tr_sg, dtype=np.int8)})
    quotes = pd.DataFrame({"ts": to_ts(qt_ts), "bid": qt_bid, "ask": qt_ask})
    return trades, quotes, m


def simulate_market(prm: SimParams | None = None):
    """Return (trades, quotes) DataFrames for all symbols and days."""
    prm = prm or SimParams()
    rng = np.random.default_rng(prm.seed)
    days = pd.bdate_range(prm.start_date, periods=prm.n_days)
    all_t, all_q = [], []
    for sym, sp in prm.symbols.items():
        log_m = math.log(sp.start_price)
        for k, day in enumerate(days):
            stress = float(prm.stress_days.get(k, 1.0))
            t, q, log_m = _simulate_day(sp, prm, rng, day, log_m, stress)
            t.insert(0, "symbol", sym)
            q.insert(0, "symbol", sym)
            all_t.append(t)
            all_q.append(q)
    trades = pd.concat(all_t, ignore_index=True)
    quotes = pd.concat(all_q, ignore_index=True)
    return trades, quotes
