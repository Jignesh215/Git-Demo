"""Pass/fail, ablation, information test and charts for the VWAP + estimated-CVD study."""
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

warnings.filterwarnings("ignore")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 300)
HERE = Path(__file__).resolve().parent; RES = HERE / "results"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
BASE = 0.0010
g = pd.read_csv(RES / "grid_cvd.csv"); dr = pd.read_pickle(RES / "daily_returns_cvd.pkl"); Q = pd.read_csv(RES / "info_quintiles.csv")
P = lambda x: f"{x:.3%}"
row = lambda name: g[g.cell == name].iloc[0]
tr = lambda name: pd.read_parquet(RES / f"trades_{name.replace(' ', '_')}.parquet")

cols = ["cell", "N", "WinRate", "AvgWin", "AvgLoss", "PF", "Gross", "Expectancy", "CI_lo", "CI_hi", "Pctile_vs_null", "Null_mean",
        "Stress_net", "YearsPositive", "IS_gross", "OOS_gross", "Sharpe", "MaxDD", "AvgBars", "Worst", "CVaR5"]
print(g[cols].to_string(index=False, float_format=lambda x: f"{x:.5f}"))

PRIMARY = "Long C1 X1"
s = row(PRIMARY); T = tr(PRIMARY)
yr = T.groupby(pd.to_datetime(T.entry_date).dt.year).ret.mean()
c = [s.CI_lo > 0, s.Pctile_vs_null >= 0.95, s.Stress_net > 0, (yr > 0).sum() >= 3]
print(f"\n=== Pre-registered pass criteria: {PRIMARY} ===\nC1 CI>0: ({P(s.CI_lo)}, {P(s.CI_hi)}) -> {c[0]}\n"
      f"C2 pct vs null: {s.Pctile_vs_null:.3f} (null {P(s.Null_mean)}) -> {c[1]}\nC3 stress {P(s.Stress_net)} -> {c[2]}\n"
      f"C4 positive years {(yr>0).sum()}/{len(yr)} -> {c[3]}\nVERDICT: {'PASS' if all(c) else 'FAIL'}")
print(yr.to_string(float_format=lambda x: f"{x:.4%}"))

print("\n=== Primary diagnostics ===")
ndays = 1197
print(f"trades per stock per day: {len(T) / (40 * ndays):.2f}; median hold {T.bars.median()*5:.0f} min; "
      f"exit mix {T.why.map({3: 'VWAP close', 4: '15:15'}).value_counts(normalize=True).round(3).to_dict()}; "
      f"cost / avg |gross| = {BASE / T.gross.abs().mean():.0%}")
ps = T.groupby("sym").ret.mean(); psg = T.groupby("sym").gross.mean()
print(f"stocks positive after costs {(ps>0).sum()}/40; gross above cost {(psg>BASE).sum()}/40; gross positive {(psg>0).sum()}/40")
T["bucket"] = pd.cut(T.entry_hhmm, [929, 1029, 1159, 1329, 1445], labels=["09:30-10:30", "10:30-12:00", "12:00-13:30", "13:30-14:45"])
print(T.groupby("bucket", observed=True).agg(n=("ret", "size"), gross=("gross", "mean"), net=("ret", "mean")).to_string(float_format=lambda x: f"{x:.5f}"))

print("\n=== Information test quintiles (forward gross return, bp) ===")
for per in ["all", "2022-24", "2025-26"]:
    x = Q[Q.period == per].pivot_table(index="quintile", columns=["side", "proxy"], values="fwd_close") * 1e4
    print(f"{per} - to 15:15:\n{x.round(2).to_string()}")
x = Q[Q.period == "all"].pivot_table(index="quintile", columns=["side", "proxy"], values="fwd_x1") * 1e4
print(f"all - to X1 exit:\n{x.round(2).to_string()}")
print(f"largest |quintile mean| to 15:15: {(Q.fwd_close.abs().max()*1e4):.1f} bp; cost to beat: {BASE*1e4:.0f} bp")


def style(ax):
    for s_ in ["top", "right"]:
        ax.spines[s_].set_visible(False)
    for s_ in ["left", "bottom"]:
        ax.spines[s_].set_color(AXIS); ax.spines[s_].set_linewidth(0.8)
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True); ax.tick_params(colors=INK2, labelsize=9, length=0)


# 1. CVD ablation
fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.3), dpi=200, sharey=True)
arms = [("C0", "VWAP breakout,\nno CVD rule"), ("C1", "+ CVD rising\n(BVC, the rule)"), ("C1clv", "+ CVD rising\n(close-location)"),
        ("C1opp", "+ CVD moving\nthe wrong way")]
for ax, side, col in zip(axes, ["Long", "Short"], [C1, C2]):
    rr = [row(f"{side} {a} X1") for a, _ in arms]; x = np.arange(len(arms))
    net = np.array([r.Expectancy for r in rr]); lo = np.array([r.CI_lo for r in rr]); hi = np.array([r.CI_hi for r in rr])
    ax.errorbar(x, net * 1e4, yerr=[(net - lo) * 1e4, (hi - net) * 1e4], fmt="o", color=col, ms=7, lw=2, capsize=0, mec="white", mew=1.5)
    ax.plot(x, [r.Null_mean * 1e4 for r in rr], "_", color=INK2, ms=22, mew=2)
    for xi, r in enumerate(rr):
        ax.annotate(f"{r.Expectancy*1e4:+.1f} bp\nN={int(r.N):,}", (xi, r.Expectancy * 1e4), xytext=(10, 0), textcoords="offset points",
                    fontsize=8, color=INK, va="center")
    ax.axhline(0, color=AXIS, lw=0.8); ax.set_xticks(x); ax.set_xticklabels([l for _, l in arms], fontsize=8.5); ax.set_xlim(-0.4, 3.75)
    style(ax); ax.set_title(f"{side}: net return per trade, 95% CI (grey dash = random entries)", loc="left", fontsize=10, color=INK)
