"""Triple RSI daily mean-reversion engine. Rules, markets and hygiene as in PREREGISTRATION.md.

Signal at the close of day t (all required): RSI5 < 30; RSI5 fell three days in a row; RSI5[t-3] < 60; close > SMA200.
Exit at the close of the first later day with RSI5 > 50. E1 fills at closes; E2 fills at the next day's open.
"""
from pathlib import Path
import json

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PANEL = HERE.parent / "ema_pullback" / "panel"
KEYS = HERE.parent / "ema_pullback" / "stock_keys.json"

END = pd.Timestamp("2026-12-04")
START = {"NIFTY": pd.Timestamp("1996-01-01"), "BANKNIFTY": pd.Timestamp("2001-01-01")}
STOCK_START = pd.Timestamp("2005-01-01")
E2_INDEX_START = pd.Timestamp("2011-01-01")
INDICES = ("NIFTY", "BANKNIFTY")
COST = {"index": (0.0005, 0.0015), "stock": (0.0030, 0.0040)}
SUBPERIODS = {
    "NIFTY": [(1996, 2005), (2006, 2015), (2016, 2026)],
    "BANKNIFTY": [(2001, 2008), (2009, 2017), (2018, 2026)],
    "stocks": [(2005, 2011), (2012, 2018), (2019, 2026)],
}
GAP_MIN, GAP_BLOCK = 3, 10      # a gap of >= 3 missing sessions blocks new entries for the next 10 sessions
QUANT_LIMIT = 0.05              # stock-year excluded if > 5 % unchanged closes or flat bars
EPS = 1e-9                      # tolerance for RSI comparisons (float noise on unchanged closes)

# Pre-registered exclusions inside the trading period (asserted against the rule-based computation)
EXPECTED_EXCLUDED = {
    "BAJFINANCE": set(range(2005, 2018)), "KOTAKBANK": {2005, 2006, 2010, 2011, 2012},
    "EICHERMOT": {2005, 2006, 2009}, "HDFCBANK": {2005}, "BAJAJFINSV": {2014},
}


def stock_list():
    return [k.replace("&", "_") for k in json.load(open(KEYS))]


def _raw(sym):
    d = pd.read_parquet(PANEL / f"{sym}_1D.parquet")
    d["date"] = d.ts.dt.tz_localize(None).dt.normalize()
    d = d.drop_duplicates("date", keep="last").sort_values("date")
    return d[d.date <= END].reset_index(drop=True)


_CAL = None


def calendar():
    global _CAL
    if _CAL is None:
        _CAL = pd.DatetimeIndex(_raw("NIFTY").date)
    return _CAL


def wilder_rsi(close, n=5):
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    ag = gain.ewm(alpha=1 / n, adjust=False).mean()
    al = loss.ewm(alpha=1 / n, adjust=False).mean()
    rsi = 100 - 100 / (1 + ag / al)
    return rsi.where(al > 0, 100.0).where(delta.notna().cumsum() > 0)


def excluded_years(d):
    y = d.date.dt.year
    unchanged = (d.close == d.close.shift(1)).groupby(y).mean()
    flat = (d.high == d.low).groupby(y).mean()
    return set(unchanged.index[(unchanged > QUANT_LIMIT) | (flat > QUANT_LIMIT)])


def load_daily(sym):
    d = _raw(sym)
    c = d.close
    d["rsi5"] = wilder_rsi(c, 5)
    d["sma200"] = c.rolling(200, min_periods=200).mean()
    pc = c.shift(1)
    tr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1)
    d["atr14"] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    d["year"] = d.date.dt.year
    is_index = sym in INDICES
    start = START[sym] if is_index else STOCK_START
    ok = (d.date >= start) & d.sma200.notna() & d.rsi5.notna()
    # sessions missing versus the Nifty calendar between consecutive rows
    cal = calendar()
    pos = cal.searchsorted(d.date.values)
    missing = np.diff(pos, prepend=pos[0]) - 1
    block = np.zeros(len(d), bool)
    for i in np.flatnonzero(missing >= GAP_MIN):
        block[i:i + GAP_BLOCK] = True
    ok &= ~block
    excl = set() if is_index else excluded_years(d)
    if not is_index:
        ok &= ~d.year.isin(excl)
    d["ok"] = ok.values
    d.attrs.update(sym=sym, kind="index" if is_index else "stock", excluded=excl,
                   gaps=[(str(d.date[i].date()), int(missing[i])) for i in np.flatnonzero(missing >= GAP_MIN)])
    return d


def _lag(x, k):
    out = np.full(len(x), np.nan)
    out[k:] = x[:len(x) - k] if k else x
    return out


def conditions(d, thr=30.0, falls=3, prior=60.0):
    r = d.rsi5.to_numpy(float)
    with np.errstate(invalid="ignore"):
        c1 = r < thr
        fall = np.ones(len(r), bool)
        for k in range(falls):
            fall &= _lag(r, k) < _lag(r, k + 1) - EPS   # an unchanged close leaves RSI unchanged: not a fall
        c3 = _lag(r, 3) < prior
        c4 = d.close.to_numpy(float) > d.sma200.to_numpy(float)
    return c1, fall, c3, c4


VARIANTS = ("A1_rsi", "A2_trend", "A3_falls", "A4_full", "D_no_trend", "D_no_falls")


