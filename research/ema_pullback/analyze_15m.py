"""Diagnostics, pass/fail and charts for the 15-minute intraday study."""
import sys, warnings
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates

warnings.filterwarnings("ignore")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 200)
TF = sys.argv[sys.argv.index("--tf") + 1] if "--tf" in sys.argv else "15m"
TFL = {"15m": "15-minute", "5m": "5-minute"}[TF]
HERE = Path(__file__).resolve().parent; RES = HERE / f"results_{TF}"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
g = pd.read_csv(RES / f"grid_{TF}.csv"); dr = pd.read_pickle(RES / f"daily_returns_{TF}.pkl"); nulls = pd.read_pickle(RES / f"nulls_{TF}.pkl")
P = lambda x: f"{x:.3%}"

cols = ["univ", "entry", "exit", "N", "TradesPerDay", "WinRate", "AvgWin", "AvgLoss", "Expectancy", "CI_lo", "CI_hi", "PF",
        "Pctile_vs_null", "Null_mean", "CAGR", "Sharpe", "MaxDD", "AvgBars", "Worst"]
print(g[[c for c in cols if c in g]].to_string(index=False, float_format=lambda x: f"{x:.4f}"))

print("\n=== Pre-registered pass criteria: primary ANY x X1 (long) ===")
for u in ["IDX", "STK"]:
    s = g[(g.univ == u) & (g.entry == "ANY") & (g.exit == "X1")].iloc[0]
    st = g[(g.univ == u) & (g.entry == "ANY@stress") & (g.exit == "X1")].iloc[0]
    yr = dr[(u, "ANY", "X1")]; yr = (1 + yr).groupby(yr.index.year).prod() - 1
    c = [s.CI_lo > 0, s.Pctile_vs_null >= 0.95, st.Expectancy > 0, (yr > 0).sum() >= 3]
    print(f"{u}: C1 CI>0={c[0]} ({P(s.CI_lo)},{P(s.CI_hi)}) | C2 pct={s.Pctile_vs_null:.2f}->{c[1]} | C3 stress exp {P(st.Expectancy)}->{c[2]} | "
          f"C4 positive years {(yr>0).sum()}/5 -> {c[3]} | VERDICT {'PASS' if all(c) else 'FAIL'}")
cells = g[g.entry.isin(["ANY", "T20", "T50", "T100"])]
print(f"Long grid cells (8 per universe, 16 total): CI>0: {(cells.CI_lo>0).sum()}, beat null 95%: {(cells.Pctile_vs_null>=0.95).sum()}, "
      f"below null 5%: {(cells.Pctile_vs_null<=0.05).sum()}, positive at base cost: {(cells.Expectancy>0).sum()}")

print("\n=== By calendar year (compounded equal-weight sleeve return) ===")
for u in ["IDX", "STK"]:
    out = {}
    for lab, key in [("Long ANYxX1", (u, "ANY", "X1")), ("MirrorShort ANYxX1", (u, "ANY-MirrorShort", "X1")),
                     ("TrendOnly-intraday", (u, "TrendOnly-intraday")), ("AlwaysLong-intraday", (u, "AlwaysLong-intraday"))]:
        r = dr[key]; out[lab] = (1 + r).groupby(r.index.year).prod() - 1
    print(u); print(pd.DataFrame(out).to_string(float_format=lambda x: f"{x:.1%}"))

print("\n=== Primary long ANYxX1: exit mix, time of day ===")
for u in ["IDX", "STK"]:
    T = pd.read_parquet(RES / f"trades_{u}_ANY_X1.parquet")
    T["exit_type"] = T.why.map({1: "stop", 2: "target", 3: "trend", 4: "square-off"})
    m = T.groupby("exit_type").ret.agg(["count", "mean"]); m["share"] = m["count"] / len(T)
    print(f"\n{u} exit mix:\n{m.to_string(float_format=lambda x: f'{x:.4f}')}")
    T["bucket"] = pd.cut(T.entry_hhmm, [929, 1059, 1259, 1445], labels=["09:30-11:00", "11:00-13:00", "13:00-14:45"])
    b = T.groupby("bucket", observed=True).ret.agg(["count", "mean", "std"])
    b["t"] = b["mean"] / (b["std"] / np.sqrt(b["count"]))
    print(f"{u} by entry time:\n{b.to_string(float_format=lambda x: f'{x:.4f}')}")
    T["gross"] = T.ret + (0.0005 if u == "IDX" else 0.0010)
    print(f"{u} gross (pre-cost) expectancy {T.gross.mean():.4%}; avg trade length {T.bars.mean()*15:.0f} min; "
          f"cost as % of gross |move| {(0.0005 if u=='IDX' else 0.001)/T.gross.abs().mean():.0%}")


