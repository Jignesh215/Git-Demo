"""Pass/fail, ablation, diagnostics and charts for the VWAP + Keltner study."""
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import binomtest
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ema_pullback"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

warnings.filterwarnings("ignore")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 200)
HERE = Path(__file__).resolve().parent; RES = HERE / "results"; DATA = HERE.parent / "ema_pullback"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
BASE = 0.0010
g = pd.read_csv(RES / "grid_vwap.csv"); dr = pd.read_pickle(RES / "daily_returns_vwap.pkl"); nulls = pd.read_pickle(RES / "nulls_vwap.pkl")
P = lambda x: f"{x:.3%}"
row = lambda name: g[g.cell == name].iloc[0]
fname = lambda name: RES / f"trades_{name.replace(' ', '_').replace('+', '')}.parquet"

cols = ["cell", "N", "TradesPerStockDay", "WinRate", "AvgWin", "AvgLoss", "Gross", "Expectancy", "CI_lo", "CI_hi", "PF",
        "Pctile_vs_null", "Null_mean", "YearsPositive", "CAGR", "Sharpe", "MaxDD", "AvgBars", "Worst"]
print(g[[c for c in cols if c in g]].to_string(index=False, float_format=lambda x: f"{x:.4f}"))

PRIMARY = "Long A3_full"
print(f"\n=== Pre-registered pass criteria: {PRIMARY}, line exit ===")
s, st = row(PRIMARY), row(PRIMARY + " @stress")
T = pd.read_parquet(fname(PRIMARY))
yr = T.groupby(pd.to_datetime(T.entry_date).dt.year).ret.agg(["count", "mean"])
c = [s.CI_lo > 0, s.Pctile_vs_null >= 0.95, st.Expectancy > 0, (yr["mean"] > 0).sum() >= 3]
print(f"C1 CI>0: ({P(s.CI_lo)}, {P(s.CI_hi)}) -> {c[0]}\nC2 percentile vs null: {s.Pctile_vs_null:.3f} (null mean {P(s.Null_mean)}) -> {c[1]}\n"
      f"C3 stress expectancy {P(st.Expectancy)} -> {c[2]}\nC4 positive years {(yr['mean']>0).sum()}/{len(yr)} -> {c[3]}\n"
      f"VERDICT: {'PASS' if all(c) else 'FAIL'}")
print("per-year expectancy:\n" + yr.to_string(float_format=lambda x: f"{x:.4%}"))

print("\n=== Ablation ladder (base cost, line exit) ===")
ab = []
for dname in ["Long", "Short"]:
    for e in ["A0_touch", "A1_lowvol", "A2_reversal", "A3_full"]:
        r = row(f"{dname} {e}")
        ab.append(dict(side=dname, step=e, N=int(r.N), Win=r.WinRate, Gross=r.Gross, Net=r.Expectancy, CI_lo=r.CI_lo, CI_hi=r.CI_hi,
                       NullNet=r.Null_mean, Pct=r.Pctile_vs_null, AvgMin=r.AvgBars * 5))
ab = pd.DataFrame(ab)
print(ab.to_string(index=False, float_format=lambda x: f"{x:.4f}"))

print("\n=== Per-stock test vs each stock's own random-entry null (base cost) ===")
for name in ["Long A0_touch", "Long A3_full", "Short A0_touch", "Short A3_full"]:
    nm = nulls[name]; Tn = pd.read_parquet(fname(name))
    act = Tn.groupby("sym").ret.mean().reindex(nm["syms"])
    nullmed = np.median(nm["sums"] / np.maximum(nm["cnts"], 1), axis=1)
    beats = int((act.values > nullmed).sum()); n = int(act.notna().sum())
    pos = int((act > 0).sum())
    print(f"{name}: stocks beating own null median {beats}/{n} (sign test p={binomtest(beats, n, 0.5).pvalue:.3f}); "
          f"stocks with positive net expectancy {pos}/{n}; best {act.idxmax()} {P(act.max())}, worst {act.idxmin()} {P(act.min())}")

