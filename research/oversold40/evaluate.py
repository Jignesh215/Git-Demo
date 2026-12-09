"""Oversold-40F paper-test evaluation (DESIGN.md section 11): verdict criteria F1-F3 and kill switches K1-K3.

    python research/oversold40/evaluate.py           # F1, F3 and the kill switches from the paper ledger
    python research/oversold40/evaluate.py --null    # also F2 (random timing); fetches daily data read-only

The verdict is due after 24 months (extension once, to 36). Earlier runs are descriptive only.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import core

HERE = Path(__file__).resolve().parent


def rolling12_excess(eq, rf):
    """Excess return over cash for every 365-day window ending on a ledger date (overlapping windows)."""
    e = eq.dropna()
    if len(e) < 2 or (e.index[-1] - e.index[0]).days < 365:
        return pd.Series(dtype=float)
    base_idx = e.index.searchsorted(e.index - pd.Timedelta(days=365), side="right") - 1
    ok = base_idx >= 0
    ends = e.index[ok]
    base = e.iloc[base_idx[ok]]
    days = (ends - base.index).days.to_numpy()
    ratio = e.loc[ends].to_numpy() / base.to_numpy()
    return pd.Series(ratio / (1 + rf) ** (days / 365) - 1, index=ends)


def kill_status(eq, cfg, runs, flips):
    out = {}
    if eq is None or not len(eq):
        return {"K1-K3": "no ledger yet"}
    e = pd.Series(eq.equity.to_numpy(float), index=pd.to_datetime(eq.date))
    dd = e / e.cummax() - 1
    lim = cfg["kill"]["max_drawdown"]
    out["K1 drawdown"] = (f"now {dd.iloc[-1]:+.2%}, worst {dd.min():+.2%}, limit {lim:.0%}: "
                          f"**{'HIT: the paper test has failed' if dd.min() <= lim else 'ok'}**")
    thr = cfg["kill"]["rolling12_excess_p5"]
    r12 = rolling12_excess(e, cfg["cash_rate"])
    if not len(r12):
        out["K2 rolling 12-month excess return"] = "not before 12 months of paper data"
    elif thr is None:
        out["K2 rolling 12-month excess return"] = f"latest {r12.iloc[-1]:+.2%}; threshold not set"
    else:
        out["K2 rolling 12-month excess return"] = (f"latest {r12.iloc[-1]:+.2%}, worst {r12.min():+.2%}, limit "
                                                     f"{thr:+.2%}: **{'HIT' if r12.min() < thr else 'ok'}**")
    st = list(runs.status.astype(str)) if len(runs) else []
    n_fail = 0
    for s in reversed(st):
        if s.startswith("fail"):
            n_fail += 1
        else:
            break
    k3 = []
    if n_fail >= cfg["kill"]["data_fail_sessions"]:
        k3.append(f"{n_fail} failed data checks in a row before this run")
    if flips:
        k3.append(f"{flips} data revision(s) changed a past decision")
    out["K3 data"] = ("**PAUSE: " + "; ".join(k3) + "**") if k3 else "ok"
    return out


def boot_ci_month(tr, col, seed=7, n_boot=10000):
    rng = np.random.default_rng(seed)
    g = tr.groupby(pd.to_datetime(tr.sig_date).dt.to_period("M"))[col]
    s, n = g.sum().to_numpy(), g.size().to_numpy()
    if len(s) < 2:
        return np.array([np.nan, np.nan])
    draws = rng.integers(0, len(s), size=(n_boot, len(s)))
    return np.percentile(s[draws].sum(axis=1) / n[draws].sum(axis=1), [2.5, 97.5])


def null_gross(trades, cfg, uni, start, end, n_null=1000, seed=11, history_days=None):
    """F2: random timing on eligible days of the same stocks (main track: setup days with the filter on), next-open
    entries, holding periods drawn from the track's own trades. Returns the null distribution of the mean gross."""
    import data
    hd = history_days or (end - start).days + 450
    cfg = dict(cfg, data=dict(cfg["data"], history_days=hd))
    nifty, raw = data.fetch_live(cfg, uni, end=end.date())
    frames, _, cal, _, _ = data.prepare(nifty, raw, cfg, uni)
    rng = np.random.default_rng(seed)
    h = trades.hold.to_numpy(int)
    pools = []
    for s, d in frames.items():
        pool = ((d.close > d.sma200) & d.ok & d.liquid & d.mkt_up & (d.date >= start) & (d.date <= end)).to_numpy()
        o = d.open.to_numpy(float)
        idx = np.flatnonzero(pool)
        idx = idx[idx + 1 + h.max() < len(o)]
        pools += [(o, i) for i in idx]
    if not pools:
        return np.array([])
    pick = rng.integers(0, len(pools), size=(n_null, len(h)))
    hs = rng.permuted(np.tile(h, (n_null, 1)), axis=1)
    out = np.empty(n_null)
    for r in range(n_null):
        out[r] = np.mean([pools[k][0][pools[k][1] + 1 + hh] / pools[k][0][pools[k][1] + 1] - 1
                          for k, hh in zip(pick[r], hs[r])])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--paper-dir")
    ap.add_argument("--null", action="store_true")
    a = ap.parse_args(argv)
    cfg, uni = core.load_config(), core.load_universe()
    paper = Path(a.paper_dir) if a.paper_dir else HERE / "paper"
    rf = cfg["cash_rate"]
    for tr in cfg["tracks"]:
        f = paper / f"equity_{tr}.csv"
        if not f.exists():
            print(f"{tr}: no ledger yet")
            continue
        eq = pd.read_csv(f, parse_dates=["date"])
        e = pd.Series(eq.equity.to_numpy(float), index=eq.date)
        tf = paper / f"trades_{tr}.csv"
        trades = pd.read_csv(tf, parse_dates=["sig_date", "entry_date", "exit_date"]) if tf.exists() else pd.DataFrame()
        days = (e.index[-1] - e.index[0]).days
        cap = cfg["paper"]["capital"]
        growth = e.iloc[-1] / cap
        print(f"\n== {cfg['tracks'][tr]['label']}: {e.index[0].date()} to {e.index[-1].date()} ({days} days, "
              f"{len(trades)} closed trades)")
        ex = growth / (1 + rf) ** (days / 365) - 1
        print(f"  Equity {e.iloc[-1]:,.0f} ({growth - 1:+.2%}); excess over {rf:.0%} cash {ex:+.2%} "
              f"({(1 + ex) ** (365 / days) - 1 if days >= 365 else float('nan'):+.2%} a year once 12 months exist)")
        dd = (e / e.cummax() - 1).min()
        print(f"  F3: excess over cash > 0 and max drawdown better than -10 %: excess {ex:+.2%}, max drawdown "
              f"{dd:+.2%} -> {'pass so far' if ex > 0 and dd > -0.10 else 'fail so far'}")
        if len(trades):
            for cost in (cfg["paper"]["cost"], 0.001):
                nx = trades.gross - cost - rf * (trades.exit_date - trades.entry_date).dt.days / 365
                lo, hi = boot_ci_month(trades.assign(nx=nx), "nx")
                print(f"  F1 at {cost:.2%} cost: mean net excess per trade {nx.mean():+.2%} "
                      f"(month-clustered 95 % CI {lo:+.2%} to {hi:+.2%}), win rate {(nx > 0).mean():.0%}")
            if a.null and tr == "main":
                nul = null_gross(trades, cfg, uni, e.index[0], e.index[-1])
                if len(nul):
                    print(f"  F2: mean gross {trades.gross.mean():+.2%} vs random timing 95th percentile "
                          f"{np.percentile(nul, 95):+.2%} (beats {(nul < trades.gross.mean()).mean():.1%} of runs)")
        runs = pd.read_csv(paper / "runs.csv") if (paper / "runs.csv").exists() else pd.DataFrame()
        if tr == "main":
            for k, v in kill_status(eq, cfg, runs, 0).items():
                print(f"  {k}: {v}")
    print("\nThe verdict is due after 24 months of paper trading (DESIGN.md section 11); earlier figures are "
          "descriptive.")


if __name__ == "__main__":
    main()
