"""Implementation checks K1-K3 of PREREGISTRATION.md section 8, run on the development set. Prints only match rates
and identity errors, never performance."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine_os as O  # noqa: E402
import engine_trsi as T  # noqa: E402

SYMS = O.dev_syms()
DATA = {s: O.load(s) for s in SYMS}
P = O.DEV
ok_all = True


def k1(cfg):
    """Portfolio with unlimited slots and entries = per-stock trades."""
    _, ptr, _ = O.portfolio(DATA, cfg, P, cost=0.001, slots=10 ** 6, max_new=10 ** 6, weight=1e-5)
    ptr = ptr[ptr.why == "exit"]
    pk = set(zip(ptr.sym, pd.to_datetime(ptr.sig_date), pd.to_datetime(ptr.entry_date), pd.to_datetime(ptr.exit_date)))
    sk = set()
    for s, d in DATA.items():
        tr = O.stock_trades(d, cfg, P)
        tr = tr[pd.to_datetime(tr.exit_date) <= P[1]]
        sk |= set(zip([s] * len(tr), pd.to_datetime(tr.sig_date), pd.to_datetime(tr.entry_date),
                      pd.to_datetime(tr.exit_date)))
    both = len(pk & sk)
    rate = both / max(len(pk | sk), 1)
    print(f"K1 {cfg}: portfolio {len(pk)}, per-stock {len(sk)}, identical {both}, match {rate:.4f}")
    for x in sorted(pk ^ sk)[:6]:
        print("   differs:", x[0], *(str(v.date()) for v in x[1:]), "(portfolio only)" if x in pk else "(per-stock only)")
    return rate >= 0.99


def k2(cfg, cost=0.001):
    eq, tr, _ = O.portfolio(DATA, cfg, P, cost=cost, rf=0.0)
    pnl = (tr.alloc * ((1 - cost / 2) ** 2 * (1 + tr.gross) - 1)).sum()
    err = abs((eq.iloc[-1] - 1) - pnl)
    print(f"K2 {cfg}: final equity - 1 vs sum of trade P&L, abs error {err:.2e} over {len(tr)} trades")
    return err < 1e-9


def k3(cfg, cut=pd.Timestamp("2012-06-29")):
    """Rebuild every series from raw data cut at `cut`; signals, trades and equity before the cut must be unchanged."""
    eq_f, tr_f, _ = O.portfolio(DATA, cfg, P)
    orig = O._raw_orig
    O._raw_orig = lambda s: orig(s).loc[lambda x: x.date <= cut].reset_index(drop=True)
    T._CAL, O._NIFTY = None, None
    try:
        cut_data = {s: O.load(s) for s in SYMS}
    finally:
        O._raw_orig = orig
        T._CAL, O._NIFTY = None, None
    eq_c, tr_c, _ = O.portfolio(cut_data, cfg, (P[0], cut))
    e, m, _ = cfg
    sig_diff = 0
    for s in SYMS:
        a, b = DATA[s], cut_data[s]
        sa = pd.Series(O.signal(a, e, m) & a.ok.to_numpy(), index=a.date)
        sb = pd.Series(O.signal(b, e, m) & b.ok.to_numpy(), index=b.date)
        sig_diff += int((sa.loc[:cut] != sb.loc[:cut]).sum())
    common = eq_f.index[eq_f.index < cut]
    eq_err = float(np.abs(eq_f.loc[common].to_numpy() - eq_c.loc[common].to_numpy()).max())
    f = tr_f[pd.to_datetime(tr_f.exit_date) < cut]
    c = tr_c[pd.to_datetime(tr_c.exit_date) < cut]
    same = (len(f) == len(c)) and (f[["sym", "sig_date", "entry_date", "exit_date"]].astype(str).values
                                   == c[["sym", "sig_date", "entry_date", "exit_date"]].astype(str).values).all()
    print(f"K3 {cfg}: signal differences before cut {sig_diff}, max equity difference {eq_err:.2e}, "
          f"trades before cut identical: {bool(same)} ({len(f)} trades)")
    return sig_diff == 0 and eq_err < 1e-12 and same


for cfg in [("E1", "M1", "X2"), ("E2", "M0", "X1")]:
    ok_all &= k1(cfg)
    ok_all &= k2(cfg)
    ok_all &= k3(cfg)
print("ALL CHECKS PASS" if ok_all else "SOME CHECK FAILED")
