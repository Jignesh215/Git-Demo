"""Post-study diagnostics, pass/fail table and charts."""
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates
from engine import load, signals, run, daily, perf, X1, XTREND, _run
from study import load_u, COST, TMAX, calibrate_p, HERE, RES

warnings.filterwarnings("ignore")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 200)
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"   # categorical slots 1-3 (validated all-pairs)

g = pd.read_csv(RES / "grid.csv")
fmt = lambda x: f"{x:.2%}" if pd.notna(x) else "-"

# ---------------------------------------------------------------- 1. summary tables
cols = ["univ", "tf", "entry", "exit", "N", "WinRate", "AvgWin", "AvgLoss", "Expectancy", "CI_lo", "CI_hi", "PF",
        "Pctile_vs_null", "Null_mean", "CAGR", "Sharpe", "MaxDD", "Exposure", "AvgBars", "Worst", "CVaR5"]
print(g[[c for c in cols if c in g]].to_string(index=False, float_format=lambda x: f"{x:.4f}"))

# ---------------------------------------------------------------- 2. pre-registered pass/fail
print("\n=== Pre-registered criteria, primary spec ANY x X1 ===")
for (u, tf), sub in g.groupby(["univ", "tf"]):
    s = sub[(sub.entry == "ANY") & (sub.exit == "X1")].iloc[0]
    st = sub[(sub.entry == "ANY@stress") & (sub.exit == "X1")].iloc[0]
    bh = sub[sub.entry == "B&H"].iloc[0]
    c1 = s.CI_lo > 0
    c2 = s.Pctile_vs_null >= 0.95
    c3 = (s.Sharpe >= bh.Sharpe) or (s.Sharpe >= 0.9 * bh.Sharpe and s.MaxDD > 0.7 * bh.MaxDD)
    print(f"{u} {tf}: C1 CI>0={c1} ({fmt(s.CI_lo)},{fmt(s.CI_hi)}) | C2 null pct={s.Pctile_vs_null:.2f} -> {c2} | "
          f"C3 Sharpe {s.Sharpe:.2f} vs B&H {bh.Sharpe:.2f}, MDD {fmt(s.MaxDD)} vs {fmt(bh.MaxDD)} -> {c3} | "
          f"stress exp {fmt(st.Expectancy)}")
cells = g[g.entry.isin(["ANY", "T20", "T50", "T100"])]
print(f"\nAll {len(cells)} grid cells: CI excludes 0 (positive): {(cells.CI_lo > 0).sum()}, "
      f"beat null at 95%: {(cells.Pctile_vs_null >= 0.95).sum()}, both: {((cells.CI_lo > 0) & (cells.Pctile_vs_null >= 0.95)).sum()}, "
      f"below null 5th pct: {(cells.Pctile_vs_null <= 0.05).sum()}")

# ---------------------------------------------------------------- 3. by-year, exit composition
print("\n=== By calendar year (primary ANY x X1): strategy sleeve return vs B&H ===")
dr = pd.read_pickle(RES / "daily_returns.pkl")
for u in ["IDX", "STK"]:
    for tf in ["1H", "1D"]:
        s, b, t = dr[(u, tf, "ANY", "X1")], dr[(u, tf, "BH")], dr[(u, tf, "TrendOnly")]
        y = pd.DataFrame({"Strat": (1 + s).groupby(s.index.year).prod() - 1, "TrendOnly": (1 + t).groupby(t.index.year).prod() - 1,
                          "B&H": (1 + b).groupby(b.index.year).prod() - 1})
        if tf == "1D":
            y = y[y.index >= 2011] if u == "STK" else y
        y["Strat>0"] = y.Strat > 0
        print(f"\n{u} {tf}: strategy positive in {y['Strat>0'].sum()}/{len(y)} years; beats B&H in {(y.Strat > y['B&H']).sum()}/{len(y)}")
        if tf == "1H" or u == "IDX":
            print(y.tail(31).to_string(float_format=lambda x: f"{x:.1%}"))

print("\n=== Exit composition and holding (primary ANY x X1) ===")
for u in ["IDX", "STK"]:
    for tf in ["1H", "1D"]:
        T = pd.read_parquet(RES / f"trades_{u}_{tf}_ANY_X1.parquet")
        data = load_u(u, tf)
        T["stop_px"] = [r.entry - 2 * data[r.sym].atr.values[r.a - 1] for r in T.itertuples()]
        T["stopped"] = T.exit <= T.stop_px + 1e-6
        losers = T[T.ret < 0]
        print(f"{u} {tf}: stopped out {T.stopped.mean():.1%} of trades (avg {T[T.stopped].ret.mean():.2%}); "
              f"trend-exit trades avg {T[~T.stopped].ret.mean():.2%}; same-bar-or-next stops {(T.stopped & (T.bars <= 2)).mean():.1%}")
        print(f"{u} {tf}: N={len(T)}  win%={(T.ret>0).mean():.1%}  median bars={T.bars.median():.0f}  "
              f"top-10% trades' share of total P&L={T.ret.nlargest(max(1,len(T)//10)).sum()/T.ret.sum() if T.ret.sum()!=0 else np.nan:.0%}  "
              f"avg loser={losers.ret.mean():.2%}")

# ---------------------------------------------------------------- 4. sub-periods for long daily index history
print("\n=== Sub-period: IDX 1D, primary vs B&H vs TrendOnly ===")
for lab, a, b_ in [("pre-2011", "1990", "2010-12-31"), ("2011-2026", "2011", "2027")]:
    for name, key in [("Strat ANYxX1", (("IDX", "1D", "ANY", "X1"))), ("TrendOnly", ("IDX", "1D", "TrendOnly")), ("B&H", ("IDX", "1D", "BH"))]:
        r = dr[key]; r = r[(r.index >= a) & (r.index <= b_)]
        p = perf(r); print(f"{lab:10s} {name:13s} CAGR={p['CAGR']:.1%} Sharpe={p['Sharpe']:.2f} MaxDD={p['MaxDD']:.1%}")


