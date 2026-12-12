"""Checks C1-C4 for the tuning runner (PLAN.md section 6). Builds and caches the six indicator sets.

    python research/oversold40_tune/check_tune.py  -> results/checks_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_tune as E  # noqa: E402

core, replay = E.core, E.replay
RES = HERE / "results"
OUT = []


def p(*a):
    s = " ".join(str(x) for x in a)
    OUT.append(s)
    print(s, flush=True)


COLS = ["sym", "sig_date", "entry_date", "exit_date", "entry", "exit", "units", "why"]


def same(tr0, tr1):
    return len(tr0) == len(tr1) and tr0[COLS].reset_index(drop=True).equals(tr1[COLS].reset_index(drop=True))


def main():
    RES.mkdir(exist_ok=True)
    E.CACHE.mkdir(parents=True, exist_ok=True)
    cfg, uni = core.load_config(), core.load_universe()
    fresh = E.load_fresh()
    Bs = {}
    for L in E.LS:
        for M in E.MS:
            B = E.build(L, M, fresh, cfg, uni)
            E.save(B, E.CACHE / f"B_L{L}_M{M}.npz")
            Bs[(L, M)] = B
            p(f"built L={L} M={M}: {len(B['cal'])} sessions {B['cal'][0].date()}..{B['cal'][-1].date()}, "
              f"{len(B['syms'])} series")
    B = Bs[(5, 200)]

    # C1: frozen settings reproduce the production replay on the stored panel
    ser, cal, _ = replay.load_series(cfg, uni)
    per = (E.START, replay.END)
    ok1 = True
    for F in (True, False):
        eq0, tr0, _ = replay.run(ser, cal, per, cfg, market_filter=F, cost=0.003, capital=1.0, integer=False)
        eq1, tr1, _ = E.run(B, dict(E=20, X=50, T=10, F=F, P=40, K=0.0), per, cfg)
        d = float(np.max(np.abs(eq0.to_numpy() - eq1.to_numpy())))
        s = same(tr0, tr1)
        ok1 &= s and d <= 1e-12
        p(f"C1 production replay vs search runner, filter={F}, 2005 to 4 Dec 2026: trades {len(tr0)} vs {len(tr1)}, "
          f"identical={s}, max equity difference {d:.1e}")
    # the 2-year whole-share result of the previous report
    win = (pd.Timestamp("2024-12-12"), E.END)
    eq2, tr2, _ = E.run(B, dict(E=20, X=50, T=10, F=True, P=40, K=0.0), win, cfg, capital=1e6, integer=True)
    prev = pd.read_csv(HERE.parent / "oversold40_2y" / "results" / "trades_main.csv", parse_dates=["sig_date",
                                                                                                    "entry_date",
                                                                                                    "exit_date"])
    s2 = same(prev, tr2)
    ok1 &= s2
    p(f"C1b last 2 years, whole shares from Rs 10 lakh: final Rs {eq2.iloc[-1] * 1e6:,.0f} (report: Rs 11,39,910); "
      f"trades identical to the 2-year report: {s2} ({len(tr2)})")

    # C2: StopBook without a stop = production Book, on a non-frozen combination
    pc = dict(E=10, X=70, T=5, F=False, P=10, K=0.0)
    B2 = Bs[(2, 100)]
    _, ta, _ = E.run(B2, pc, (E.START, E.END), cfg, book_cls=core.Book)
    _, tb, _ = E.run(B2, pc, (E.START, E.END), cfg)
    ok2 = same(ta, tb)
    p(f"C2 StopBook(stop 0) vs production Book, L2 E10 X70 T5 M100 no filter 10 slots: {len(ta)} trades, identical={ok2}")

    # C3: stop exits
    ps = dict(E=20, X=50, T=10, F=True, P=40, K=0.10)
    _, ts, _ = E.run(B, ps, (E.START, E.END), cfg)
    st = ts[ts.why == "exit_stop"]
    col = {s: j for j, s in enumerate(B["syms"])}
    bad = 0
    for r in st.itertuples():
        j = col[r.sym]
        rows = (B["cal"] >= r.entry_date) & (B["cal"] < r.exit_date)
        closes = B["C"][rows, j]
        closes = closes[~np.isnan(closes)]
        lvl = r.entry * 0.9
        bad += int(not (closes[-1] <= lvl + 1e-9 and (closes[:-1] > lvl).all()))
    ok3 = bad == 0 and len(st) > 0
    p(f"C3 stop exits with a 10 % stop (frozen otherwise): {len(st)} of {len(ts)} trades; violations {bad}")

    # C4: no look-ahead for the non-frozen lengths
    rng = np.random.default_rng(4)
    days = B2["cal"][(B2["cal"] >= "2008-01-01")]
    picks = sorted(rng.choice(len(days), 10, replace=False))
    bad4 = 0
    for i in picks:
        d = days[i]
        Bc = E.build(2, 100, fresh, cfg, uni, end=d)
        for F in (True, False):
            sf = E.signals(B2, B2["cal"] == d, 20, F)[0]
            sc = E.signals(Bc, Bc["cal"] == d, 20, F)[0]
            jf = {s: k for k, s in enumerate(B2["syms"])}
            bad4 += int(not all(sf[jf[s]] == sc[k] for k, s in enumerate(Bc["syms"])))
        rf = B2["R"][B2["cal"] == d][0]
        rc = Bc["R"][Bc["cal"] == d][0]
        bad4 += int(not np.allclose(rf, rc, equal_nan=True, rtol=0, atol=1e-9))
    ok4 = bad4 == 0
    p(f"C4 data cut at 10 random dates (RSI 2, SMA 100): mismatches {bad4}")
    p("summary:", dict(C1=ok1, C2=ok2, C3=ok3, C4=ok4))
    (RES / "checks_output.txt").write_text("\n".join(OUT) + "\n")


if __name__ == "__main__":
    main()
