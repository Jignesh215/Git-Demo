"""Post-hoc descriptions for the report (not pre-registered; labelled as such). Run from the repository root after
study_ra.py:  python research/rsi_adx/posthoc_ra.py > research/rsi_adx/results/posthoc_output.txt
1. How often RSI is at or past 70 (30) when ADX crosses below 25: is the image's RSI condition doing anything?
2. Does ADX fall during big declines, as the image's chart shows? ADX by the size of the move over the last 20 days,
   and ADX 20 days after the short signals that were followed by a fall of 10 % or more.
3. The direction of the trend that weakened (+DI above or below -DI at the signal): short trades split by it.
4. Time in the market of each equal-slice portfolio, and the break-even win rate at a 2R target after costs.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_ra as X  # noqa: E402

RES = HERE / "results"
COST = {"T1": 0.001, "T2": 0.001}


def di(d, n=14):
    """+DI and -DI with the engine's Wilder smoothing (same formulas as engine_ra.adx)."""
    H, L, C = (d[c].to_numpy(float) for c in ("high", "low", "close"))
    Hp, Lp, Cp = np.r_[np.nan, H[:-1]], np.r_[np.nan, L[:-1]], np.r_[np.nan, C[:-1]]
    tr = np.nanmax(np.vstack([H - L, np.abs(H - Cp), np.abs(L - Cp)]), axis=0)
    upm, dnm = H - Hp, Lp - L
    pdm = np.where((upm > dnm) & (upm > 0), upm, 0.0)
    ndm = np.where((dnm > upm) & (dnm > 0), dnm, 0.0)
    pdm[0] = ndm[0] = 0.0
    atr = X.wilder(tr, n)
    with np.errstate(divide="ignore", invalid="ignore"):  # a flat first candle has no range
        return 100 * X.wilder(pdm, n) / atr, 100 * X.wilder(ndm, n) / atr


def pct(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x * 100:+.{d}f}%"


