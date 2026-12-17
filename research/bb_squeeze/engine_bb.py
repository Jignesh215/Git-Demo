"""Bollinger squeeze breakout engine. Rules: PLAN.md (pre-registered) and RULES.md (exact definitions).

Indicators are computed on each series' own sessions: a "packed" matrix holds, in row k of column j, series j's k-th
session, so a rolling window over the rows is a window over that stock's own trading days. Signals are mapped back to
the calendar and traded by a compiled day-by-day portfolio simulator.
"""
from math import floor
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit

HERE = Path(__file__).resolve().parent
PANEL = HERE.parent / "data_cache" / "bb_squeeze" / "panel.npz"
CAPITAL, COST = 1_000_000.0, 0.0015            # Rs 10 lakh; 0.15 % per fill = 0.30 % per round trip
LIQ_WIN, LIQ_FLOOR, VOL_WIN, ATR_N = 126, 2e8, 20, 14

SPACE = {
    "side": ("long", "short", "both"),
    "n": (10, 15, 20, 25, 30, 40, 50),
    "L": (50, 100, 125, 250),
    "q": (0.02, 0.05, 0.10, 0.15, 0.20, 0.30),
    "W": (1, 3, 5, 10, 20),
    "r": (7, 9, 14, 21),
    "theta": (50, 55, 60),
    "stop": ("1%", "2%", "3%", "5%", "8%", "1ATR", "1.5ATR", "2ATR", "3ATR", "none"),
    "H": (0, 10, 20, 40),                       # 0 = no maximum holding period
    "P": (5, 10, 20),
    "vol": (0.0, 1.5),                          # 0 = no volume filter
    "mkt": (0, 1),                              # 1 = Nifty 200-day trend filter
}
KEYS = tuple(SPACE)
GRID_SIZE = int(np.prod([len(v) for v in SPACE.values()]))
BASELINE = dict(side="both", n=20, L=125, q=0.05, W=5, r=14, theta=50, stop="2%", H=0, P=10, vol=0.0, mkt=0)
REASONS = {1: "stop", 2: "middle band", 3: "series end", 4: "run end", 5: "time"}


def decode(idx):
    """Grid index -> version; the first key in SPACE is the most significant digit."""
    out = {}
    for k in reversed(KEYS):
        idx, d = divmod(int(idx), len(SPACE[k]))
        out[k] = SPACE[k][d]
    return {k: out[k] for k in KEYS}


def stop_spec(s):
    if s == "none":
        return 0, 0.0
    if s.endswith("%"):
        return 1, float(s[:-1]) / 100
    return 2, float(s[:-3])


def label(v):
    stop = "no stop" if v["stop"] == "none" else f"stop {v['stop']}"
    return (f"{v['side']} | BB{v['n']} | squeeze q{v['q']:g}/L{v['L']} within {v['W']}d | RSI{v['r']}>{v['theta']} | "
            f"{stop} | {'H' + str(v['H']) if v['H'] else 'no time exit'} | P{v['P']}"
            f"{' | vol 1.5x' if v['vol'] else ''}{' | Nifty>200d' if v['mkt'] else ''}")


def rsi_frame(df, n):
    """core.wilder_rsi, column by column."""
    delta = df.diff()
    gain, loss = delta.clip(lower=0), (-delta).clip(lower=0)
    ag = gain.ewm(alpha=1 / n, adjust=False).mean()
    al = loss.ewm(alpha=1 / n, adjust=False).mean()
    rsi = 100 - 100 / (1 + ag / al)
    return rsi.where(al > 0, 100.0).where(delta.notna().cumsum() > 0)