def signal(d, variant="A4_full", thr=30.0, falls=3, prior=60.0):
    c1, fall, c3, c4 = conditions(d, thr, falls, prior)
    return {
        "A1_rsi": c1,
        "A2_trend": c1 & c4,
        "A3_falls": c1 & c4 & fall,          # = full rule without the "< 60 three days ago" condition
        "A4_full": c1 & fall & c3 & c4,
        "D_no_trend": c1 & fall & c3,
        "D_no_falls": c1 & c3 & c4,
    }[variant]


def simulate(d, sig, fill="close", exit_thr=50.0, cost=0.0, entry_from=None, time_stop=0, atr_stop=0.0):
    """One position at a time. Returns completed trades; a trade still open at the data end is dropped
    (reported through d.attrs['open_trade'])."""
    o = d.open.to_numpy(float)
    c = d.close.to_numpy(float)
    r = d.rsi5.to_numpy(float)
    atr = d.atr14.to_numpy(float)
    ok = d.ok.to_numpy(bool).copy()
    if entry_from is not None:
        ok &= (d.date >= entry_from).to_numpy()
    n = len(c)
    rows = []
    t = 0
    open_trade = None
    while t < n:
        if not (sig[t] and ok[t]):
            t += 1
            continue
        a = t if fill == "close" else t + 1
        if a >= n:
            open_trade = (str(d.date[t].date()), None)
            break
        entry = c[t] if fill == "close" else o[a]
        stop_lvl = c[t] - atr_stop * atr[t] if atr_stop > 0 else -np.inf
        u, why = None, None
        for k in range(t + 1, n):
            if r[k] > exit_thr:
                u, why = k, "rsi"
                break
            if atr_stop > 0 and c[k] < stop_lvl:
                u, why = k, "stop"
                break
            if time_stop and k - t >= time_stop:
                u, why = k, "time"
                break
        if u is None or (fill == "open" and u + 1 >= n):
            open_trade = (str(d.date[t].date()), float(entry))
            break
        b = u if fill == "close" else u + 1
        exitp = c[u] if fill == "close" else o[b]
        gross = exitp / entry - 1
        mae = min(0.0, min(c[a:b + 1].min() if fill == "close" else c[a:b].min(), exitp) / entry - 1)
        rows.append((t, a, u, b, d.date[t], d.date[b], entry, exitp, gross, gross - cost, u - t, mae, why))
        t = u + 1 if fill == "close" else b
    d.attrs["open_trade"] = open_trade
    cols = ["t", "a", "u", "b", "sig_date", "exit_date", "entry", "exit", "gross", "net", "hold", "mae", "why"]
    tr = pd.DataFrame(rows, columns=cols)
    tr["year"] = pd.to_datetime(tr.sig_date).dt.year if len(tr) else []
    return tr


def daily_returns(d, tr, fill="close", cost=0.0):
    """Daily strategy return series on the instrument's own dates (0 when flat); cost split half at entry, half at exit."""
    o = d.open.to_numpy(float)
    c = d.close.to_numpy(float)
    ret = np.zeros(len(c))
    pos = np.zeros(len(c), bool)
    for a, b in zip(tr.a.to_numpy(), tr.b.to_numpy()):
        if fill == "close":
            seg = c[a + 1:b + 1] / c[a:b] - 1
            ret[a + 1:b + 1] += seg
            pos[a + 1:b + 1] = True
        else:
            ret[a] += c[a] / o[a] - 1
            if b - 1 > a:
                ret[a + 1:b] += c[a + 1:b] / c[a:b - 1] - 1
            ret[b] += o[b] / c[b - 1] - 1
            pos[a:b + 1] = True
        ret[a] -= cost / 2
        ret[b] -= cost / 2
    return pd.Series(ret, index=d.date.values), pd.Series(pos, index=d.date.values)


def perf(daily, years=None):
    """CAGR, Sharpe (cash at 0 %), max drawdown of a daily return series."""
    eq = (1 + daily).cumprod()
    days = (daily.index[-1] - daily.index[0]).days
    cagr = eq.iloc[-1] ** (365.25 / days) - 1 if days > 0 else np.nan
    sd = daily.std()
    sharpe = daily.mean() / sd * np.sqrt(252) if sd > 0 else np.nan
    dd = (eq / eq.cummax() - 1).min()
    return dict(CAGR=cagr, Sharpe=sharpe, MaxDD=dd, Final=eq.iloc[-1])


def trade_stats(tr, col="net"):
    x = tr[col].to_numpy(float)
    if len(x) == 0:
        return dict(N=0)
    w, l = x[x > 0], x[x <= 0]
    worst5 = np.sort(tr.gross.to_numpy(float))[: max(1, int(round(0.05 * len(x))))]
    gp = tr.gross[tr.gross > 0].sum()
    return dict(
        N=len(x), WinRate=(x > 0).mean(), AvgWin=w.mean() if len(w) else np.nan,
        AvgLoss=l.mean() if len(l) else np.nan,
        Payoff=(w.mean() / -l.mean()) if len(w) and len(l) and l.mean() < 0 else np.nan,
        PF=(w.sum() / -l.sum()) if len(l) and l.sum() < 0 else np.inf,
        Mean=x.mean(), Median=np.median(x), Worst=x.min(), P5=np.percentile(x, 5), Best=x.max(),
        WorstMAE=tr.mae.min(), MedHold=tr.hold.median(), MaxHold=tr.hold.max(),
        Worst5pctShareOfGrossProfit=(-worst5.sum() / gp) if gp > 0 else np.nan,
    )
