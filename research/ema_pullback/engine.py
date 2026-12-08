"""Backtest engine for the EMA 20/50/100 pullback study.

Conventions (see PREREGISTRATION.md):
- All signals use information up to and including the close of bar i.
- Entries fill at open[i+1]. Stops are intrabar and gap-aware; stop is assumed before target.
- Close-based exits (trend break, time stop) fill at the next bar's open.
- Costs: round-trip fraction of notional, charged half at entry and half at exit.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from numba import njit

WARMUP = 300
X1, X2, XTREND = 1, 2, 3


# ----------------------------------------------------------------- features
def load(path: str, tf: str, start: str | None = None, min_px: float = 0.0) -> pd.DataFrame:
    d = pd.read_parquet(path)
    if tf == "1D":
        d["ts"] = pd.to_datetime(d.ts.dt.date)
        d = d.drop_duplicates("ts", keep="last")
    else:
        per = d.groupby(d.ts.dt.date).ts.transform("size")
        d = d[per >= 4]                                   # drop Muhurat / special short sessions
    # repair rare OHLC inconsistencies
    d["high"] = d[["high", "open", "close"]].max(axis=1)
    d["low"] = d[["low", "open", "close"]].min(axis=1)
    if start:
        d = d[d.ts >= pd.Timestamp(start, tz=d.ts.dt.tz)]
    if min_px > 0:                                        # start where price stays >= min_px
        bad = np.where(d.close.values < min_px)[0]
        if len(bad):
            d = d.iloc[bad[-1] + 1:]
    d = d.reset_index(drop=True)
    for s in (20, 50, 100):
        d[f"e{s}"] = d.close.ewm(span=s, adjust=False).mean()
    pc = d.close.shift(1)
    tr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1)
    d["atr"] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    d["date"] = d.ts.dt.tz_localize(None).dt.normalize() if d.ts.dt.tz is not None else d.ts.dt.normalize()
    return d


def signals(d: pd.DataFrame, direction: int = 1) -> dict[str, np.ndarray]:
    o = {}
    if direction == 1:
        stack = (d.e20 > d.e50) & (d.e50 > d.e100)
        touch = {L: (d.low <= d[f"e{L}"]) & (d.close > d[f"e{L}"]) for L in (20, 50, 100)}
    else:
        stack = (d.e20 < d.e50) & (d.e50 < d.e100)
        touch = {L: (d.high >= d[f"e{L}"]) & (d.close < d[f"e{L}"]) for L in (20, 50, 100)}
    warm = np.arange(len(d)) >= WARMUP
    o["stack"] = (stack.values & warm)
    for L in (20, 50, 100):
        o[f"T{L}"] = (touch[L] & stack).values & warm
    o["ANY"] = o["T20"] | o["T50"] | o["T100"]
    return o


# ------------------------------------------------------------------- engine
@njit(cache=True)
def _run(o, h, l, c, e20, e50, stack, atr, sig, rnd, p, mode, direction, k_stop, k_tgt, tmax, cost):
    """If p >= 0 the entry rule is random: enter when stack[i] and rnd[i] < p (null model).
    Returns trades array [entry_i, exit_i, entry_px, exit_px, net_ret] and per-bar returns."""
    n = len(c)
    trades = np.empty((n, 5))
    nt = 0
    bar = np.zeros(n)
    pos = False
    pending = False
    a = 0; E = 0.0; stop = 0.0; tgt = 0.0; prev = 0.0
    for i in range(n):
        if pos:
            X = -1.0
            if pending:
                X = o[i]
            else:
                if direction == 1:
                    if i > a and o[i] <= stop:
                        X = o[i]
                    elif l[i] <= stop:
                        X = stop
                    elif mode == 2 and i > a and o[i] >= tgt:
                        X = o[i]
                    elif mode == 2 and h[i] >= tgt:
                        X = tgt
                else:
                    if i > a and o[i] >= stop:
                        X = o[i]
                    elif h[i] >= stop:
                        X = stop
                    elif mode == 2 and i > a and o[i] <= tgt:
                        X = o[i]
                    elif mode == 2 and l[i] <= tgt:
                        X = tgt
            prev = E if i == a else c[i - 1]
            if X > 0:
                bar[i] += direction * (X / prev - 1.0) - cost / 2
                trades[nt, 0] = a; trades[nt, 1] = i; trades[nt, 2] = E; trades[nt, 3] = X
                trades[nt, 4] = direction * (X / E - 1.0) - cost
                nt += 1
                pos = False; pending = False
        if pos:
            bar[i] += direction * (c[i] / prev - 1.0)
            # close-based exits -> fill next open
            if mode == 1:
                if (direction == 1 and e20[i] < e50[i]) or (direction == -1 and e20[i] > e50[i]):
                    pending = True
            elif mode == 2:
                if i - a + 1 >= tmax:
                    pending = True
            elif mode == 3:
                if not stack[i]:
                    pending = True
            if i == n - 1:        # mark-to-market close at end of data
                trades[nt, 0] = a; trades[nt, 1] = i; trades[nt, 2] = E; trades[nt, 3] = c[i]
                trades[nt, 4] = direction * (c[i] / E - 1.0) - cost
                bar[i] -= cost / 2
                nt += 1
            continue
        # flat: look for entry at next open
        if i + 1 < n:
            go = (stack[i] and rnd[i] < p) if p >= 0 else sig[i]
            if go:
                a = i + 1; E = o[a]; pos = True; pending = False
                stop = E - direction * k_stop * atr[i]
                tgt = E + direction * k_tgt * atr[i]
                bar[a] -= cost / 2
                # the entry bar is processed on the next loop iteration
    return trades[:nt], bar


def run(d, sig, mode, cost, direction=1, k_stop=2.0, k_tgt=4.0, tmax=35, stack=None, rnd=None, p=-1.0):
    if stack is None:
        stack = sig
    if rnd is None:
        rnd = np.zeros(len(d))
    ks = 1e9 if mode == XTREND else k_stop      # trend-only baseline has no stop
    tr, bar = _run(d.open.values, d.high.values, d.low.values, d.close.values, d.e20.values, d.e50.values,
                   stack, d.atr.values, sig, rnd, p, mode, direction, ks, k_tgt, tmax, cost)
    t = pd.DataFrame(tr, columns=["a", "b", "entry", "exit", "ret"])
    t[["a", "b"]] = t[["a", "b"]].astype(int)
    t["entry_date"] = d.date.values[t.a.values] if len(t) else pd.Series(dtype="datetime64[ns]")
    t["bars"] = t.b - t.a + 1
    return t, pd.Series(bar, index=d.date.values)


# ------------------------------------------------------------------ metrics
def daily(bar: pd.Series) -> pd.Series:
    return (1 + bar).groupby(level=0).prod() - 1


def perf(dr: pd.Series, ppy: int = 252) -> dict:
    dr = dr.dropna()
    eq = (1 + dr).cumprod()
    yrs = len(dr) / ppy
    cagr = eq.iloc[-1] ** (1 / yrs) - 1 if yrs > 0 else np.nan
    vol = dr.std() * np.sqrt(ppy)
    sharpe = dr.mean() / dr.std() * np.sqrt(ppy) if dr.std() > 0 else np.nan
    mdd = (eq / eq.cummax() - 1).min()
    return dict(CAGR=cagr, Vol=vol, Sharpe=sharpe, MaxDD=mdd, Calmar=cagr / abs(mdd) if mdd < 0 else np.nan,
                TotalRet=eq.iloc[-1] - 1)


def trade_stats(t: pd.DataFrame) -> dict:
    r = t.ret
    if len(r) == 0:
        return dict(N=0)
    w, lo = r[r > 0], r[r <= 0]
    q05 = r.quantile(0.05)
    return dict(N=len(r), WinRate=(r > 0).mean(), AvgWin=w.mean() if len(w) else 0, AvgLoss=lo.mean() if len(lo) else 0,
                Expectancy=r.mean(), Median=r.median(), PF=w.sum() / -lo.sum() if lo.sum() < 0 else np.inf,
                Worst=r.min(), CVaR5=r[r <= q05].mean(), Skew=r.skew(), AvgBars=t.bars.mean(),
                tstat=r.mean() / (r.std(ddof=1) / np.sqrt(len(r))) if len(r) > 1 else np.nan)


def cluster_boot_ci(t: pd.DataFrame, n_boot=5000, seed=7, freq="M"):
    """95% CI of mean trade return, resampling calendar months (handles cross-sectional + serial correlation)."""
    if len(t) < 5:
        return (np.nan, np.nan)
    g = pd.to_datetime(t.entry_date).dt.to_period(freq)
    sums = t.groupby(g).ret.agg(["sum", "count"])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(sums), size=(n_boot, len(sums)))
    s, c = sums["sum"].values[idx].sum(1), sums["count"].values[idx].sum(1)
    m = s / c
    return (np.percentile(m, 2.5), np.percentile(m, 97.5))
