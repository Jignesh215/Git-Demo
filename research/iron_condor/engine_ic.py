"""VIX-sized weekly Nifty iron condor (see PREREGISTRATION.md).

Each signal week: at 14:31 sell the call and the put about m standard deviations of the VIX-implied move from spot,
buy the call and the put 200 points beyond them, and hold to the Tuesday 15:10 exit (or expiry settlement when the
expiry comes first). Optional stop: close everything when the condor's loss reaches k times the credit, checked every
5 minutes. Reuses the checked utilities of engine_nae (LTP lookup, charges, equity, metrics, bootstrap).
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH / "nifty_alpha_edge"))
import engine_nae as E  # noqa: E402

DD = RESEARCH / "data_cache" / "ic"
UNITS = E.UNITS            # 8 units on ₹10 lakh, as in the spread studies
WING = 200.0
MULTS = (0.75, 1.0, 1.25)
LEGS = (("sc", "CE", -1), ("lc", "CE", 1), ("sp", "PE", -1), ("lp", "PE", 1))   # (name, type, +1 bought / -1 sold)
DECISION_HM = 1430
STOP_STEP = 5              # minutes between stop checks


@dataclass
class Data:
    weeks: pd.DataFrame
    opt: dict                       # (d, strike, type) -> E.Series1m
    close: pd.Series                # official daily Nifty close
    lot: dict
    excluded: pd.DataFrame | None = None


def load() -> Data:
    w = pd.read_csv(DD / "weeks_ic.csv", parse_dates=["d", "e_star", "tue", "data_end"])
    opt = pd.read_parquet(DD / "opt_1m.parquet")
    od = {k: E.Series1m.of(g) for k, g in opt.groupby(["d", "strike", "type"])}
    lots = opt.groupby("d").lot.first().to_dict()
    close = pd.read_parquet(E.DD / "spot_daily.parquet").set_index("day").close

    def complete(r: pd.Series) -> bool:
        return all((r.d, float(r[f"{leg}_{m}"]), typ) in od for m in MULTS for leg, typ, _ in LEGS)

    ok = w.apply(complete, axis=1)
    return Data(w[ok].reset_index(drop=True), od, close, lots, w[~ok].reset_index(drop=True))


def intrinsic(k: float, typ: str, s: float) -> float:
    return max(s - k, 0.0) if typ == "CE" else max(k - s, 0.0)


def trade(D: Data, w: pd.Series, mult: float, slip: float, stop: float | None = None,
          mark_days: bool = False) -> dict:
    d = w.d
    tf = E.order_instant(d, DECISION_HM)
    stt = E.stt_rates(d)
    K = {leg: float(w[f"{leg}_{mult}"]) for leg, _, _ in LEGS}
    S = {leg: D.opt[(d, K[leg], typ)] for leg, typ, _ in LEGS}
    p, age = {}, []
    for leg, _, _ in LEGS:
        p[leg], a = S[leg].ltp(tf)
        age.append(a)
    fill = {leg: (p[leg] + slip) if side == 1 else max(E.TICK, p[leg] - slip) for leg, _, side in LEGS}
    credit = fill["sc"] + fill["sp"] - fill["lc"] - fill["lp"]
    credit0 = p["sc"] + p["sp"] - p["lc"] - p["lp"]
    lot = D.lot[d]
    qty = lot * UNITS
    sched_t = np.datetime64(w.tue + E.SCHED, "ns")
    last_t = sched_t if w.sched_exit else np.datetime64(w.e_star + pd.Timedelta(hours=15, minutes=30), "ns")

    def mark(t: np.datetime64) -> float:
        return sum(-side * S[leg].ltp(t)[0] for leg, _, side in LEGS)          # value of the short condor

    exit_t, etype = None, None
    if stop is not None:
        t = tf + np.timedelta64(STOP_STEP - int(pd.Timestamp(tf).minute) % STOP_STEP or STOP_STEP, "m")
        while t < last_t:
            hm = pd.Timestamp(t).hour * 100 + pd.Timestamp(t).minute
            if 916 <= hm <= 1530:
                mk = mark(t)
                if np.isfinite(mk) and mk - credit0 >= stop * credit0:
                    exit_t, etype = t + np.timedelta64(1, "m"), "stop"
                    break
            t += np.timedelta64(STOP_STEP, "m")
    if etype is None:
        exit_t, etype = (sched_t, "scheduled") if w.sched_exit else (None, "settle")

    out = dict(d=d, mult=mult, slip=slip, stop=stop if stop is not None else np.nan, spot=w.spot, vix=w.vix, sd=w.sd,
               lot=lot, qty=qty, credit=credit, credit0=credit0, entry_t=pd.Timestamp(tf),
               age_entry=float(np.nanmax(age)), side=0, **{f"k_{leg}": K[leg] for leg in K},
               **{f"p_{leg}": p[leg] for leg in p}, **{f"fill_{leg}": fill[leg] for leg in fill})
    if etype != "settle":
        q, agex = {}, []
        for leg, _, _ in LEGS:
            q[leg], a = S[leg].ltp(exit_t)
            agex.append(a)
        close = {leg: (q[leg] + slip) if side == -1 else max(E.TICK, q[leg] - slip) for leg, _, side in LEGS}
        pts = credit - (close["sc"] + close["sp"] - close["lc"] - close["lp"])
        pts0 = credit0 - (q["sc"] + q["sp"] - q["lc"] - q["lp"])
        buys = (fill["lc"] + fill["lp"] + close["sc"] + close["sp"]) * qty
        sells = (fill["sc"] + fill["sp"] + close["lc"] + close["lp"]) * qty
        ch = E.charges(buys, sells, 8, stt=stt)
        out.update(exit_t=pd.Timestamp(exit_t), age_exit=float(np.nanmax(agex)), settle_px=np.nan,
                   **{f"q_{leg}": q[leg] for leg in q}, **{f"close_{leg}": close[leg] for leg in close})
    else:
        sx = float(D.close.loc[w.e_star])
        iv = {leg: intrinsic(K[leg], typ, sx) for leg, typ, _ in LEGS}
        pts = credit - (iv["sc"] + iv["sp"] - iv["lc"] - iv["lp"])
        pts0 = credit0 - (iv["sc"] + iv["sp"] - iv["lc"] - iv["lp"])
        buys = (fill["lc"] + fill["lp"]) * qty
        sells = (fill["sc"] + fill["sp"]) * qty
        ch = E.charges(buys, sells, 4, exercise_val=(iv["lc"] + iv["lp"]) * qty, stt=stt)
        out.update(exit_t=pd.Timestamp(w.e_star + pd.Timedelta(hours=15, minutes=30)), age_exit=0.0, settle_px=sx,
                   **{f"q_{leg}": iv[leg] for leg in iv}, **{f"close_{leg}": iv[leg] for leg in iv})
    out.update(exit=etype, pts=pts, pts_noslip=pts0, gross=pts * qty, charges=ch, net=pts * qty - ch,
               slip_cost=(pts0 - pts) * qty)
    if mark_days:
        marks = []
        entry_ch = E.charges((fill["lc"] + fill["lp"]) * qty, (fill["sc"] + fill["sp"]) * qty, 4, stt=stt)
        day = pd.Timestamp(d)
        while day < out["exit_t"].normalize():
            t_close = np.datetime64(day + pd.Timedelta(hours=15, minutes=30), "ns")
            mk = mark(t_close)
            if np.isfinite(mk) and S["sc"].ltp(t_close)[1] < 400:     # a session with trading that day
                marks.append((day, (credit - mk) * qty - entry_ch))
            day += pd.Timedelta(days=1)
        out["marks"] = marks
    return out


def all_trades(D: Data, mult: float, slip: float, stop: float | None = None, mark_days: bool = False) -> pd.DataFrame:
    t = pd.DataFrame([trade(D, w, mult, slip, stop, mark_days) for _, w in D.weeks.iterrows()])
    t["month"] = t.d.dt.strftime("%Y-%m")
    t["year"] = np.where(t.d <= pd.Timestamp("2025-12-09"), 1, 2)
    t["era"] = np.where(D.weeks.e_star.to_numpy() >= np.datetime64("2025-09-01"), "Tuesday expiry", "Thursday expiry")
    return t


def select(t: pd.DataFrame) -> pd.DataFrame:
    """One condor at a time: a week is skipped if the previous one is still open at its order time."""
    keep, open_until = [], None
    for r in t.sort_values("entry_t").itertuples(index=False):
        if open_until is not None and r.entry_t < open_until:
            continue
        keep.append(r)
        open_until = r.exit_t
    return pd.DataFrame(keep)
