"""Checks for the iron condor backtest.

    python check_ic.py data   -> coverage only (no trade simulated), results/data_check.csv
    python check_ic.py        -> K1..K5 (after the pre-registration is committed)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_ic as I  # noqa: E402

E = I.E
RES = HERE / "results"


def data_checks() -> None:
    w = pd.read_csv(I.DD / "weeks_ic.csv", parse_dates=["d", "e_star", "tue", "data_end"])
    D = I.load()
    rows = []
    for _, r in w.iterrows():
        tf = E.order_instant(r.d, I.DECISION_HM)
        need = {(float(r[f"{leg}_{m}"]), typ) for m in I.MULTS for leg, typ, _ in I.LEGS}
        ages, exit_ages = [], []
        for k, typ in need:
            s = D.opt.get((r.d, k, typ))
            ages.append(s.ltp(tf)[1] if s is not None else np.nan)
            if r.sched_exit and s is not None:
                exit_ages.append(s.ltp(np.datetime64(r.tue + E.SCHED, "ns"))[1])
        rows.append(dict(d=r.d.date(), e_star=r.e_star.date(), sched_exit=bool(r.sched_exit), spot=r.spot, vix=r.vix,
                         days=r.days, sd=r.sd, sd_pct=r.sd / r.spot, legs_needed=len(need),
                         legs_missing=int(sum((r.d, k, t) not in D.opt for k, t in need)),
                         max_entry_age=np.nanmax(ages) if np.isfinite(ages).any() else np.nan,
                         entry_over_5=int(np.sum(np.array(ages) > E.STALE_MIN)),
                         max_exit_age=np.nanmax(exit_ages) if len(exit_ages) else np.nan,
                         exit_over_5=int(np.sum(np.array(exit_ages) > E.STALE_MIN)) if len(exit_ages) else 0,
                         lot=D.lot.get(r.d, np.nan), note=r.note if isinstance(r.note, str) else ""))
    dc = pd.DataFrame(rows)
    RES.mkdir(exist_ok=True)
    dc.to_csv(RES / "data_check.csv", index=False)
    ok = dc[dc.legs_missing == 0]
    print("weeks:", len(dc), "| complete:", len(ok), "| excluded:", dc[dc.legs_missing > 0][["d", "note"]].to_string(
        index=False))
    print("entry prices older than 5 min:", int(ok.entry_over_5.sum()), "| max entry age:", ok.max_entry_age.max())
    print("scheduled exits:", int(ok.sched_exit.sum()), "| exit prices older than 5 min:", int(ok.exit_over_5.sum()),
          "| max exit age:", ok.max_exit_age.max())
    print("settlement weeks:", ok[~ok.sched_exit][["d", "e_star"]].to_string(index=False))
    print("implied 1-SD move: points min/median/max", round(ok.sd.min()), round(ok.sd.median()), round(ok.sd.max()),
          "| % of spot median", round(100 * ok.sd_pct.median(), 2))
    print("lots:", ok.groupby("lot").size().to_dict())
    print("stale legs by week (entry > 5 min):", ok[ok.entry_over_5 > 0][["d", "entry_over_5", "max_entry_age"]]
          .to_string(index=False))


# ---- K1..K5 ---------------------------------------------------------------------------------------------------------------
def k1(D: I.Data) -> int:
    spot = pd.read_parquet(E.DD / "spot_1m.parquet").sort_values("ts")
    vix = pd.read_parquet(E.DD / "vix_1m.parquet").sort_values("ts")
    rng = np.random.default_rng(11)
    bad = 0
    for _, w in D.weeks.iterrows():
        tf = pd.Timestamp(E.order_instant(w.d, I.DECISION_HM))
        s = spot[(spot.ts < tf) & (spot.ts >= tf.normalize())].close.iloc[-1]
        v = vix[(vix.ts < tf) & (vix.ts >= tf.normalize())].close.iloc[-1]
        sd = s * v / 100 * np.sqrt(w.days / 365)
        for m in I.MULTS:
            bad += int(50 * round((s + m * sd) / 50) != w[f"sc_{m}"]) + int(50 * round((s - m * sd) / 50) != w[f"sp_{m}"])
        full = I.trade(D, w, 1.0, 0.25)
        t64 = np.datetime64(tf, "ns")
        opt2 = {}
        for key, ser in D.opt.items():
            if key[0] == w.d:
                f = np.where(ser.ts < t64, 1.0, rng.uniform(0.2, 3.0, len(ser.ts)))
                opt2[key] = E.Series1m(ser.ts, ser.o * f, ser.h * f, ser.l * f, ser.c * f)
            else:
                opt2[key] = ser
        sc = I.trade(I.Data(D.weeks, opt2, D.close, D.lot), w, 1.0, 0.25)
        for f in ("credit", "credit0", "fill_sc", "fill_lc", "fill_sp", "fill_lp", "k_sc", "k_sp"):
            bad += int(not np.isclose(sc[f], full[f]))
    return bad


def k2(T: pd.DataFrame) -> dict:
    ce_in = T.p_sc - T.p_lc
    pe_in = T.p_sp - T.p_lp
    ce_out = (T.q_sc - T.q_lc)[T.exit != "settle"]
    pe_out = (T.q_sp - T.q_lp)[T.exit != "settle"]
    lo = T.credit - 2 * I.WING - 4 * T.slip
    within = (T.pts >= lo - 1e-9) & (T.pts <= T.credit + 1e-9)
    beyond_one_side = T.pts < T.credit - I.WING - 4 * T.slip - 1e-9
    return dict(n=len(T), entry_out=int(((ce_in < 0) | (ce_in > 200) | (pe_in < 0) | (pe_in > 200)).sum()),
                exit_out=int(((ce_out < -0.05) | (ce_out > 200.05) | (pe_out < -0.05) | (pe_out > 200.05)).sum()),
                pts_out=int((~within).sum()), loss_beyond_one_wing=int(beyond_one_side.sum()))


def slow_trade(raw: pd.DataFrame, w: pd.Series, mult: float, slip: float, stop: float | None, close: pd.Series) -> dict:
    """Independent re-implementation with plain pandas filters."""
    tf = w.d + pd.Timedelta(hours=14, minutes=31)
    K = dict(sc=(w[f"sc_{mult}"], "CE", -1), lc=(w[f"lc_{mult}"], "CE", 1), sp=(w[f"sp_{mult}"], "PE", -1),
             lp=(w[f"lp_{mult}"], "PE", 1))
    o = raw[raw.d == w.d]
    bars = {leg: o[(o.strike == k) & (o.type == t)].sort_values("ts") for leg, (k, t, _) in K.items()}

    def last(leg, t):
        x = bars[leg]
        x = x[(x.ts < t) & (x.ts >= t.normalize())]
        return float(x.close.iloc[-1]) if len(x) else np.nan

    p = {leg: last(leg, tf) for leg in K}
    fill = {leg: p[leg] + slip if K[leg][2] == 1 else max(0.05, p[leg] - slip) for leg in K}
    credit = fill["sc"] + fill["sp"] - fill["lc"] - fill["lp"]
    credit0 = p["sc"] + p["sp"] - p["lc"] - p["lp"]
    sched = w.tue + pd.Timedelta(hours=15, minutes=10)
    end = sched if w.sched_exit else w.e_star + pd.Timedelta(hours=15, minutes=30)
    tx, kind = None, None
    if stop is not None:
        t = tf.ceil("5min")
        if t == tf:
            t += pd.Timedelta(minutes=5)
        while t < end:
            if 916 <= t.hour * 100 + t.minute <= 1530:
                mk = last("sc", t) + last("sp", t) - last("lc", t) - last("lp", t)
                if np.isfinite(mk) and mk - credit0 >= stop * credit0:
                    tx, kind = t + pd.Timedelta(minutes=1), "stop"
                    break
            t += pd.Timedelta(minutes=5)
    if kind is None and w.sched_exit:
        tx, kind = sched, "scheduled"
    qty = int(o.lot.iloc[0]) * 8
    rate = 0.0015 if w.d >= pd.Timestamp("2026-04-01") else 0.001
    ex_rate = 0.0015 if w.d >= pd.Timestamp("2026-04-01") else 0.00125
    if kind is not None:
        q = {leg: last(leg, tx) for leg in K}
        c = {leg: q[leg] + slip if K[leg][2] == -1 else max(0.05, q[leg] - slip) for leg in K}
        pts = credit - (c["sc"] + c["sp"] - c["lc"] - c["lp"])
        buys = (fill["lc"] + fill["lp"] + c["sc"] + c["sp"]) * qty
        sells = (fill["sc"] + fill["sp"] + c["lc"] + c["lp"]) * qty
        n, exv = 8, 0.0
    else:
        kind = "settle"
        sx = float(close.loc[w.e_star])
        iv = {leg: (max(sx - k, 0.0) if t == "CE" else max(k - sx, 0.0)) for leg, (k, t, _) in K.items()}
        pts = credit - (iv["sc"] + iv["sp"] - iv["lc"] - iv["lp"])
        buys, sells, n, exv = (fill["lc"] + fill["lp"]) * qty, (fill["sc"] + fill["sp"]) * qty, 4, (iv["lc"] + iv["lp"]) * qty
    brk = 20.0 * n
    ex_ = 0.0003503 * (buys + sells)
    se = 1e-6 * (buys + sells)
    ch = brk + rate * sells + ex_rate * exv + ex_ + se + 0.00003 * buys + 0.18 * (brk + ex_ + se)
    return dict(pts=pts, net=pts * qty - ch, exit=kind)


def k3(D: I.Data, runs: dict) -> int:
    raw = pd.read_parquet(I.DD / "opt_1m.parquet")
    mism = 0
    for (mult, slip, stop), t in runs.items():
        idx = t.set_index("d")
        for _, w in D.weeks.iterrows():
            s = slow_trade(raw, w, mult, slip, stop, D.close)
            f = idx.loc[w.d]
            mism += int(not (np.isclose(s["pts"], f.pts, atol=1e-6) and np.isclose(s["net"], f.net, atol=1e-6)
                             and s["exit"] == f.exit))
    return mism


def k4(D: I.Data, runs: dict) -> None:
    for (mult, slip, stop), kind in (((1.0, 0.0, None), "scheduled"), ((1.0, 0.0, None), "settle"),
                                     ((1.0, 0.0, 2.0), "stop")):
        t = runs[(mult, slip, stop)]
        x = t[t.exit == kind]
        if not len(x):
            print(f"K4 {kind}: none")
            continue
        r = x.iloc[len(x) // 2]
        print(f"\nK4 {kind}: {r.d.date()} spot {r.spot:.2f} VIX {r.vix:.2f} SD {r.sd:.1f} -> short {r.k_sc:.0f}CE/"
              f"{r.k_sp:.0f}PE, long {r.k_lc:.0f}CE/{r.k_lp:.0f}PE, qty {r.qty}")
        print(f"  entry LTPs sc {r.p_sc:.2f} lc {r.p_lc:.2f} sp {r.p_sp:.2f} lp {r.p_lp:.2f} -> credit {r.credit:.2f}")
        print(f"  exit {r.exit} at {r.exit_t}: sc {r.q_sc:.2f} lc {r.q_lc:.2f} sp {r.q_sp:.2f} lp {r.q_lp:.2f}"
              + (f" (settle close {r.settle_px:.2f})" if kind == "settle" else ""))
        print(f"  points {r.pts:.2f} gross {r.gross:,.2f} charges {r.charges:,.2f} net {r.net:,.2f}")


def main() -> None:
    D = I.load()
    runs = {(m, s, st): I.all_trades(D, m, s, st) for m, s, st in ((1.0, 0.0, None), (1.0, 0.25, None),
                                                                     (0.75, 0.0, None), (1.25, 0.0, None),
                                                                     (1.0, 0.0, 2.0))}
    b1 = k1(D)
    print("K1 look-ahead mismatches:", b1)
    k2r = {k: k2(t) for k, t in runs.items()}
    print("K2:", k2r)
    m3 = k3(D, runs)
    print("K3 mismatches:", m3, "of", sum(len(t) for t in runs.values()))
    k4(D, runs)
    t = runs[(1.0, 0.0, None)]
    r = t[t.exit == "scheduled"].iloc[0]
    buys = (r.fill_lc + r.fill_lp + r.close_sc + r.close_sp) * r.qty
    sells = (r.fill_sc + r.fill_sp + r.close_lc + r.close_lp) * r.qty
    rate = E.stt_rates(r.d)[0]
    brk, ex_, se = 160.0, 0.0003503 * (buys + sells), 1e-6 * (buys + sells)
    hand = brk + rate * sells + ex_ + se + 0.00003 * buys + 0.18 * (brk + ex_ + se)
    nan = int(pd.concat(runs.values())[["credit", "pts", "net"]].isna().sum().sum())
    stale = int(sum(((x.age_entry > E.STALE_MIN) | (x.age_exit > E.STALE_MIN)).sum() for x in runs.values()))
    print(f"\nK5 {r.d.date()}: hand {hand:.2f} engine {r.charges:.2f}; NaN fields {nan}; stale fills {stale}")
    print("summary:", dict(K1=b1 == 0, K2=all(v["pts_out"] == 0 for v in k2r.values()), K3=m3 == 0,
                           K5=abs(hand - r.charges) < 1e-6 and nan == 0))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "data":
        data_checks()
    else:
        main()
