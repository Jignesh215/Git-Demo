"""Engine checks: no look-ahead (truncation), intraday-only, entry window, exits, P&L, no overlap."""
import sys, tempfile
from pathlib import Path
import numpy as np, pandas as pd
import engine_cvd
from engine_cvd import load_cvd, signals_cvd, run_c, breakout_events, DATA

sym = sys.argv[1] if len(sys.argv) > 1 else "RELIANCE"
d = load_cvd(sym)
ok = True
raw = pd.read_parquet(DATA / "panel" / f"{sym}_5m.parquet")
for cut in [30000, 55555, 80001]:
    tmp = Path(tempfile.mkdtemp()); (tmp / "panel").mkdir()
    raw[raw.ts <= d.ts.iloc[cut]].to_parquet(tmp / "panel" / f"{sym}_5m.parquet")
    engine_cvd.DATA = tmp; dt = load_cvd(sym); engine_cvd.DATA = DATA
    k = int((dt.date < d.date.iloc[cut]).sum())
    for col in ["vwap", "sigma", "d_bvc", "d_clv", "cvd_bvc", "cvd_clv"]:
        same = np.allclose(d[col].values[:k], dt[col].values[:k], equal_nan=True, rtol=1e-10, atol=1e-9)
        ok &= same
        if not same: print("LOOKAHEAD", col, cut)
    for dr in (1, -1):
        s1, s2 = signals_cvd(d, dr), signals_cvd(dt, dr)
        for key in ["state", "C0", "C1", "C1clv", "C1opp"]:
            same = (s1[key][:k] == s2[key][:k]).all(); ok &= same
            if not same: print("LOOKAHEAD signal", key, dr, cut)
print("truncation test:", "PASS" if ok else "FAIL")
for dr in (1, -1):
    sg = signals_cvd(d, dr)
    for ex in ["X1", "X2", "X4"]:
        t, _, _ = run_c(d, sg, sg["C1"], ex, 0.001)
        same_day = (d.date.values[t.a] == d.date.values[t.b]).all()
        win = ((t.entry_hhmm >= 930) & (t.entry_hhmm <= 1445)).all()
        sq = (d.hhmm.values[t.b] <= 1515).all() and (d.hhmm.values[t.b[t.why == 4]] == 1515).all()
        sig_ok = sg["C1"][t.a - 1].all()
        E = d.open.values[t.a]; X = t.exit.values * dr
        pnl = np.allclose(dr * (X / E - 1), t.gross.values)
        nolap = (t.a.values[1:] > t.b.values[:-1]).all()
        st = t.why == 1
        stop_ok = (t.exit.values[st] <= sg["stop"][t.a - 1][st] + 1e-9).all()
        line = t.why == 3
        line_ok = (sg["c"][t.b[line] - 1] < sg["xline"][t.b[line] - 1]).all()
        only = {"X1": {3, 4}, "X2": {1, 4}, "X4": {4}}[ex]
        why_ok = set(t.why.unique()) <= only
        good = same_day and win and sq and sig_ok and pnl and nolap and stop_ok and line_ok and why_ok
        ok &= good
        print(f"dir={dr} {ex}: N={len(t)} same_day={same_day} window={win} squareoff={sq} signal={sig_ok} pnl={pnl} "
              f"no_overlap={nolap} stop={stop_ok} line={line_ok} exit_types={why_ok}")
    # information-test forward returns vs the simulator: X1 forward return of the first breakout equals the trade's gross
    ev = breakout_events(d, sg, dr)
    t1, _, _ = run_c(d, sg, sg["C0"], "X1", 0.0)
    first = t1.iloc[0]
    e0 = ev[(ev.date == d.date.values[first.a - 1]) & (ev.hhmm == d.hhmm.values[first.a - 1])]
    fwd_ok = np.isclose(e0.fwd_x1.values[0], first.gross); ok &= fwd_ok
    print(f"dir={dr} forward-return calc matches simulator: {fwd_ok}")
print("ALL CHECKS", "PASS" if ok else "FAIL")