class Cache:
    """Panel, packed indicators and calendar matrices, computed once. `upto` truncates the panel (look-ahead check)."""

    def __init__(self, upto=None, ns=SPACE["n"], Ls=SPACE["L"], rs=SPACE["r"]):
        z = np.load(PANEL, allow_pickle=False)
        T = len(z["cal"]) if upto is None else upto + 1
        self.cal = pd.DatetimeIndex(z["cal"][:T])
        self.names = z["names"]
        self.O, self.H, self.L, self.C, V = (np.ascontiguousarray(z[k][:T], dtype=np.float64)
                                             for k in ("open", "high", "low", "close", "volume"))
        self.nifty = z["nifty"][:T]
        sma = z["nifty_sma200"][:T]
        self.stored_liquid = z["liquid"][:T]
        T, N = self.C.shape
        valid = ~np.isnan(self.C)
        cnt = valid.sum(0)
        R = np.full((int(cnt.max()), N), -1, np.int64)
        for j in range(N):
            r = np.flatnonzero(valid[:, j])
            R[:len(r), j] = r
        self.R, self.pm = R, R >= 0
        self._r = R[self.pm]
        self._c = np.broadcast_to(np.arange(N), R.shape)[self.pm]
        self.last_row = np.array([np.flatnonzero(valid[:, j])[-1] if cnt[j] else -1 for j in range(N)], np.int64)

        Cp, Hp, Lp, Vp = (self.pack(X) for X in (self.C, self.H, self.L, V))
        self.Cp, self.Vp = Cp, Vp
        dfC = pd.DataFrame(Cp)
        self.mid, self.bw, self.rank, self.midcal = {}, {}, {}, {}
        for n in ns:
            m = dfC.rolling(n, min_periods=n).mean()
            bw = 2 * dfC.rolling(n, min_periods=n).std(ddof=0) / m
            self.mid[n], self.bw[n] = self.mask(m.to_numpy()), self.mask(bw.to_numpy())
            self.midcal[n] = self.unpack(self.mid[n])
            for L in Ls:
                rk = bw.rolling(L, min_periods=L).rank(method="min").to_numpy() - 1     # count strictly smaller
                self.rank[(n, L)] = np.where(self.pm & ~np.isnan(rk), rk, -1).astype(np.int16)
        self.rsi = {r: self.mask(rsi_frame(dfC, r).to_numpy()) for r in rs}
        prev = np.vstack([np.full((1, N), np.nan), Cp[:-1]])
        tr = np.fmax(Hp - Lp, np.fmax(np.abs(Hp - prev), np.abs(Lp - prev)))
        atr = pd.DataFrame(tr).ewm(alpha=1 / ATR_N, adjust=False).mean().to_numpy()
        seen = np.cumsum(self.pm, axis=0)
        self.atr = self.mask(np.where(seen >= ATR_N, atr, np.nan))
        self.atrcal = self.unpack(self.atr)
        self.volavg = self.mask(pd.DataFrame(Vp).rolling(VOL_WIN, min_periods=VOL_WIN).mean().shift(1).to_numpy())
        med = pd.DataFrame(Cp * Vp).rolling(LIQ_WIN, min_periods=LIQ_WIN).median().to_numpy()
        self.liq = self.pm & (np.nan_to_num(med, nan=0.0) >= LIQ_FLOOR)
        rows = np.where(self.pm, R, 0)
        up, dn = np.nan_to_num(self.nifty > sma), np.nan_to_num(self.nifty < sma)
        self.mkt_up, self.mkt_dn = self.pm & up[rows], self.pm & dn[rows]

    def pack(self, X):
        out = np.full(self.R.shape, np.nan)
        out[self.pm] = X[self._r, self._c]
        return out

    def mask(self, Xp):
        return np.where(self.pm, Xp, np.nan)

    def unpack(self, Xp, fill=np.nan, dtype=np.float64):
        out = np.full((len(self.cal), self.R.shape[1]), fill, dtype)
        out[self._r, self._c] = Xp[self.pm]
        return out

    def day(self, date, after=True):
        """Calendar index of the first session on/after (or last on/before) a date."""
        d = pd.Timestamp(date)
        return int(self.cal.searchsorted(d, "left" if after else "right")) - (0 if after else 1)


def signal_matrices(cache, v):
    """Packed boolean signal matrices {+1: long, -1: short} for version v."""
    n, L = v["n"], v["L"]
    rk = cache.rank[(n, L)]
    sq = (rk >= 0) & (rk <= floor(v["q"] * (L - 1)))
    cs = np.cumsum(sq, axis=0, dtype=np.int32)
    recent = cs.copy()
    recent[v["W"]:] -= cs[:-v["W"]]
    base = (recent > 0) & cache.liq
    if v["vol"]:
        base &= cache.Vp >= v["vol"] * cache.volavg
    C, mid, rsi = cache.Cp, cache.mid[n], cache.rsi[v["r"]]
    out = {}
    sides = {"long": (1,), "short": (-1,), "both": (1, -1)}[v["side"]]
    for s in sides:
        A = ((C > mid) & (rsi > v["theta"])) if s == 1 else ((C < mid) & (rsi < 100 - v["theta"]))
        prev = np.zeros_like(A)
        prev[1:] = A[:-1]
        sig = base & A & ~prev
        if v["mkt"]:
            sig &= cache.mkt_up if s == 1 else cache.mkt_dn
        out[s] = sig
    return out


