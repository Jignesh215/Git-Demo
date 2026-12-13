"""Checks K1-K5 for the 9/15 EMA + liquidity-sweep engine (PREREGISTRATION.md section 5).

    python check_sw.py    -> results/checks_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_sw as W  # noqa: E402
import study_sw as St  # noqa: E402

RES = HERE / "results"
OUT = []


def p(*a):
    s = " ".join(str(x) for x in a)
    OUT.append(s)
    print(s, flush=True)


def scan(c: pd.DataFrame, P: dict) -> set:
    """Independent candle-by-candle state machine for the bullish sweep setup. Returns {entry candle index}."""
    o, h, l, cl = (c[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    e9, e15 = c.e9.to_numpy(float), c.e15.to_numpy(float)
    n = len(c)
    lw = pd.Series(l)
    left = (lw < lw.shift(1)) & (lw < lw.shift(2))
    right = (lw <= lw.shift(-1)) & (lw <= lw.shift(-2))
    is_pl = (left & right).fillna(False).to_numpy()
    known, levels, entries = [], [], set()
    for k in range(n):
        b = k - 2
        if b >= 2 and is_pl[b] and b + 2 < n:
            cands = [a for a in known if b - a >= P["eq_gap"] and abs(l[a] - l[b]) <= P["tol"] * abs(l[b])]
            if cands:
                a = cands[-1]
                levels.append(dict(a=a, b=b, lv=min(l[a], l[b]), st="wait"))
            known.append(b)
        for L in levels:
            if L["st"] == "wait":
                if k <= L["b"]:
                    continue
                if k > L["a"] + P["eq_look"]:
                    L["st"] = "dead"
                elif l[k] < L["lv"]:
                    if cl[k] > L["lv"] and e9[k] < e15[k]:
                        L.update(st="swept", s=k, hi=h[L["b"]:k].max(), xc=None, xm=None)
                    else:
                        L["st"] = "dead"
            elif L["st"] == "swept":
                s = L["s"]
                if k > s + P["arm_win"] or cl[k] < l[s]:
                    L["st"] = "dead"
                    continue
                if L["xc"] is None and e9[k] > e15[k] and e9[k - 1] <= e15[k - 1]:
                    L["xc"] = k
                if L["xm"] is None and cl[k] > L["hi"]:
                    L["xm"] = k
                if L["xc"] is not None and L["xm"] is not None:
                    L.update(st="armed", arm=k)
            elif L["st"] == "armed":
                if k > L["arm"] + P["retest_win"]:
                    L["st"] = "dead"
                    continue
                if l[k] <= e9[k] and cl[k] > e15[k]:
                    L.update(st="retest", r=k)
                elif cl[k] < e15[k] or cl[k] < l[L["s"]]:
                    L["st"] = "dead"
                    continue
            if L["st"] == "retest":
                if k > L["r"] + P["trig_win"]:
                    L["st"] = "dead"
                elif cl[k] > o[k] and cl[k] > e9[k]:
                    entries.add(k + 1)
                    L["st"] = "done"
    return entries


def scan_entries(c, P):
    out = set()
    for side, cc in ((1, c), (-1, W._mirror(c))):
        for i in scan(cc, P):
            if i < len(c) and c.day.iat[i] == c.day.iat[i - 1]:
                hm = c.start.iat[i].hour * 100 + c.start.iat[i].minute
                if W.ENTRY_FROM <= hm <= W.ENTRY_TO and W.WIN[0] <= c.day.iat[i] <= W.WIN[1]:
                    out.add((c.start.iat[i], side))
    return out


def main():
    RES.mkdir(exist_ok=True)
    spot = W.load_spot()
    sp = W.Spot(spot)
    # K2: independent state machine vs engine
    bad2 = 0
    for name in ("A primary (5-minute)", "B 3-minute candles", "E equal-low tolerance 0.08%", "D equal-low tolerance 0.02%"):
        P = dict(W.PRIMARY, **St.VARIANTS[name])
        c = W.candles(spot, P["tf"])
        S = W.setups(c, P)
        eng = {(r.entry_ts, int(r.side)) for r in S.itertuples()}
        ind = scan_entries(c, P)
        bad2 += len(eng ^ ind)
        p(f"K2 {name}: engine {len(eng)} setups, state machine {len(ind)}, differences {len(eng ^ ind)}")
    # K1: look-ahead, data cut at random minutes
    P = W.PRIMARY
    S_full = W.setups(W.candles(spot, P["tf"]), P)
    rng = np.random.default_rng(3)
    win_ts = spot.ts[(spot.day >= W.WIN[0]) & (spot.day <= W.WIN[1])].to_numpy()
    cuts = sorted(pd.Timestamp(x) for x in rng.choice(win_ts, 12, replace=False))
    cuts += [pd.Timestamp(e) for e in S_full.entry_ts.iloc[::3]]          # cuts exactly at entry instants too
    bad1 = 0
    for x in cuts:
        Sc = W.setups(W.candles(spot[spot.ts < x], P["tf"]), P)
        a = {(r.entry_ts, int(r.side)) for r in S_full.itertuples() if r.entry_ts < x}
        b = {(r.entry_ts, int(r.side)) for r in Sc.itertuples() if r.entry_ts < x}
        bad1 += len(a ^ b)
    p(f"K1 data cut at {len(cuts)} instants (12 random, the rest at entry instants): differences {bad1}")
    # K3 hand checks, K4 charges, K5 limits
    opt = St.load_options()
    exps = sorted({pd.Timestamp(e) for e in (W.DD / "expiries.txt").read_text().split()} | {pd.Timestamp("2026-12-15")})
    T = W.option_trades(W.index_trades(S_full, sp, P), opt, exps, P)
    c = W.candles(spot, P["tf"])
    for side in (1, -1):
        sel = T[(T.side == side) & ~T.missing.astype(bool)]
        if not len(sel):
            p(f"K3 side {side}: none")
            continue
        r = sel.iloc[0]
        s = S_full[(S_full.entry_ts == r.entry_ts) & (S_full.side == side)].iloc[0]
        p(f"\nK3 {'CALL' if side == 1 else 'PUT'} {r.entry_ts}: equal lows/highs at candles {c.start.iat[int(s.a)]} and "
          f"{c.start.iat[int(s.b)]} level {s.level * side if side == 1 else -s.level:.2f}; sweep {c.start.iat[int(s.s)]}; "
          f"armed {c.start.iat[int(s.arm)]}; retest {c.start.iat[int(s.r)]}; trigger {c.start.iat[int(s.t)]}")
        p(f"  Nifty entry {r.entry:.2f} stop {r.stop:.2f} target {r.target:.2f} risk {r.risk:.2f}; exit {r.exit_idx:.2f} "
          f"({r.kind}) at {r.exit_ts}; {r.strike:.0f} {r.type} exp {r.expiry.date()}: option {r.opt_entry:.2f} -> "
          f"{r.opt_exit:.2f}; qty {r.qty}; gross {r.gross:,.2f} charges {r.charges:,.2f} net {r.net:,.2f}")
        w = c.iloc[int(s.s) - 1:int(s.t) + 2][["start", "open", "high", "low", "close", "e9", "e15"]]
        p(w.to_string(index=False, float_format=lambda v: f"{v:.2f}"))
    r = T[~T.missing.astype(bool)].iloc[0]
    buy, sell = r.buy * r.qty, r.sell * r.qty
    brk, ex_, se = 40.0, 0.0003503 * (buy + sell), 0.000001 * (buy + sell)
    hand = brk + 0.0015 * sell + ex_ + se + 0.00003 * buy + 0.18 * (brk + ex_ + se)
    p(f"\nK4 charges {r.entry_ts}: hand {hand:.4f} engine {r.charges:.4f}")
    k4 = abs(hand - r.charges) < 1e-6
    TT = T.sort_values("entry_ts")
    overlap = int((TT.entry_ts.iloc[1:].to_numpy() <= TT.exit_ts.iloc[:-1].to_numpy()).sum())
    hm = TT.entry_ts.dt.hour * 100 + TT.entry_ts.dt.minute
    p(f"K5 overlapping positions {overlap}; entries outside 09:30-14:30 {int(((hm < 930) | (hm > 1430)).sum())}; "
      f"missing option prices {int(T.missing.astype(bool).sum())}")
    p("summary:", dict(K1=bad1 == 0, K2=bad2 == 0, K4=k4, K5=overlap == 0))
    (RES / "checks_output.txt").write_text("\n".join(OUT) + "\n")


if __name__ == "__main__":
    main()
