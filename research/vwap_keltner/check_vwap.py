"""Engine checks: no look-ahead (truncation), no overnight, entry window, square-off, mirror consistency."""
import numpy as np, pandas as pd, sys, tempfile
from pathlib import Path
DATA = Path(__file__).resolve().parent.parent / "ema_pullback"
sys.path.insert(0, str(DATA))
from engine_vwap import *
sym = sys.argv[1] if len(sys.argv) > 1 else "RELIANCE"
d = load_vwap(str(DATA / "panel" / f"{sym}_5m.parquet"))
ok = True
# 1. truncation: indicators & signals at bar i must not change when the data after bar i is removed
for cut in [30000, 55555, 80001]:
    import engine_intraday as ei
    raw = pd.read_parquet(str(DATA / "panel" / f"{sym}_5m.parquet"))
    # truncate raw at the timestamp of bar `cut` (keep sessions through that bar only)
    ts_cut = d.ts.iloc[cut]
    tmp = str(Path(tempfile.gettempdir()) / f"_trunc_{sym}.parquet")
    raw[raw.ts <= ts_cut].to_parquet(tmp)
    dt = load_vwap(tmp)
    # load5 drops sessions with <60 bars: the truncated last session may be dropped, compare complete sessions only
    last_full = d.date.iloc[cut]
    m = (dt.date < last_full).values
    k = m.sum()
    for col in ["vwap", "e20", "atr10", "lkc", "ukc", "rvol"]:
        a, b = d[col].values[:k], dt[col].values[:k]
        same = np.allclose(a, b, equal_nan=True, rtol=1e-12, atol=1e-9)
        ok &= same
        if not same: print("LOOKAHEAD in", col, cut)
    for direction in (1, -1):
        s1, s2 = signals_vwap(d, direction), signals_vwap(dt, direction)
        for e in [A0, A1, A2, A3]:
            same = (s1[e][:k] == s2[e][:k]).all(); ok &= same
            if not same: print("LOOKAHEAD in signal", e, direction, cut)
print("truncation test:", "PASS" if ok else "FAIL")
# 2. trade-level checks
for direction in (1, -1):
    sg = signals_vwap(d, direction)
    for e in [A0, A3]:
        for st in (False, True):
            t = run_v(d, sg, e, 0.001, use_stop=st)
            same_day = (d.date.values[t.a] == d.date.values[t.b]).all()
            win = ((t.entry_hhmm >= 930) & (t.entry_hhmm <= 1445)).all()
            exit_hhmm = d.hhmm.values[t.b]
            sq = (exit_hhmm <= 1515).all()
            eod_ok = (exit_hhmm[t.why.values == 4] == 1515).mean()
            sig_ok = sg[e][t.a - 1].all()
            # independent P&L recompute in real prices
            E = d.open.values[t.a]; 
            Xr = np.where(direction == 1, t.exit.values, -t.exit.values)
            g = direction * (Xr / E - 1)
            pnl_ok = np.allclose(g, t.gross.values)
            # positions never overlap
            nolap = (t.a.values[1:] > t.b.values[:-1]).all()
            good = same_day and win and sq and sig_ok and pnl_ok and nolap
            ok &= good
            print(f"dir={direction} {e} stop={st}: same_day={same_day} window={win} exit<=15:15={sq} "
                  f"eod@1515={eod_ok:.3f} signal_prev_bar={sig_ok} pnl={pnl_ok} no_overlap={nolap}")
print("ALL CHECKS", "PASS" if ok else "FAIL")