def main():
    cal, uni = X.EM.calendar(), X.EM.core.load_universe()
    frames = {"T1": {s["sym"]: f for s in uni["stocks"] if (f := X.frame("T1", s["sym"], cal, uni)) is not None},
              "T2": {s: X.frame("T2", s) for s in X.VP.KEYS}}
    tr = pd.read_parquet(RES / "trades_all.parquet")
    tr = tr[(tr.universe == "stocks") & (tr.arm == "R1") & (tr["mode"] == "X1")]

    # 1. RSI at the ADX cross
    print("1. RSI on the candle where ADX crosses below 25 (every cross in the window, stocks):")
    rsi_rows = []
    for tf, fr in frames.items():
        vals = np.concatenate([d.rsi.to_numpy()[X.signals(d, tf, -1, "R0")] for d in fr.values()])
        rsi_rows.append(dict(tf=tf, crosses=len(vals), share_ge70=(vals >= 70).mean(), share_le30=(vals <= 30).mean(),
                             p05=np.percentile(vals, 5), median=np.median(vals), p95=np.percentile(vals, 95),
                             max=vals.max(), min=vals.min()))
        r = rsi_rows[-1]
        print(f"   {tf}: {r['crosses']} crosses; RSI at or above 70 in {r['share_ge70']:.2%}, at or below 30 in "
              f"{r['share_le30']:.2%}; median {r['median']:.1f}, 5-95 % {r['p05']:.1f}..{r['p95']:.1f}, range "
              f"{r['min']:.1f}..{r['max']:.1f}")
    pd.DataFrame(rsi_rows).to_csv(RES / "posthoc_rsi_at_cross.csv", index=False)

    # 2. ADX and the size of the move (daily stocks)
    edges = [-np.inf, -0.15, -0.10, -0.05, 0.0, 0.05, 0.10, 0.15, np.inf]
    labels = ["below -15%", "-15 to -10%", "-10 to -5%", "-5 to 0%", "0 to +5%", "+5 to +10%", "+10 to +15%",
              "above +15%"]
    parts = []
    for sym, d in frames["T1"].items():
        c = d.close.to_numpy(float)
        ret = np.r_[np.full(20, np.nan), c[20:] / c[:-20] - 1]
        w = (d.ts >= X.WIN_START).to_numpy() & np.isfinite(ret) & np.isfinite(d.adx.to_numpy())
        parts.append(pd.DataFrame(dict(ret=ret[w], adx=d.adx.to_numpy()[w])))
    allx = pd.concat(parts)
    allx["bucket"] = pd.cut(allx.ret, edges, labels=labels)
    u = allx.groupby("bucket", observed=True).adx.agg(["size", "median", lambda v: (v > 25).mean()])
    u.columns = ["days", "median_adx", "share_above_25"]
    u.to_csv(RES / "posthoc_adx_by_move.csv")
    print("\n2. ADX(14) by the stock's move over the previous 20 days (210 stocks, every day of the window):")
    for b, r in u.iterrows():
        print(f"   {b:12s} {int(r.days):6d} days  median ADX {r.median_adx:5.1f}  ADX above 25 on {r.share_above_25:.0%}")
    fw = []
    for sym, d in frames["T1"].items():
        c, a = d.close.to_numpy(float), d.adx.to_numpy()
        for t in X.signals(d, "T1", -1, "R1"):
            if t + 20 <= d.attrs["iend"]:
                fw.append((c[t + 20] / c[t] - 1, a[t], a[t + 20], np.nanmax(a[t + 1:t + 21])))
    fw = pd.DataFrame(fw, columns=["ret20", "adx0", "adx20", "adx_max"])
    big = fw[fw.ret20 <= -0.10]
    print(f"   Short signals (R1) followed by a fall of 10 % or more within 20 days: {len(big)} of {len(fw)}. ADX was "
          f"higher 20 days later in {(big.adx20 > big.adx0).mean():.0%} of them and went back above 25 at some point "
          f"in {(big.adx_max > 25).mean():.0%} (median ADX {big.adx0.median():.1f} at the signal, "
          f"{big.adx20.median():.1f} 20 days later).")
    fw.to_csv(RES / "posthoc_after_short_signals.csv", index=False)

    # 3. direction of the trend that weakened
    print("\n3. Short trades (R1, X1) by the trend that weakened (post-hoc split):")
    rows = []
    for tf, fr in frames.items():
        t = tr[(tr.tf == tf) & (tr.side == -1)].copy()
        up = np.zeros(len(t), bool)
        for sym, g in t.groupby("sym"):
            p, m = di(fr[sym])
            i = g.entry_i.to_numpy() - 1
            up[np.flatnonzero(t.sym.to_numpy() == sym)] = p[i] > m[i]
        t["was_up"] = up
        for flag, name in ((True, "uptrend fading (+DI above -DI)"), (False, "downtrend fading (-DI above +DI)")):
            g = t[t.was_up == flag]
            lo, hi = X.month_boot(g.net.to_numpy(), g.month.to_numpy())
            rows.append(dict(tf=tf, trend=name, trades=len(g), win=(g.net > 0).mean(), mean_gross=g.gross.mean(),
                             mean_net=g.net.mean(), ci_lo=lo, ci_hi=hi))
            print(f"   {tf} {name:33s} trades {len(g):5d}  win {(g.net > 0).mean():.0%}  gross {pct(g.gross.mean())}  "
                  f"net {pct(g.net.mean())} [{pct(lo)}, {pct(hi)}]")
        a, b = t[t.was_up], t[~t.was_up]
        d_, lo, hi = X.diff_boot(a, b)
        print(f"   {tf} difference (uptrend fading minus downtrend fading): {pct(d_)} [{pct(lo)}, {pct(hi)}]")
    pd.DataFrame(rows).to_csv(RES / "posthoc_trend_split.csv", index=False)

    # 4. time in the market, and the win rate a 2R target needs after costs
    print("\n4. Time in the market (equal-slice portfolios, R1 X1) and the break-even win rate:")
    rows = []
    for tf, fr in frames.items():
        days = len(X.EM.window(cal))
        for side in (-1, 1):
            t = tr[(tr.tf == tf) & (tr.side == side)]
            held = (t.bars + 1).sum()
            exp = held / (len(fr) * days * (1 if tf == "T1" else 6))
            c = COST[tf] / t.risk_pct.median()
            need = (1 + c) / 3
            rows.append(dict(tf=tf, side=side, exposure=exp, cost_in_R=c, breakeven_win=need,
                             win=(t.gross > 0).mean()))
            print(f"   {tf} {('short', 'long')[side == 1]:5s} money at work {exp:.1%} of the time; cost = "
                  f"{c:.2f} R at the median stop; a 2R target then needs a win rate of about {need:.0%} "
                  f"(actual {(t.gross > 0).mean():.0%})")
    pd.DataFrame(rows).to_csv(RES / "posthoc_exposure.csv", index=False)


if __name__ == "__main__":
    main()
