"""Charts for the Volume Profile + VWAP study (reads study_vp.py outputs). Usage: python3 analyze_vp.py"""
import math
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_vp as V  # noqa: E402

RES = HERE / "results"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
NULLGREY = "#b9b9b9"
SIDECOL = {"Long": C1, "Short": C2}


def sbp(v, dec=1):
    """Basis points with a true minus sign."""
    s = f"{v:+.{dec}f}"
    return s.replace("-", "−")


def style(ax, grid_axis="y"):
    for s_ in ["top", "right"]:
        ax.spines[s_].set_visible(False)
    for s_ in ["left", "bottom"]:
        ax.spines[s_].set_color(AXIS)
        ax.spines[s_].set_linewidth(0.8)
    ax.grid(axis=grid_axis, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=INK2, labelsize=9, length=0)


def boot_mean_ci(df, col, n_boot=2000, seed=3):
    g = pd.to_datetime(df.entry_date).dt.to_period("M")
    s = df.groupby(g)[col].agg(["sum", "count"])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(s), size=(n_boot, len(s)))
    m = s["sum"].values[idx].sum(1) / s["count"].values[idx].sum(1)
    return np.percentile(m, 2.5), np.percentile(m, 97.5)


lad = pd.read_csv(RES / "ladder_vp.csv").set_index("cell")

# 1. Ablation ladder: gross per trade with CI, against the cost ---------------------------------------------------
arms = [("A0", "A0  VWAP retest"), ("A1", "A1  + rejection candle"), ("A2", "A2  + HVN at VWAP  (the image's setup)"),
        ("A2c", "A2c rejection, VWAP not on an HVN"), ("B1", "B1  rejection at an HVN above VWAP")]
fig, ax = plt.subplots(figsize=(10, 4.6), dpi=200)
for i, (key, lab) in enumerate(arms):
    y = len(arms) - 1 - i
    for side, off in (("Long", 0.16), ("Short", -0.16)):
        r = lad.loc[f"{side} {key} X1"]
        g, lo, hi = 1e4 * r.Gross, 1e4 * (r.CI_lo + 0.001), 1e4 * (r.CI_hi + 0.001)
        ax.plot([lo, hi], [y + off, y + off], color=SIDECOL[side], lw=2, solid_capstyle="round")
        ax.scatter([g], [y + off], s=46, color=SIDECOL[side], edgecolor="white", linewidth=1.5, zorder=3)
        ax.annotate(f"{sbp(g)} bp  (n={int(r.N):,})", (hi, y + off), xytext=(6, 0), textcoords="offset points",
                    va="center", fontsize=8, color=INK2)
ax.axvline(0, color=AXIS, lw=1)
ax.axvline(10, color=INK, lw=1, ls=(0, (4, 3)))
ax.annotate("cost of one round trip: 10 bp", (10, len(arms) - 0.45), xytext=(-4, 0), textcoords="offset points",
            ha="right", fontsize=8.5, color=INK)
ax.set_yticks(range(len(arms)))
ax.set_yticklabels([lab for _, lab in arms][::-1], fontsize=9, color=INK)
ax.set_xlim(-6, 16)
ax.set_xticks([-5, 0, 5, 10, 15])
ax.set_ylim(-0.6, len(arms) - 0.3)
ax.set_xlabel("Average return per trade before costs, basis points (1 bp = 0.01%), with 95% CI", color=INK2, fontsize=9)
style(ax, "x")
h = [plt.Line2D([], [], color=SIDECOL[s], marker="o", lw=2, markeredgecolor="white") for s in ("Long", "Short")]
ax.legend(h, ["Long", "Short (mirror)"], frameon=False, fontsize=8.5, loc="upper left", ncol=1)
fig.suptitle("Adding the volume profile did not create an edge: every version earns about 0 bp before a 10 bp cost",
             x=0.01, y=0.98, va="top", ha="left", fontsize=11.5, color=INK, fontweight="bold")
fig.text(0.01, 0.925, "40 large-cap NSE stocks, 5-minute bars, Feb 2022 – Dec 2026. Exit on the first close back through "
         "VWAP, flat by 15:15. CIs resample calendar months.", fontsize=9, color=INK2, va="top")
