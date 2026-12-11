"""Checks for the Nifty Alpha Edge benchmark.

    python check_nae.py data   -> data coverage only (no trade simulated), results/data_check.csv
    python check_nae.py        -> K1..K5 (run after the pre-registration is committed)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_nae as E  # noqa: E402

RES = HERE / "results"


def data_checks() -> None:
    D = E.load()
    rows = []
    for _, w in D.weeks.iterrows():
        d = w.d
        r = dict(d=d.date(), e_star=w.e_star.date(), sched_exit=bool(w.sched_exit), lot=D.lot.get(d, np.nan))
        need = set()
        for tag, hm in E.DECISIONS.items():
            a = float(w[f"atm_{tag}"])
            for side in (-1, 1):
                need |= set(E.legs(side, a))
        r["legs_needed"] = len(need)
        r["legs_missing"] = sum((d, k, t) not in D.opt for k, t in need)
        ages = []
        for tag, hm in E.DECISIONS.items():
            tf = E.order_instant(d, hm)
            a = float(w[f"atm_{tag}"])
            for side in (-1, 1):
                for k, t in E.legs(side, a):
                    s = D.opt.get((d, k, t))
                    ages.append(s.ltp(tf)[1] if s is not None else np.nan)
            r[f"spot_age_{tag}"] = D.spot.ltp(tf)[1]
            r[f"vix_age_{tag}"] = D.vix.ltp(tf)[1]
            r[f"vix_{tag}"] = D.vix.ltp(tf)[0]
            r[f"fut_age_{tag}"] = D.fut[d].ltp(tf)[1] if d in D.fut else np.nan
        r["max_entry_age_min"] = np.nanmax(ages) if np.isfinite(ages).any() else np.nan
        r["entry_ages_over_5"] = int(np.sum(np.array(ages) > E.STALE_MIN))
        if w.sched_exit:
            tx = np.datetime64(w.tue + E.SCHED, "ns")
            ex = []
            for tag in E.DECISIONS:
                a = float(w[f"atm_{tag}"])
                for side in (-1, 1):
                    for k, t in E.legs(side, a):
                        s = D.opt.get((d, k, t))
                        ex.append(s.ltp(tx)[1] if s is not None else np.nan)
            r["max_sched_exit_age_min"] = np.nanmax(ex)
            r["sched_exit_ages_over_5"] = int(np.sum(np.array(ex) > E.STALE_MIN))
        else:
            r["settle_close_available"] = w.e_star in D.close.index
        f = D.fut.get(d)
        if f is not None:
            days = pd.DatetimeIndex(f.ts).normalize()
            cnt = pd.Series(1, index=days).groupby(level=0).size()
            r["fut_sessions"], r["fut_min_bars_per_session"] = len(cnt), int(cnt.min())
        rows.append(r)
    dc = pd.DataFrame(rows)
    RES.mkdir(exist_ok=True)
    dc.to_csv(RES / "data_check.csv", index=False)
    spot_days = pd.Series(1, index=pd.DatetimeIndex(D.spot.ts).normalize()).groupby(level=0).size()
    print("weeks with a signal day:", len(dc), "| weeks in weeks.csv incl. skipped:",
          len(pd.read_csv(E.DD / "weeks.csv")))
    print("legs missing:", int(dc.legs_missing.sum()), "| entry fills older than 5 min:", int(dc.entry_ages_over_5.sum()),
          "| max entry age (min):", float(dc.max_entry_age_min.max()))
    print("scheduled exits:", int(dc.sched_exit.sum()), "| exit LTPs older than 5 min:",
          int(dc.sched_exit_ages_over_5.sum()), "| max exit age (min):", float(dc.max_sched_exit_age_min.max()))
    st = dc[~dc.sched_exit]
    print("settlement weeks:", len(st), st[["d", "e_star"]].to_string(index=False) if len(st) else "")
    print("spot sessions:", len(spot_days), "min/median bars:", int(spot_days.min()), int(spot_days.median()))
    print("max spot/fut/vix age at order (min):", float(dc[["spot_age_1430", "spot_age_1015"]].max().max()),
          float(dc[["fut_age_1430", "fut_age_1015"]].max().max()), float(dc[["vix_age_1430", "vix_age_1015"]].max().max()))
    print("futures min bars per session:", int(dc.fut_min_bars_per_session.min()))
    print("lot sizes:", dc.groupby("lot").size().to_dict())
    print("VIX at 14:31 below 12.5:", int((dc.vix_1430 < E.VIX_CUT).sum()), "of", len(dc))


# ---- K1..K5 ---------------------------------------------------------------------------------------------------------------
def _cut(s: E.Series1m, t: np.datetime64, scramble: np.random.Generator | None = None) -> E.Series1m:
    """Bars before t kept; bars at or after t dropped (scramble=None) or replaced by noise."""
    keep = s.ts < t
    if scramble is None:
        return E.Series1m(s.ts[keep], s.o[keep], s.h[keep], s.l[keep], s.c[keep])
    f = np.where(keep, 1.0, scramble.uniform(0.2, 3.0, len(s.ts)))
    return E.Series1m(s.ts, s.o * f, s.h * f, s.l * f, s.c * f)


def _variant(D: E.Data, d: pd.Timestamp, t: np.datetime64, rng=None) -> E.Data:
    opt = {k: (_cut(v, t, rng) if k[0] == d else v) for k, v in D.opt.items()}
    fut = {k: (_cut(v, t, rng) if k == d else v) for k, v in D.fut.items()}
    return E.Data(D.weeks, opt, fut, _cut(D.spot, t, rng), _cut(D.vix, t, rng), D.close, D.lot)


ENTRY_FIELDS = ["atm", "p_long", "p_short", "fill_long", "fill_short", "credit", "f0"]


def k1(D: E.Data) -> int:
    bad = 0
    rng = np.random.default_rng(7)
    for _, w in D.weeks.iterrows():
        for tag, hm in E.DECISIONS.items():
            tf = E.order_instant(w.d, hm)
            # the ATM in weeks.csv must follow from spot bars before the order instant
            s_cut, _ = _cut(D.spot, tf).ltp(tf)
            bad += int(E.atm_of(s_cut) != float(w[f"atm_{tag}"]))
            v_full = E.vix_side(D, w.d, hm)
            for side in (-1, 1):
                full = E.trade(D, w, side, hm, 0.25)
                for V in (_variant(D, w.d, tf), _variant(D, w.d, tf, rng)):
                    v_entry = E.vix_side(V, w.d, hm)
                    bad += int(v_entry[0] != v_full[0])
                    if V.spot.ts[-1] < tf:          # truncated copy: only entry quantities can be computed
                        L_, S_ = E.legs(side, full["atm"])
                        pl = V.opt[(w.d, *L_)].ltp(tf)[0]
                        ps = V.opt[(w.d, *S_)].ltp(tf)[0]
                        f0 = V.fut[w.d].ltp(tf)[0]
                        bad += int(not (np.isclose(pl, full["p_long"]) and np.isclose(ps, full["p_short"])
                                        and np.isclose(f0, full["f0"])))
                    else:                           # scrambled future: entries identical
                        sc = E.trade(V, w, side, hm, 0.25)
                        bad += sum(int(not np.isclose(sc[f], full[f])) for f in ENTRY_FIELDS)
    return bad


def k2(T: pd.DataFrame) -> dict:
    ent = T.p_short - T.p_long
    ex = (T.q_short - T.q_long)[T.exit != "settle"]
    lo = T.credit - E.WIDTH - 2 * T.slip - 1e-9
    hi = T.credit + 1e-9
    ok_ex = (ex >= 0) & (ex <= E.WIDTH)
    pts_ok = (T.pts >= lo) & (T.pts <= hi)
    return dict(entry_mark_out=int(((ent < 0) | (ent > E.WIDTH)).sum()), exit_mark_out=int((~ok_ex).sum()),
                pts_out_of_bounds=int((~pts_ok[T.exit == "settle"]).sum() + (~pts_ok[T.exit != "settle"][ok_ex]).sum()),
                n=len(T))


def slow_trade(raw: dict, w: pd.Series, side: int, hm: int, slip: float) -> dict:
    """Independent re-implementation with plain pandas filters and a Python loop over futures bars."""
    d = w.d
    tf = d + pd.Timedelta(hours=hm // 100, minutes=hm % 100 + 1)
    a = float(w[f"atm_{hm}"])
    if side == -1:
        kl, ks, typ = a + 200, a, "CE"
    else:
        kl, ks, typ = a - 200, a, "PE"
    o = raw["opt"]
    ob = o[(o.d == d) & (o.type == typ)]

    def last(df, t):
        x = df[(df.ts < t) & (df.ts >= t.normalize())]
        return float(x.sort_values("ts").close.iloc[-1])

    lb, sb = ob[ob.strike == kl], ob[ob.strike == ks]
    pl, ps = last(lb, tf), last(sb, tf)
    fl, fs = pl + slip, max(0.05, ps - slip)
    credit = fs - fl
    fb = raw["fut"][raw["fut"].d == d].sort_values("ts")
    f0 = last(fb, tf)
    sched_t = w.tue + pd.Timedelta(hours=15, minutes=10)
    end_t = sched_t if w.sched_exit else w.data_end + pd.Timedelta(hours=15, minutes=30)
    tx, kind = None, None
    for r in fb[(fb.ts >= tf) & (fb.ts < end_t)].itertuples(index=False):
        tgt = 400.0 if r.ts.weekday() in (0, 1) else 300.0
        if (side == 1 and r.high >= f0 + tgt) or (side == -1 and r.low <= f0 - tgt):
            tx, kind = r.ts + pd.Timedelta(minutes=1), "target"
            break
    if kind is None and w.sched_exit:
        tx, kind = sched_t, "scheduled"
    qty = raw["lot"][d] * 8
    if kind is not None:
        ql, qs = last(lb, tx), last(sb, tx)
        cs, cl = qs + slip, max(0.05, ql - slip)
        pts = credit - (cs - cl)
        buys, sells, n, exv = (fl + cs) * qty, (fs + cl) * qty, 4, 0.0
    else:
        kind = "settle"
        sx = float(raw["daily"].set_index("day").close.loc[w.e_star])
        iv = (lambda k: max(sx - k, 0.0)) if typ == "CE" else (lambda k: max(k - sx, 0.0))
        pts = credit - (iv(ks) - iv(kl))
        buys, sells, n, exv = fl * qty, fs * qty, 2, iv(kl) * qty
    brk = 20.0 * n
    ex = 0.0003503 * (buys + sells)
    sb_ = 1e-6 * (buys + sells)
    ch = brk + 0.001 * sells + 0.00125 * exv + ex + sb_ + 0.00003 * buys + 0.18 * (brk + ex + sb_)
    return dict(pts=pts, net=pts * qty - ch, exit=kind)


def k3(D: E.Data, T: dict) -> int:
    raw = dict(opt=pd.read_parquet(E.DD / "opt_1m.parquet"), fut=pd.read_parquet(E.DD / "fut_1m.parquet"),
               daily=pd.read_parquet(E.DD / "spot_daily.parquet"), lot=D.lot)
    mism = 0
    for (hm, slip), t in T.items():
        idx = t.set_index(["d", "side"])
        for _, w in D.weeks.iterrows():
            for side in (-1, 1):
                s = slow_trade(raw, w, side, hm, slip)
                f = idx.loc[(w.d, side)]
                mism += int(not (np.isclose(s["pts"], f.pts, atol=1e-6) and np.isclose(s["net"], f.net, atol=1e-6)
                                 and s["exit"] == f.exit))
    return mism


def k4(D: E.Data, t: pd.DataFrame) -> None:
    for kind in ("target", "scheduled", "settle"):
        x = t[t.exit == kind]
        if not len(x):
            print(f"K4 {kind}: no such week")
            continue
        r = x.iloc[len(x) // 2]
        print(f"\nK4 {kind}: signal {r.d.date()} side {'bear' if r.side == -1 else 'bull'} ATM {r.atm:.0f}, "
              f"long {r.k_long:.0f}{r.typ}, short {r.k_short:.0f}{r.typ}, lot {r.lot}, qty {r.qty}")
        tf = np.datetime64(r.entry_t, "ns")
        L, S = D.opt[(r.d, r.k_long, r.typ)], D.opt[(r.d, r.k_short, r.typ)]
        for nm, s in (("long", L), ("short", S), ("future", D.fut[r.d])):
            i = int(np.searchsorted(s.ts, tf)) - 1
            print(f"  entry {nm}: last bar {pd.Timestamp(s.ts[i])} close {s.c[i]:.2f}")
        print(f"  fills: long {r.fill_long:.2f} short {r.fill_short:.2f} credit {r.credit:.2f}; F0 {r.f0:.2f}")
        if kind != "settle":
            tx = np.datetime64(r.exit_t, "ns")
            for nm, s in (("long", L), ("short", S)):
                i = int(np.searchsorted(s.ts, tx)) - 1
                print(f"  exit {nm}: last bar {pd.Timestamp(s.ts[i])} close {s.c[i]:.2f}")
            if kind == "target":
                F = D.fut[r.d]
                i = int(np.searchsorted(F.ts, tx)) - 1
                lvl = r.f0 + r.side * (400 if pd.Timestamp(F.ts[i]).weekday() in (0, 1) else 300)
                print(f"  target bar {pd.Timestamp(F.ts[i])} high {F.h[i]:.2f} low {F.l[i]:.2f} vs level {lvl:.2f}")
        else:
            print(f"  settlement close {r.settle_px:.2f}: short intrinsic {r.q_short:.2f}, long intrinsic {r.q_long:.2f}")
        print(f"  exit {r.exit} at {r.exit_t}: pts {r.pts:.2f}, gross {r.gross:,.2f}, charges {r.charges:,.2f}, "
              f"net {r.net:,.2f}")


def k5(t: pd.DataFrame) -> None:
    r = t[(t.exit == "scheduled")].iloc[0]
    buys = (r.fill_long + r.close_short) * r.qty
    sells = (r.fill_short + r.close_long) * r.qty
    brk, exch, sebi = 4 * 20.0, 0.0003503 * (buys + sells), 1e-6 * (buys + sells)
    stt, stamp, gst = 0.001 * sells, 0.00003 * buys, 0.18 * (brk + exch + sebi)
    hand = brk + exch + sebi + stt + stamp + gst
    print(f"\nK5 week {r.d.date()}: buys ₹{buys:,.2f}, sells ₹{sells:,.2f}; brokerage {brk:.2f} + exchange {exch:.2f} + "
          f"SEBI {sebi:.2f} + STT {stt:.2f} + stamp {stamp:.2f} + GST {gst:.2f} = {hand:.2f}; engine {r.charges:.2f}")
    nan = t[["credit", "f0", "q_long", "q_short", "pts", "net"]].isna().sum().sum()
    print(f"K5 completeness: NaN fields {int(nan)}; stale entry fills {(t.age_entry > E.STALE_MIN).sum()}; "
          f"stale exit fills {(t.age_exit > E.STALE_MIN).sum()} of {len(t)}")
    return abs(hand - r.charges) < 1e-6 and nan == 0


def main() -> None:
    D = E.load()
    T = {(hm, s): E.all_trades(D, hm, s) for hm in (1430, 1015) for s in (0.25, 1.0)}
    b1 = k1(D)
    print("K1 look-ahead mismatches:", b1)
    k2r = {k: k2(t) for k, t in T.items()}
    print("K2 bounds:", k2r)
    m3 = k3(D, T)
    print("K3 independent re-implementation mismatches:", m3, "of", sum(len(t) for t in T.values()))
    k4(D, T[(1430, 0.25)])
    ok5 = k5(T[(1430, 0.25)])
    res = dict(K1=b1 == 0, K2=all(v["pts_out_of_bounds"] == 0 for v in k2r.values()), K3=m3 == 0, K5=bool(ok5))
    print("\nsummary:", res)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "data":
        data_checks()
    else:
        main()