print("\n=== Primary: exit mix, entry time, holding time, cost burden ===")
for name in [PRIMARY, "Long A3_full +Stop", "Short A3_full"]:
    T = pd.read_parquet(fname(name))
    T["exit_type"] = T.why.map({1: "stop (pullback low)", 3: "close below line", 4: "15:15 square-off"})
    m = T.groupby("exit_type").agg(count=("ret", "size"), net=("ret", "mean"), gross=("gross", "mean")); m["share"] = m["count"] / len(T)
    print(f"\n{name} exit mix:\n{m.to_string(float_format=lambda x: f'{x:.4f}')}")
    T["bucket"] = pd.cut(T.entry_hhmm, [929, 1029, 1159, 1329, 1445], labels=["09:30-10:30", "10:30-12:00", "12:00-13:30", "13:30-14:45"])
    b = T.groupby("bucket", observed=True).agg(count=("ret", "size"), gross=("gross", "mean"), net=("ret", "mean"), sd=("ret", "std"))
    b["t_net"] = b["net"] / (b["sd"] / np.sqrt(b["count"]))
    print(f"by entry time:\n{b.drop(columns='sd').to_string(float_format=lambda x: f'{x:.4f}')}")
    print(f"gross {P(T.gross.mean())}; median hold {T.bars.median()*5:.0f} min, mean {T.bars.mean()*5:.0f} min; "
          f"cost as share of avg |gross move| {BASE / T.gross.abs().mean():.0%}; win rate {(T.ret>0).mean():.1%}; "
          f"avg win {P(T.ret[T.ret>0].mean())} avg loss {P(T.ret[T.ret<=0].mean())}; worst {P(T.ret.min())}; "
          f"5% CVaR {P(T.ret[T.ret <= T.ret.quantile(.05)].mean())}")

print("\n=== Calendar-year sleeve return (equal capital per stock, compounded) ===")
out = {}
for lab, key in [("Long full rule", (PRIMARY, BASE)), ("Long full +stop", ("Long A3_full +Stop", BASE)),
                 ("Short full rule", ("Short A3_full", BASE)), ("Always long 09:30-15:15", ("AlwaysLong", BASE))]:
    r = dr[key]; out[lab] = (1 + r).groupby(r.index.year).prod() - 1
print(pd.DataFrame(out).to_string(float_format=lambda x: f"{x:.1%}"))

print("\n=== EXPLORATORY: gross expectancy by conditions at the signal bar (in-sample slicing, not a rule) ===")
import json
from engine_vwap import load_vwap, signals_vwap
SY = [x.replace("&", "_") for x in json.load(open(DATA / "stock_keys.json"))]
feat = []
for side, dr_ in [("Long", 1), ("Short", -1)]:
    T = pd.read_parquet(fname(f"{side} A3_full"))
    for sname, Ts in T.groupby("sym"):
        d = load_vwap(str(DATA / "panel" / f"{sname}_5m.parquet")); sg = signals_vwap(d, dr_)
        r = Ts.a.values - 1
        f = pd.DataFrame({"side": side, "gross": Ts.gross.values,
                          "trend_atr": (sg["ema"][r] - sg["vwap"][r]) / d.atr10.values[r],
                          "rvol_rev": d.rvol.values[r],
                          "dist_atr": (sg["c"][r] - sg["xline"][r]) / d.atr10.values[r]})
        feat.append(f)
F = pd.concat(feat, ignore_index=True)
for col, lab in [("trend_atr", "EMA20 minus VWAP, in ATRs (trend strength)"), ("rvol_rev", "relative volume of the reversal candle"),
                 ("dist_atr", "entry distance above the exit line, in ATRs")]:
    for side in ["Long", "Short"]:
        x = F[F.side == side]
        q = pd.qcut(x[col], 5, labels=["Q1 low", "Q2", "Q3", "Q4", "Q5 high"])
        t = x.groupby(q, observed=True).gross.agg(["count", "mean", "std"])
        t["t"] = t["mean"] / (t["std"] / np.sqrt(t["count"]))
        t["edges"] = x.groupby(q, observed=True)[col].agg(lambda v: f"{v.min():.2f}..{v.max():.2f}")
        print(f"{side} by {lab}:\n" + t.drop(columns="std").to_string(float_format=lambda v: f"{v:.4f}"))


def style(ax):
    for s_ in ["top", "right"]:
        ax.spines[s_].set_visible(False)
    for s_ in ["left", "bottom"]:
        ax.spines[s_].set_color(AXIS); ax.spines[s_].set_linewidth(0.8)
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True); ax.tick_params(colors=INK2, labelsize=9, length=0)


# 1. equity
fig, ax = plt.subplots(figsize=(10, 4.8), dpi=200)
Tp = pd.read_parquet(fname(PRIMARY)); idx = dr[(PRIMARY, BASE)].index
gross_port = Tp.groupby(["entry_date", "sym"]).gross.sum().unstack().reindex(idx).fillna(0).sum(axis=1) / 40
series = [("Long, full rule, before costs", gross_port, C3), ("Long, full rule, after costs", dr[(PRIMARY, BASE)], C1),
          ("Short, full rule, after costs", dr[("Short A3_full", BASE)], C2)]
