"""Oversold-40F backtests (DESIGN.md section 10). POST-HOC and descriptive: the 40-slot construction and the market
filter were chosen after seeing 2019-2026 results, and the stock list is today's F&O list (survivorship bias). These
numbers describe history; they do not validate the rules. Only the forward paper test can do that.

    python research/oversold40/backtest.py > research/oversold40/results/backtest_output.txt

Also writes the kill-switch K2 threshold (5th percentile of rolling 12-month excess returns of the main track, whole
shares, 0.30 % cost, 2005-2026) into config.json, as DESIGN.md section 11 requires before the first paper run.
"""
import re
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mticker  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "oversold_system"))
import core  # noqa: E402
import evaluate  # noqa: E402
import replay  # noqa: E402
import engine_os as O  # noqa: E402  (metric definitions shared with the oversold report)

RES = HERE / "results"
START = pd.Timestamp("2005-01-01")
PERIODS = {"2005-2018": (START, pd.Timestamp("2018-12-31")), "2019-2026": (pd.Timestamp("2019-01-01"), replay.END),
           "2005-2026": (START, replay.END)}
TRACKS = {"main": True, "shadow": False}
LABEL = {"main": "Oversold-40F (filter)", "shadow": "Oversold-40 (no filter)"}


def pnl_by_day(tr, cost):
    """Rupee-free P&L of each trade in units of starting equity, grouped by signal day."""
    p = tr.alloc * ((1 - cost / 2) ** 2 * tr.exit / tr.entry - 1)
    return p.groupby(tr.sig_date).sum().sort_values(ascending=False)


def run(ser, cal, up, cfg, period, track, cost, integer, capital=1e6):
    cap = capital if integer else 1.0
    eq, tr, info = replay.run(ser, cal, period, cfg, market_filter=TRACKS[track], cost=cost, capital=cap,
                              integer=integer)
    d = info["daily"]
    st = O.port_stats(eq, cfg["cash_rate"], d.exposure)
    yrs = (period[1] - period[0]).days / 365.25
    days = pnl_by_day(tr, cost)
    top20 = days.head(20).sum() / days.sum() if days.sum() > 0 else np.nan
    rest = tr[~tr.sig_date.isin(days.head(20).index)]
    u = up[(up.index >= period[0]) & (up.index <= period[1])]
    st.update(MaxExposure=d.exposure.max(), MaxPositions=int(d.positions.max()), MaxNewInDay=int(d.new.max()),
              Trades=len(tr), TradesPerYear=len(tr) / yrs, Skipped=info["skipped"], Unaffordable=info["unaffordable"],
              MeanGross=tr.gross.mean(), MeanNetX=tr.net_x.mean(), WinRate=(tr.net_x > 0).mean(),
              WorstTrade=tr.net.min(), Top20DaysShare=top20, MeanNetXExTop20=rest.net_x.mean(),
              FilterOnShare=u.mean())
    return eq, tr, info, st


def fmt_table(rows, pct):
    df = pd.DataFrame(rows).T
    out = df.copy().astype(object)
    for c in df.columns:
        if c in pct:
            out[c] = df[c].map(lambda v: f"{v:+.2%}" if pd.notna(v) else "")
        elif df[c].dtype.kind == "f":
            out[c] = df[c].map(lambda v: f"{v:.2f}" if pd.notna(v) else "")
    return out.to_string()


PCT = {"CAGR", "ExcessCAGR", "MaxDD", "WorstMonth", "Exposure", "MaxExposure", "MeanGross", "MeanNetX", "WinRate",
       "WorstTrade", "Top20DaysShare", "MeanNetXExTop20", "FilterOnShare"}


def by_year(eq, rf):
    e = eq.copy()
    out = {}
    for y, g in e.groupby(e.index.year):
        prev = e[e.index < g.index[0]]
        base = prev.iloc[-1] if len(prev) else 1.0
        start = prev.index[-1] if len(prev) else g.index[0]
        r = g.iloc[-1] / base - 1
        days = (g.index[-1] - start).days
        out[y] = dict(ret=r, excess=(1 + r) / (1 + rf) ** (days / 365) - 1)
    return pd.DataFrame(out).T