def candidates(cache, v):
    """Signals as arrays sorted by (signal day, band width, series): day, col, side, signal-day ATR, band width."""
    parts = []
    for s, sig in signal_matrices(cache, v).items():
        k, j = np.nonzero(sig)
        parts.append((cache.R[k, j], j, np.full(len(k), s, np.int64), cache.atr[k, j], cache.bw[v["n"]][k, j]))
    day, col, side, atr, key = (np.concatenate(x) for x in zip(*parts))
    o = np.lexsort((col, key, day))
    return day[o].astype(np.int64), col[o].astype(np.int64), side[o], atr[o], key[o]


@njit(cache=True)
def _sim(O, Hh, Ll, C, MID, ATRc, last_row, ptr, ccol, cside, catr, start, end, P, stop_type, stop_val, hold_max,
         cost, capital, null_mode, n_long, n_short, elig_long, elig_short, seed, max_trades):
    T, N = C.shape
    eq = np.empty(end - start + 1)
    npos = np.zeros(end - start + 1, np.int64)
    gross_out = np.zeros(end - start + 1)
    a_col = np.full(P, -1, np.int64)
    a_side = np.zeros(P, np.int64)
    a_qty = np.zeros(P)
    a_ent = np.zeros(P)
    a_stop = np.zeros(P)
    a_held = np.zeros(P, np.int64)
    a_flag = np.zeros(P, np.int64)          # 0 none, 2 middle band, 5 time: exit at the next open
    a_last = np.zeros(P)
    a_eday = np.zeros(P, np.int64)
    a_on = np.zeros(P, np.bool_)
    busy = np.zeros(N, np.bool_)
    t_eday = np.zeros(max_trades, np.int64)
    t_xday = np.zeros(max_trades, np.int64)
    t_col = np.zeros(max_trades, np.int64)
    t_side = np.zeros(max_trades, np.int64)
    t_ent = np.zeros(max_trades)
    t_exit = np.zeros(max_trades)
    t_qty = np.zeros(max_trades)
    t_pnl = np.zeros(max_trades)
    t_why = np.zeros(max_trades, np.int64)
    nt = 0
    realized = 0.0
    eq_prev = capital
    freed = np.zeros(P, np.int64)
    elig = np.zeros(N, np.int64)
    if null_mode:
        np.random.seed(seed)
    for i in range(start, end + 1):
        # 1) band / time exits at the open
        nfreed = 0
        for k in range(P):
            if a_on[k] and a_flag[k] > 0:
                j = a_col[k]
                o = O[i, j]
                if not np.isnan(o):
                    realized += a_side[k] * a_qty[k] * (o - a_ent[k]) - cost * a_qty[k] * o
                    if nt < max_trades:
                        t_eday[nt] = a_eday[k]; t_xday[nt] = i; t_col[nt] = j; t_side[nt] = a_side[k]
                        t_ent[nt] = a_ent[k]; t_exit[nt] = o; t_qty[nt] = a_qty[k]; t_why[nt] = a_flag[k]
                        t_pnl[nt] = a_side[k] * a_qty[k] * (o - a_ent[k]) - cost * a_qty[k] * (a_ent[k] + o)
                    nt += 1
                    a_on[k] = False
                    freed[nfreed] = j
                    nfreed += 1
        # 2) entries at the open, from the previous session's signals
        gross = 0.0
        nact = 0
        for k in range(P):
            if a_on[k]:
                gross += a_qty[k] * a_last[k]
                nact += 1
        avail = eq_prev - gross
        size = eq_prev / P
        d = i - 1
        if d >= 0 and eq_prev > 0:
            for s_i in range(2):
                if null_mode:
                    side = 1 if s_i == 0 else -1
                    need = n_long[i] if side == 1 else n_short[i]
                    if need == 0:
                        continue
                    m = 0
                    for j in range(N):
                        ok = elig_long[d, j] if side == 1 else elig_short[d, j]
                        if ok and not busy[j] and not np.isnan(O[i, j]):
                            elig[m] = j
                            m += 1
                    take = min(need, m)
                    for t in range(take):
                        u = t + np.random.randint(0, m - t)
                        tmp = elig[t]; elig[t] = elig[u]; elig[u] = tmp
                    lo, hi = 0, take
                else:
                    if s_i == 1:
                        break
                    lo, hi = ptr[d], ptr[d + 1]
                for c in range(lo, hi):
                    if nact >= P or avail <= 1e-9:
                        break
                    if null_mode:
                        j = elig[c]
                        side_c = 1 if s_i == 0 else -1
                        atr_c = ATRc[d, j]
                    else:
                        j = ccol[c]
                        side_c = cside[c]
                        atr_c = catr[c]
                        if busy[j]:
                            continue
                    o = O[i, j]
                    if np.isnan(o):
                        continue
                    alloc = min(size, avail)
                    k = 0
                    while a_on[k]:
                        k += 1
                    a_on[k] = True; a_col[k] = j; a_side[k] = side_c; a_qty[k] = alloc / o; a_ent[k] = o
                    a_held[k] = 0; a_flag[k] = 0; a_last[k] = o; a_eday[k] = i
                    if stop_type == 1:
                        a_stop[k] = o * (1 - side_c * stop_val)
                    elif stop_type == 2:
                        a_stop[k] = o - side_c * stop_val * atr_c
                    realized -= cost * alloc
                    avail -= alloc
                    nact += 1
                    busy[j] = True
        for f in range(nfreed):
            busy[freed[f]] = False
        # 3) stops during the session
        if stop_type != 0:
            for k in range(P):
                if not a_on[k]:
                    continue
                j = a_col[k]
                o = O[i, j]
                if np.isnan(o) or np.isnan(a_stop[k]):
                    continue
                fill = np.nan
                if a_side[k] == 1:
                    if o <= a_stop[k]:
                        fill = o
                    elif Ll[i, j] <= a_stop[k]:
                        fill = a_stop[k]
                else:
                    if o >= a_stop[k]:
                        fill = o
                    elif Hh[i, j] >= a_stop[k]:
                        fill = a_stop[k]
                if not np.isnan(fill):
                    realized += a_side[k] * a_qty[k] * (fill - a_ent[k]) - cost * a_qty[k] * fill
                    if nt < max_trades:
                        t_eday[nt] = a_eday[k]; t_xday[nt] = i; t_col[nt] = j; t_side[nt] = a_side[k]
                        t_ent[nt] = a_ent[k]; t_exit[nt] = fill; t_qty[nt] = a_qty[k]; t_why[nt] = 1
                        t_pnl[nt] = a_side[k] * a_qty[k] * (fill - a_ent[k]) - cost * a_qty[k] * (a_ent[k] + fill)
                    nt += 1
                    a_on[k] = False
                    busy[j] = False
        # 4) the close: marks, band and time exits, series end, run end
        for k in range(P):
            if not a_on[k]:
                continue
            j = a_col[k]
            c = C[i, j]
            if not np.isnan(c):
                a_last[k] = c
                a_held[k] += 1
            why = 0
            if i == end:
                why = 4
            elif i == last_row[j]:
                why = 3
            elif not np.isnan(c):
                if (a_side[k] == 1 and c < MID[i, j]) or (a_side[k] == -1 and c > MID[i, j]):
                    a_flag[k] = 2
                elif hold_max > 0 and a_held[k] >= hold_max:
                    a_flag[k] = 5
            if why > 0:
                px = a_last[k]
                realized += a_side[k] * a_qty[k] * (px - a_ent[k]) - cost * a_qty[k] * px
                if nt < max_trades:
                    t_eday[nt] = a_eday[k]; t_xday[nt] = i; t_col[nt] = j; t_side[nt] = a_side[k]
                    t_ent[nt] = a_ent[k]; t_exit[nt] = px; t_qty[nt] = a_qty[k]; t_why[nt] = why
                    t_pnl[nt] = a_side[k] * a_qty[k] * (px - a_ent[k]) - cost * a_qty[k] * (a_ent[k] + px)
                nt += 1
                a_on[k] = False
                busy[j] = False
        # 5) equity at the close
        unreal = 0.0
        g = 0.0
        cnt = 0
        for k in range(P):
            if a_on[k]:
                unreal += a_side[k] * a_qty[k] * (a_last[k] - a_ent[k])
                g += a_qty[k] * a_last[k]
                cnt += 1
        eq_prev = capital + realized + unreal
        eq[i - start] = eq_prev
        npos[i - start] = cnt
        gross_out[i - start] = g
    m = min(nt, max_trades)
    return (eq, npos, gross_out, nt, t_eday[:m], t_xday[:m], t_col[:m], t_side[:m], t_ent[:m], t_exit[:m], t_qty[:m],
            t_pnl[:m], t_why[:m])


