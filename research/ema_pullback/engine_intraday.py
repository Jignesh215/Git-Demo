"""Intraday (15-minute) engine for the EMA 20/50/100 pullback study.

Same conventions as engine.py, plus:
- entries only when the fill bar is in the same session and starts 09:30-14:45,
- forced square-off at the open of the 15:15 bar (or the session's last bar if it is missing),
- no overnight positions.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from numba import njit

WARMUP = 300
X1, X2, XTREND, XDRIFT = 1, 2, 3, 4


def load15(path: str) -> pd.DataFrame:
    return load_intraday(path, last_bar=1515, min_bars=20)


def load5(path: str) -> pd.DataFrame:
    return load_intraday(path, last_bar=1525, min_bars=60)


def load_intraday(path: str, last_bar: int, min_bars: int) -> pd.DataFrame:
    d = pd.read_parquet(path)
    hm = d.ts.dt.hour * 100 + d.ts.dt.minute
    d = d[hm <= last_bar].reset_index(drop=True)                 # drop post-close prints
    per = d.groupby(d.ts.dt.date).ts.transform("size")
    d = d[per >= min_bars].reset_index(drop=True)                # drop Muhurat / special sessions
    d["high"] = d[["high", "open", "close"]].max(axis=1)
    d["low"] = d[["low", "open", "close"]].min(axis=1)
    for s in (20, 50, 100):
        d[f"e{s}"] = d.close.ewm(span=s, adjust=False).mean()
    pc = d.close.shift(1)
    tr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1)
    d["atr"] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    d["date"] = d.ts.dt.tz_localize(None).dt.normalize()
    d["hhmm"] = d.ts.dt.hour * 100 + d.ts.dt.minute
    last_of_day = d.date.ne(d.date.shift(-1))
    d["eod"] = (d.hhmm == 1515) | last_of_day
    nxt_same = d.date.eq(d.date.shift(-1))
    nxt_hhmm = d.hhmm.shift(-1)
    nxt_eod = d.eod.shift(-1, fill_value=True)
    d["entry_ok"] = nxt_same & (nxt_hhmm >= 930) & (nxt_hhmm <= 1445) & ~nxt_eod
    return d


def signals15(d: pd.DataFrame, direction: int = 1) -> dict[str, np.ndarray]:
    if direction == 1:
        stack = (d.e20 > d.e50) & (d.e50 > d.e100)
        touch = {L: (d.low <= d[f"e{L}"]) & (d.close > d[f"e{L}"]) for L in (20, 50, 100)}
    else:
        stack = (d.e20 < d.e50) & (d.e50 < d.e100)
        touch = {L: (d.high >= d[f"e{L}"]) & (d.close < d[f"e{L}"]) for L in (20, 50, 100)}
    warm = np.arange(len(d)) >= WARMUP
    o = {"stack": (stack.values & warm)}
    for L in (20, 50, 100):
        o[f"T{L}"] = (touch[L] & stack).values & warm
    o["ANY"] = o["T20"] | o["T50"] | o["T100"]
    o["open_bar"] = ((d.hhmm == 915).values & warm)               # for the always-long drift baseline
    return o


@njit(cache=True)
def _run_id(o, h, l, c, e20, e50, stack, atr, sig, entry_ok, eod, rnd, p, mode, direction, k_stop, k_tgt, cost):
    n = len(c)
    trades = np.empty((n, 6))      # a, b, entry, exit, ret, exit_reason (1 stop, 2 target, 3 trend, 4 eod)
    nt = 0
    bar = np.zeros(n)
    pos = False; pending = False
    a = 0; E = 0.0; stop = 0.0; tgt = 0.0; prev = 0.0
    for i in range(n):
        if pos:
            X = -1.0; why = 0
            if eod[i]:
                X = o[i]; why = 4
            elif pending:
                X = o[i]; why = 3
            else:
                if direction == 1:
                    if i > a and o[i] <= stop:
                        X = o[i]; why = 1
                    elif l[i] <= stop:
                        X = stop; why = 1
                    elif mode == 2 and i > a and o[i] >= tgt:
                        X = o[i]; why = 2
                    elif mode == 2 and h[i] >= tgt:
                        X = tgt; why = 2
                else:
                    if i > a and o[i] >= stop:
                        X = o[i]; why = 1
                    elif h[i] >= stop:
                        X = stop; why = 1
                    elif mode == 2 and i > a and o[i] <= tgt:
                        X = o[i]; why = 2
                    elif mode == 2 and l[i] <= tgt:
                        X = tgt; why = 2
            prev = E if i == a else c[i - 1]
            if X > 0:
                bar[i] += direction * (X / prev - 1.0) - cost / 2
                trades[nt, 0] = a; trades[nt, 1] = i; trades[nt, 2] = E; trades[nt, 3] = X
                trades[nt, 4] = direction * (X / E - 1.0) - cost; trades[nt, 5] = why
                nt += 1
                pos = False; pending = False
        if pos:
            bar[i] += direction * (c[i] / prev - 1.0)
            if mode == 1:
                if (direction == 1 and e20[i] < e50[i]) or (direction == -1 and e20[i] > e50[i]):
                    pending = True
            elif mode == 3:
                if not stack[i]:
                    pending = True
            if i == n - 1:
                trades[nt, 0] = a; trades[nt, 1] = i; trades[nt, 2] = E; trades[nt, 3] = c[i]
                trades[nt, 4] = direction * (c[i] / E - 1.0) - cost; trades[nt, 5] = 4
                bar[i] -= cost / 2
                nt += 1
            continue
        if i + 1 < n and entry_ok[i]:
            go = (stack[i] and rnd[i] < p) if p >= 0 else sig[i]
            if go:
                a = i + 1; E = o[a]; pos = True; pending = False
                stop = E - direction * k_stop * atr[i]
                tgt = E + direction * k_tgt * atr[i]
                bar[a] -= cost / 2
    return trades[:nt], bar


def run15(d, sig, mode, cost, direction=1, k_stop=2.0, k_tgt=4.0, stack=None, rnd=None, p=-1.0):
    if stack is None:
        stack = sig
    if rnd is None:
        rnd = np.zeros(len(d))
    ks = 1e9 if mode in (XTREND, XDRIFT) else k_stop
    tr, bar = _run_id(d.open.values, d.high.values, d.low.values, d.close.values, d.e20.values, d.e50.values,
                      stack, d.atr.values, sig, d.entry_ok.values, d.eod.values, rnd, p, mode, direction, ks, k_tgt, cost)
    t = pd.DataFrame(tr, columns=["a", "b", "entry", "exit", "ret", "why"])
    t[["a", "b", "why"]] = t[["a", "b", "why"]].astype(int)
    t["entry_date"] = d.date.values[t.a.values] if len(t) else pd.Series(dtype="datetime64[ns]")
    t["entry_hhmm"] = d.hhmm.values[t.a.values] if len(t) else pd.Series(dtype=int)
    t["bars"] = t.b - t.a + 1
    return t, pd.Series(bar, index=d.date.values)