def main():
    cfg, uni = core.load_config(), core.load_universe()
    rf = cfg["cash_rate"]
    ser, cal, up = replay.load_series(cfg, uni)
    nifty = replay.panel_raw("NIFTY")
    nc = pd.Series(nifty.close.to_numpy(), index=nifty.date)
    print("POST-HOC BACKTESTS of the frozen Oversold-40F rules on all 218 current F&O stocks (231 series after splits).")
    print("Descriptive only: the construction and the filter were chosen after seeing 2019-2026; survivorship bias.\n")

    rows, keep = {}, {}
    for pname, per in PERIODS.items():
        if pname == "2005-2026":
            continue
        for track in TRACKS:
            for cost, integer in ((0.001, False), (0.003, False), (0.003, True)):
                key = f"{pname} | {track} | {cost:.2%}{' | whole shares Rs 10 lakh' if integer else ''}"
                eq, tr, info, st = run(ser, cal, up, cfg, per, track, cost, integer)
                rows[key] = st
                keep[(pname, track, cost, integer)] = (eq, tr, info)
        rows[f"{pname} | Nifty 50 buy and hold"] = O.bh_stats(nc, per, rf)
    print("== 1. Summary (excess = over 6 % cash; Sharpe of daily excess returns)")
    cols_a = ["CAGR", "ExcessCAGR", "ExSharpe", "MaxDD", "WorstMonth", "Exposure", "MaxExposure", "MaxPositions",
              "MaxNewInDay"]
    cols_b = ["Trades", "TradesPerYear", "Skipped", "Unaffordable", "MeanGross", "MeanNetX", "WinRate", "WorstTrade",
              "Top20DaysShare", "MeanNetXExTop20", "FilterOnShare"]
    df = pd.DataFrame(rows).T
    print(fmt_table(df.reindex(columns=cols_a).T.to_dict(), PCT))
    print()
    print(fmt_table(df.reindex(columns=cols_b).dropna(how="all").T.to_dict(), PCT))
    df.to_csv(RES / "backtest_summary.csv")

    print("\n== 2. Capital and whole shares (main track, 2019-2026, 0.30 %)")
    cap_rows = {}
    for capital in (5e5, 1e6, 2.5e6, 1e7):
        _, tr, info, st = run(ser, cal, up, cfg, PERIODS["2019-2026"], "main", 0.003, True, capital)
        st = {k: st[k] for k in ("CAGR", "ExcessCAGR", "ExSharpe", "MaxDD", "Trades", "Unaffordable")}
        st["UnaffordableStocks"] = ", ".join(sorted(set(info["events"].query("event == 'unaffordable'").sym)))
        cap_rows[f"Rs {capital / 1e5:g} lakh"] = st
    _, _, _, st = run(ser, cal, up, cfg, PERIODS["2019-2026"], "main", 0.003, False)
    cap_rows["fractional (research mode)"] = {k: st[k] for k in ("CAGR", "ExcessCAGR", "ExSharpe", "MaxDD", "Trades")}
    print(fmt_table(cap_rows, PCT))
    pd.DataFrame(cap_rows).T.to_csv(RES / "backtest_capital.csv")

    print("\n== 3. By year (whole shares, Rs 10 lakh, 0.30 %, one continuous run 2005-2026)")
    full = {}
    for track in TRACKS:
        eq, tr, info, st = run(ser, cal, up, cfg, PERIODS["2005-2026"], track, 0.003, True)
        full[track] = (eq, tr, info, st)
    yb = pd.concat({LABEL[t]: by_year(full[t][0], rf).excess for t in TRACKS}, axis=1)
    ncy = nc[(nc.index >= START) & (nc.index <= replay.END)]
    yb["Nifty 50 price return"] = by_year(ncy / ncy.iloc[0], rf).ret
    ntr = {t: full[t][1].groupby(full[t][1].sig_date.dt.year).size() for t in TRACKS}
    yb["trades (filter)"] = ntr["main"].reindex(yb.index).fillna(0).astype(int)
    yb["trades (no filter)"] = ntr["shadow"].reindex(yb.index).fillna(0).astype(int)
    u = up[(up.index >= START) & (up.index <= replay.END)]
    yb["filter on (share of days)"] = u.groupby(u.index.year).mean()
    print(yb.to_string(formatters={c: (lambda v: f"{v:+.2%}") for c in yb.columns if "trades" not in c}))
    yb.to_csv(RES / "backtest_by_year.csv")
    print(f"\nYears with negative excess return: filter {int((yb.iloc[:, 0] < 0).sum())} of {len(yb)}, "
          f"no filter {int((yb.iloc[:, 1] < 0).sum())} of {len(yb)}")

    print("\n== 4. Rolling 12-month excess return over cash (overlapping windows, whole shares, 0.30 %)")
    r12 = {}
    qs = [0.01, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90]
    rr = {}
    for track in TRACKS:
        s = evaluate.rolling12_excess(full[track][0] * 1e6, rf)
        r12[track] = s
        for pname, (a, b) in PERIODS.items():
            x = s[(s.index >= a + pd.Timedelta(days=365)) & (s.index <= b)]
            rr[f"{LABEL[track]}, windows ending {pname if pname != '2005-2026' else 'any time'}"] = dict(
                {f"p{int(q * 100)}": x.quantile(q) for q in qs}, negative=(x < 0).mean(), n=len(x))
    rdf = pd.DataFrame(rr).T
    print(rdf.to_string(formatters={c: (lambda v: f"{v:+.2%}") for c in rdf.columns if c != "n"}))
    rdf.to_csv(RES / "backtest_rolling12.csv")
    p5 = float(r12["main"].quantile(0.05))
    print(f"\nKill switch K2 threshold (main track, 5th percentile, 2005-2026): {p5:+.2%}")
    cpath = HERE / "config.json"
    txt = cpath.read_text()
    new = re.sub(r'"rolling12_excess_p5": [^,\n]+', f'"rolling12_excess_p5": {p5:.4f}', txt)
    if new != txt:
        cpath.write_text(new)
        print("  written to config.json")

    print("\n== 5. Concentration: share of the profit from the 20 best signal days (main track, 0.10 %, research mode)")
    for pname in ("2005-2018", "2019-2026"):
        eq, tr, info = keep[(pname, "main", 0.001, False)]
        days = pnl_by_day(tr, 0.001)
        print(f"  {pname}: {len(days)} signal days, best 20 give {days.head(20).sum() / days.sum():.0%} of the profit; "
              f"best day {days.index[0].date()} ({days.iloc[0] / days.sum():.0%})")

    print("\n== 6. Worst stretches (main track, whole shares, 0.30 %, 2005-2026)")
    e = full["main"][0]
    dd = e / e.cummax() - 1
    trough = dd.idxmin()
    peak = e[:trough].idxmax()
    print(f"  Max drawdown {dd.min():+.2%}: peak {peak.date()}, trough {trough.date()}")
    d = full["main"][2]["daily"]
    print(f"  Highest exposure {d.exposure.max():.1%} on {d.exposure.idxmax().date()} "
          f"({int(d.positions.loc[d.exposure.idxmax()])} positions)")
    mo = (1 + e.pct_change().fillna(0)).resample("ME").prod() - 1
    print("  Five worst months:", ", ".join(f"{i.strftime('%Y-%m')} {v:+.2%}" for i, v in mo.nsmallest(5).items()))

    charts(full, yb, r12, p5, rf)
    print("\nBACKTEST DONE")


