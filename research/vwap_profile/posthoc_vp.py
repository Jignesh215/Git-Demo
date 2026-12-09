"""POST-HOC checks: NOT pre-registered. Written after study_vp.py's results were seen, to answer the obvious objections.

P1  15-minute bars instead of 5-minute (same rules; VWAP slope over 2 bars = the same 30 minutes).
P2  Only the first setup per stock per day (5-minute, primary rule).
P3  Why random entries in the same trend beat the setup: distance from VWAP at entry, holding time, exits.
P4  Break-even cost of every arm.
P5  Strict trend days only: >= 90 % of the session's closes so far beyond VWAP and VWAP moving the trade's way over the
    last hour (closer to the clean trend drawn in the image).
Usage: python3 posthoc_vp.py  (writes results/posthoc_output.txt via the shell redirect in the report's instructions)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import engine_vp as V
from engine import cluster_boot_ci
from study_vp import BASE, N_BOOT, RES, SIDE, SYMS, boot_diff, calibrate


def run_all(data, sigs, dr, key, ex="X1", cost=BASE, sig_fn=None):
    out = []
    for s, d in data.items():
        sg = sigs[(s, dr)]
        sig = sig_fn(d, sg) if sig_fn else sg[key]
        t = V.run_vp(d, sg, sig, ex, cost); t["sym"] = s
        t["dist"] = (sg["c"][t.a.values - 1] - sg["xline"][t.a.values - 1]) / d.atr.values[t.a.values - 1]
        t["sig_hhmm"] = d.hhmm.values[t.a.values - 1]
        out.append(t)
    return pd.concat(out, ignore_index=True)


def line(name, T):
    lo, hi = cluster_boot_ci(T, n_boot=N_BOOT)
    yr = T.groupby(pd.to_datetime(T.entry_date).dt.year).ret.mean()
    return (f"{name:28s} N={len(T):6d} win={(T.ret > 0).mean():.3f} gross={T.gross.mean():+.4%} net={T.ret.mean():+.4%} "
            f"CI=({lo:+.4%},{hi:+.4%}) yrs+={int((yr > 0).sum())}/{len(yr)} bars={T.bars.mean():.1f}")


def p1_15m():
    print("=== P1. 15-minute bars (post-hoc). Same rules; slope over 2 bars (30 min); signal at or after 10:15")
    data = {s: V.load_vp(s, None, tf="15m") for s in SYMS}
    sigs = {(s, dr): V.signals_vp(d, dr, slope_bars=2) for s, d in data.items() for dr in (1, -1)}
    rows = []
    for dr in (1, -1):
        for key in ("A0", "A1", "A2", "A2c"):
            T = run_all(data, sigs, dr, key)
            print(line(f"15m {SIDE[dr]} {key} X1", T))
            rows.append(dict(side=SIDE[dr], arm=key, N=len(T), gross=T.gross.mean(), net=T.ret.mean()))
        ev = []
        for s, d in data.items():
            e = V.events(d, sigs[(s, dr)], "A1"); e["sym"] = s; ev.append(e)
        E = pd.concat(ev, ignore_index=True)
        pt, lo, hi = boot_diff(E, "out_i")
        print(f"15m {SIDE[dr]} information test: {len(E):,} A1 events, {E.hvn.mean():.1%} at HVN; HVN - non-HVN "
              f"{pt:+.4%} CI ({lo:+.4%}, {hi:+.4%})")
    pd.DataFrame(rows).to_csv(RES / "posthoc_p1_15m.csv", index=False)


def first_of_day(d, sg):
    m = sg["A2"] & d.entry_ok.values
    idx = np.flatnonzero(m)
    s = d.sess.values[idx]
    keep = idx[np.r_[True, s[1:] != s[:-1]]] if len(idx) else idx
    out = np.zeros(len(d), dtype=bool); out[keep] = True
    return out


def p2_p3_p4(data, sigs):
    print("\n=== P2. Only the first A2 setup per stock per day (5-minute, exit X1; post-hoc)")
    for dr in (1, -1):
        T = run_all(data, sigs, dr, "A2", sig_fn=first_of_day)
        print(line(f"{SIDE[dr]} A2 first-of-day", T))
        tod = pd.cut(T.sig_hhmm, [1014, 1125, 1255, 1440], labels=["10:15-11:25", "11:30-12:55", "13:00-14:40"])
        g = T.groupby(tod, observed=False).gross.agg(["mean", "size"])
        print("   gross by signal time: " + ", ".join(f"{k} {r['mean']:+.4%} (n={int(r['size'])})" for k, r in g.iterrows()))

    print("\n=== P3. Why random entries in the same trend beat the setup (one matched random run per stock, 20 seeds)")
    rows = []
    for dr in (1, -1):
        T = run_all(data, sigs, dr, "A2")
        counts = T.groupby("sym").size()
        nt = []
        for k, (s, d) in enumerate(data.items()):
            sg = sigs[(s, dr)]
            A, X = V.arrays(d, sg, np.zeros(len(d), dtype=bool), "X1")
            p = calibrate(A, X, len(d), counts[s], BASE, 11 + k)
            for seed in range(20):
                rng = np.random.default_rng(5000 + 97 * k + seed)
                tn = V._run_r(*A, rng.random(len(d)), p, *X, BASE)
                a = tn[:, 0].astype(np.int64)
                nt.append(pd.DataFrame({"gross": tn[:, 6], "why": tn[:, 5].astype(int), "bars": tn[:, 1] - tn[:, 0] + 1,
                                        "dist": (sg["c"][a - 1] - sg["xline"][a - 1]) / d.atr.values[a - 1]}))
        N = pd.concat(nt, ignore_index=True)
        for name, X_ in ((f"{SIDE[dr]} rule (A2)", T), (f"{SIDE[dr]} random in trend", N)):
            q = (X_.why == 3).mean()
            fast = (X_.bars <= 3).mean()
            print(f"{name:24s} n={len(X_):7d} gross={X_.gross.mean():+.4%} dist from VWAP at signal="
                  f"{X_.dist.median():.2f} ATR (median) bars={X_.bars.mean():.1f} exit on VWAP close={q:.1%} "
                  f"out within 3 bars={fast:.1%}")
            rows.append(dict(set=name, n=len(X_), gross=X_.gross.mean(), dist_med=X_.dist.median(), bars=X_.bars.mean(),
                             vwap_exit=q, out_3bars=fast))
        N["dq"] = pd.qcut(N.dist, 5, labels=["closest", "2", "3", "4", "furthest"])
        g = N.groupby("dq", observed=False).agg(dist=("dist", "median"), gross=("gross", "mean"), bars=("bars", "mean"))
        print(f"   random entries by distance from VWAP at entry (quintiles):\n" +
              g.to_string(float_format=lambda x: f"{x:+.4f}"))
        g.to_csv(RES / f"posthoc_p3_distance_{SIDE[dr]}.csv")
    pd.DataFrame(rows).to_csv(RES / "posthoc_p3.csv", index=False)

    print("\n=== P4. Break-even round-trip cost = gross return per trade (pre-registered arms, exit X1)")
    lad = pd.read_csv(RES / "ladder_vp.csv")
    for _, r in lad.iterrows():
        print(f"{r.cell:16s} break-even cost {r.Gross:+.4%} per round trip (sell-side STT alone is 0.025%)")


def p5_strict(data, sigs):
    print("\n=== P5. Strict trend days only (>= 90% of closes so far beyond VWAP, VWAP moving the trade's way over 60 min)")
    rows = []
    for dr in (1, -1):
        strict = {}
        for s, d in data.items():
            sg = sigs[(s, dr)]
            sess = d.sess.values
            above = (sg["c"] > sg["xline"]).astype(float)
            cum = pd.Series(above).groupby(sess).cumsum().values - above          # closes beyond VWAP before bar t
            nb = pd.Series(np.ones(len(d))).groupby(sess).cumsum().values - 1       # bars before t in the session
            vw12, same12 = V._lag(sg["xline"], 12, sess, fill=np.nan)
            strict[s] = (nb > 0) & (cum >= 0.9 * np.maximum(nb, 1)) & same12 & (sg["xline"] > vw12)
        for key in ("A1", "A2", "A2c"):
            T = run_all(data, sigs, dr, key, sig_fn=lambda d, sg, k=key: sg[k] & strict_of(d, strict))
            print(line(f"strict {SIDE[dr]} {key} X1", T))
            rows.append(dict(side=SIDE[dr], arm=key, N=len(T), gross=T.gross.mean(), net=T.ret.mean()))
        ev = []
        for s, d in data.items():
            sg = dict(sigs[(s, dr)]); sg["A1s"] = sg["A1"] & strict[s]
            e = V.events(d, sg, "A1s"); e["sym"] = s; ev.append(e)
        E = pd.concat(ev, ignore_index=True)
        pt, lo, hi = boot_diff(E, "out_i")
        print(f"strict {SIDE[dr]} information test: {len(E):,} events, {E.hvn.mean():.1%} at HVN; HVN - non-HVN "
              f"{pt:+.4%} CI ({lo:+.4%}, {hi:+.4%})")
    pd.DataFrame(rows).to_csv(RES / "posthoc_p5_strict.csv", index=False)


def strict_of(d, strict):
    return strict[d.attrs["sym"]]


if __name__ == "__main__":
    p1_15m()
    nifty = V.load_nifty()
    data = {s: V.load_vp(s, nifty) for s in SYMS}
    sigs = {(s, dr): V.signals_vp(d, dr) for s, d in data.items() for dr in (1, -1)}
    for s, d in data.items():
        d.attrs["sym"] = s
    p2_p3_p4(data, sigs)
    p5_strict(data, sigs)
    print("\nPOSTHOC VP DONE")