# ---------------------------------------------------------------- 5. charts
def style(ax):
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    for s in ["left", "bottom"]:
        ax.spines[s].set_color(AXIS); ax.spines[s].set_linewidth(0.8)
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
    ax.tick_params(colors=INK2, labelsize=9, length=0)


def nifty_curves(tf):
    d = load(str(HERE / "panel" / f"NIFTY_{tf}.parquet"), tf)
    sg = signals(d); start = d.date.iloc[300]
    _, bs = run(d, sg["ANY"], X1, COST["IDX"][0], tmax=TMAX[tf], stack=sg["stack"])
    _, bt = run(d, sg["stack"], XTREND, COST["IDX"][0], stack=sg["stack"])
    bh = d[d.date >= start].groupby("date").close.last().pct_change().fillna(0)
    out = {"Buy & hold": bh, "Trend filter only": daily(bt[bt.index >= start]), "EMA pullback (ANY×X1)": daily(bs[bs.index >= start])}
    return {k: (1 + v).cumprod() for k, v in out.items()}


fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), dpi=200)
for ax, tf, title in [(axes[0], "1D", "NIFTY 50, daily bars, 1996–2026 (log scale)"), (axes[1], "1H", "NIFTY 50, 1-hour bars, 2022–2026")]:
    cur = nifty_curves(tf)
    for (name, eq), col in zip(cur.items(), [C1, C3, C2]):
        ax.plot(eq.index, eq.values, color=col, lw=2, solid_capstyle="round")
        ax.annotate(f"{name}  {eq.iloc[-1]:.2f}×", (eq.index[-1], eq.iloc[-1]), xytext=(6, 0), textcoords="offset points",
                    color=INK, fontsize=8.5, va="center")
        ax.plot([eq.index[-1]], [eq.iloc[-1]], "o", ms=5, color=col, mec="white", mew=1.5)
    if tf == "1D":
        ax.set_yscale("log")
    ax.set_title(title, loc="left", fontsize=11, color=INK)
    ax.set_ylabel("Growth of ₹1 (after costs)", color=INK2, fontsize=9)
    style(ax)
    idx = list(cur.values())[0].index
    years = range(2000, 2026, 5) if tf == "1D" else range(idx[0].year + 1, idx[-1].year + 1)
    ax.set_xticks([pd.Timestamp(f"{y}-01-01") for y in years])
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y"))
    span = idx[-1] - idx[0]
    ax.set_xlim(idx[0] - span * 0.02, idx[-1] + span * 0.34)
fig.suptitle("EMA 20/50/100 pullback vs simply holding, or holding only while the EMAs are stacked", x=0.01, ha="left", fontsize=12.5, color=INK)
fig.tight_layout(); fig.savefig(RES / "equity_nifty.png", facecolor="white"); plt.close(fig)


def null_dist(u, tf, n=1000, seed=11):
    data = load_u(u, tf); allr = [[] for _ in range(n)]; real = []
    for k, (s, d) in enumerate(data.items()):
        sg = signals(d)
        t, _ = run(d, sg["ANY"], X1, COST[u][0], tmax=TMAX[tf], stack=sg["stack"]); real.append(t.ret.values)
        if len(t) == 0:
            continue
        p = calibrate_p(d, sg, X1, COST[u][0], TMAX[tf], len(t), seed + k)
        rng = np.random.default_rng(seed * 1000 + k)
        A = (d.open.values, d.high.values, d.low.values, d.close.values, d.e20.values, d.e50.values, sg["stack"], d.atr.values, sg["stack"])
        for j in range(n):
            tn, _ = _run(*A, rng.random(len(d)), p, X1, 1, 2.0, 4.0, TMAX[tf], COST[u][0]); allr[j].append(tn[:, 4])
    return np.concatenate(real).mean(), np.array([np.concatenate(x).mean() for x in allr])


fig, axes = plt.subplots(1, 4, figsize=(14, 4.0), dpi=200, sharey=False)
for ax, (u, tf, lab) in zip(axes, [("IDX", "1H", "Indices · 1H"), ("STK", "1H", "40 stocks · 1H"), ("IDX", "1D", "Indices · 1D"), ("STK", "1D", "40 stocks · 1D")]):
    real, nm = null_dist(u, tf)
    ax.hist(nm * 100, bins=40, color=C1, alpha=0.85, edgecolor="white", linewidth=0.6)
    ax.axvline(real * 100, color=C2, lw=2)
    pct = (nm < real).mean()
    ax.text(0, 1.03, f"Pullback: {real:.2%}/trade · beats {pct:.0%} of random runs", transform=ax.transAxes, fontsize=8.5, color=INK2)
    ax.set_title(lab, loc="left", fontsize=10.5, color=INK, pad=20); ax.set_xlabel("Mean net return per trade, %", color=INK2, fontsize=8.5)
    style(ax)
axes[0].set_ylabel("Random-entry runs (of 1,000)", color=INK2, fontsize=8.5)
fig.suptitle("Does touching the EMA beat random entries taken in the same uptrend, with the same exits and costs?\n"
             "Blue bars: 1,000 random-entry runs · orange line: the EMA-pullback rule (ANY touch, trend exit)", x=0.01, ha="left", fontsize=11.5, color=INK)
fig.tight_layout(); fig.savefig(RES / "null_test.png", facecolor="white"); plt.close(fig)
print("\ncharts written")
