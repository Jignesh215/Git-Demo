"""Engine checks (PREREGISTRATION.md section 11). Usage: python3 check_vp.py [SYM ...]

1. Volume conservation: each session's developing profile adds up to the session's volume.
2. Brute force: profile ratios, POC distances and HVN-only flags recomputed by an independent slow loop.
3. No look-ahead: features and signals rebuilt on truncated data match the full run before the cut.
4. Trades: intraday, entry window, 15:15 square-off, signal precedes entry, P&L from raw prices, no overlap,
   stop and VWAP exits where they should be; event outcomes agree with the simulator.
"""
import math
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

import engine_vp as V

syms = sys.argv[1:] or ["RELIANCE", "TATASTEEL", "HINDUNILVR"]
nifty = V.load_nifty()
ALL = True


def report(name, ok, extra=""):
    global ALL
    ALL &= bool(ok)
    print(f"  {name}: {'PASS' if ok else 'FAIL'} {extra}")


def slow_profile(rows, lnw):
    prof = {}
    for lo, hi, v in rows:
        if v <= 0:
            continue
        x0, x1 = math.log(lo) / lnw, math.log(hi) / lnw
        k0, k1 = math.floor(x0), math.floor(x1)
        if x1 - x0 <= 1e-12 or k0 == k1:
            prof[k0] = prof.get(k0, 0.0) + v
            continue
        for k in range(k0, k1 + 1):
            a, b = max(x0, k), min(x1, k + 1)
            if b > a:
                prof[k] = prof.get(k, 0.0) + v * (b - a) / (x1 - x0)
    return prof


def ratio_and_dist(prof, kv):
    if not prof:
        return np.nan, None
    m = max(prof.values())
    if m <= 0:
        return np.nan, None
    tops = [k for k, x in prof.items() if x == m]
    return prof.get(kv, 0.0) / m, (kv - tops[0] if len(tops) == 1 else None)


