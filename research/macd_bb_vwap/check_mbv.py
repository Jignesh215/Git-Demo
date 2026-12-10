"""Checks K1-K5 of PREREGISTRATION.md section 8. Run from the repository root:
    python research/macd_bb_vwap/check_mbv.py > research/macd_bb_vwap/results/checks_output.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_mbv as X  # noqa: E402


def ema_loop(x, span):
    a, out, e = 2 / (span + 1), [], x[0]
    for v in x:
        e = a * v + (1 - a) * e
        out.append(e)
    return np.array(out)


def synth(closes, mids, vwaps, macd, sig):
    n = len(closes)
    d = pd.DataFrame(dict(open=closes, high=np.array(closes) + 1, low=np.array(closes) - 1, close=closes,
                          volume=1.0, mid=mids, mid_ema=mids, vwap=vwaps, macd=macd, sig=sig), dtype=float)
    d["ts"] = pd.date_range("2025-03-03 10:00", periods=n, freq="5min")
    d["day"] = d.ts.dt.normalize()
    d["hm"] = d.ts.dt.hour * 100 + d.ts.dt.minute
    d["open"] = d.close.shift(1).fillna(d.close.iloc[0]) + 0.5
    return d


def main():
    rng = np.random.default_rng(13)
    out = []

    # K1 indicators vs loops
    worst = 0.0
    for d in (X.stock_frame("INFY"), X.futures_frame("BANKNIFTY")):
        seg = d.iloc[-3000:].reset_index(drop=True) if "contract" not in d else d[d.contract == d.contract.iloc[-1]]
        full = d if "contract" not in d else X.add_indicators(X._prep(pd.read_parquet(
            X.DM / f"BANKNIFTY_{d.contract.iloc[-1]}.parquet")[["ts", "open", "high", "low", "close", "volume"]], None))
        c = full.close.to_numpy()
        m = ema_loop(c, 12) - ema_loop(c, 26)
        s = ema_loop(m, 9)
        sma = pd.Series([np.mean(c[i - 19:i + 1]) if i >= 19 else np.nan for i in range(len(c))])
        worst = max(worst, float(np.nanmax(np.abs(m - full.macd.to_numpy()))), float(np.nanmax(np.abs(s - full.sig.to_numpy()))),
                    float(np.nanmax(np.abs(sma.to_numpy() - full.mid.to_numpy()))))
        for day in rng.choice(full.day.unique()[-20:], 3, replace=False):
            g = full[full.day == day]
            tp = ((g.high + g.low + g.close) / 3).to_numpy()
            v = g.volume.to_numpy()
            ref = np.cumsum(tp * v) / np.cumsum(v)
            worst = max(worst, float(np.nanmax(np.abs(ref - g.vwap.to_numpy()))))
        del seg
    out.append(("K1", worst < 1e-6, f"MACD, signal line, 20-bar middle band and session VWAP vs loops (INFY, a Bank Nifty "
                f"contract): max abs diff {worst:.1e}"))

    # K2 futures mapping
    bad2, n2 = 0, 0
    for name in ("NIFTY", "BANKNIFTY"):
        f = X.futures_frame(name)
        exps = sorted(p.stem.split("_", 1)[1] for p in X.DM.glob(f"{name}_*.parquet"))
        exps = [e for e in exps if (name, e) not in X.NO_DATA]
        for day, g in f.groupby("day"):
            n2 += 1
            want = min(e for e in exps if e > day.strftime("%Y-%m-%d"))
            bad2 += int(g.contract.nunique() != 1 or g.contract.iloc[0] != want)
        for i in rng.integers(0, len(f), 20):
            r = f.iloc[i]
            raw = pd.read_parquet(X.DM / f"{name}_{r.contract}.parquet")
            raw["ts"] = pd.to_datetime(raw.ts).dt.tz_localize(None)
            rr = raw[raw.ts == r.ts].iloc[0]
            bad2 += int(not np.allclose([rr.open, rr.high, rr.low, rr.close], [r.open, r.high, r.low, r.close]))
    out.append(("K2", bad2 == 0, f"front-month mapping: {n2} index-sessions each use one contract, the nearest expiry after "
                f"the session (apart from the two missing ones); 40 random bars equal the raw contract files: {bad2} errors"))

    # K3 truncation
    bad3, n3 = 0, 0
    for sym, kind in (("RELIANCE", "stock"), ("ICICIBANK", "stock"), ("NIFTY", "fut")):
        full = X.stock_frame(sym) if kind == "stock" else X.futures_frame(sym)
        days = full.day[full.ts >= X.WIN_START].unique()
        for _ in range(2):
            cut = pd.Timestamp(rng.choice(days[20:-20])) + pd.Timedelta(hours=11, minutes=5 * int(rng.integers(0, 40)))
            part = X.stock_frame(sym, end=cut) if kind == "stock" else X.futures_frame(sym, end=cut)
            last = part.ts.iloc[-1]
            for side in (1, -1):
                for arm in ("A0", "A1", "A2", "A3"):
                    for mode in ("X1", "X2"):
                        a = X.trades(full, side, arm, mode, 0.001, sym)
                        b = X.trades(part, side, arm, mode, 0.001, sym)
                        ka = [] if not len(a) else list(a[a.exit_ts < last][["entry_ts", "entry", "exit"]].itertuples(index=False))
                        kb = [] if not len(b) else list(b[b.exit_ts < last][["entry_ts", "entry", "exit"]].itertuples(index=False))
                        n3 += len(ka)
                        bad3 += int(ka != kb)
    out.append(("K3", bad3 == 0, f"trades from data cut at 6 random times (2 stocks, Nifty futures; 4 arms, 2 exits, "
                f"both sides) equal the full-data trades that ended before the cut: {n3} compared, {bad3} mismatches"))

    # K4 exits on hand-built sequences (entry at bar 1's open, long)
    cases = []
    base = dict(mids=[90] * 6, vwaps=[80] * 6, macd=[1, 2, 3, 4, 5, 6], sig=[0, 1, 2, 3, 4, 5])
    d = synth([100, 101, 89, 102, 103, 104], **base)  # bar 2 closes below the middle band (90)
    px, xi, why = X.exit_fill(d, np.array([1]), X.next_exit(d, 1, "X1"), X.day_last(d))
    cases.append(("close below the middle band: exit next open", xi[0] == 3 and why[0] == "signal" and px[0] == d.open.iat[3]))
    px, xi, why = X.exit_fill(d, np.array([1]), X.next_exit(d, 1, "X2"), X.day_last(d))
    cases.append(("X2 ignores the middle band", why[0] == "time" and xi[0] == 5 and px[0] == 104))
    d = synth([100, 101, 95, 102, 103, 104], mids=[90] * 6, vwaps=[80, 80, 96, 80, 80, 80], macd=base["macd"], sig=base["sig"])
    px, xi, why = X.exit_fill(d, np.array([1]), X.next_exit(d, 1, "X2"), X.day_last(d))
    cases.append(("close below VWAP: exit next open", xi[0] == 3 and why[0] == "signal"))
    d = synth([100, 101, 102, 103, 104, 105], mids=[90] * 6, vwaps=[80] * 6, macd=[1, 2, 3, 2, 1, 0], sig=[0, 1, 2, 2.5, 2, 1])
    px, xi, why = X.exit_fill(d, np.array([1]), X.next_exit(d, 1, "X1"), X.day_last(d))
    cases.append(("MACD bearish crossover: exit next open", xi[0] == 4 and why[0] == "signal"))
    d = synth([100, 101, 102, 103, 104, 105], **base)
    px, xi, why = X.exit_fill(d, np.array([1]), X.next_exit(d, 1, "X1"), X.day_last(d))
    cases.append(("no exit signal: last close of the session", why[0] == "time" and px[0] == 105))
    out.append(("K4", all(ok for _, ok in cases), "; ".join(f"{n} {'ok' if ok else 'WRONG'}" for n, ok in cases)))

    # K5 listings
    lines = []
    for name, d, cost in (("RELIANCE", X.stock_frame("RELIANCE"), 0.001), ("NIFTY futures", X.futures_frame("NIFTY"), 0.0005)):
        t = X.trades(d, 1, "A3", "X1", cost, name)
        lines.append(f"{name} A3 long X1: first 3 of {len(t)} trades")
        for r in t.head(3).itertuples():
            a, b = d.iloc[r.entry_i - 2], d.iloc[r.entry_i - 1]
            lines.append(f"  signal {b.ts}: MACD {a.macd:.3f}->{b.macd:.3f} vs signal {a.sig:.3f}->{b.sig:.3f} | candle O "
                         f"{b.open:.2f} C {b.close:.2f} | middle {b.mid:.2f} | VWAP {b.vwap:.2f}")
            x = d.iloc[r.exit_i - 1] if r.reason == "signal" else d.iloc[r.exit_i]
            lines.append(f"    entry {r.entry_ts} at {r.entry:.2f}; exit {r.exit_ts} at {r.exit:.2f} ({r.reason}; bar before "
                         f"exit: close {x.close:.2f}, middle {x.mid:.2f}, VWAP {x.vwap:.2f}, MACD {x.macd:.3f} vs {x.sig:.3f}), "
                         f"net {r.net:+.3%}")
    out.append(("K5", True, "trade listings printed below for a manual check"))

    print("MACD + Bollinger + VWAP checks\n")
    for k, ok, msg in out:
        print(f"{'PASS' if ok else 'FAIL'}  {k} {msg}")
    print(f"\n{sum(ok for _, ok, _ in out)} of {len(out)} checks passed.\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
