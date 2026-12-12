"""Data checks for the 2-year Oversold-40F backtest, run before any trade is simulated.

    python research/oversold40_2y/check_2y.py     -> results/data_check.txt and results/data_check_*.csv
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OS40 = HERE.parent / "oversold40"
sys.path.insert(0, str(OS40))
import core  # noqa: E402
import data  # noqa: E402
import replay  # noqa: E402

DD = HERE.parent / "data_cache" / "os40_2y"
RES = HERE / "results"
WIN = (pd.Timestamp("2024-12-12"), pd.Timestamp("2026-12-11"))
PX = ["open", "high", "low", "close"]


def load():
    nifty = pd.read_parquet(DD / "nifty.parquet")
    st = pd.read_parquet(DD / "stocks.parquet")
    raw = {s: g.drop(columns="sym").reset_index(drop=True) for s, g in st.groupby("sym", sort=False)}
    return nifty, raw


def main():
    RES.mkdir(exist_ok=True)
    cfg, uni = core.load_config(), core.load_universe()
    nifty, raw = load()
    out = []
    p = out.append
    meta = json.loads((DD / "fetch_meta.json").read_text())
    p(f"Fetch: {meta}")
    ok, rep = data.validate(nifty, raw, cfg)
    p(f"Production validation on the latest session ({rep.get('latest')}): ok={ok}, coverage {rep['coverage']:.1%}, "
      f"missing {rep['missing']}, problems {rep['problems']}")
    cal = pd.DatetimeIndex(nifty.date)
    win = cal[(cal >= WIN[0]) & (cal <= WIN[1])]
    p(f"Nifty sessions: {len(cal)} from {cal[0].date()} to {cal[-1].date()}; in the window {len(win)} "
      f"({win[0].date()} to {win[-1].date()})")
    # coverage per window session
    have = pd.Series(0, index=win)
    for s, d in raw.items():
        have += pd.Series(1, index=pd.DatetimeIndex(d.date)).reindex(win).fillna(0).astype(int)
    p(f"Stocks with a candle per window session: min {have.min()} on {have.idxmin().date()}, median {have.median():.0f},"
      f" max {have.max()} of {len(raw)}; sessions below 98 %: {int((have < 0.98 * len(raw)).sum())}")
    # integrity
    bad = []
    for s, d in raw.items():
        if d.date.duplicated().any():
            bad.append((s, "duplicate dates"))
        if (d[PX] <= 0).any().any():
            bad.append((s, f"non-positive prices on {int((d[PX] <= 0).any(axis=1).sum())} rows"))
        if (d.high < d.low).any():
            bad.append((s, "high below low"))
        if d[PX + ["volume"]].isna().any().any():
            bad.append((s, "NaN"))
        extra = set(d.date) - set(cal)
        if extra:
            bad.append((s, f"{len(extra)} dates not on the Nifty calendar"))
    p(f"Integrity problems: {bad if bad else 'none'}")
    # warm-up before the window
    rows = []
    for s, d in raw.items():
        n_before = int((d.date < WIN[0]).sum())
        rows.append(dict(sym=s, first=d.date.min().date() if len(d) else None, last=d.date.max().date() if len(d) else None,
                         rows=len(d), sessions_before_window=n_before,
                         window_rows=int(((d.date >= WIN[0]) & (d.date <= WIN[1])).sum())))
    wu = pd.DataFrame(rows)
    short = wu[wu.sessions_before_window < 250]
    p(f"Stocks with fewer than 250 sessions before 12 Dec 2024 (they cannot signal until 200 sessions exist): "
      f"{len(short)}: {', '.join(f'{r.sym} (first {r.first})' for r in short.itertuples())}")
    ended = wu[wu["last"] < WIN[1].date()]
    p(f"Stocks without a candle on 11 Dec 2026: {', '.join(f'{r.sym} (last {r.last})' for r in ended.itertuples()) or 'none'}")
    wu.to_csv(RES / "data_check_stocks.csv", index=False)
    # comparison with the stored research panel (cut at 4 Dec 2026), on the overlapping dates
    comp = []
    for s, d in list(raw.items()) + [("NIFTY", nifty)]:
        try:
            old = replay.panel_raw(s)
        except FileNotFoundError:
            comp.append(dict(sym=s, note="not in the stored panel"))
            continue
        old = old[old.date >= pd.Timestamp("2022-01-01")]
        m = d.merge(old[["date"] + PX + ["volume"]], on="date", how="outer", suffixes=("", "_old"), indicator=True)
        m = m[m.date <= replay.END]
        both = m[m._merge == "both"]
        diff = np.zeros(len(both), bool)
        for c in PX + ["volume"]:
            a, b = both[c].to_numpy(float), both[c + "_old"].to_numpy(float)
            diff |= ~np.isclose(a, b, rtol=1e-9, atol=0)
        comp.append(dict(sym=s, rows_both=len(both), only_new=int((m._merge == "left_only").sum()),
                         only_old=int((m._merge == "right_only").sum()), rows_differing=int(diff.sum()),
                         first_diff=str(both.date[diff].min().date()) if diff.any() else ""))
    cp = pd.DataFrame(comp)
    cp.to_csv(RES / "data_check_vs_stored.csv", index=False)
    n_diff = cp[(cp.rows_differing > 0) | (cp.only_new > 0) | (cp.only_old > 0)]
    p(f"Fresh pull vs the stored research data (1 Jan 2022 to 4 Dec 2026, {int(cp.rows_both.sum()):,} matching rows): "
      f"{len(n_diff)} series differ" + (":\n" + n_diff.to_string(index=False) if len(n_diff) else ""))
    # large moves inside the window (possible unrecorded corporate actions)
    jm = []
    for s, d in raw.items():
        d = d.sort_values("date").reset_index(drop=True)
        pc = d.close.shift(1)
        g, mv = d.open / pc - 1, d.close / pc - 1
        sel = ((g.abs() >= 0.15) | (mv.abs() >= 0.15)) & (d.date >= WIN[0]) & (d.date <= WIN[1])
        for i in np.flatnonzero(sel.to_numpy()):
            jm.append(dict(sym=s, date=d.date.iloc[i].date(), gap=round(g.iloc[i], 4), move=round(mv.iloc[i], 4),
                           recorded_break=str(d.date.iloc[i].date()) in uni["breaks"].get(s, [])))
    jdf = pd.DataFrame(jm)
    jdf.to_csv(RES / "data_check_jumps.csv", index=False)
    p(f"Gaps or daily moves of 15 % or more in the window: {len(jdf)}"
      + (":\n" + jdf.to_string(index=False) if len(jdf) else ""))
    br = {s: b for s, b in uni["breaks"].items() if any(WIN[0] <= pd.Timestamp(x) <= WIN[1] for x in b)}
    p(f"Recorded breaks inside the window (frozen universe.json): {br}")
    n = nifty[(nifty.date >= WIN[0]) & (nifty.date <= WIN[1])]
    up = core.market_up(nifty, cfg)
    uw = up[(up.index >= WIN[0]) & (up.index <= WIN[1])]
    p(f"Nifty: {n.close.iloc[0]:.2f} on {n.date.iloc[0].date()}, {n.close.iloc[-1]:.2f} on {n.date.iloc[-1].date()}; "
      f"above its 200-day average on {uw.mean():.1%} of window sessions")
    txt = "\n".join(out)
    (RES / "data_check.txt").write_text(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()