for sym in syms:
    print(f"== {sym}")
    d = V.load_vp(sym, nifty)
    lnw = math.log1p(V.W_BIN)
    # 1. volume conservation
    vs = d.groupby("sess").volume.sum().values
    tot = d.attrs["tot"]
    rel = np.abs(tot - vs) / np.maximum(vs, 1)
    report("volume conservation", rel.max() < 1e-9, f"max rel err {rel.max():.2e} over {len(vs)} sessions")
    # 2. brute force on sampled bars
    rng = np.random.default_rng(5)
    cand = np.flatnonzero((d.hhmm.values >= V.T_START) & d.warm.values)
    sample = rng.choice(cand, 300, replace=False)
    lo, hi, cl, vol, vw, atr = (d[c].values for c in ["low", "high", "close", "volume", "vwap", "atr"])
    sess = d.sess.values
    starts = np.r_[0, np.flatnonzero(np.diff(sess)) + 1]
    ends = np.r_[starts[1:], len(d)]
    bad = {"S": 0, "P": 0, "C": 0, "hvn": 0}
    nd = {"S": 0, "P": 0, "C": 0}
    for t in sample:
        s = sess[t]
        kv = math.floor(math.log(vw[t]) / lnw)
        rows_S = list(zip(lo[starts[s]:t], hi[starts[s]:t], vol[starts[s]:t]))
        profs = {"S": slow_profile(rows_S, lnw),
                 "P": slow_profile(list(zip(lo[starts[s - 1]:ends[s - 1]], hi[starts[s - 1]:ends[s - 1]],
                                            vol[starts[s - 1]:ends[s - 1]])), lnw),
                 "C": slow_profile(list(zip(lo[starts[s - 5]:ends[s - 1]], hi[starts[s - 5]:ends[s - 1]],
                                            vol[starts[s - 5]:ends[s - 1]])), lnw)}
        for p, prof in profs.items():
            r, dist = ratio_and_dist(prof, kv)
            if not np.isclose(r, d[f"r{p}"].values[t], rtol=1e-9, atol=1e-12, equal_nan=True):
                bad[p] += 1
            if dist is not None:
                nd[p] += 1
                if dist != d[f"d{p}"].values[t]:
                    bad[p] += 1
        # HVN-only flags from the slow S profile
        prof = profs["S"]
        m = max(prof.values()) if prof else 0
        lim = V.TOUCH_ATR * atr[t]
        kl, kh, kc = (math.floor(math.log(x) / lnw) for x in (lo[t], hi[t], cl[t]))
        fl = m > 0 and lo[t] > vw[t] + lim and any(prof.get(k, 0) >= V.THR * m and math.exp(k * lnw) > vw[t] + lim
                                                    for k in range(kl, kc))
        fs = m > 0 and hi[t] < vw[t] - lim and any(prof.get(k, 0) >= V.THR * m and math.exp((k + 1) * lnw) < vw[t] - lim
                                                    for k in range(kc + 1, kh + 1))
        bad["hvn"] += (fl != bool(d.hvnL.values[t])) + (fs != bool(d.hvnS.values[t]))
    report("brute-force profiles", sum(bad.values()) == 0, f"mismatches {bad}, POC distances compared {nd}")
    # HVN-only flags are rare at random bars, so also brute-force every flagged bar
    flagged = np.flatnonzero(d.hvnL.values | d.hvnS.values)
    fb = 0
    for t in flagged[:200]:
        s = sess[t]
        prof = slow_profile(list(zip(lo[starts[s]:t], hi[starts[s]:t], vol[starts[s]:t])), lnw)
        m = max(prof.values())
        lim = V.TOUCH_ATR * atr[t]
        kl, kh, kc = (math.floor(math.log(x) / lnw) for x in (lo[t], hi[t], cl[t]))
        fl = lo[t] > vw[t] + lim and any(prof.get(k, 0) >= V.THR * m and math.exp(k * lnw) > vw[t] + lim
                                         for k in range(kl, kc))
        fs = hi[t] < vw[t] - lim and any(prof.get(k, 0) >= V.THR * m and math.exp((k + 1) * lnw) < vw[t] - lim
                                         for k in range(kc + 1, kh + 1))
        fb += (fl != bool(d.hvnL.values[t])) + (fs != bool(d.hvnS.values[t]))
    report("brute-force HVN-only flags", fb == 0, f"{min(len(flagged), 200)} flagged bars checked, {fb} mismatches")
    # 3. truncation
    raw = pd.read_parquet(V.DATA / "panel" / f"{sym}_5m.parquet")
    cols = ["vwap", "atr", "rS", "dS", "rP", "dP", "rC", "dC", "hvnL", "hvnS"]
    keys = ["state", "hvn", "A0", "A1", "A2", "A2c", "B1"]
    tr_ok = True
    for cut in [30000, 55555, 80001]:
        tmp = Path(tempfile.mkdtemp()); (tmp / "panel").mkdir()
        raw[raw.ts <= d.ts.iloc[cut]].to_parquet(tmp / "panel" / f"{sym}_5m.parquet")
        dt = V.load_vp(sym, nifty, data_dir=tmp)
        k = int((d.date < d.date.iloc[cut]).sum())
        for c in cols:
            same = np.allclose(d[c].values[:k].astype(float), dt[c].values[:k].astype(float), equal_nan=True,
                               rtol=1e-12, atol=1e-12)
            if not same:
                print("    LOOKAHEAD", c, cut); tr_ok = False
        for dr in (1, -1):
            for prof, rule in [("S", "H70"), ("P", "POC1"), ("C", "H70")]:
                s1, s2 = V.signals_vp(d, dr, prof, rule), V.signals_vp(dt, dr, prof, rule)
                for key in keys:
                    if not (s1[key][:k] == s2[key][:k]).all():
                        print("    LOOKAHEAD signal", key, dr, prof, rule, cut); tr_ok = False
    report("truncation (3 cuts)", tr_ok)
    # 4. trades
    for dr in (1, -1):
        sg = V.signals_vp(d, dr)
        for ex in ["X1", "X2"]:
            t = V.run_vp(d, sg, sg["A2"], ex, 0.001)
            same_day = (d.date.values[t.a] == d.date.values[t.b]).all()
            win = ((t.entry_hhmm >= 930) & (t.entry_hhmm <= 1445)).all() and (d.hhmm.values[t.a - 1] >= V.T_START).all()
            sq = (d.hhmm.values[t.b] <= 1515).all() and (d.hhmm.values[t.b[t.why == 4]] == 1515).all()
            sig_ok = sg["A2"][t.a - 1].all()
            E = d.open.values[t.a]; X = t.exit.values * dr
            pnl = np.allclose(dr * (X / E - 1), t.gross.values) and np.allclose(t.gross - 0.001, t.ret)
            nolap = (t.a.values[1:] > t.b.values[:-1]).all()
            st = (t.why == 1).values
            stop_ok = (t.exit.values[st] <= sg["stop"][t.a - 1][st] + 1e-9).all() and (ex == "X2" or st.sum() == 0)
            ln = (t.why == 3).values
            line_ok = (sg["c"][t.b[ln] - 1] < sg["xline"][t.b[ln] - 1]).all() and (ex == "X1" or ln.sum() == 0)
            # nothing earlier in the trade closed beyond VWAP (X1) / touched the stop (X2)
            early = True
            for a, b, why in zip(t.a.values, t.b.values, t.why.values):
                if ex == "X1":
                    early &= not (sg["c"][a:b - 1] < sg["xline"][a:b - 1]).any()
                else:
                    early &= not (sg["l"][a:b] <= sg["stop"][a - 1]).any()
            ev_ok = True
            if ex == "X1":
                ev = V.events(d, sg, "A2").set_index("t")
                ev_ok = np.allclose(ev.loc[t.a.values - 1, "out_i"].values, t.gross.values) and \
                    (ev.loc[t.a.values - 1, "xb"].values == t.b.values).all()
            good = same_day and win and sq and sig_ok and pnl and nolap and stop_ok and line_ok and early and ev_ok
            report(f"trades dir={dr:+d} {ex}", good,
                   f"N={len(t)} same_day={same_day} window={win} squareoff={sq} signal={sig_ok} pnl={pnl} "
                   f"no_overlap={nolap} stop={stop_ok} line={line_ok} no_early_exit={early} events={ev_ok}")
    # 5. one signal for a hand check
    sg = V.signals_vp(d, 1)
    idx = np.flatnonzero(sg["A2"] & d.entry_ok.values)
    t0 = int(idx[len(idx) // 2])
    show = d.iloc[t0 - 6:t0 + 2][["ts", "open", "high", "low", "close", "volume", "vwap", "atr", "rS", "dS"]].copy()
    show["vwap_bin"] = np.floor(np.log(show.vwap) / lnw).astype(int)
    print("  hand check (signal bar is the second-last row; entry at the last row's open):")
    print(show.to_string(float_format=lambda x: f"{x:.4f}"))
print("ALL CHECKS", "PASS" if ALL else "FAIL")