_EMPTY_I = np.zeros(1, np.int64)
_EMPTY_B = np.zeros((1, 1), np.bool_)


def run(cache, v, start, end, cost=COST, cands=None, null=None, max_trades=200_000):
    """Simulate version v over calendar rows [start, end] from a flat Rs 10 lakh.
    null: None, or dict(n_long, n_short, elig_long, elig_short, seed) for a random-entry run.
    Returns dict(eq, npos, gross, trades DataFrame)."""
    day, col, side, atr, _ = cands if cands is not None else candidates(cache, v)
    ptr = np.searchsorted(day, np.arange(len(cache.cal) + 1)).astype(np.int64)
    st, sv = stop_spec(v["stop"])
    if null is None:
        nl = ns = _EMPTY_I
        el = es = _EMPTY_B
        mode, seed = False, 0
    else:
        nl, ns, el, es, seed = null["n_long"], null["n_short"], null["elig_long"], null["elig_short"], null["seed"]
        mode = True
    out = _sim(cache.O, cache.H, cache.L, cache.C, cache.midcal[v["n"]], cache.atrcal, cache.last_row, ptr, col, side,
               atr,
               int(start), int(end), int(v["P"]), st, sv, int(v["H"]), float(cost), CAPITAL, mode, nl, ns, el, es,
               int(seed), max_trades)
    eq, npos, gross, nt = out[:4]
    if nt > max_trades:
        raise RuntimeError("trade log overflow")
    tr = pd.DataFrame(dict(entry_row=out[4], exit_row=out[5], col=out[6], side=out[7], entry=out[8], exit=out[9],
                           qty=out[10], pnl=out[11], why=out[12]))
    return dict(eq=eq, npos=npos, gross=gross, trades=tr, start=int(start), end=int(end))


