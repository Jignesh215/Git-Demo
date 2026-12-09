"""Pass/fail, ablation, diagnostics and charts for the VWAP + RVOL study and its enhancement test."""
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import binomtest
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
g = pd.read_csv(RES / "grid_rvol.csv"); dr = pd.read_pickle(RES / "daily_returns_rvol.pkl"); nulls = pd.read_pickle(RES / "nulls_rvol.pkl")
P = lambda x: f"{x:.3%}"
row = lambda name: g[g.cell == name].iloc[0]
tr = lambda name: pd.read_parquet(RES / f"trades_{name.replace(' ', '_')}.parquet")

cols = ["cell", "N", "WinRate", "AvgWin", "AvgLoss", "Gross", "Expectancy", "CI_lo", "CI_hi", "PF", "Pctile_vs_null", "Null_mean",
        "YearsPositive", "CAGR", "Sharpe", "MaxDD", "AvgBars", "Worst", "CVaR5"]
print(g[[c for c in cols if c in g]].to_string(index=False, float_format=lambda x: f"{x:.4f}"))

PRIMARY = "Long R1 X1"
s, st = row(PRIMARY), row(PRIMARY + " @stress")
T = tr(PRIMARY)
yr = T.groupby(pd.to_datetime(T.entry_date).dt.year).ret.agg(["count", "mean"])
c = [s.CI_lo > 0, s.Pctile_vs_null >= 0.95, st.Expectancy > 0, (yr["mean"] > 0).sum() >= 3]
print(f"\n=== Pre-registered pass criteria: {PRIMARY} ===")
print(f"C1 CI>0: ({P(s.CI_lo)}, {P(s.CI_hi)}) -> {c[0]}\nC2 pct vs null: {s.Pctile_vs_null:.3f} (null {P(s.Null_mean)}) -> {c[1]}\n"
      f"C3 stress {P(st.Expectancy)} -> {c[2]}\nC4 positive years {(yr['mean']>0).sum()}/{len(yr)} -> {c[3]}\nVERDICT: {'PASS' if all(c) else 'FAIL'}")
print(yr.to_string(float_format=lambda x: f"{x:.4%}"))

print("\n=== Volume ablation (exit X1): no volume rule vs RVOL>1.5 (image) vs RVOL<1 (previous image) ===")
ab = []
for side in ["Long", "Short"]:
    for arm, lab in [("R0", "retest, no volume rule"), ("R1", "retest + RVOL > 1.5"), ("R1low", "retest + RVOL < 1")]:
        r = row(f"{side} {arm} X1")
        ab.append(dict(side=side, arm=arm, label=lab, N=int(r.N), Win=r.WinRate, Gross=r.Gross, Net=r.Expectancy, CI_lo=r.CI_lo,
                       CI_hi=r.CI_hi, Null=r.Null_mean, Pct=r.Pctile_vs_null, AvgMin=r.AvgBars * 5))
ab = pd.DataFrame(ab); print(ab.to_string(index=False, float_format=lambda x: f"{x:.4f}"))

print("\n=== Exit variants (RVOL > 1.5) ===")
for side in ["Long", "Short"]:
    for ex in ["X1", "X2", "X3"]:
        name = f"{side} R1 {ex}"; r = row(name); Tx = tr(name)
        mix = Tx.why.map({1: "stop", 2: "target", 3: "VWAP close", 4: "15:15"}).value_counts(normalize=True).round(3).to_dict()
        print(f"{name}: N={int(r.N)} win={r.WinRate:.1%} avgwin={P(r.AvgWin)} avgloss={P(r.AvgLoss)} gross={P(r.Gross)} "
              f"net={P(r.Expectancy)} worst={P(r.Worst)} CVaR5={P(r.CVaR5)} hold={r.AvgBars*5:.0f}min exits={mix}")