def style(ax):
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    for s in ["left", "bottom"]:
        ax.spines[s].set_color(AXIS); ax.spines[s].set_linewidth(0.8)
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True); ax.tick_params(colors=INK2, labelsize=9, length=0)


fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), dpi=200)
for ax, u, title in [(axes[0], "IDX", "Nifty + Bank Nifty (index futures costs 0.05 %)"), (axes[1], "STK", "40 large caps (intraday costs 0.10 %)")]:
    series = [("EMA pullback, long (ANY×X1)", (u, "ANY", "X1"), C1), ("Mirrored short", (u, "ANY-MirrorShort", "X1"), C2),
              ("Always long 09:30→15:15", (u, "AlwaysLong-intraday"), C3)]
    ends = []
    for name, key, col in series:
        eq = (1 + dr[key]).cumprod()
        ax.plot(eq.index, eq.values, color=col, lw=2, solid_capstyle="round")
        ax.plot([eq.index[-1]], [eq.iloc[-1]], "o", ms=5, color=col, mec="white", mew=1.5)
        ends.append((eq.iloc[-1], name, eq.index[-1]))
    ends.sort()
    for k, (v, name, x) in enumerate(ends):          # nudge labels apart if ends are close
        ax.annotate(f"{name}  {v:.2f}×", (x, v), xytext=(6, (k - 1) * 9), textcoords="offset points", color=INK, fontsize=8.5, va="center")
    ax.axhline(1, color=AXIS, lw=0.8)
    idx = dr[(u, "ANY", "X1")].index
    ax.set_xticks([pd.Timestamp(f"{y}-01-01") for y in range(2023, 2027)])
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y"))
    span = idx[-1] - idx[0]; ax.set_xlim(idx[0] - span * 0.02, idx[-1] + span * 0.42)
    ax.set_title(title, loc="left", fontsize=11, color=INK); ax.set_ylabel("Growth of ₹1, after costs", color=INK2, fontsize=9)
    style(ax)
fig.suptitle(f"{TFL} EMA 20/50/100 pullback, intraday only (flat by 15:15), Jan-2022 → Dec-2026", x=0.01, ha="left", fontsize=12.5, color=INK)
fig.tight_layout(); fig.savefig(RES / f"equity_{TF}.png", facecolor="white"); plt.close(fig)

fig, axes = plt.subplots(1, 4, figsize=(14, 4.0), dpi=200)
for ax, (u, e, lab) in zip(axes, [("IDX", "ANY", "Indices · long"), ("STK", "ANY", "40 stocks · long"),
                                  ("IDX", "ANY-MirrorShort", "Indices · mirrored short"), ("STK", "ANY-MirrorShort", "40 stocks · mirrored short")]):
    nm = nulls[(u, e, "X1")]; real = g[(g.univ == u) & (g.entry == e) & (g.exit == "X1")].iloc[0].Expectancy
    ax.hist(nm * 100, bins=40, color=C1, alpha=0.85, edgecolor="white", linewidth=0.6); ax.axvline(real * 100, color=C2, lw=2)
    ax.text(0, 1.03, f"Rule: {real:.3%}/trade · beats {(nm < real).mean():.0%} of random runs", transform=ax.transAxes, fontsize=8.3, color=INK2)
    ax.set_title(lab, loc="left", fontsize=10.5, color=INK, pad=20); ax.set_xlabel("Mean net return per trade, %", color=INK2, fontsize=8.5)
    style(ax)
axes[0].set_ylabel("Random-entry runs (of 1,000)", color=INK2, fontsize=8.5)
fig.suptitle(f"{TFL} intraday: does touching the EMA beat random entries in the same trend, same exits and costs?\n"
             "Blue bars: 1,000 random-entry runs · orange line: the EMA-pullback rule (ANY touch, trend exit)", x=0.01, ha="left", fontsize=11.5, color=INK)
fig.tight_layout(); fig.savefig(RES / f"null_{TF}.png", facecolor="white"); plt.close(fig)
print("\ncharts written")
