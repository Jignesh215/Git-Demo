"""Oversold-40F checks V1-V7 (DESIGN.md section 9). All must pass before the first paper run.

    python research/oversold40/checks.py > research/oversold40/results/checks_output.txt
    python research/oversold40/checks.py --live-only     # V8 alone; needs UPSTOX_ACCESS_TOKEN

V1-V7 use the stored research panel only (no network). V8 (--live or --live-only) fetches daily candles read-only. V1 and V2 compare against research/oversold_system/engine_os.py.
"""
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "oversold_system"))
import core  # noqa: E402
import data  # noqa: E402
import replay  # noqa: E402
import run_daily  # noqa: E402

RESULTS = []


def report(name, ok, detail):
    RESULTS.append((name, ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}", flush=True)


def research():
    import engine_os as O
    return O


def v1(cfg, uni):
    O = research()
    ser, cal, _ = replay.load_series(cfg, uni)
    names = O.dev_syms() + O.val_syms()
    assert list(ser) == names, "series order differs from the research engine"
    worst, bad = 0.0, []
    n_sig = 0
    for name in names:
        a, b = ser[name], O.load(name)
        same_dates = len(a) == len(b) and (a.date.values == b.date.values).all()
        if not same_dates:
            bad.append(f"{name}: dates")
            continue
        r = np.abs(a.rsi5.to_numpy() - b.rsi5.to_numpy())
        r = np.nanmax(r) if np.isfinite(r).any() else 0.0
        worst = max(worst, r)
        checks = dict(
            ok=(a.ok.to_numpy() == b.ok.to_numpy()).all(),
            liquid=(a.liquid.to_numpy() == b.liquid.to_numpy()).all(),
            mkt_up=(a.mkt_up.to_numpy() == b.mkt_up.to_numpy()).all(),
            sma=np.allclose(a.sma200.to_numpy(), b.sma200.to_numpy(), rtol=0, atol=1e-9, equal_nan=True),
            setup=(a.setup.to_numpy() == (O.signal(b, "E1", "M0") & b.ok.to_numpy())).all(),
            signal=(a.signal.to_numpy() == (O.signal(b, "E1", "M1") & b.ok.to_numpy())).all(),
        )
        n_sig += int(a.signal.sum())
        if not all(checks.values()) or r > 1e-9:
            bad.append(f"{name}: {[k for k, v in checks.items() if not v]} rsi {r:.2e}")
    report("V1 indicators, eligibility and signals vs engine_os, all series, full history",
           not bad, f"{len(names)} series, {n_sig:,} main-track signal days, max |RSI diff| {worst:.1e}"
           + (f"; mismatches: {bad[:5]}" if bad else ""))
    return ser, cal


def _cmp(tr1, tr0, eq1, eq0):
    cols = ["sym", "sig_date", "entry_date", "exit_date", "entry", "exit", "hold"]
    a = tr1[cols].reset_index(drop=True)
    b = tr0[cols].reset_index(drop=True)
    why = (tr1.why.str.replace(r"^exit_.*", "exit", regex=True).to_numpy() == tr0.why.to_numpy()).all() \
        if len(tr1) == len(tr0) else False
    rel = float(np.abs(eq1.to_numpy() / eq0.to_numpy() - 1).max()) if len(eq1) == len(eq0) else np.inf
    return a.equals(b) and why, rel


def v2(cfg, uni, ser, cal):
    O = research()
    sets = {
        "178 F&O stocks, 2019-2026": (O.val_syms(), O.VAL),
        "40 large caps, 2005-2018": (O.dev_syms(), O.DEV),
        "all 218, 2019-2026": (O.dev_syms() + O.val_syms(), O.VAL),
    }
    for label, (names, period) in sets.items():
        sub = {n: ser[n] for n in names}
        rdata = {n: O.load(n) for n in names}
        for mf, m in ((True, "M1"), (False, "M0")):
            eq1, tr1, i1 = replay.run(sub, cal, period, cfg, market_filter=mf, cost=0.001)
            eq0, tr0, i0 = O.portfolio(rdata, ("E1", m, "X2"), period, cost=0.001, slots=40, weight=0.025,
                                       max_new=40)
            same, rel = _cmp(tr1, tr0, eq1, eq0)
            report(f"V2 replay vs engine_os.portfolio, {label}, {'with' if mf else 'without'} filter",
                   same and rel <= 1e-9 and i1["skipped"] == i0["skipped"],
                   f"{len(tr1)} vs {len(tr0)} trades, identical={same}, max equity rel diff {rel:.1e}, "
                   f"skipped {i1['skipped']} vs {i0['skipped']}")


def v3(cfg, uni, ser):
    """Decisions for sampled days, recomputed with data cut at that day, equal the full-data decisions."""
    rng = np.random.default_rng(3)
    cal = pd.DatetimeIndex(replay.panel_raw("NIFTY").date)
    days = sorted(rng.choice(cal[(cal >= "2019-01-01") & (cal <= "2026-12-04")], 10, replace=False))
    bad = []
    for day in days:
        day = pd.Timestamp(day)
        cut, _, _ = replay.load_series(cfg, uni, end=day)
        for n, d in ser.items():
            full = d[d.date == day]
            if n not in cut:
                if len(full) and (full.signal.any() or full.setup.any()):
                    bad.append(f"{day.date()} {n}: missing in cut data")
                continue
            c = cut[n][cut[n].date == day]
            if len(full) != len(c):
                bad.append(f"{day.date()} {n}: row")
                continue
            if len(full) and (bool(full.signal.iloc[0]) != bool(c.signal.iloc[0])
                              or bool(full.setup.iloc[0]) != bool(c.setup.iloc[0])
                              or abs(full.rsi5.iloc[0] - c.rsi5.iloc[0]) > 1e-9):
                bad.append(f"{day.date()} {n}")
    report("V3 truncation: data cut at the decision day gives the same decisions", not bad,
           f"{len(days)} random days 2019-2026, all series" + (f"; mismatches {bad[:5]}" if bad else ""))


def v4(cfg, uni, ser):
    """The live window (history_days of data) vs full history, over the last 200 sessions before 2026-12-04."""
    nifty, raw = data.fetch_offline(cfg, uni, replay.END)
    frames, _, cal_w, _, _ = data.prepare(nifty, raw, cfg, uni)
    last = cal_w[-200:]
    worst, bad, n = 0.0, [], 0
    for s in uni["stocks"]:
        w = frames[s["sym"]]
        w = w[w.date.isin(last)].set_index("date")
        fulls = [d for k, d in ser.items() if k == s["sym"] or k.startswith(s["sym"] + "#")]
        f = pd.concat(fulls)
        f = f[f.date.isin(last)].set_index("date")
        if not w.index.equals(f.index):
            bad.append(f"{s['sym']}: dates")
            continue
        r = np.nanmax(np.abs(w.rsi5 - f.rsi5).to_numpy()) if w.rsi5.notna().any() else 0.0
        worst = max(worst, r)
        n += int(w.signal.sum())
        if (w.signal != f.signal).any() or (w.setup != f.setup).any() or (w.ok != f.ok).any() or r > 1e-9:
            bad.append(s["sym"])
    report("V4 live 1,100-day window vs full history, last 200 sessions", not bad,
           f"218 stocks, {n} signal days, max |RSI diff| {worst:.1e}" + (f"; mismatches {bad[:5]}" if bad else ""))


def v5(cfg, ser, cal):
    """Saving and reloading the state after every session changes nothing."""
    c = cal[(cal >= "2022-01-01") & (cal <= "2023-12-31")]
    syms = list(ser)
    out = {}
    for mode in ("continuous", "reloaded"):
        M = {k: replay._matrix(ser, c, k) for k in ("open", "close", "rsi5", "setup")}
        S = M["setup"] == 1
        Cf = pd.DataFrame(M["close"]).ffill().to_numpy()
        VC = np.cumsum(~np.isnan(M["close"]), axis=0)
        row = {d: i for i, d in enumerate(c)}
        book = core.Book(syms, cfg, 0.003, 1e6, True)
        eqs, trades = [], []
        for i, day in enumerate(c):
            if mode == "reloaded" and i > 0:
                trades += book.trades
                book = core.Book.from_state(json.loads(json.dumps(book.to_state())), syms, cfg)
            eqs.append(book.session(day, M["open"][i], M["close"][i], M["rsi5"][i], S[i], Cf[i],
                                    np.zeros(len(syms), bool), lambda j, sd, i=i: VC[i, j] - VC[row[sd], j])["equity"])
        out[mode] = (np.array(eqs), pd.DataFrame(trades + book.trades))
    same_eq = np.array_equal(out["continuous"][0], out["reloaded"][0])
    same_tr = out["continuous"][1].equals(out["reloaded"][1])
    report("V5 state saved to JSON and reloaded after every session, 2022-2023, whole shares, no filter",
           same_eq and same_tr, f"{len(out['continuous'][1])} trades, equity identical={same_eq}, "
           f"trades identical={same_tr}")


def v6(cfg, ser, cal):
    """Whole-share accounting rebuilt independently from the fill log."""
    eq, tr, info = replay.run(ser, cal, (pd.Timestamp("2019-01-01"), replay.END), cfg, market_filter=True,
                              cost=0.003, capital=1e6, integer=True)
    fills, daily = info["fills"], info["daily"]
    ints = bool(np.all(fills.units == np.round(fills.units)))
    cash, days, prev = 1e6, daily.index, None
    rebuilt = []
    by_day = {d: g for d, g in fills.groupby("date")}
    for d in days:
        if prev is not None:
            cash *= (1 + cfg["cash_rate"]) ** ((d - prev).days / 365)
        if d in by_day:
            g = by_day[d]
            if d == days[-1]:
                g = g[g.why != "period_end"]
            cash += g.cash_flow.sum()
        rebuilt.append(cash)
        prev = d
    rebuilt = np.array(rebuilt)
    diff = np.abs(rebuilt - daily.cash.to_numpy()).max()
    neg = daily.cash.min()
    ident = np.abs(daily.equity - daily.cash - daily.invested).iloc[:-1].max()   # last row: after liquidation
    report("V6 whole-share accounting, all 218, 2019-2026, filter on, Rs 10 lakh, 0.30 %",
           ints and diff < 1e-4 and neg >= 0 and ident < 1e-6,
           f"{len(tr)} trades, integer units={ints}, cash rebuilt from fills max diff Rs {diff:.1e}, "
           f"lowest cash Rs {neg:,.0f}, equity identity max diff {ident:.1e}, unaffordable {info['unaffordable']}")


def v7(cfg, uni, ser, cal):
    """The daily runner (offline data windows, catch-up runs, state on disk) vs one replay over the same period."""
    start = pd.Timestamp("2026-06-01")
    for mode, args, kw in (("research mode", ["--fractional", "--capital", "1", "--cost", "0.001"],
                            dict(cost=0.001, capital=1.0, integer=False)),
                           ("whole shares", [], dict(cost=0.003, capital=1e6, integer=True))):
        tmp = Path(tempfile.mkdtemp())
        try:
            for asof in ("2026-07-15", "2026-09-30", "2026-12-04"):
                rc = run_daily.main(["--offline-asof", asof, "--paper-dir", str(tmp), "--start", str(start.date()),
                                     "--quiet"] + args)
                assert rc == 0, rc
            for tr, mf in (("main", True), ("shadow", False)):
                live = pd.read_csv(tmp / f"fills_{tr}.csv", parse_dates=["date"])
                leq = pd.read_csv(tmp / f"equity_{tr}.csv", parse_dates=["date"])
                eq, trd, info = replay.run(ser, cal, (start, replay.END), cfg, market_filter=mf, **kw)
                rf = info["fills"]
                rf = rf[rf.why != "period_end"].copy()
                rf["sym"] = rf.sym.str.replace(r"#\d+$", "", regex=True)
                cols = ["date", "sym", "side", "units", "price"]
                a = live[cols].reset_index(drop=True)
                b = rf[cols].reset_index(drop=True)
                same = len(a) == len(b) and (a.date.values == b.date.values).all() and (a.sym == b.sym).all() \
                    and (a.side == b.side).all() and np.allclose(a.units, b.units, rtol=1e-12) \
                    and np.allclose(a.price, b.price, rtol=0)
                d = info["daily"]
                rel = np.abs(leq.equity.to_numpy()[:-1] / d.equity.to_numpy()[:-1] - 1).max()
                report(f"V7 daily runner (3 catch-up runs on cut data) vs replay, {mode}, {tr}",
                       same and rel < 1e-9, f"{len(a)} vs {len(b)} fills, identical={same}, "
                                            f"max equity rel diff {rel:.1e}")
        finally:
            shutil.rmtree(tmp)


def v8(cfg, uni):
    """Optional (needs the token): live-fetched history equals the stored research panel over the overlap, and the
    live indicators give the same decisions there."""
    nifty_l, raw_l = data.fetch_live(cfg, uni, log=lambda *x: None)
    nifty_o, raw_o = data.fetch_offline(cfg, uni, replay.END)
    first = max(nifty_l.date.min(), nifty_o.date.min())
    cols = ["open", "high", "low", "close", "volume"]
    bad_px = []
    for s in raw_o:
        a = raw_l[s][(raw_l[s].date >= first) & (raw_l[s].date <= replay.END)].reset_index(drop=True)
        b = raw_o[s][raw_o[s].date >= first].reset_index(drop=True)
        if len(a) != len(b) or not (a.date.values == b.date.values).all() or \
                not np.array_equal(a[cols].to_numpy(float), b[cols].to_numpy(float)):
            bad_px.append(s)
    fl, _, cal_l, _, _ = data.prepare(nifty_l, raw_l, cfg, uni)
    fo, _, _, _, _ = data.prepare(nifty_o, raw_o, cfg, uni)
    last = [d for d in cal_l if d <= replay.END][-120:]
    bad_sig = [s for s in fo if not (fl[s][fl[s].date.isin(last)].signal.to_numpy()
                                     == fo[s][fo[s].date.isin(last)].signal.to_numpy()).all()]
    report("V8 live fetch vs stored panel (overlap up to 2026-12-04) and decisions over the last 120 sessions",
           not bad_px and not bad_sig, f"{len(raw_o)} stocks from {first.date()}; price mismatches {bad_px[:5]}, "
                                       f"signal mismatches {bad_sig[:5]}; live data ends {nifty_l.date.max().date()}")


def main():
    t0 = time.time()
    cfg, uni = core.load_config(), core.load_universe()
    print(f"Oversold-40F checks, config {cfg['_hash']}\n")
    if "--live-only" in sys.argv:
        v8(cfg, uni)
        return 0 if all(ok for _, ok in RESULTS) else 1
    ser, cal = v1(cfg, uni)
    v2(cfg, uni, ser, cal)
    v3(cfg, uni, ser)
    v4(cfg, uni, ser)
    v5(cfg, ser, cal)
    v6(cfg, ser, cal)
    v7(cfg, uni, ser, cal)
    if "--live" in sys.argv:
        v8(cfg, uni)
    n_ok = sum(ok for _, ok in RESULTS)
    print(f"\n{n_ok} of {len(RESULTS)} checks passed ({time.time() - t0:.0f}s)."
          + (" ALL CHECKS PASS" if n_ok == len(RESULTS) else " SOME CHECKS FAILED"))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
