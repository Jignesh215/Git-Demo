"""Engine for the EMA 9/21/50/200 study (PREREGISTRATION.md, sections 3-7).

Conventions
- Every condition is read at the close of bar t ("decision" for bar t+1); fills are at the open of the next bar.
- h[j] = True when the position is held during window bar j: bought at or before the open of bar j and not sold at
  that open. A 0->1 switch buys at O[j], a 1->0 switch sells at O[j], a position still held at the last bar is sold
  at its close. Half the round-trip cost is charged on each side.
- One slice per instrument, value 1 at the start, fractional units, never rebalanced.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH / "oversold40"))
import core  # noqa: E402  (read-only: universe, clean, split)

DATA = RESEARCH / "data_cache" / "ema_system"
WINDOW_START = pd.Timestamp("2024-12-10")
MIN_HISTORY = 200


# ---- data ------------------------------------------------------------------------------------------------------------
def calendar():
    n = pd.read_parquet(DATA / "NIFTY.parquet")
    return pd.DatetimeIndex(n.date)


def window(cal, end=None):
    w = cal[cal >= WINDOW_START]
    return w if end is None else w[w <= pd.Timestamp(end)]


def instrument(sym, cal, uni=None, end=None):
    """The data segment active at the window start, cut at `end` (for truncation tests), with the window bounds.
    Returns None if the instrument is not eligible (fewer than MIN_HISTORY bars before the window)."""
    d = pd.read_parquet(DATA / f"{sym}.parquet")
    if end is not None:
        d = d[d.date <= pd.Timestamp(end)]
    if uni is not None and sym in {s["sym"] for s in uni["stocks"]}:
        d = core.clean(d, cal, 250, uni["drop_before"].get(sym))
        segs = core.split(d, uni["breaks"].get(sym, []))
    else:
        d = d[~(d[["open", "high", "low", "close"]] <= 0).any(axis=1)].reset_index(drop=True)
        segs = [d]
    ws = WINDOW_START
    seg = [g for g in segs if len(g) and g.date.min() < ws and g.date.max() >= ws]
    if not seg:
        return None
    g = seg[0]
    i0 = int(np.searchsorted(g.date.values, np.datetime64(ws)))  # first window bar
    if i0 < MIN_HISTORY:
        return None
    w = window(cal)
    iend = int(np.searchsorted(g.date.values, np.datetime64(w[-1]), side="right")) - 1
    return dict(sym=sym, dates=pd.DatetimeIndex(g.date), O=g.open.to_numpy(float), H=g.high.to_numpy(float),
                L=g.low.to_numpy(float), C=g.close.to_numpy(float), i0=i0, iend=iend,
                broken=bool(g.date.max() < w[-1]))


# ---- indicators ------------------------------------------------------------------------------------------------------
def ema(x, n):
    """EMA with alpha 2/(n+1) seeded with the mean of the first n values (TradingView); NaN before bar n-1."""
    x = np.asarray(x, float)
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    tail = x[n - 1:].copy()
    tail[0] = x[:n].mean()
    out[n - 1:] = pd.Series(tail).ewm(alpha=2.0 / (n + 1), adjust=False).mean().to_numpy()
    return out


def ema_loop(x, n):
    """Independent reference implementation (check E1)."""
    x = np.asarray(x, float)
    out = [np.nan] * len(x)
    a = 2.0 / (n + 1)
    for i in range(n - 1, len(x)):
        out[i] = sum(x[:n]) / n if i == n - 1 else a * x[i] + (1 - a) * out[i - 1]
    return np.array(out)


def vol_high(C):
    """20-bar std of log returns above its 250-bar median (at least 120 values; otherwise False)."""
    lr = np.log(pd.Series(C)).diff()
    v = lr.rolling(20, min_periods=20).std()
    med = v.rolling(250, min_periods=120).median()
    return (v > med).fillna(False).to_numpy()


def conditions(ins):
    C, L = ins["C"], ins["L"]
    e9, e21, e50, e200 = (ema(C, n) for n in (9, 21, 50, 200))
    with np.errstate(invalid="ignore"):
        s1 = e9 > e21
        s2 = e21 > e50
        s3 = e50 > e200
        hv = vol_high(C)
        s5 = np.where(hv, s2, s1)
        prev_s1 = np.r_[True, s1[:-1]]  # no cross on the first bar
        cross = s1 & ~prev_s1
        pull = (e9 > e21) & (e21 > e50) & (L <= e21) & (C > e21)
        above200 = C > e200
        above50 = C > e50
        below50 = C < e50
    return dict(e9=e9, e21=e21, e50=e50, e200=e200, s1=s1, s2=s2, s3=s3, s5=s5, hv=hv,
                s4_entry=above200 & above50 & (cross | pull), s4_exit=below50,
                s4_entry_no200=above50 & (cross | pull),
                s4_entry_cross=above200 & above50 & cross,
                s4_exit921=~s1)


# ---- positions -------------------------------------------------------------------------------------------------------
def decide_state(cond, i0, iend):
    """Decision after each close t = i0-1 .. iend for a state system (T+1 values)."""
    return cond[i0 - 1:iend + 1].astype(bool)


def decide_machine(entry, exit_, i0, iend):
    """Flat at the start; enter on `entry`, leave on `exit_`, both read at the close (T+1 decisions)."""
    dec = np.zeros(iend - i0 + 2, bool)
    pos = False
    for t in range(i0 - 1, iend + 1):
        if not pos and entry[t]:
            pos = True
        elif pos and exit_[t]:
            pos = False
        dec[t - (i0 - 1)] = pos
    return dec


def held(ins, cond, system):
    """Held flags h for window bars i0..iend: the decisions at closes i0-1 .. iend-1."""
    return decisions(ins, cond, system)[:-1]


def decisions(ins, cond, system):
    """Decision after each close i0-1 .. iend; element j applies to window bar j (the last one to the next bar)."""
    i0, iend = ins["i0"], ins["iend"]
    if system in ("S1", "S2", "S3", "S5"):
        return decide_state(cond[system.lower()], i0, iend)
    if system in ("S1f", "S2f", "S3f"):
        c = cond[system[:2].lower()]
        prev = np.r_[c[0], c[:-1]]
        return decide_machine(c & ~prev, ~c, i0, iend)
    if system == "S4":
        return decide_machine(cond["s4_entry"], cond["s4_exit"], i0, iend)
    if system == "S4_no200":
        return decide_machine(cond["s4_entry_no200"], cond["s4_exit"], i0, iend)
    if system == "S4_cross_only":
        return decide_machine(cond["s4_entry_cross"], cond["s4_exit"], i0, iend)
    if system == "S4_exit921":
        return decide_machine(cond["s4_entry"], cond["s4_exit921"], i0, iend)
    if system == "BH":
        return np.ones(iend - i0 + 2, bool)
    raise ValueError(system)


# ---- accounting ------------------------------------------------------------------------------------------------------
def slice_path(h, O, C, cost, r_cash=0.0):
    """Value of a slice (start 1) at each window close; the last value includes the final exit cost."""
    half = cost / 2
    V = np.empty(len(h))
    v, prev = 1.0, False
    for j in range(len(h)):
        if h[j] and not prev:
            v *= (1 - half) * C[j] / O[j]
        elif h[j] and prev:
            v *= C[j] / C[j - 1]
        elif prev:
            v *= O[j] / C[j - 1] * (1 - half)
        else:
            v *= 1 + r_cash
        V[j] = v
        prev = bool(h[j])
    if h[-1]:
        V[-1] *= 1 - half
    return V


def log_final(H, O, C, cost):
    """Vectorised log final value for many held-flag rows H (n x T) on the same prices (null test)."""
    H = np.asarray(H, bool)
    lc = np.log1p(-cost / 2)
    Hp = np.zeros_like(H)
    Hp[:, 1:] = H[:, :-1]
    Cp = np.r_[O[0], C[:-1]]
    enter = H & ~Hp
    hold = H & Hp
    leave = ~H & Hp
    out = (enter * (lc + np.log(C / O))).sum(1) + (hold * np.log(C / Cp)).sum(1) \
        + (leave * (np.log(O / Cp) + lc)).sum(1) + H[:, -1] * lc
    return out


def trade_list(h, dates, O, C, cost):
    half = cost / 2
    out, T, j = [], len(h), 0
    while j < T:
        if h[j] and (j == 0 or not h[j - 1]):
            k = j
            while k + 1 < T and h[k + 1]:
                k += 1
            end = k + 1 >= T
            px, d = (C[k], dates[k]) if end else (O[k + 1], dates[k + 1])
            out.append(dict(entry=dates[j], exit=d, entry_px=O[j], exit_px=px, gross=px / O[j] - 1,
                            net=(1 - half) ** 2 * px / O[j] - 1, bars=k + 1 - j, open_at_end=end))
            j = k + 1
        else:
            j += 1
    return out


# ---- portfolio -------------------------------------------------------------------------------------------------------
def run(insts, system, cost, cal_w, r_cash=0.0, conds=None):
    """Equal slices across `insts`. Returns equity and exposure on the window calendar, the trade list and the
    per-instrument held flags."""
    vals, inv, trades, H = [], [], [], {}
    for ins in insts:
        cond = conds[ins["sym"]] if conds else conditions(ins)
        h = held(ins, cond, system)
        sl = slice(ins["i0"], ins["iend"] + 1)
        O, C, dates = ins["O"][sl], ins["C"][sl], ins["dates"][sl]
        V = slice_path(h, O, C, cost, r_cash)
        invested = np.where(h, V, 0.0)
        invested[-1] = 0.0 if h[-1] else invested[-1]  # sold at the last close
        s = pd.Series(V, index=dates).reindex(cal_w).ffill().fillna(1.0)
        iv = pd.Series(invested, index=dates).reindex(cal_w).ffill().fillna(0.0)
        if ins["broken"]:
            iv[cal_w > dates[-1]] = 0.0
        vals.append(s.to_numpy())
        inv.append(iv.to_numpy())
        for t in trade_list(h, dates, O, C, cost):
            t["sym"] = ins["sym"]
            trades.append(t)
        H[ins["sym"]] = h
    vals, inv = np.array(vals), np.array(inv)
    eq = pd.Series(vals.mean(0), index=cal_w)
    expo = pd.Series(inv.sum(0) / vals.sum(0), index=cal_w)
    return dict(equity=eq, exposure=expo, trades=pd.DataFrame(trades), held=H, slices=vals)


def stats(res, cal_w):
    eq = res["equity"]
    r = eq.pct_change().fillna(eq.iloc[0] - 1.0)
    years = (cal_w[-1] - cal_w[0]).days / 365.25
    dd = eq / np.maximum.accumulate(np.r_[1.0, eq.to_numpy()])[1:] - 1
    tr = res["trades"]
    out = dict(total=eq.iloc[-1] - 1, cagr=eq.iloc[-1] ** (1 / years) - 1, vol=r.std() * np.sqrt(252),
               sharpe=r.mean() / r.std() * np.sqrt(252) if r.std() > 0 else np.nan, maxdd=dd.min(),
               exposure=res["exposure"].mean())
    if len(tr):
        w, lo = tr.net[tr.net > 0], tr.net[tr.net <= 0]
        out.update(trades=len(tr), win=(tr.net > 0).mean(), mean_net=tr.net.mean(), median_net=tr.net.median(),
                   avg_win=w.mean() if len(w) else np.nan, avg_loss=lo.mean() if len(lo) else np.nan,
                   pf=w.sum() / -lo.sum() if lo.sum() < 0 else np.inf, bars=tr.bars.mean(),
                   open_at_end=int(tr.open_at_end.sum()))
    return out


def null_totals(insts, H, cost, ks):
    """Total return of the equal-slice portfolio when every instrument's held flags are shifted by the same k
    sessions (circular within its own window), for each k in ks."""
    tot = np.zeros(len(ks))
    for ins in insts:
        h = H[ins["sym"]]
        sl = slice(ins["i0"], ins["iend"] + 1)
        O, C = ins["O"][sl], ins["C"][sl]
        rows = np.array([np.roll(h, k % len(h)) for k in ks])
        tot += np.exp(log_final(rows, O, C, cost))
    return tot / len(insts) - 1


def month_boot_ci(trades, reps=10_000, seed=20261210):
    """95 % interval for the mean net trade return, resampling entry months."""
    if not len(trades):
        return np.nan, np.nan
    m = trades.entry.dt.to_period("M")
    groups = [g.to_numpy() for _, g in trades.net.groupby(m)]
    sums = np.array([g.sum() for g in groups])
    cnts = np.array([len(g) for g in groups])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(groups), size=(reps, len(groups)))
    means = sums[idx].sum(1) / cnts[idx].sum(1)
    return np.percentile(means, 2.5), np.percentile(means, 97.5)