# ---- charts ----------------------------------------------------------------------------------------------------------
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1, C2 = "#257de0", "#f47230"


def style(ax, grid_axis="y"):
    for s_ in ["top", "right"]:
        ax.spines[s_].set_visible(False)
    for s_ in ["left", "bottom"]:
        ax.spines[s_].set_color(AXIS)
        ax.spines[s_].set_linewidth(0.8)
    ax.grid(axis=grid_axis, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=INK2, labelsize=9, length=0)


def spct(v, dec=0):
    return f"{v:+.{dec}%}".replace("-", "−")


def charts(full, yb, r12, p5, rf):
    # 1. growth relative to cash
    fig, ax = plt.subplots(figsize=(10, 5), dpi=200)
    fig.subplots_adjust(left=0.07, right=0.80, top=0.83, bottom=0.10)
    for track, col in (("main", C1), ("shadow", C2)):
        e = full[track][0]
        days = (e.index - e.index[0]).days.to_numpy()
        rel = e.to_numpy() / (1 + rf) ** (days / 365)
        ax.plot(e.index, rel, color=col, lw=2)
        ax.annotate(f"{LABEL[track]}\n×{rel[-1]:.2f}", (e.index[-1], rel[-1]), xytext=(8, 0),
                    textcoords="offset points", va="center", fontsize=9, color=INK, annotation_clip=False)
    first, last = full["main"][0].index[0], full["main"][0].index[-1]
    ax.plot([first, last], [1.0, 1.0], color=INK2, lw=1, ls=(0, (4, 3)))
    ax.annotate("Cash at 6 %\n×1.00", (last, 1.0), xytext=(8, 0), textcoords="offset points",
                va="center", fontsize=9, color=INK2, annotation_clip=False)
    ax.set_xlim(first - pd.Timedelta(days=60), last + pd.Timedelta(days=30))
    lo, hi = ax.get_ylim()
    ax.set_ylim(min(lo, 0.86), hi)
    b = pd.Timestamp("2019-01-01")
    ax.axvline(b, color=AXIS, lw=1)
    ax.annotate("40 × 2.5 % and the filter were chosen after seeing 2019–2026 →", (b, 0.905), xytext=(6, 0),
                textcoords="offset points", va="center", fontsize=8.5, color=INK2)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"×{v:.1f}"))
    style(ax)
    fig.text(0.07, 0.955, "Growth of ₹1 relative to cash, 218 F&O stocks, 2005–2026", fontsize=13, color=INK,
             weight="bold", va="top")
    fig.text(0.07, 0.905, "Whole shares from ₹10 lakh, 0.30 % cost. Above 1 = beat 6 % cash. Post-hoc backtest "
                          "on today's F&O list (survivorship bias).", fontsize=9.5, color=INK2, va="top")
    fig.savefig(RES / "growth_vs_cash.png")
    plt.close(fig)

    # 2. excess return by year
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=200)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.80, bottom=0.10)
    x = np.arange(len(yb))
    w = 0.38
    for k, (col_name, col) in enumerate(((yb.columns[0], C1), (yb.columns[1], C2))):
        v = yb[col_name].to_numpy() * 100
        ax.bar(x + (k - 0.5) * w, v, width=w - 0.04, color=col, label=col_name, zorder=2)
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels([str(y) if y % 2 == 1 else "" for y in yb.index])
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:+.0f}%".replace("-", "−")
                                                       if v else "0%"))
    style(ax)
    ax.legend(frameon=False, fontsize=9, loc="upper left", labelcolor=INK)
    fig.text(0.07, 0.955, "Excess return over cash by year", fontsize=13, color=INK, weight="bold", va="top")
    fig.text(0.07, 0.905, "Whole shares from ₹10 lakh, 0.30 % cost, continuous run 2005–2026. Post-hoc backtest; "
                          "survivorship bias.", fontsize=9.5, color=INK2, va="top")
    fig.savefig(RES / "excess_by_year.png")
    plt.close(fig)

    # 3. rolling 12-month excess return distribution (main track) with K2
    fig, ax = plt.subplots(figsize=(10, 4.6), dpi=200)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.80, bottom=0.12)
    s = r12["main"] * 100
    bins = np.arange(np.floor(s.min()) - 0.5, np.ceil(s.max()) + 1, 1.0)
    ax.hist(s, bins=bins, color=C1, edgecolor="white", linewidth=1.5, zorder=2)
    ax.axvline(p5 * 100, color=INK, lw=1.5, ls=(0, (4, 3)))
    ax.annotate(f"K2 kill switch: {spct(p5, 1)}\n(5th percentile)", (p5 * 100, ax.get_ylim()[1]), xytext=(-6, -4),
                textcoords="offset points", va="top", ha="right", fontsize=9, color=INK)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:+.0f}%".replace("-", "−") if v else "0%"))
    ax.set_ylabel("Trading days", color=INK2, fontsize=9)
    style(ax)
    fig.text(0.07, 0.955, "Rolling 12-month excess return over cash, Oversold-40F (filter)", fontsize=13, color=INK,
             weight="bold", va="top")
    fig.text(0.07, 0.905, "Every trading day's trailing 12 months, 2006–2026 (overlapping windows). Whole shares from "
                          "₹10 lakh, 0.30 % cost. Post-hoc.", fontsize=9.5, color=INK2, va="top")
    fig.savefig(RES / "rolling12_distribution.png")
    plt.close(fig)


if __name__ == "__main__":
    main()