ends = []
for name, r, col in series:
    eq = (1 + r).cumprod()
    ax.plot(eq.index, eq.values, color=col, lw=2, solid_capstyle="round")
    ax.plot([eq.index[-1]], [eq.iloc[-1]], "o", ms=5, color=col, mec="white", mew=1.5)
    ends.append((eq.iloc[-1], name, col, eq.index[-1]))
ends.sort()
for k, (v, name, col, x) in enumerate(ends):
    ax.annotate(f"{name}  {v:.2f}×", (x, v), xytext=(6, (k - 1) * 10), textcoords="offset points", color=INK, fontsize=8.5, va="center")
ax.axhline(1, color=AXIS, lw=0.8)
yrs = pd.date_range("2022-01-01", "2026-01-01", freq="YS")
ax.set_xticks(yrs); ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
ax.set_xlim(dr[(PRIMARY, BASE)].index[0], pd.Timestamp("2028-01-01"))
style(ax); ax.set_ylabel("Growth of ₹1 (equal capital per stock)", color=INK2, fontsize=9)
ax.set_title("VWAP + Keltner low-volume pullback, 40 large-cap stocks, 5-minute, intraday only (Feb-2022 → Dec-2026)",
             loc="left", fontsize=11, color=INK)
fig.tight_layout(); fig.savefig(RES / "equity_vwap.png", facecolor="white"); plt.close(fig)

# 2. null histograms
fig, axes = plt.subplots(1, 4, figsize=(14, 4.0), dpi=200, sharey=True)
for ax, name in zip(axes, ["Long A0_touch", "Long A3_full", "Short A0_touch", "Short A3_full"]):
    nm = nulls[name]["pooled"]; real = row(name).Expectancy
    ax.hist(nm * 100, bins=40, color=C1, alpha=0.85, edgecolor="white", linewidth=0.6); ax.axvline(real * 100, color=C2, lw=2)
    ax.text(0, 1.03, f"Rule {real:.3%}/trade · beats {(nm < real).mean():.0%} of runs", transform=ax.transAxes, fontsize=8.3, color=INK2)
    lab = {"A0_touch": "any touch", "A3_full": "full rule"}[name.split()[1]]
    ax.set_title(f"{name.split()[0]}, {lab}", loc="left", fontsize=10.5, color=INK, pad=20)
    ax.set_xlabel("Mean net return per trade, %", color=INK2, fontsize=8.5); style(ax)
axes[0].set_ylabel("Random-entry runs (of 1,000)", color=INK2, fontsize=8.5)
fig.suptitle("Blue: 1,000 runs of random entries in the same trend, same exits and costs · orange: the strategy",
             x=0.01, ha="left", fontsize=11.5, color=INK)
fig.tight_layout(); fig.savefig(RES / "null_vwap.png", facecolor="white"); plt.close(fig)

# 3. ablation: gross expectancy per step vs the random-entry null (gross)
fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), dpi=200, sharey=True)
labels = ["Touch in trend", "+ low volume", "+ reversal candle", "+ breakout volume\n(full rule)"]
for ax, side, col in zip(axes, ["Long", "Short"], [C1, C2]):
    a = ab[ab.side == side]
    x = np.arange(4)
    ax.errorbar(x, a.Net.values * 1e4, yerr=[(a.Net - a.CI_lo).values * 1e4, (a.CI_hi - a.Net).values * 1e4], fmt="o", color=col,
                ms=7, lw=2, capsize=0, mec="white", mew=1.5)
    ax.plot(x, a.NullNet.values * 1e4, "_", color=INK2, ms=22, mew=2)
    ax.axhline(0, color=AXIS, lw=0.8)
    for xi, (n, v) in enumerate(zip(a.N, a.Net)):
        ax.annotate(f"{v*1e4:+.1f} bp\nN={n:,}", (xi, v * 1e4), xytext=(10, 0), textcoords="offset points", fontsize=8, color=INK, va="center")
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8.5); ax.set_xlim(-0.4, 3.7); style(ax)
    ax.set_title(f"{side}: net return per trade, 95% CI (grey dash = random entries)", loc="left", fontsize=10, color=INK)
axes[0].set_ylabel("Basis points per trade, after 0.10% cost", color=INK2, fontsize=8.5)
fig.suptitle("Adding each rule component in turn — does any of them improve on random entry?", x=0.01, ha="left", fontsize=11.5, color=INK)
fig.tight_layout(); fig.savefig(RES / "ablation_vwap.png", facecolor="white"); plt.close(fig)
print("\ncharts written")
