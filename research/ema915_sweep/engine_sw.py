"""Engine for the 9/15 EMA + liquidity-sweep setup on Nifty, traded through ATM weekly options (PREREGISTRATION.md).

Setups are found on N-minute Nifty candles built from 1-minute data; every quantity at candle k uses candles up to k
only (pivots are known two candles late). Exits are evaluated on 1-minute Nifty candles; option prices use the
last-traded-price convention (close of the latest 1-minute candle stamped before the instant).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "nifty_alpha_edge"))
import engine_nae as N  # noqa: E402  (charges, STT dates)

DD = HERE.parent / "data_cache" / "ema915"
WIN = (pd.Timestamp("2026-06-12"), pd.Timestamp("2026-12-11"))
ENTRY_FROM, ENTRY_TO, SQ_HM = 930, 1430, 1515
PRIMARY = dict(tf=5, tol=0.0004, sweep=True, retest=True, target=4.0, zero_dte=False, slip=0.25, min_risk=10.0,
               eq_gap=3, eq_look=48, arm_win=12, retest_win=12, trig_win=3)
LOTS, CAPITAL = 10, 1_000_000.0


# ---------------------------------------------------------------- data
def load_spot() -> pd.DataFrame:
    s = pd.read_parquet(DD / "spot_1m.parquet")
    s["day"] = s.ts.dt.normalize()
    n = s.groupby("day").ts.transform("size")
    return s[n >= 300].sort_values("ts").reset_index(drop=True)        # skips the special session of 8 Nov 2026


def candles(spot: pd.DataFrame, tf: int) -> pd.DataFrame:
    """N-minute candles anchored at 09:15 each session; 'start' is the candle's first minute, 'end' its close instant."""
    m = (spot.ts - spot.day - pd.Timedelta(hours=9, minutes=15)).dt.total_seconds() // 60
    k = (m // tf).astype(int)
    g = spot.groupby([spot.day, k])
    c = pd.DataFrame(dict(open=g.open.first(), high=g.high.max(), low=g.low.min(), close=g.close.last(),
                          start=g.ts.first(), last=g.ts.last())).reset_index(drop=True)
    c["day"] = c.start.dt.normalize()
    c["end"] = c["last"] + pd.Timedelta(minutes=1)
    c["e9"] = c.close.ewm(span=9, adjust=False).mean()
    c["e15"] = c.close.ewm(span=15, adjust=False).mean()
    return c


def pivots(h: np.ndarray, l: np.ndarray):
    n = len(h)
    sh = np.zeros(n, bool)
    sl = np.zeros(n, bool)
    for i in range(2, n - 2):
        if h[i] > h[i - 1] and h[i] > h[i - 2] and h[i] >= h[i + 1] and h[i] >= h[i + 2]:
            sh[i] = True
        if l[i] < l[i - 1] and l[i] < l[i - 2] and l[i] <= l[i + 1] and l[i] <= l[i + 2]:
            sl[i] = True
    return sh, sl


# ---------------------------------------------------------------- setups (bullish; bearish by mirroring prices)
def _mirror(c: pd.DataFrame) -> pd.DataFrame:
    m = c.copy()
    m["open"], m["close"] = -c.open, -c.close
    m["high"], m["low"] = -c.low, -c.high
    m["e9"], m["e15"] = -c.e9, -c.e15
    return m


def _bull_setups(c: pd.DataFrame, p: dict) -> list[dict]:
    o, h, l, cl = (c[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    e9, e15 = c.e9.to_numpy(float), c.e15.to_numpy(float)
    n = len(c)
    _, sl = pivots(h, l)
    lows = np.flatnonzero(sl)
    out = []
    if not p["sweep"]:
        cross = np.flatnonzero((e9[1:] > e15[1:]) & (e9[:-1] <= e15[:-1])) + 1
        for x in cross:
            e = _retest_and_trigger(x, o, l, cl, e9, e15, n, p, void_low=-np.inf)
            if e is not None:
                out.append(dict(kind="cross", a=-1, b=-1, s=-1, arm=int(x), **e))
        return out
    for bi, b in enumerate(lows):
        prev = [a for a in lows[:bi] if b - a >= p["eq_gap"] and abs(l[a] - l[b]) <= p["tol"] * abs(l[b])]
        if not prev:
            continue
        a = prev[-1]
        level = min(l[a], l[b])
        s = None
        for k in range(b + 1, min(n, a + p["eq_look"] + 1)):
            if l[k] < level:
                s = k
                break
        if s is None or not (cl[s] > level and e9[s] < e15[s]):
            continue
        hi_mss = h[b:s].max()
        xc = xm = None
        arm = None
        for k in range(s + 1, min(n, s + p["arm_win"] + 1)):
            if cl[k] < l[s]:
                break
            if xc is None and e9[k] > e15[k] and e9[k - 1] <= e15[k - 1]:
                xc = k
            if xm is None and cl[k] > hi_mss:
                xm = k
            if xc is not None and xm is not None:
                arm = max(xc, xm)
                break
        if arm is None:
            continue
        if p["retest"]:
            e = _retest_and_trigger(arm, o, l, cl, e9, e15, n, p, void_low=l[s])
        else:
            e = dict(r=-1, t=int(arm), stop=float(l[s])) if arm + 1 < n else None
        if e is not None:
            out.append(dict(kind="sweep", a=int(a), b=int(b), s=int(s), arm=int(arm), level=float(level), **e))
    return out


def _retest_and_trigger(arm, o, l, cl, e9, e15, n, p, void_low):
    r = None
    for k in range(arm + 1, min(n, arm + p["retest_win"] + 1)):
        if l[k] <= e9[k] and cl[k] > e15[k]:
            r = k
            break
        if cl[k] < e15[k] or cl[k] < void_low:
            return None
    if r is None:
        return None
    for t in range(r, min(n, r + p["trig_win"] + 1)):
        if cl[t] > o[t] and cl[t] > e9[t]:
            return dict(r=int(r), t=int(t), stop=float(l[r:t + 1].min()))
    return None


def setups(c: pd.DataFrame, p: dict) -> pd.DataFrame:
    rows = []
    for side, cc in ((1, c), (-1, _mirror(c))):
        for s in _bull_setups(cc, p):
            t = s["t"]
            if t + 1 >= len(c) or c.day.iat[t + 1] != c.day.iat[t]:
                continue                                                  # entry must be in the same session
            hm = c.start.iat[t + 1].hour * 100 + c.start.iat[t + 1].minute
            if not (ENTRY_FROM <= hm <= ENTRY_TO):
                continue
            s.update(side=side, entry_ts=c.start.iat[t + 1], stop=side * s["stop"], day=c.day.iat[t])
            rows.append(s)
    S = pd.DataFrame(rows)
    if len(S):
        S = S.drop_duplicates(["entry_ts", "side"]).sort_values("entry_ts").reset_index(drop=True)
        S = S[(S.day >= WIN[0]) & (S.day <= WIN[1])].reset_index(drop=True)
    return S


# ---------------------------------------------------------------- the index leg
class Spot:
    def __init__(self, spot: pd.DataFrame):
        self.ts = spot.ts.to_numpy("datetime64[ns]")
        self.o, self.h, self.l, self.c = (spot[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        self.day = spot.day.to_numpy("datetime64[ns]")

    def ltp(self, instant) -> float:
        i = int(np.searchsorted(self.ts, np.datetime64(instant, "ns"), side="left")) - 1
        if i < 0 or self.day[i] != np.datetime64(pd.Timestamp(instant).normalize(), "ns"):
            return np.nan
        return float(self.c[i])

    def walk(self, entry_ts, side: int, entry: float, stop: float, target: float):
        """1-minute walk from the entry minute: (exit index price, kind, trigger minute start, best move in points)."""
        i = int(np.searchsorted(self.ts, np.datetime64(entry_ts, "ns"), side="left"))
        day = self.day[i]
        best = 0.0
        while i < len(self.ts) and self.day[i] == day:
            hm = pd.Timestamp(self.ts[i]).hour * 100 + pd.Timestamp(self.ts[i]).minute
            hi, lo = self.h[i], self.l[i]
            if side == 1:
                if lo <= stop:
                    return min(self.o[i], stop) if self.ts[i] > np.datetime64(entry_ts, "ns") else stop, "stop", \
                        self.ts[i], best
                best = max(best, hi - entry)
                if hi >= target:
                    return max(self.o[i], target), "target", self.ts[i], best
            else:
                if hi >= stop:
                    return max(self.o[i], stop) if self.ts[i] > np.datetime64(entry_ts, "ns") else stop, "stop", \
                        self.ts[i], best
                best = max(best, entry - lo)
                if lo <= target:
                    return min(self.o[i], target), "target", self.ts[i], best
            if hm >= SQ_HM - 1:                                    # the 15:14 candle: LTP at 15:15 is its close
                return self.c[i], "eod", self.ts[i], best
            i += 1
        return self.c[i - 1], "eod", self.ts[i - 1], best


def index_trades(S: pd.DataFrame, spot: Spot, p: dict) -> pd.DataFrame:
    """Index-side trade plan with one position at a time; no option prices used."""
    rows, busy_until = [], None
    for r in S.itertuples(index=False):
        if busy_until is not None and r.entry_ts <= busy_until:
            continue
        entry = spot.ltp(r.entry_ts)
        if not np.isfinite(entry):
            continue
        side = int(r.side)
        stop = r.stop
        if side * (entry - stop) < p["min_risk"]:
            stop = entry - side * p["min_risk"]
        risk = side * (entry - stop)
        target = entry + side * p["target"] * risk
        px, kind, trig, best = spot.walk(r.entry_ts, side, entry, stop, target)
        exit_ts = pd.Timestamp(trig) + pd.Timedelta(minutes=1)
        rows.append(dict(day=r.day, side=side, entry_ts=r.entry_ts, exit_ts=exit_ts, entry=entry, stop=stop,
                         target=target, risk=risk, exit_idx=px, kind=kind, r_idx=side * (px - entry) / risk,
                         mfe_r=best / risk, setup=r.kind, level=getattr(r, "level", np.nan)))
        busy_until = exit_ts
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- the option leg
def atm(spot_px: float, step: float = 50.0) -> float:
    lo = np.floor(spot_px / step) * step
    return float(lo if spot_px - lo <= lo + step - spot_px else lo + step)


def choose_expiry(day: pd.Timestamp, expiries: list, zero_dte: bool) -> pd.Timestamp:
    ok = [e for e in expiries if (e >= day if zero_dte else e > day)]
    return min(ok)


def option_ltp(bars: pd.DataFrame, instant) -> tuple[float, float]:
    b = bars[(bars.ts < instant) & (bars.ts >= pd.Timestamp(instant).normalize())]
    if not len(b):
        return np.nan, np.nan
    return float(b.close.iloc[-1]), (pd.Timestamp(instant) - b.ts.iloc[-1]).total_seconds() / 60


def option_trades(T: pd.DataFrame, opt: dict, expiries: list, p: dict, lots: int = LOTS) -> pd.DataFrame:
    """Prices each index trade with its ATM option. opt: (day, expiry, strike, type) -> 1-minute candles."""
    rows = []
    for r in T.itertuples(index=False):
        e = choose_expiry(r.day, expiries, p["zero_dte"])
        k = atm(r.entry)
        typ = "CE" if r.side == 1 else "PE"
        bars = opt.get((r.day, e, k, typ))
        if bars is None:
            rows.append(dict(missing=True))
            continue
        lot = int(bars.lot.iloc[0])
        p0, age0 = option_ltp(bars, r.entry_ts)
        p1, age1 = option_ltp(bars, r.exit_ts)
        if not (np.isfinite(p0) and np.isfinite(p1)) or age0 > 5 or age1 > 5:
            rows.append(dict(missing=True, stale=True))
            continue
        buy = p0 + p["slip"]
        sell = max(0.05, p1 - p["slip"])
        q = lot * lots
        ch = N.charges(buy * q, sell * q, 2, stt=N.stt_rates(r.day))
        gross = (sell - buy) * q
        rows.append(dict(missing=False, expiry=e, strike=k, type=typ, lot=lot, qty=q, opt_entry=p0, opt_exit=p1,
                         buy=buy, sell=sell, age_entry=age0, age_exit=age1, gross=gross, charges=ch, net=gross - ch,
                         net_per_lot=(gross - ch) / lots, prem_move_pct=p1 / p0 - 1))
    O = pd.DataFrame(rows, index=T.index)
    return T.join(O)
