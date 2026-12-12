"""Checks for the VWAP + 10 EMA pullback study.

    python check_v10.py data   -> data coverage only (no trade simulated), results/data_check.txt
    python check_v10.py        -> K1..K5 (after the pre-registration is committed)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_v10 as E  # noqa: E402

RES = HERE / "results"
OUT = []


def p(*a):
    s = " ".join(str(x) for x in a)
    OUT.append(s)
    print(s, flush=True)


def data_checks():
    raw = pd.read_parquet(E.DD / "bars_5m.parquet")
    p("rows", len(raw), "instruments", raw.sym.nunique(), "from", raw.ts.min(), "to", raw.ts.max())
    b = E.load_bars()
    p("regular-session rows (09:15-15:25):", len(b), "| dropped outside-session rows:", len(raw) - len(b))
    rows = []
    for s, g in b.groupby("sym"):
        per_day = g.groupby("date").size()
        dup = int(g.duplicated("ts").sum())
        bad = int(((g[["open", "high", "low", "close"]] <= 0).any(axis=1) | (g.high < g.low)).sum())
        zero_vol = float((g.volume <= 0).mean()) if g.kind.iat[0] == "stock" else np.nan
        d = g.groupby("date").agg(o=("open", "first"), c=("close", "last"), v=("volume", "sum"))
        jumps = d.index[((d.o / d.c.shift(1) - 1).abs() >= E.JUMP)].strftime("%Y-%m-%d").tolist()
        rows.append(dict(sym=s, kind=g.kind.iat[0], days=len(per_day), full_days=int((per_day == 75).sum()),
                         short_days=int((per_day < 75).sum()), min_bars=int(per_day.min()), dup=dup, bad_bars=bad,
                         zero_volume_share=zero_vol, median_close=float(g.close.median()),
                         min_close=float(d.c.min()), median_day_volume=float(d.v.median()),
                         min_day_volume=float(d.v.min()), jumps=";".join(jumps)))
    dc = pd.DataFrame(rows)
    RES.mkdir(exist_ok=True)
    dc.to_csv(RES / "data_check.csv", index=False)
    pd.set_option("display.width", 250)
    p(dc.to_string(index=False))
    cal = sorted(b[b.sym == "Nifty 50"].date.unique())
    p("Nifty 50 sessions:", len(cal), "first", pd.Timestamp(cal[0]).date(), "last", pd.Timestamp(cal[-1]).date())
    st = b[b.kind == "stock"]
    miss = {s: len(set(cal) - set(g.date.unique())) for s, g in st.groupby("sym")}
    p("stock sessions missing against the Nifty calendar:", {k: v for k, v in miss.items() if v})
    S = {s: E.prep_stock(b[b.sym == s]) for s in E.ORDER}
    scr = {s: float(g.groupby("date").screen.first().mean()) for s, g in S.items()}
    p("share of days passing the screen (prev close >= 200, prev volume >= 3 lakh):",
      {k: round(v, 3) for k, v in scr.items()})
    (RES / "data_check.txt").write_text("\n".join(OUT) + "\n")


# ---------------------------------------------------------------- K1..K5
def slow_signals(g: pd.DataFrame, p_: dict) -> set:
    """Independent row-by-row signal detection with plain pandas lookups."""
    out = set()
    rows = g.reset_index(drop=True)
    for t in range(1, len(rows)):
        r, q = rows.iloc[t], rows.iloc[t - 1]
        if r.date != q.date or not (E.SIG_FROM <= r.hm <= p_["sig_to"]) or r.jump or r.special or r.date < E.START:
            continue
        touch = (q.low <= q.ema <= q.high)
        if r.close > r.open and q.close < q.open and r.open <= q.close and r.close >= q.open and touch \
                and r.close > r.vwap and r.struct == 1 and r.sector_chg > 0:
            out.add((t, 1))
        if r.close < r.open and q.close > q.open and r.open >= q.close and r.close <= q.open and touch \
                and r.close < r.vwap and r.struct == -1 and r.sector_chg < 0:
            out.add((t, -1))
    return out


def slow_exit(g, i, side, stop, entry, target, slip):
    """Independent exit walk: returns (exit price, kind)."""
    day = g.date.iat[i]
    rows = g[(g.date == day)].reset_index()
    pos = int(np.flatnonzero(rows["index"].to_numpy() == g.index[i + 1])[0])
    for k in range(pos, len(rows)):
        r = rows.iloc[k]
        if k > pos:
            if side == 1 and r.open <= stop or side == -1 and r.open >= stop:
                return r.open * (1 - side * slip), "stop"
            if side == 1 and r.open >= target or side == -1 and r.open <= target:
                return r.open, "target"
        if side == 1 and r.low <= stop or side == -1 and r.high >= stop:
            return stop * (1 - side * slip), "stop"
        if side == 1 and r.high >= target or side == -1 and r.low <= target:
            return target, "target"
        if r.hm >= E.SQ_HM:
            return r.close * (1 - side * slip), "eod"
    return rows.iloc[-1].close * (1 - side * slip), "eod"


def main():
    P = E.PRIMARY
    S = E.prepare()
    # K5 sanity on indicators
    bad_vwap = sum(int(((g.vwap < g.groupby("date").low.transform("min") - 1e-9) |
                        (g.vwap > g.groupby("date").high.transform("max") + 1e-9)).sum()) for g in S.values())
    p("K5a VWAP outside the day's range so far:", bad_vwap)
    # K2 independent signals on 4 stocks
    mism = 0
    for s in ("BAJFINANCE", "TRENT", "DIXON", "DLF"):
        g = S[s]
        fast = {(int(r.i), int(r.side)) for r in E.signals(g, P).itertuples()}
        slow = slow_signals(g, P)
        mism += len(fast ^ slow)
        p(f"K2 signals {s}: engine {len(fast)}, row-by-row {len(slow)}, differences {len(fast ^ slow)}")
    cand = E.candidates(S, P)
    T, daily = E.portfolio(cand, P)
    # K2 exits
    bad_exit = 0
    for r in cand.sample(min(300, len(cand)), random_state=1).itertuples():
        g = S[r.sym]
        px, kind = slow_exit(g, int(r.i), int(r.side), r.stop, r.entry, r.target, P["slip"])
        bad_exit += int(not (np.isclose(px, r.exit) and kind == r.kind))
    p(f"K2 exits: 300 random candidates re-walked row by row, mismatches {bad_exit}")
    # K1 look-ahead: cut the data at 20 random candles, recompute, compare signals at the cut
    b = E.load_bars()
    rng = np.random.default_rng(7)
    bad1 = 0
    for _ in range(20):
        s = E.ORDER[rng.integers(len(E.ORDER))]
        g = S[s]
        k = int(rng.integers(5000, len(g) - 10))
        cut_ts = g.ts.iat[k]
        bc = b[b.ts <= cut_ts]
        Sc = E.prepare(bc)
        gc = Sc[s]
        f_full = {(int(r.i), int(r.side)) for r in E.signals(g, P).itertuples() if r.i == k}
        f_cut = {(int(r.i), int(r.side)) for r in E.signals(gc, P).itertuples() if r.i == k}
        cols = ["vwap", "ema", "struct", "sector_chg", "breadth"]
        same_ind = np.allclose(g.loc[k, cols].to_numpy(float), gc.loc[k, cols].to_numpy(float), equal_nan=True)
        bad1 += int(f_full != f_cut or not same_ind)
    p(f"K1 data cut at 20 random candles: mismatches in signals or indicators {bad1}")
    # K3 hand checks
    for label, sel in (("VWAP-stop long", T[(T.side == 1) & ~T.far]), ("engulfing-stop short", T[(T.side == -1) & T.far]),
                       ("square-off", T[T.kind == "eod"])):
        if not len(sel):
            p(f"K3 {label}: none")
            continue
        r = sel.iloc[len(sel) // 2]
        g = S[r.sym]
        w = g.iloc[int(r.i) - 1:int(r.i) + 2][["ts", "open", "high", "low", "close", "vwap", "ema", "struct",
                                                "sector_chg"]]
        p(f"\nK3 {label}: {r.sym} side {r.side} signal {g.ts.iat[int(r.i)]} entry {r.entry:.2f} stop {r.stop:.2f} "
          f"target {r.target:.2f} exit {r.exit:.2f} ({r.kind}) at {r.exit_ts}; qty {r.qty} half {r.half_final}; "
          f"gross {r.gross:,.2f} cost {r.cost:,.2f} net {r.net:,.2f} net R {r.net_r:.3f}")
        p(w.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    # K4 charges by hand for one trade
    r = T.iloc[0]
    buy = (r.entry if r.side == 1 else r.exit) * r.qty
    sell = (r.exit if r.side == 1 else r.entry) * r.qty
    brk = 40.0
    ex_ = 0.0000297 * (buy + sell)
    se = 0.000001 * (buy + sell)
    hand = brk + 0.00025 * sell + ex_ + se + 0.00003 * buy + 0.18 * (brk + ex_ + se)
    p(f"\nK4 charges {r.sym} {r.date.date()}: hand {hand:.4f} engine {r.cost:.4f}")
    k4_ok = abs(hand - r.cost) < 1e-6
    # K5 account limits
    ev = []
    for r in T.itertuples():
        ev += [(r.entry_ts, 1), (r.exit_ts + pd.Timedelta(minutes=4, seconds=59), -1)]
    ev.sort(key=lambda x: (x[0], -x[1]))
    cur = mx = 0
    for _, d in ev:
        cur += d
        mx = max(mx, cur)
    per_day = T.groupby("date").size().max()
    hm_bad = int(((T.entry_ts.dt.hour * 100 + T.entry_ts.dt.minute) > 1430).sum() +
                 ((T.entry_ts.dt.hour * 100 + T.entry_ts.dt.minute) < 930).sum())
    p(f"K5b max positions open at once (counting an exit candle as still open): {mx}; max entries in a day "
      f"{per_day}; entries outside 09:30-14:30: {hm_bad}")
    p("summary:", dict(K1=bad1 == 0, K2=(mism == 0 and bad_exit == 0), K4=k4_ok,
                       K5=(bad_vwap == 0 and per_day <= 4 and hm_bad == 0)))
    (RES / "checks_output.txt").write_text("\n".join(OUT) + "\n")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "data":
        data_checks()
    else:
        main()