axes[0].set_ylabel("Basis points per trade, after 0.10% cost", color=INK2, fontsize=8.5)
fig.suptitle("VWAP breakout with and without CVD confirmation: no difference, all lose the cost", x=0.01, ha="left", fontsize=11.5, color=INK)
fig.tight_layout(); fig.savefig(RES / "ablation_cvd.png", facecolor="white"); plt.close(fig)

# 2. information test
fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.5), dpi=200, sharey=True)
for ax, side in zip(axes, ["Long", "Short"]):
    ends = {pr: Q[(Q.period == "all") & (Q.side == side) & (Q.proxy == pr)].sort_values("quintile").fwd_close.iloc[-1] for pr in ("bvc", "clv")}
    for proxy, col, lab in [("bvc", C1, "BVC delta"), ("clv", C3, "close-location delta")]:
        x = Q[(Q.period == "all") & (Q.side == side) & (Q.proxy == proxy)].sort_values("quintile")
        ax.errorbar(x.quintile + (-0.06 if proxy == "bvc" else 0.06), x.fwd_close * 1e4, yerr=1.96 * x.se_close * 1e4, fmt="o-",
                    color=col, ms=6, lw=2, capsize=0, mec="white", mew=1.2)
        ax.annotate(lab, (5.1, x.fwd_close.iloc[-1] * 1e4), xytext=(4, 8 if ends[proxy] >= max(ends.values()) else -8), textcoords="offset points",
                    fontsize=8.5, color=col, va="center")
    ax.axhline(0, color=AXIS, lw=0.8)
    ax.axhline(10, color=C2, lw=1.2, ls=(0, (4, 3)))
    ax.annotate("0.10% round-trip cost to beat", (0.85, 10), xytext=(0, 4), textcoords="offset points", fontsize=8, color=C2)
    ax.set_xticks([1, 2, 3, 4, 5]); ax.set_xticklabels(["Q1\nselling", "Q2", "Q3", "Q4", "Q5\nbuying"] if side == "Long" else
                                                       ["Q1\nbuying", "Q2", "Q3", "Q4", "Q5\nselling"], fontsize=8.5)
    ax.set_xlim(0.7, 6.1); style(ax)
    ax.set_title(f"{side} breakouts: rest-of-day return by delta strength", loc="left", fontsize=10, color=INK)
axes[0].set_ylabel("Gross bp, next open → 15:15 (95% CI)", color=INK2, fontsize=8.5)
fig.suptitle("Does estimated order flow at a VWAP breakout predict the rest of the day? (≈130,000 breakouts per side)",
             x=0.01, ha="left", fontsize=11.5, color=INK)
fig.tight_layout(); fig.savefig(RES / "information_cvd.png", facecolor="white"); plt.close(fig)

# 3. equity
fig, ax = plt.subplots(figsize=(10, 4.6), dpi=200)
idx = dr[PRIMARY].index
gross_port = T.groupby(["entry_date", "sym"]).gross.sum().unstack().reindex(idx).fillna(0).sum(axis=1) / 40
ends = []
for name, r, col in [("Long, before costs", gross_port, C3), ("Long, after costs", dr[PRIMARY], C1), ("Short, after costs", dr["Short C1 X1"], C2)]:
    eq = (1 + r).cumprod()
    ax.plot(eq.index, eq.values, color=col, lw=2); ax.plot([eq.index[-1]], [eq.iloc[-1]], "o", ms=5, color=col, mec="white", mew=1.5)
    ends.append((eq.iloc[-1], name, col, eq.index[-1]))
for k, (v, name, col, x) in enumerate(sorted(ends)):
    ax.annotate(f"{name}  {v:.2f}×", (x, v), xytext=(6, (k - 1) * 10), textcoords="offset points", color=INK, fontsize=8.5, va="center")
ax.axhline(1, color=AXIS, lw=0.8); ax.set_yscale("log")
ax.set_yticks([0.1, 0.2, 0.5, 1.0]); ax.set_yticklabels(["0.1", "0.2", "0.5", "1.0"])
ax.set_xticks(pd.date_range("2022-01-01", "2026-01-01", freq="YS")); ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
ax.set_xlim(idx[0], pd.Timestamp("2027-12-01")); style(ax)
ax.set_ylabel("Growth of ₹1, log scale (equal capital per stock)", color=INK2, fontsize=9)
ax.set_title("VWAP breakout + CVD rising, exit on close back through VWAP — 40 large caps, 5-minute", loc="left", fontsize=11, color=INK)
fig.tight_layout(); fig.savefig(RES / "equity_cvd.png", facecolor="white"); plt.close(fig)
print("\ncharts written")