print("\n=== Primary diagnostics ===")
T["bucket"] = pd.cut(T.entry_hhmm, [929, 1029, 1159, 1329, 1445], labels=["09:30-10:30", "10:30-12:00", "12:00-13:30", "13:30-14:45"])
b = T.groupby("bucket", observed=True).agg(count=("ret", "size"), gross=("gross", "mean"), net=("ret", "mean"), sd=("ret", "std"))
b["t_net"] = b.net / (b.sd / np.sqrt(b["count"])); print(b.drop(columns="sd").to_string(float_format=lambda x: f"{x:.4f}"))
ps = T.groupby("sym").ret.mean()
print(f"stocks with positive net expectancy: {(ps>0).sum()}/{len(ps)}; best {ps.idxmax()} {P(ps.max())}; worst {ps.idxmin()} {P(ps.min())}")
psg = T.groupby("sym").gross.mean()
print(f"stocks with gross expectancy above the 0.10% cost: {(psg>BASE).sum()}/{len(psg)}; positive gross: {(psg>0).sum()}/{len(psg)} "
      f"(sign test p={binomtest(int((psg>0).sum()), len(psg), 0.5).pvalue:.3f})")
print(f"median hold {T.bars.median()*5:.0f} min; cost / avg |gross| = {BASE / T.gross.abs().mean():.0%}")

print("\n=== Enhancement: in-sample selection, out-of-sample test ===")
E = pd.read_csv(RES / "enhance_all_configs.csv"); S = pd.read_csv(RES / "enhance_selected.csv")
print(S.T.to_string())
ok = (E.IS_N >= 200) & (E.OOS_N >= 50)
print(f"configs evaluated: {len(E)}, eligible: {ok.sum()}; IS net>0: {(E[ok].IS_net>0).sum()}; OOS net>0: {(E[ok].OOS_net>0).sum()}; "
      f"IS gross>cost: {(E[ok].IS_gross>BASE).sum()}; OOS gross>cost: {(E[ok].OOS_gross>BASE).sum()}")
print("best 5 configs by OOS net (for information only; choosing these would be look-ahead):")
print(E[ok].sort_values("OOS_net", ascending=False).head(5)[["side", "config", "IS_N", "IS_net", "OOS_N", "OOS_net"]]
      .to_string(index=False, float_format=lambda x: f"{x:.5f}"))
print("filter-by-filter effect (mean IS and OOS net across configs with vs without each filter, X1 exit):")
for i, f in enumerate(["E1", "E2", "E3", "E4", "E5"]):
    x = E[ok & (E.exit == "X1")]
    on = x["mask"].astype(str).str.zfill(5).str[i] == "1"
    print(f"  {f}: IS {x[on].IS_net.mean():.4%} vs {x[~on].IS_net.mean():.4%} | OOS {x[on].OOS_net.mean():.4%} vs {x[~on].OOS_net.mean():.4%}")


def style(ax):
    for s_ in ["top", "right"]:
        ax.spines[s_].set_visible(False)
    for s_ in ["left", "bottom"]:
        ax.spines[s_].set_color(AXIS); ax.spines[s_].set_linewidth(0.8)
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True); ax.tick_params(colors=INK2, labelsize=9, length=0)


# 1. equity
fig, ax = plt.subplots(figsize=(10, 4.8), dpi=200)
idx = dr[PRIMARY].index
gross_port = T.groupby(["entry_date", "sym"]).gross.sum().unstack().reindex(idx).fillna(0).sum(axis=1) / 40
series = [("Long, before costs", gross_port, C3), ("Long, after costs", dr[PRIMARY], C1), ("Short, after costs", dr["Short R1 X1"], C2)]
ends = []
for name, r, col in series:
    eq = (1 + r).cumprod()
    ax.plot(eq.index, eq.values, color=col, lw=2, solid_capstyle="round")
    ax.plot([eq.index[-1]], [eq.iloc[-1]], "o", ms=5, color=col, mec="white", mew=1.5)
    ends.append((eq.iloc[-1], name, col, eq.index[-1]))
for k, (v, name, col, x) in enumerate(sorted(ends)):
    ax.annotate(f"{name}  {v:.2f}×", (x, v), xytext=(6, (k - 1) * 10), textcoords="offset points", color=INK, fontsize=8.5, va="center")