fig.subplots_adjust(left=0.27, right=0.97, bottom=0.13, top=0.84)
fig.savefig(RES / "ladder.png", facecolor="white")
plt.close(fig)

# 2. Information test: outcome by how high-volume the VWAP's price level is ----------------------------------------
labels = ["0–0.2", "0.2–0.4", "0.4–0.6", "0.6–0.7", "0.7–0.8", "0.8–<1", "1 (POC)"]
edges = [-0.001, 0.2, 0.4, 0.6, 0.7, 0.8, 0.999, 1.0]
fig, ax = plt.subplots(figsize=(10, 4.8), dpi=200)
x = np.arange(len(labels))
ax.add_patch(Rectangle((3.5, -12), 3.0, 30, color="#f3f3f3", zorder=0, lw=0))
ax.annotate("HVN at VWAP (A2)", (5.0, 13.3), ha="center", fontsize=8.5, color=INK2)
share, ends, pocshare = {}, {}, {}
for side, off in (("Long", -0.08), ("Short", 0.08)):
    E = pd.read_parquet(RES / f"events_A1_{side}.parquet")
    share[side] = E.hvn.mean()
    pocshare[side] = (E.ratio >= 0.999).mean()
    E["bucket"] = pd.cut(E.ratio, edges, labels=labels)
    m, lo, hi, n = [], [], [], []
    for b in labels:
        sub = E[E.bucket == b]
        m.append(1e4 * sub.out_i.mean())
        a_, b_ = boot_mean_ci(sub, "out_i")
        lo.append(1e4 * a_); hi.append(1e4 * b_); n.append(len(sub))
    for xi, l_, h_ in zip(x + off, lo, hi):
        ax.plot([xi, xi], [l_, h_], color=SIDECOL[side], lw=1.6, solid_capstyle="round")
    ax.plot(x + off, m, color=SIDECOL[side], lw=2, marker="o", ms=6, markeredgecolor="white", markeredgewidth=1.5)
    ends[side] = m[-1]
    if side == "Long":
        for xi, ni in zip(x, n):
            ax.annotate(f"n={ni:,}", (xi, -10.6), ha="center", fontsize=7.5, color=INK2)
lo_side, hi_side = sorted(ends, key=ends.get)
gap = max(0.0, 1.6 - (ends[hi_side] - ends[lo_side])) / 2
for sd, yv in ((lo_side, ends[lo_side] - gap), (hi_side, ends[hi_side] + gap)):
    ax.annotate(sd, (x[-1] + 0.08, yv), xytext=(10, 0), textcoords="offset points", va="center", fontsize=9, color=INK)
ax.axhline(0, color=AXIS, lw=1)
ax.axhline(10, color=INK, lw=1, ls=(0, (4, 3)))
ax.annotate("needed just to cover costs: +10 bp", (-0.4, 10), xytext=(0, 4), textcoords="offset points", fontsize=8.5,
            color=INK)
ax.set_xticks(x)
ax.set_xticklabels(labels, fontsize=9)
ax.set_xlim(-0.5, len(labels) - 0.2)
ax.set_ylim(-11.5, 14.5)
ax.set_xlabel("Volume at the VWAP's price level ÷ volume at the point of control (developing session profile)",
              color=INK2, fontsize=9)
ax.set_ylabel("Avg return per setup before costs (bp)", color=INK2, fontsize=9)
style(ax)
fig.suptitle("Whether VWAP sits on a high-volume node makes no difference to what happens next",
             x=0.01, y=0.98, va="top", ha="left", fontsize=11.5, color=INK, fontweight="bold")
fig.text(0.01, 0.925, f"Every VWAP rejection in a trend (A1), from entry to the first close back through VWAP, 95% CIs. "
         f"{share['Long']:.0%} of long and {share['Short']:.0%} of short\nsetups have VWAP on a high-volume node; "
         f"in {pocshare['Long']:.0%} (long) and {pocshare['Short']:.0%} (short) VWAP sits in the single busiest price bin "
         f"(the POC).", fontsize=9, color=INK2, va="top")
fig.subplots_adjust(left=0.075, right=0.91, bottom=0.12, top=0.80)
fig.savefig(RES / "information.png", facecolor="white")
plt.close(fig)

