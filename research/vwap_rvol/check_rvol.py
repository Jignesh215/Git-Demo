"""Engine checks: no look-ahead (truncation), intraday-only, entry window, exits, P&L, no overlap."""
import sys, tempfile
from pathlib import Path
import numpy as np, pandas as pd
from engine_rvol import load_nifty, load_rvol, signals_rvol, run_r, FILTERS, DATA
import engine_rvol

sym = sys.argv[1] if len(sys.argv) > 1 else "RELIANCE"
nifty = load_nifty(); d = load_rvol(sym, nifty)
ok = True
cols = ["vwap", "rvol", "cum_rvol", "sret", "nret", "atr"]
keys = ["state", "R0", "R1", "R1low"] + FILTERS
raw = pd.read_parquet(DATA / "panel" / f"{sym}_5m.parquet")
for cut in [30000, 55555, 80001]:
    ts_cut = d.ts.iloc[cut]
    tmpdir = Path(tempfile.mkdtemp()); (tmpdir / "panel").mkdir()
    raw[raw.ts <= ts_cut].to_parquet(tmpdir / "panel" / f"{sym}_5m.parquet")
    engine_rvol.DATA = tmpdir                                   # truncated stock data; Nifty stays full (aligned by time)
    dt = load_rvol(sym, nifty)
    engine_rvol.DATA = DATA
    k = int((dt.date < d.date.iloc[cut]).sum())
    for col in cols:
        same = np.allclose(d[col].values[:k], dt[col].values[:k], equal_nan=True, rtol=1e-12, atol=1e-12)
        ok &= same
        if not same: print("LOOKAHEAD", col, cut)
    for dr in (1, -1):
        s1, s2 = signals_rvol(d, dr), signals_rvol(dt, dr)
        for key in keys:
            same = (s1[key][:k] == s2[key][:k]).all(); ok &= same
            if not same: print("LOOKAHEAD signal", key, dr, cut)
print("truncation test:", "PASS" if ok else "FAIL")
for dr in (1, -1):
    sg = signals_rvol(d, dr)
    for ex in ["X1", "X2", "X3"]:
        t = run_r(d, sg, sg["R1"], ex, 0.001)
        same_day = (d.date.values[t.a] == d.date.values[t.b]).all()
        win = ((t.entry_hhmm >= 930) & (t.entry_hhmm <= 1445)).all()
        sq = (d.hhmm.values[t.b] <= 1515).all() and (d.hhmm.values[t.b[t.why == 4]] == 1515).all()
        sig_ok = sg["R1"][t.a - 1].all()
        E = d.open.values[t.a]; X = t.exit.values * (1 if dr == 1 else -1)
        pnl = np.allclose(dr * (X / E - 1), t.gross.values)
        nolap = (t.a.values[1:] > t.b.values[:-1]).all()
        stop = sg["stop"][t.a - 1]                                 # mirrored space
        st = t.why == 1
        stop_ok = (t.exit.values[st] <= stop[st] + 1e-9).all()
        tg = t.why == 2
        tgt = t.entry.values + 2 * (t.entry.values - stop)
        tgt_ok = (t.exit.values[tg] >= tgt[tg] - 1e-9).all()
        line = t.why == 3                                          # previous close was below VWAP (mirrored)
        line_ok = (sg["c"][t.b[line] - 1] < sg["xline"][t.b[line] - 1]).all()
        good = same_day and win and sq and sig_ok and pnl and nolap and stop_ok and tgt_ok and line_ok
        ok &= good
        print(f"dir={dr} {ex}: N={len(t)} same_day={same_day} window={win} squareoff={sq} signal={sig_ok} pnl={pnl} "
              f"no_overlap={nolap} stop={stop_ok} target={tgt_ok} line={line_ok}")
print("ALL CHECKS", "PASS" if ok else "FAIL")