ax.axhline(1, color=AXIS, lw=0.8)
ax.set_xticks(pd.date_range("2022-01-01", "2026-01-01", freq="YS")); ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
ax.set_xlim(idx[0], pd.Timestamp("2027-12-01")); style(ax)
ax.set_ylabel("Growth of ₹1 (equal capital per stock)", color=INK2, fontsize=9)
ax.set_title("VWAP retest + RVOL > 1.5, exit on close back through VWAP — 40 large caps, 5-minute, intraday",
             loc="left", fontsize=11, color=INK)
fig.tight_layout(); fig.savefig(RES / "equity_rvol.png", facecolor="white"); plt.close(fig)

# 2. volume contrast
fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), dpi=200, sharey=True)
labels = ["Retest, no\nvolume rule", "Retest +\nRVOL > 1.5 (image)", "Retest +\nRVOL < 1 (Day-251 image)"]
for ax, side, col in zip(axes, ["Long", "Short"], [C1, C2]):
    a = ab[ab.side == side]; x = np.arange(3)
    ax.errorbar(x, a.Net.values * 1e4, yerr=[(a.Net - a.CI_lo).values * 1e4, (a.CI_hi - a.Net).values * 1e4], fmt="o", color=col,
                ms=7, lw=2, capsize=0, mec="white", mew=1.5)
    ax.plot(x, a.Null.values * 1e4, "_", color=INK2, ms=22, mew=2)
    for xi, (n, v) in enumerate(zip(a.N, a.Net)):
        ax.annotate(f"{v*1e4:+.1f} bp\nN={n:,}", (xi, v * 1e4), xytext=(10, 0), textcoords="offset points", fontsize=8, color=INK, va="center")
    ax.axhline(0, color=AXIS, lw=0.8); ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8.5); ax.set_xlim(-0.4, 2.7); style(ax)
    ax.set_title(f"{side}: net return per trade, 95% CI (grey dash = random entries)", loc="left", fontsize=10, color=INK)
axes[0].set_ylabel("Basis points per trade, after 0.10% cost", color=INK2, fontsize=8.5)
fig.suptitle("High volume, low volume or no volume rule at the VWAP retest: the result is the same", x=0.01, ha="left", fontsize=11.5, color=INK)
fig.tight_layout(); fig.savefig(RES / "volume_rvol.png", facecolor="white"); plt.close(fig)

# 3. IS vs OOS across all enhancement configurations
fig, ax = plt.subplots(figsize=(8.5, 6), dpi=200)
for side, col in [("Long", C1), ("Short", C2)]:
    x = E[ok & (E.side == side)]
    ax.scatter(x.IS_net * 1e4, x.OOS_net * 1e4, s=22, color=col, alpha=0.75, edgecolor="white", linewidth=0.5, label=side)
for _, pk in S.iterrows():
    m = E[(E.side == pk.side) & (E.config == pk.config)].iloc[0]
    ax.scatter([m.IS_net * 1e4], [m.OOS_net * 1e4], s=110, facecolor="none", edgecolor=INK, linewidth=1.6, zorder=5)
    ax.annotate(f"{pk.side} pick (best in 2022-24)\n{pk.config}", (m.IS_net * 1e4, m.OOS_net * 1e4), xytext=(10, -4),
                textcoords="offset points", fontsize=8, color=INK)
ax.axhline(0, color=AXIS, lw=0.8); ax.axvline(0, color=AXIS, lw=0.8); style(ax); ax.grid(axis="x", color=GRID, lw=0.8)
ax.set_xlabel("In-sample 2022-2024: net bp per trade", color=INK2, fontsize=9)
ax.set_ylabel("Out-of-sample 2025-2026: net bp per trade", color=INK2, fontsize=9)
ax.legend(frameon=False, fontsize=9, loc="upper left")
ax.set_title("192 'enhanced' versions: in-sample vs out-of-sample", loc="left", fontsize=11, color=INK)
fig.tight_layout(); fig.savefig(RES / "enhance_is_oos.png", facecolor="white"); plt.close(fig)
print("\ncharts written")