# 3. Null test: the image's setup against random entries in the same trend ----------------------------------------
nulls = pd.read_pickle(RES / "nulls_vp.pkl")
fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), dpi=200, sharey=True)
for ax, side in zip(axes, ("Long", "Short")):
    nm = 1e4 * np.asarray(nulls[f"{side} A2 X1"])
    r = lad.loc[f"{side} A2 X1"]
    ax.hist(nm, bins=40, color=NULLGREY, edgecolor="white", linewidth=0.6)
    v = 1e4 * r.Expectancy
    ax.axvline(v, color=SIDECOL[side], lw=2)
    ax.axvline(1e4 * np.percentile(np.asarray(nulls[f"{side} A2 X1"]), 95), color=INK2, lw=1, ls=(0, (3, 3)))
    beat = ("worse than all\n1,000 random runs" if r.Pctile_vs_null == 0 else
            f"worse than {round((1 - r.Pctile_vs_null) * 1000):,} of\n1,000 random runs")
    ax.annotate(f"{side} rule: {sbp(v)} bp\n{beat}", (v, ax.get_ylim()[1] * 0.92),
                xytext=(6, 0), textcoords="offset points", fontsize=8.5, color=INK, va="top")
    ax.annotate("95th pct", (1e4 * np.percentile(np.asarray(nulls[f"{side} A2 X1"]), 95), ax.get_ylim()[1] * 0.45),
                xytext=(4, 0), textcoords="offset points", fontsize=8, color=INK2)
    ax.set_xlabel("Average net return per trade (bp), 1,000 random-entry runs", color=INK2, fontsize=9)
    style(ax)
    ax.set_title(side, loc="left", fontsize=10, color=INK)
axes[0].set_ylabel("Runs", color=INK2, fontsize=9)
fig.suptitle("Random entries in the same trend did better than the setup", x=0.01, y=0.98, va="top", ha="left",
             fontsize=11.5, color=INK, fontweight="bold")
fig.text(0.01, 0.925, "Average net return per trade of the image's setup (A2, exit on a close back through VWAP) against "
         "1,000 runs of random entries with the same\nstocks, trend state, trade count, exit and 0.10% cost. "
         "Both lose; the setup loses more.", fontsize=9, color=INK2, va="top")
fig.subplots_adjust(left=0.065, right=0.985, bottom=0.15, top=0.76, wspace=0.06)
fig.savefig(RES / "null.png", facecolor="white")
plt.close(fig)

# 4. Illustration: how the engine reads one setup -------------------------------------------------------------------
nifty = V.load_nifty()
sym = "RELIANCE"
d = V.load_vp(sym, nifty)
sg = V.signals_vp(d, 1)
trs = V.run_vp(d, sg, sg["A2"], "X1", 0.001)          # pick a signal that was actually traded
sh = d.hhmm.values[trs.a.values - 1]
cand = trs[(sh >= 1200) & (sh <= 1300) & (trs.entry_date >= pd.Timestamp("2026-01-01")).values]
tr = cand.iloc[len(cand) // 2]
t = int(tr.a) - 1
s0 = int(np.flatnonzero(d.sess.values == d.sess.values[t])[0])
s1 = int(np.flatnonzero(d.sess.values == d.sess.values[t])[-1])
lnw = math.log1p(V.W_BIN)
prof = {}
for lo, hi, v in zip(d.low.values[s0:t], d.high.values[s0:t], d.volume.values[s0:t]):
    x0, x1 = math.log(lo) / lnw, math.log(hi) / lnw
    k0, k1 = math.floor(x0), math.floor(x1)
    if x1 - x0 <= 1e-12 or k0 == k1:
        prof[k0] = prof.get(k0, 0) + v
        continue
    for k in range(k0, k1 + 1):
        a, b = max(x0, k), min(x1, k + 1)
        if b > a:
            prof[k] = prof.get(k, 0) + v * (b - a) / (x1 - x0)
mx = max(prof.values())
fig, (axp, axc) = plt.subplots(1, 2, figsize=(10, 5), dpi=200, sharey=True, gridspec_kw=dict(width_ratios=[1, 3.2]))
for k, v in prof.items():
    lo_, hi_ = math.exp(k * lnw), math.exp((k + 1) * lnw)
    axp.barh((lo_ + hi_) / 2, v / 1e6, height=(hi_ - lo_) * 0.9, color=C1 if v >= V.THR * mx else NULLGREY, lw=0)
axp.invert_xaxis()
axp.set_xlabel("Volume by price, 09:15 to signal\n(million shares)", color=INK2, fontsize=8.5)
style(axp, "x")
axp.text(0.04, 0.98, "blue: high-volume bins\n(≥ 0.7 × the busiest bin)", transform=axp.transAxes, fontsize=8,
         color=INK, ha="left", va="top", bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="none", alpha=0.9))
