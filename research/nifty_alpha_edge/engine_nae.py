"""Engine for the Nifty Alpha Edge structure benchmark (see PREREGISTRATION.md).

One trade per signal week: a 200-point credit spread sold at the money (bear call or bull put), closed when the
one-lot futures monitor reaches its 300/400-point target, else at 15:10 on the following Tuesday, else (if that exit
does not run) settled at expiry. Prices are 1-minute trade candles; fills are at the last traded price plus slippage.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
DD = RESEARCH / "data_cache" / "nae"

WIDTH = 200.0
CAPITAL = 1_000_000.0
UNIT_BUDGET = 125_000.0
UNITS = int(CAPITAL // UNIT_BUDGET)            # 8, constant in unit mode
TGT_WED_FRI, TGT_MON_TUE = 300.0, 400.0
VIX_CUT = 12.5
SCHED = pd.Timedelta(hours=15, minutes=10)
TICK = 0.05
STALE_MIN = 5.0
# charges (rates in force from October 2024)
BROKERAGE, STT_SELL, EXCH, SEBI, STAMP_BUY, GST, STT_EXERCISE = 20.0, 0.001, 0.0003503, 1e-6, 0.00003, 0.18, 0.00125
DECISIONS = {"1430": 1430, "1015": 1015}
SEED = 20261211


# ---- data ---------------------------------------------------------------------------------------------------------------
@dataclass
class Series1m:
    ts: np.ndarray       # datetime64[ns], sorted
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray

    @classmethod
    def of(cls, df: pd.DataFrame) -> "Series1m":
        df = df.sort_values("ts")
        return cls(df.ts.to_numpy("datetime64[ns]"), *(df[k].to_numpy(float) for k in ("open", "high", "low", "close")))

    def ltp(self, instant: np.datetime64) -> tuple[float, float]:
        """(price, age in minutes) of the last trade before a whole-minute instant, same session; (nan, nan) if none."""
        i = int(np.searchsorted(self.ts, instant, side="left")) - 1
        day0 = instant.astype("datetime64[D]")
        if i < 0 or self.ts[i] < day0:
            return np.nan, np.nan
        age = (instant - self.ts[i]) / np.timedelta64(1, "m")
        return float(self.c[i]), float(age)


@dataclass
class Data:
    weeks: pd.DataFrame
    opt: dict            # (d, strike, type) -> Series1m
    fut: dict            # d -> Series1m
    spot: Series1m
    vix: Series1m
    close: pd.Series     # official daily close by day
    lot: dict            # d -> lot size
    excluded: pd.DataFrame | None = None   # weeks without the data to trade them


def load() -> Data:
    w = pd.read_csv(DD / "weeks.csv", parse_dates=["wed", "d", "e_star", "tue", "data_end", "fut_expiry"])
    w = w[w.d.notna()].reset_index(drop=True)
    opt = pd.read_parquet(DD / "opt_1m.parquet")
    fut = pd.read_parquet(DD / "fut_1m.parquet")
    spot = pd.read_parquet(DD / "spot_1m.parquet")
    vix = pd.read_parquet(DD / "vix_1m.parquet")
    daily = pd.read_parquet(DD / "spot_daily.parquet")
    od = {k: Series1m.of(g) for k, g in opt.groupby(["d", "strike", "type"])}
    fd = {k: Series1m.of(g) for k, g in fut.groupby("d")}
    lots = opt.groupby("d").lot.first().to_dict()

    def complete(r: pd.Series) -> bool:
        need = set()
        for hm in DECISIONS:
            for side in (-1, 1):
                need |= set(legs(side, float(r[f"atm_{hm}"])))
        return r.d in fd and all((r.d, k, t) in od for k, t in need)

    ok = w.apply(complete, axis=1)
    return Data(w[ok].reset_index(drop=True), od, fd, Series1m.of(spot), Series1m.of(vix),
                daily.set_index("day").close, lots, w[~ok].reset_index(drop=True))


# ---- one trade ----------------------------------------------------------------------------------------------------------
def atm_of(spot: float, step: float = 50.0) -> float:
    """Nearest strike on the 50-point grid; a tie goes to the lower strike (Definition 3.3)."""
    lo = np.floor(spot / step) * step
    return float(lo if spot - lo <= lo + step - spot else lo + step)


def legs(side: int, a: float) -> tuple[tuple[float, str], tuple[float, str]]:
    """(long, short) legs; side -1 = bearish (bear call spread), +1 = bullish (bull put spread)."""
    if side == -1:
        return (a + WIDTH, "CE"), (a, "CE")
    return (a - WIDTH, "PE"), (a, "PE")


def intrinsic(k: float, typ: str, s: float) -> float:
    return max(s - k, 0.0) if typ == "CE" else max(k - s, 0.0)


def charges(buy_val: float, sell_val: float, n_orders: int, exercise_val: float = 0.0,
            stt: tuple[float, float] = (STT_SELL, STT_EXERCISE)) -> float:
    brk = BROKERAGE * n_orders
    exch = EXCH * (buy_val + sell_val)
    sebi = SEBI * (buy_val + sell_val)
    return brk + stt[0] * sell_val + stt[1] * exercise_val + exch + sebi + STAMP_BUY * buy_val + \
        GST * (brk + exch + sebi)


# Budget 2026 raised STT on option sales from 0.10 % to 0.15 % of premium, and on exercised options to 0.15 % of
# intrinsic value, from 1 April 2026 (added 11 Dec 2026, after the 2-year report; used when stt_dated=True).
STT_CHANGE = pd.Timestamp("2026-04-01")


def stt_rates(day: pd.Timestamp) -> tuple[float, float]:
    return (0.0015, 0.0015) if day >= STT_CHANGE else (STT_SELL, STT_EXERCISE)


def order_instant(d: pd.Timestamp, hm: int) -> np.datetime64:
    return np.datetime64(d + pd.Timedelta(hours=hm // 100, minutes=hm % 100 + 1), "ns")


def trade(D: Data, w: pd.Series, side: int, hm: int, slip: float, mark_days: bool = False,
          stt_dated: bool = False) -> dict:
    d = w.d
    stt = stt_rates(d) if stt_dated else (STT_SELL, STT_EXERCISE)
    tf = order_instant(d, hm)
    a = float(w[f"atm_{hm}"])
    (kl, tl), (ks, ts_) = legs(side, a)
    L, S = D.opt[(d, kl, tl)], D.opt[(d, ks, ts_)]
    pl, agel = L.ltp(tf)
    ps, ages = S.ltp(tf)
    fill_l, fill_s = pl + slip, max(TICK, ps - slip)
    credit, credit0 = fill_s - fill_l, ps - pl
    F = D.fut[d]
    f0, agef = F.ltp(tf)

    # monitor target, checked on bars stamped at or after the order instant, before the scheduled exit if it runs
    sched_t = np.datetime64(w.tue + SCHED, "ns")
    last_t = sched_t if w.sched_exit else np.datetime64(w.data_end + pd.Timedelta(hours=15, minutes=30), "ns")
    j0 = int(np.searchsorted(F.ts, tf, side="left"))
    j1 = int(np.searchsorted(F.ts, last_t, side="left"))
    ts_w = F.ts[j0:j1]
    wd = pd.DatetimeIndex(ts_w).weekday.to_numpy()
    tgt = np.where(np.isin(wd, (0, 1)), TGT_MON_TUE, TGT_WED_FRI)
    hit = (F.h[j0:j1] >= f0 + tgt) if side == 1 else (F.l[j0:j1] <= f0 - tgt)
    lot = D.lot[d]
    qty = lot * UNITS
    out = dict(d=d, side=side, hm=hm, slip=slip, atm=a, k_long=kl, k_short=ks, typ=ts_, p_long=pl, p_short=ps,
               fill_long=fill_l, fill_short=fill_s, credit=credit, f0=f0, lot=lot, qty=qty,
               age_entry=max(agel, ages), age_fut=agef, entry_t=pd.Timestamp(tf))
    if hit.any():
        m = ts_w[int(np.argmax(hit))]
        tx = m + np.timedelta64(1, "m")
        etype = "target"
    elif w.sched_exit:
        tx, etype = sched_t, "scheduled"
    else:
        tx, etype = None, "settle"
    if etype != "settle":
        ql, agexl = L.ltp(tx)
        qs, agexs = S.ltp(tx)
        close_s, close_l = qs + slip, max(TICK, ql - slip)
        pts = credit - (close_s - close_l)
        pts0 = credit0 - (qs - ql)
        ch = charges(buy_val=(fill_l + close_s) * qty, sell_val=(fill_s + close_l) * qty, n_orders=4, stt=stt)
        out.update(q_long=ql, q_short=qs, close_long=close_l, close_short=close_s, age_exit=max(agexl, agexs),
                   exit_t=pd.Timestamp(tx), settle_px=np.nan)
    else:
        sx = float(D.close.loc[w.e_star])
        il, is_ = intrinsic(kl, tl, sx), intrinsic(ks, ts_, sx)
        pts = credit - (is_ - il)
        pts0 = credit0 - (is_ - il)
        ch = charges(buy_val=fill_l * qty, sell_val=fill_s * qty, n_orders=2, exercise_val=il * qty, stt=stt)
        out.update(q_long=il, q_short=is_, close_long=il, close_short=is_, age_exit=0.0,
                   exit_t=pd.Timestamp(w.e_star + pd.Timedelta(hours=15, minutes=30)), settle_px=sx)
    out.update(exit=etype, pts=pts, pts_noslip=pts0, gross=pts * qty, charges=ch, net=pts * qty - ch,
               slip_cost=(pts0 - pts) * qty)
    if mark_days:   # daily marks of the open spread at each session close before the exit day (no exit costs)
        marks = []
        days = pd.DatetimeIndex(np.unique(F.ts[j0:j1].astype("datetime64[D]")))
        for day in days:
            if day >= out["exit_t"].normalize():
                break
            t_close = np.datetime64(day + pd.Timedelta(hours=15, minutes=30), "ns")
            ml, _ = L.ltp(t_close)
            ms, _ = S.ltp(t_close)
            marks.append((day, (credit - (ms - ml)) * qty - charges(fill_l * qty, fill_s * qty, 2, stt=stt)))
        out["marks"] = marks
    return out


def vix_side(D: Data, d: pd.Timestamp, hm: int) -> tuple[int, float]:
    v, _ = D.vix.ltp(order_instant(d, hm))
    return (-1 if (np.isfinite(v) and v < VIX_CUT) else 1), v


def all_trades(D: Data, hm: int, slip: float, mark_days: bool = False, stt_dated: bool = False) -> pd.DataFrame:
    rows = []
    for _, w in D.weeks.iterrows():
        for side in (-1, 1):
            rows.append(trade(D, w, side, hm, slip, mark_days, stt_dated))
    t = pd.DataFrame(rows)
    t["month"] = t.d.dt.strftime("%Y-%m")
    t["year"] = np.where(t.d <= pd.Timestamp("2025-12-09"), 1, 2)
    t["era"] = np.where(D.weeks.set_index("d").loc[t.d, "e_star"].to_numpy() >= np.datetime64("2025-09-01"),
                        "Tuesday expiry", "Thursday expiry")
    return t


# ---- portfolio ------------------------------------------------------------------------------------------------------------
def pick(t: pd.DataFrame, sides: np.ndarray) -> pd.DataFrame:
    """Rows of t (two per week, sides -1 and +1, weeks in order) for one side per week, with Gate 5.12 applied."""
    weeks = t.d.drop_duplicates().to_numpy()
    by = {(r.d, r.side): r for r in t.itertuples(index=False)}
    keep, open_until = [], None
    for i, d in enumerate(weeks):
        r = by[(d, int(sides[i]))]
        if open_until is not None and r.entry_t < open_until:
            continue                                      # previous spread still open: week skipped
        keep.append(r)
        open_until = r.exit_t
    return pd.DataFrame(keep)


def daily_equity(sel: pd.DataFrame, days: pd.DatetimeIndex) -> pd.Series:
    """Daily equity: capital + realised net P&L (at exit day) + marked open position at each close."""
    real = pd.Series(0.0, index=days)
    openm = pd.Series(0.0, index=days)
    for r in sel.itertuples(index=False):
        xd = r.exit_t.normalize()
        real.loc[real.index >= xd] += r.net
        for day, m in getattr(r, "marks", []) or []:
            if day in openm.index:
                openm.loc[day] += m
    return CAPITAL + real + openm


def max_drawdown(eq: pd.Series) -> tuple[float, float, int]:
    peak = eq.cummax()
    dd = eq - peak
    i = int(np.argmin(dd.to_numpy()))
    dd_pct = float((dd / peak).min())
    # longest stretch below a previous peak, in sessions
    under = (dd < 0).to_numpy()
    longest = cur = 0
    for u in under:
        cur = cur + 1 if u else 0
        longest = max(longest, cur)
    return float(dd.iloc[i]), dd_pct, longest


def metrics(sel: pd.DataFrame, eq: pd.Series) -> dict:
    net = sel.net.to_numpy()
    wins, losses = net[net > 0], net[net <= 0]
    final = CAPITAL + net.sum()
    span_days = (sel.exit_t.max() - sel.entry_t.min()).days
    cagr = (final / CAPITAL) ** (365.0 / span_days) - 1 if span_days > 0 and final > 0 else np.nan
    r = net / CAPITAL
    down = r[r < 0]
    sharpe = r.mean() / r.std(ddof=1) * np.sqrt(52) if len(r) > 1 and r.std(ddof=1) > 0 else np.nan
    sortino = r.mean() / np.sqrt((down ** 2).sum() / len(r)) * np.sqrt(52) if len(down) else np.nan
    dd_rs, dd_pct, dd_len = max_drawdown(eq)
    streak = cur = 0
    for x in net:
        cur = cur + 1 if x <= 0 else 0
        streak = max(streak, cur)
    held = (sel.exit_t - sel.entry_t).dt.total_seconds() / 86400
    return dict(
        trades=len(net), final=final, net_pnl=net.sum(), total_ret=net.sum() / CAPITAL, cagr=cagr,
        max_dd_rs=dd_rs, max_dd_pct=dd_pct, longest_dd_sessions=dd_len,
        sharpe=sharpe, sortino=sortino, calmar=(cagr / abs(dd_pct)) if dd_pct < 0 and np.isfinite(cagr) else np.nan,
        win_rate=len(wins) / len(net), avg_win=wins.mean() if len(wins) else np.nan,
        avg_loss=losses.mean() if len(losses) else np.nan,
        payoff=(wins.mean() / -losses.mean()) if len(wins) and len(losses) and losses.mean() < 0 else np.nan,
        profit_factor=(wins.sum() / -losses.sum()) if losses.sum() < 0 else np.nan,
        expectancy=net.mean(), exp_pts_unit=(sel.pts - sel.charges / sel.qty).mean(),
        best=net.max(), worst=net.min(), max_losing_streak=streak,
        target_exits=(sel.exit == "target").mean(), sched_exits=(sel.exit == "scheduled").mean(),
        settle_exits=(sel.exit == "settle").mean(), avg_days_held=held.mean(),
        charges=sel.charges.sum(), slippage=sel.slip_cost.sum(), avg_credit_pts=sel.credit.mean(),
    )


# ---- statistics ---------------------------------------------------------------------------------------------------------
def month_boot(net: np.ndarray, months: np.ndarray, reps: int = 10_000, seed: int = SEED) -> tuple[float, float]:
    g = pd.Series(net).groupby(pd.Series(months))
    sums, cnts = g.sum().to_numpy(), g.size().to_numpy()
    idx = np.random.default_rng(seed).integers(0, len(sums), size=(reps, len(sums)))
    m = sums[idx].sum(1) / cnts[idx].sum(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def random_runs(t: pd.DataFrame, runs: int = 1000, p_skill: float | None = None, seed: int = SEED) -> pd.DataFrame:
    """Random or 'skilled' direction runs. p_skill=None: fair coin. Otherwise the better side with probability p."""
    rng = np.random.default_rng(seed)
    weeks = t.d.drop_duplicates().to_numpy()
    piv = t.pivot(index="d", columns="side", values="net").loc[weeks]
    better = np.where(piv[1].to_numpy() >= piv[-1].to_numpy(), 1, -1)
    out = []
    for _ in range(runs):
        u = rng.random(len(weeks))
        if p_skill is None:
            sides = np.where(u < 0.5, 1, -1)
        else:
            sides = np.where(u < p_skill, better, -better)
        sel = pick(t, sides)
        out.append(dict(mean_net=sel.net.mean(), total=sel.net.sum(), trades=len(sel)))
    return pd.DataFrame(out)
