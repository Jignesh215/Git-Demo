"""Checks K1-K5 for the Bollinger squeeze engine, run before any result is read. Prints pass/fail and counts, no P&L.

    python research/bb_squeeze/check_bb.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view as swv

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "oversold40"))
import core  # noqa: E402
import engine_bb as E  # noqa: E402

RNG = np.random.default_rng(7)
V_LONG = dict(side="long", n=30, L=250, q=0.10, W=10, r=9, theta=55, stop="1.5ATR", H=20, P=5, vol=1.5, mkt=1)
V_SHORT = dict(side="short", n=10, L=50, q=0.02, W=1, r=21, theta=60, stop="none", H=10, P=20, vol=0.0, mkt=1)
TEST = [E.BASELINE, V_LONG, V_SHORT] + [E.decode(i) for i in RNG.choice(E.GRID_SIZE, 3, replace=False)]
RESULTS = []


def report(name, ok, detail=""):
    RESULTS.append((name, bool(ok)))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}  {detail}")


# ---- independent re-implementation (numpy windows on the raw panel, production RSI, plain-Python simulator) ----------
def indep_series(z, j, v):
    """Signals of one series from the raw panel: dict side -> calendar rows; plus calendar mid, band width and ATR."""
    C = z["close"][:, j]
    rows = np.flatnonzero(~np.isnan(C))
    c, h, lo, vol = C[rows], z["high"][rows, j], z["low"][rows, j], z["volume"][rows, j]
    m, n, L = len(c), v["n"], v["L"]
    mid, bw = np.full(m, np.nan), np.full(m, np.nan)
    if m >= n:
        w = swv(c, n)
        mid[n - 1:] = w.mean(1)
        bw[n - 1:] = 2 * w.std(1) / mid[n - 1:]
    sq = np.zeros(m, bool)
    if m >= n - 1 + L:
        qv = np.quantile(swv(bw[n - 1:], L), v["q"], axis=1)
        sq[n - 1 + L - 1:] = bw[n - 1 + L - 1:] <= qv
    rec = np.array([sq[max(0, t - v["W"] + 1):t + 1].any() for t in range(m)])
    rsi = core.wilder_rsi(pd.Series(c), v["r"]).to_numpy()
    liq = np.zeros(m, bool)
    if m >= E.LIQ_WIN:
        liq[E.LIQ_WIN - 1:] = np.median(swv(c * vol, E.LIQ_WIN), axis=1) >= E.LIQ_FLOOR
    va = np.full(m, np.nan)
    if m > 20:
        va[20:] = swv(vol[:-1], 20).mean(1)
    atr = np.full(m, np.nan)
    a = np.nan
    for t in range(m):
        trv = h[t] - lo[t] if t == 0 else max(h[t] - lo[t], abs(h[t] - c[t - 1]), abs(lo[t] - c[t - 1]))
        a = trv if t == 0 else a + (trv - a) / E.ATR_N
        if t >= E.ATR_N - 1:
            atr[t] = a
    nifty, sma = z["nifty"][rows], z["nifty_sma200"][rows]
    out = {}
    for s in {"long": (1,), "short": (-1,), "both": (1, -1)}[v["side"]]:
        with np.errstate(invalid="ignore"):
            A = (c > mid) & (rsi > v["theta"]) if s == 1 else (c < mid) & (rsi < 100 - v["theta"])
            sig = rec & liq & A & ~np.r_[False, A[:-1]]
            if v["vol"]:
                sig &= vol >= v["vol"] * va
            if v["mkt"]:
                sig &= (nifty > sma) if s == 1 else (nifty < sma)
        out[s] = rows[sig]
    T = len(z["cal"])
    full = {k: np.full(T, np.nan) for k in ("mid", "bw", "atr")}
    full["mid"][rows], full["bw"][rows], full["atr"][rows] = mid, bw, atr
    return out, full


def indep_sim(z, v, sigs, mats, start, end, cost=E.COST):
    """Plain-Python day loop written from RULES.md, independent of engine_bb._sim."""
    O, H, Lo, C = z["open"], z["high"], z["low"], z["close"]
    T, N = C.shape
    last = [int(np.flatnonzero(~np.isnan(C[:, j]))[-1]) for j in range(N)]
    by_day = {}
    for (j, s), rows in sigs.items():
        for d in rows:
            by_day.setdefault(int(d), []).append((mats[j]["bw"][d], j, s))
    kind, val = E.stop_spec(v["stop"])
    P, cap = v["P"], E.CAPITAL
    pos, trades, eqs = {}, [], []
    realized, eq_prev = 0.0, cap

    def close_out(j, px, day, why):
        nonlocal realized
        p = pos.pop(j)
        realized += p["side"] * p["qty"] * (px - p["entry"]) - cost * p["qty"] * px
        trades.append((p["day"], day, j, p["side"], p["entry"], px, p["qty"],
                       p["side"] * p["qty"] * (px - p["entry"]) - cost * p["qty"] * (p["entry"] + px), why))

    for i in range(start, end + 1):
        held_at_signal = set(pos)
        for j in [j for j, p in pos.items() if p["flag"] and not np.isnan(O[i, j])]:
            close_out(j, O[i, j], i, pos[j]["flag"])
        avail = eq_prev - sum(p["qty"] * p["last"] for p in pos.values())
        size = eq_prev / P
        for _, j, s in sorted(by_day.get(i - 1, [])):
            if len(pos) >= P or avail <= 1e-9:
                break
            if j in held_at_signal or j in pos or np.isnan(O[i, j]):
                continue
            alloc = min(size, avail)
            o = O[i, j]
            stop = None if kind == 0 else (o * (1 - s * val) if kind == 1 else o - s * val * mats[j]["atr"][i - 1])
            pos[j] = dict(side=s, qty=alloc / o, entry=o, stop=stop, held=0, flag=0, last=o, day=i)
            realized -= cost * alloc
            avail -= alloc
        for j in list(pos):
            p = pos[j]
            if p["stop"] is None or np.isnan(O[i, j]):
                continue
            if p["side"] == 1 and (O[i, j] <= p["stop"] or Lo[i, j] <= p["stop"]):
                close_out(j, min(O[i, j], p["stop"]), i, 1)
            elif p["side"] == -1 and (O[i, j] >= p["stop"] or H[i, j] >= p["stop"]):
                close_out(j, max(O[i, j], p["stop"]), i, 1)
        for j in list(pos):
            p = pos[j]
            if not np.isnan(C[i, j]):
                p["last"] = C[i, j]
                p["held"] += 1
            if i == end:
                close_out(j, p["last"], i, 4)
            elif i == last[j]:
                close_out(j, p["last"], i, 3)
            elif not np.isnan(C[i, j]):
                below = C[i, j] < mats[j]["mid"][i] if p["side"] == 1 else C[i, j] > mats[j]["mid"][i]
                if below:
                    p["flag"] = 2
                elif v["H"] and p["held"] >= v["H"]:
                    p["flag"] = 5
        eq_prev = cap + realized + sum(p["side"] * p["qty"] * (p["last"] - p["entry"]) for p in pos.values())
        eqs.append(eq_prev)
    tr = pd.DataFrame(trades, columns=["entry_row", "exit_row", "col", "side", "entry", "exit", "qty", "pnl", "why"])
    return np.array(eqs), tr.sort_values(["exit_row", "col"]).reset_index(drop=True)


def packed_to_rows(cache, sig, j):
    k = np.flatnonzero(sig[:, j])
    return cache.R[k, j]


def main():
    z = dict(np.load(E.PANEL, allow_pickle=False))
    full = E.Cache()
    N = len(full.names)
    print(f"versions under test: {len(TEST)}")
    for v in TEST:
        print("   ", E.label(v))

    # ---- K1 look-ahead: truncated data gives the same signals and the same equity before the cut ---------------------
    cuts = np.sort(RNG.choice(np.arange(full.day("2006-01-01"), len(full.cal) - 5), 5, replace=False))
    bad_sig = bad_eq = 0
    for c in cuts:
        tc = E.Cache(upto=int(c))
        for v in TEST:
            a, b = E.candidates(full, v), E.candidates(tc, v)
            keep = a[0] <= c
            same = (len(b[0]) == keep.sum() and all(np.array_equal(x[keep], y) for x, y in zip(a[:3], b[:3]))
                    and np.allclose(a[3][keep], b[3], equal_nan=True) and np.allclose(a[4][keep], b[4]))
            bad_sig += not same
            s = max(full.day("2005-01-01"), int(c) - 750)
            ra, rb = E.run(full, v, s, len(full.cal) - 1), E.run(tc, v, s, int(c))
            bad_eq += not np.allclose(ra["eq"][:c - s], rb["eq"][:c - s], rtol=0, atol=1e-6)
    report("K1 look-ahead: signals on data cut at 5 random dates equal the full-data signals", bad_sig == 0,
           f"({len(cuts)} cuts x {len(TEST)} versions, {bad_sig} differences; cuts "
           f"{', '.join(str(full.cal[c].date()) for c in cuts)})")
    report("K1 look-ahead: daily equity up to each cut is unchanged by later data", bad_eq == 0, f"({bad_eq} differences)")

    # ---- K2 independent re-implementation -----------------------------------------------------------------------------
    liq_cal = full.unpack(full.liq.astype(float), fill=0.0).astype(bool)
    warm = np.cumsum(~np.isnan(full.C), axis=0) < E.LIQ_WIN          # fewer than 126 own sessions inside the panel
    diff = liq_cal != full.stored_liquid
    report("K2 liquidity filter equals the one stored by data_bb.py", not diff[~warm].any(),
           f"({int(liq_cal.sum()):,} liquid stock-days; {int(diff[warm].sum())} warm-up cells differ, last on "
           f"{full.cal[np.nonzero(diff)[0].max()].date() if diff.any() else '-'}: data_bb.py also saw pre-2003 rows)")
    five = RNG.choice(N, 5, replace=False)
    mism = tot = 0
    for v in TEST:
        sm = E.signal_matrices(full, v)
        for j in five:
            ind, _ = indep_series(z, j, v)
            for s in sm:
                a = packed_to_rows(full, sm[s], j)
                tot += len(a)
                mism += not np.array_equal(a, ind[s])
    report("K2 signals: numpy windows + np.quantile + production RSI reproduce the engine for five stocks", mism == 0,
           f"(stocks {', '.join(full.names[five])}; {tot} signals, {mism} series differ)")

    for v, tag in ((E.BASELINE, "baseline"), (V_LONG, "long version with ATR stop, time exit and both filters")):
        sigs, mats = {}, {}
        for j in range(N):
            ind, mats[j] = indep_series(z, j, v)
            for s, rows in ind.items():
                sigs[(j, s)] = rows
        s0, s1 = full.day("2019-01-01"), full.day("2020-12-31", after=False)
        eq_i, tr_i = indep_sim(z, v, sigs, mats, s0, s1)
        r = E.run(full, v, s0, s1)
        tr_e = r["trades"].sort_values(["exit_row", "col"]).reset_index(drop=True)
        same_tr = (len(tr_e) == len(tr_i) and
                   all(np.array_equal(tr_e[k].to_numpy(), tr_i[k].to_numpy()) for k in ("entry_row", "exit_row", "col",
                                                                                         "side", "why"))
                   and all(np.allclose(tr_e[k], tr_i[k], rtol=1e-9) for k in ("entry", "exit", "qty", "pnl")))
        same_eq = np.allclose(r["eq"], eq_i, rtol=1e-10)
        report(f"K2 simulator: a plain-Python simulator on independent signals reproduces the {tag}, 2019-2020",
               same_tr and same_eq, f"({len(tr_e)} engine trades, {len(tr_i)} independent; equity equal: {same_eq})")

    # ---- K3 hand checks -----------------------------------------------------------------------------------------------
    s0, s1 = E.periods(full)["OOS"]
    r = E.run(full, E.BASELINE, s0, s1)
    tr = r["trades"].sort_values("entry_row")
    n, L = 20, 125
    for side in (1, -1):
        t = tr[(tr.side == side) & (tr.why == 2)].iloc[0]
        e_row, x_row = int(t["entry_row"]), int(t["exit_row"])
        j = int(t.col)
        C = z["close"][:, j]
        rows = np.flatnonzero(~np.isnan(C))
        pos_sig = np.searchsorted(rows, e_row - 1)
        c = C[rows]
        lo_k, hi_k = pos_sig - 6, np.searchsorted(rows, x_row) + 1
        print(f"\nK3 {'long' if side == 1 else 'short'} trade in {full.names[j]}: signal {full.cal[e_row - 1].date()}"
              f", entry {full.cal[e_row].date()} at the open {t.entry:.2f}, exit {full.cal[x_row].date()} "
              f"at {t.exit:.2f} ({E.REASONS[int(t.why)]}), qty {t.qty:.4f}, net {t.pnl:,.2f}")
        print("   date        open      high      low       close     mid20     bw%     rank/125  RSI14")
        rsi = core.wilder_rsi(pd.Series(c), 14).to_numpy()
        rec = {}
        for k in range(lo_k, min(hi_k, len(rows))):
            mid = c[k - n + 1:k + 1].mean()
            bwk = [2 * c[x - n + 1:x + 1].std() / c[x - n + 1:x + 1].mean() for x in range(k - L + 1, k + 1)]
            rank = sum(b < bwk[-1] for b in bwk)
            i = rows[k]
            rec[k] = (mid, rank, rsi[k])
            print(f"   {full.cal[i].date()}  {z['open'][i, j]:8.2f}  {z['high'][i, j]:8.2f}  {z['low'][i, j]:8.2f}  "
                  f"{c[k]:8.2f}  {mid:8.2f}  {100 * bwk[-1]:5.2f}  {rank:4d}      {rsi[k]:5.1f}")

        def state(k):
            return (c[k] > rec[k][0] and rec[k][2] > 50) if side == 1 else (c[k] < rec[k][0] and rec[k][2] < 50)
        ks, thr = pos_sig, int(np.floor(0.05 * (L - 1)))
        ok_sig = (state(ks) and not state(ks - 1) and any(rec[k][1] <= thr for k in range(ks - 4, ks + 1))
                  and z["liquid"][rows[ks], j])
        ok_entry = rows[ks + 1] == e_row and np.isclose(z["open"][e_row, j], t.entry)
        kx = next(k for k in range(ks + 1, max(rec) + 1) if (c[k] < rec[k][0] if side == 1 else c[k] > rec[k][0]))
        ok_exit = rows[kx + 1] == x_row and np.isclose(z["open"][x_row, j], t.exit)
        stop = t.entry * (1 - side * 0.02)
        ok_stop = all((z["low"][i, j] > stop) if side == 1 else (z["high"][i, j] < stop) for i in rows[ks + 1:kx + 1])
        hand = side * t.qty * (t.exit - t.entry) - 0.0015 * t.qty * (t.entry + t.exit)
        print(f"   by hand: squeeze = rank <= floor(0.05*124) = {thr} within the 5 sessions to the signal; first close "
              f"beyond the middle band {full.cal[rows[kx]].date()} -> exit at the next open; 2% stop {stop:.2f} never "
              f"touched; net = side*qty*(exit-entry) - 0.15%*qty*(entry+exit) = {hand:,.2f}")
        report(f"K3 hand check of a {'long' if side == 1 else 'short'} trade (signal, entry, exit, stop, P&L)",
               ok_sig and ok_entry and ok_exit and ok_stop and np.isclose(hand, t.pnl),
               f"(signal {ok_sig}, entry {ok_entry}, exit {ok_exit}, stop untouched {ok_stop})")

    # ---- K4 accounting and invariants ---------------------------------------------------------------------------------
    vs = [E.BASELINE, V_LONG, V_SHORT] + [E.decode(i) for i in RNG.choice(E.GRID_SIZE, 30, replace=False)]
    bad = dict(identity=0, trade=0, slots=0, overlap=0, signal=0, stop=0)
    for v in vs:
        cands = E.candidates(full, v)
        sigset = set(zip(cands[0].tolist(), cands[1].tolist(), cands[2].tolist()))
        kind, val = E.stop_spec(v["stop"])
        atr_of = dict(zip(zip(cands[0].tolist(), cands[1].tolist()), cands[3].tolist()))
        for per in ("IS", "OOS"):
            res = E.run(full, v, *E.periods(full)[per], cands=cands)
            t = res["trades"]
            bad["identity"] += not np.isclose(res["eq"][-1] - E.CAPITAL, t.pnl.sum(), rtol=1e-9, atol=1e-4)
            hand = t.side * t.qty * (t.exit - t.entry) - E.COST * t.qty * (t.entry + t.exit)
            bad["trade"] += not np.allclose(hand, t.pnl, rtol=1e-12, atol=1e-6)
            bad["slots"] += res["npos"].max() > v["P"]
            for _, g in t.sort_values("entry_row").groupby("col"):
                bad["overlap"] += (g.entry_row.to_numpy()[1:] <= g.exit_row.to_numpy()[:-1]).sum()
            bad["signal"] += sum((e - 1, c, s) not in sigset for e, c, s in zip(t.entry_row, t.col, t.side))
            st = t[t.why == 1]
            if kind == 1:
                lvl = st.entry * (1 - st.side * val)
            elif kind == 2:
                lvl = st.entry - st.side * val * np.array([atr_of[(e - 1, c)] for e, c in zip(st.entry_row, st.col)])
            if kind and len(st):
                bad["stop"] += ((st.side * (st.exit - lvl)) > 1e-9 * st.entry).sum()
            elif not kind:
                bad["stop"] += len(st)
    report("K4 equity: final equity - Rs 10 lakh = sum of trade net P&L", bad["identity"] == 0,
           f"({len(vs)} versions x 2 periods, {bad['identity']} mismatches)")
    report("K4 trades: net P&L = side*qty*(exit-entry) - 0.15%*qty*(entry+exit)", bad["trade"] == 0)
    report("K4 never more than P positions; no overlapping trades in one stock", bad["slots"] + bad["overlap"] == 0,
           f"(slots {bad['slots']}, overlaps {bad['overlap']})")
    report("K4 every entry is the session after a signal of that stock and side", bad["signal"] == 0,
           f"({bad['signal']} without a signal)")
    report("K4 stop exits fill at or beyond the stop level (gap fills at the open)", bad["stop"] == 0)

    # ---- K5 random-entry null mechanics -------------------------------------------------------------------------------
    s0, s1 = E.periods(full)["OOS"]
    v = dict(V_LONG, side="both", mkt=0)
    real = E.run(full, v, s0, s1)["trades"]
    T = len(full.cal)
    nl, ns = np.zeros(T, np.int64), np.zeros(T, np.int64)
    np.add.at(nl, real.entry_row[real.side == 1].to_numpy(), 1)
    np.add.at(ns, real.entry_row[real.side == -1].to_numpy(), 1)
    has = ~np.isnan(full.C)
    liq = full.unpack(full.liq.astype(float), fill=0.0).astype(bool)
    elig = dict(n_long=nl, n_short=ns, elig_long=liq & has, elig_short=liq & has)
    runs = [E.run(full, v, s0, s1, null=dict(elig, seed=s)) for s in (1, 2)]
    over = ineligible = atr_bad = 0
    for rr in runs:
        t = rr["trades"]
        for side, need in ((1, nl), (-1, ns)):
            got = np.bincount(t.entry_row[t.side == side], minlength=T)
            over += (got > need).sum()
        ineligible += (~(liq & has)[t.entry_row - 1, t.col]).sum()
        st = t[t.why == 1]
        lvl = st.entry - st.side * 1.5 * full.atrcal[st.entry_row - 1, st.col]
        atr_bad += ((st.side * (st.exit - lvl)) > 1e-9 * st.entry).sum()
    differ = not np.array_equal(runs[0]["trades"].col.to_numpy()[:50], runs[1]["trades"].col.to_numpy()[:50])
    report("K5 null runs: never more entries than the real version per day and side, only eligible stocks, "
           "ATR stops at the right level, seeds differ", over == 0 and ineligible == 0 and atr_bad == 0 and differ,
           f"(real {len(real)} trades; null {len(runs[0]['trades'])}/{len(runs[1]['trades'])}; over {over}, "
           f"ineligible {ineligible}, bad stops {atr_bad})")

    print(f"\n{sum(ok for _, ok in RESULTS)}/{len(RESULTS)} checks pass")


if __name__ == "__main__":
    main()