sl = slice(s0, s1 + 1)
xs = np.arange(s1 - s0 + 1)
o_, h_, l_, c_ = (d[c].values[sl] for c in ("open", "high", "low", "close"))
for xi, o, h, l, c in zip(xs, o_, h_, l_, c_):
    col = INK2 if c >= o else NULLGREY
    axc.plot([xi, xi], [l, h], color=col, lw=0.8)
    axc.add_patch(Rectangle((xi - 0.32, min(o, c)), 0.64, max(abs(c - o), 1e-6), color=col, lw=0))
axc.plot(xs, d.vwap.values[sl], color=C1, lw=2)
axc.annotate("VWAP", (xs[-1], d.vwap.values[s1]), xytext=(6, 0), textcoords="offset points", color=INK, fontsize=9,
             va="center")
ts = t - s0
axc.scatter([ts], [d.low.values[t]], s=140, facecolor="none", edgecolor=INK, linewidth=1.4, zorder=4)
axc.annotate("signal bar: low touches VWAP, VWAP is on a\nhigh-volume bin, close in the upper half",
             (ts, d.low.values[t]), xytext=(0.22, 0.95), textcoords="axes fraction", fontsize=8, color=INK, va="top",
             arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8), bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="none", alpha=0.9))
ea, eb = int(tr.a) - s0, int(tr.b) - s0
axc.scatter([ea, eb], [tr.entry, tr.exit], s=42, color=[C3, C2], zorder=5, edgecolor="white", linewidth=1.2)
reason = {3: "first close below VWAP", 4: "15:15 square-off", 1: "stop"}[int(tr.why)]
axc.annotate(f"entry at next open {tr.entry:,.2f}", (ea, tr.entry), xytext=(0.60, 0.95),
             textcoords="axes fraction", fontsize=8, color=INK, va="top",
             arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8), bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="none", alpha=0.9))
axc.annotate(f"exit {tr.exit:,.2f} ({reason})\nresult {sbp(1e4 * tr.gross, 0)} bp before costs", (eb, tr.exit),
             xytext=(0.60, 0.80), textcoords="axes fraction", fontsize=8, color=INK, va="top",
             arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8), bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="none", alpha=0.9))
tick_ix = [i for i in xs if d.hhmm.values[s0 + i] % 100 == 0 and (d.hhmm.values[s0 + i] // 100) % 1 == 0]
axc.set_xticks(tick_ix)
axc.set_xticklabels([f"{d.hhmm.values[s0 + i] // 100}:00" for i in tick_ix], fontsize=8.5)
style(axc)
axp.set_ylabel(f"{sym} price (₹)", color=INK2, fontsize=9)
day = pd.Timestamp(d.date.values[t]).strftime("%d %b %Y")
fig.suptitle(f"How the test reads the image: one long setup, {sym}, {day}", x=0.01, y=0.98, va="top", ha="left",
             fontsize=11.5,
             color=INK, fontweight="bold")
fig.text(0.01, 0.925, "Illustration of the rules only: the middle traded midday signal of 2026 in this stock, not "
         "chosen for its outcome. Profile from 5-minute bars up to the bar\nbefore the signal. Dark candles closed up, "
         "light candles closed down.", fontsize=9, color=INK2, va="top")
fig.subplots_adjust(left=0.075, right=0.94, bottom=0.17, top=0.81, wspace=0.05)
fig.savefig(RES / "example_setup.png", facecolor="white")
plt.close(fig)
print("charts written:", [p.name for p in sorted(RES.glob("*.png"))])