def max_drawdown(eq):
    path = np.concatenate([[CAPITAL], eq])
    peak = np.maximum.accumulate(path)
    dd = path / peak - 1
    rs = path - peak
    return dd.min(), rs.min()


def metrics(cache, res):
    eq, tr = res["eq"], res["trades"]
    s, e = res["start"], res["end"]
    d0, d1 = cache.cal[max(s - 1, 0)], cache.cal[e]
    years = (d1 - d0).days / 365.25
    path = np.concatenate([[CAPITAL], eq])
    ret = path[1:] / path[:-1] - 1
    gaps = np.diff(np.concatenate([[d0.value], cache.cal[s:e + 1].values.astype(np.int64)])) / 86400e9
    ex = ret - (1.06 ** (gaps / 365) - 1)
    dd, dd_rs = max_drawdown(eq)
    win, loss = tr.pnl[tr.pnl > 0].sum(), -tr.pnl[tr.pnl < 0].sum()
    sd = ret.std()
    return dict(
        net=eq[-1] - CAPITAL, final=eq[-1], cagr=(eq[-1] / CAPITAL) ** (1 / years) - 1 if eq[-1] > 0 else -1.0,
        maxdd=dd, maxdd_rs=dd_rs, sharpe0=ret.mean() / sd * np.sqrt(252) if sd > 0 else 0.0,
        sharpe6=ex.mean() / ex.std() * np.sqrt(252) if sd > 0 else 0.0,
        trades=len(tr), win=(tr.pnl > 0).mean() if len(tr) else np.nan,
        pf=win / loss if loss > 0 else (np.inf if win > 0 else np.nan),
        avg_trade_pct=(tr.pnl / (tr.qty * tr.entry)).mean() if len(tr) else np.nan,
        long_net=tr.pnl[tr.side == 1].sum(), short_net=tr.pnl[tr.side == -1].sum(),
        n_long=int((tr.side == 1).sum()), n_short=int((tr.side == -1).sum()),
        hold=(tr.exit_row - tr.entry_row + 1).mean() if len(tr) else np.nan,
        exposure=(res["npos"] > 0).mean(), gross=np.mean(res["gross"] / eq),
        stops=(tr.why == 1).mean() if len(tr) else np.nan, years=years)


def nifty_bh(cache, start, end):
    px = cache.nifty[max(start - 1, 0):end + 1]
    eq = CAPITAL * px[1:] / px[0]
    dd, dd_rs = max_drawdown(eq)
    years = (cache.cal[end] - cache.cal[max(start - 1, 0)]).days / 365.25
    ret = np.concatenate([[CAPITAL], eq])
    ret = ret[1:] / ret[:-1] - 1
    return dict(net=eq[-1] - CAPITAL, final=eq[-1], cagr=(eq[-1] / CAPITAL) ** (1 / years) - 1, maxdd=dd,
                maxdd_rs=dd_rs, sharpe0=ret.mean() / ret.std() * np.sqrt(252), eq=eq)


def periods(cache):
    return dict(IS=(cache.day("2005-01-01"), cache.day("2018-12-31", after=False)),
                OOS=(cache.day("2019-01-01"), len(cache.cal) - 1),
                LAST2=(cache.day("2024-12-12"), len(cache.cal) - 1))
