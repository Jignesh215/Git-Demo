"""Real-data backtest of the PDF's weekly trade, direction set by India VIX at 14:31 (pulled fresh), for a window.

    python research/nifty_alpha_edge/study_real.py 6m    # last 6 months: signals 10 Jun - 2 Dec 2026
    python research/nifty_alpha_edge/study_real.py 2y    # last 2 years: signals from 11 Dec 2024 (first trade 26 Dec)

- India VIX is pulled again from Upstox into an empty cache folder, so no earlier download is reused, and compared
  minute by minute with the stored copy.
- Every price is an actual traded price (1-minute candles from Upstox): no slippage is added in the main result.
- Charges at the rates in force on each trade date (STT 0.15 % on option sales from 1 April 2026, 0.10 % before).
Needs UPSTOX_ACCESS_TOKEN (read-only market data).
"""
from __future__ import annotations

import os
import sys
import tempfile
from datetime import date
from pathlib import Path

os.environ["UPSTOX_CACHE"] = tempfile.mkdtemp(prefix="vix_fresh_")   # before upstox_client is imported

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import data_nae as DN  # noqa: E402
import engine_nae as E  # noqa: E402
from upstox_client import Upstox  # noqa: E402  (read-only market data)

RES = HERE / "results"
END = pd.Timestamp("2026-12-09")
WINDOWS = {"6m": dict(start=pd.Timestamp("2026-06-10"), vix_from=date(2026, 6, 1), day_fmt="%a %d %b"),
           "2y": dict(start=pd.Timestamp("2024-12-11"), vix_from=date(2024, 12, 1), day_fmt="%a %d %b %y")}
LAST6 = pd.Timestamp("2026-06-10")


def pull_vix(tag: str, start: date) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    u = Upstox()
    m1 = DN.clean(u.candles_v3(DN.VIX, "minutes", 1, start, END.date()))
    dy = u.candles_v3(DN.VIX, "days", 1, start, END.date())
    dy["ts"] = pd.to_datetime(dy.ts)
    if dy.ts.dt.tz is not None:
        dy["ts"] = dy.ts.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    old = pd.read_parquet(E.DD / "vix_1m.parquet")
    mg = m1.merge(old[["ts", "close"]], on="ts", how="left", suffixes=("", "_stored"))
    cmp = dict(requests=u.n_requests, bars=len(m1), first=m1.ts.min(), last=m1.ts.max(),
               matched=int(mg.close_stored.notna().sum()), max_diff=float((mg.close - mg.close_stored).abs().max()))
    m1.to_parquet(E.DD / f"vix_1m_fresh_{tag}.parquet")
    return m1, dy, cmp


def fmt_contract(k: float, typ: str, e: pd.Timestamp) -> str:
    return f"{k:.0f} {typ} {e:%d %b}"


def vix_sides(D: E.Data, days) -> np.ndarray:
    return np.array([E.vix_side(D, d, 1430)[0] for d in days])


def run(tag: str) -> None:
    cfg = WINDOWS[tag]
    start = cfg["start"]
    vix1m, vixd, cmp = pull_vix(tag, cfg["vix_from"])
    print("VIX pull:", cmp)
    D = E.load()
    D.vix = E.Series1m.of(vix1m)               # decisions read the fresh VIX only
    weeks = D.weeks[D.weeks.d >= start].reset_index(drop=True)
    DW = E.Data(weeks, D.opt, D.fut, D.spot, D.vix, D.close, D.lot)
    days = pd.DatetimeIndex(np.unique(D.spot.ts.astype("datetime64[D]")))
    out = {}
    for name, slip in (("real", 0.0), ("bidask", 0.25)):
        t = E.all_trades(DW, 1430, slip, mark_days=True, stt_dated=True)
        sel = E.pick(t, vix_sides(DW, weeks.d))
        eq = E.daily_equity(sel, days[(days >= sel.entry_t.min().normalize()) & (days <= sel.exit_t.max().normalize())])
        m = E.metrics(sel, eq)
        ref = {arm: E.pick(t, np.full(len(weeks), s)).net.sum() for arm, s in (("bearish", -1), ("bullish", 1))}
        out[name] = (t, sel, eq, m, ref)

    t, sel, eq, m, ref = out["real"]
    e_star = weeks.set_index("d").e_star
    fmt = cfg["day_fmt"]
    log, cum = [], E.CAPITAL
    for r in sel.itertuples(index=False):
        v, _ = DW.vix.ltp(E.order_instant(r.d, 1430))
        cum += r.net
        log.append({
            "Week (signal day)": f"{r.d:{fmt}}",
            "Signal date": f"{r.d:%Y-%m-%d}",
            "VIX at 14:31": round(v, 2),
            "Direction": "Bearish (bear call)" if r.side == -1 else "Bullish (bull put)",
            "Sold": f"{fmt_contract(r.k_short, r.typ, e_star[r.d])} @ {r.fill_short:.2f}",
            "Bought": f"{fmt_contract(r.k_long, r.typ, e_star[r.d])} @ {r.fill_long:.2f}",
            "Expiry": f"{e_star[r.d]:%Y-%m-%d}",
            "Credit (pts)": round(r.credit, 2),
            "Futures at entry": round(r.f0, 2),
            "Exit": {"target": "Futures target", "scheduled": "Tue 15:10", "settle": "Expiry settlement"}[r.exit],
            "Exit time": f"{r.exit_t:{fmt} %H:%M}",
            "Exit date": f"{r.exit_t:%Y-%m-%d %H:%M}",
            "Bought back short @": round(r.close_short, 2),
            "Sold long @": round(r.close_long, 2),
            "P&L (pts/unit)": round(r.pts, 2),
            "Qty per leg": int(r.qty),
            "Gross ₹": round(r.gross, 2),
            "Charges ₹": round(r.charges, 2),
            "Net ₹": round(r.net, 2),
            "Equity ₹": round(cum, 2),
            "Year": int(r.year),
            "Era": r.era,
        })
    pd.DataFrame(log).to_csv(RES / f"trades_{tag}_vix_real.csv", index=False)
    msum = pd.DataFrame({k: v[3] for k, v in out.items()}).T
    msum["ref_bearish"] = [v[4]["bearish"] for v in out.values()]
    msum["ref_bullish"] = [v[4]["bullish"] for v in out.values()]
    msum.to_csv(RES / f"summary_{tag}_vix_real.csv")
    eq.rename("equity").to_frame().to_csv(RES / f"equity_{tag}_vix_real.csv")
    vixd[["ts", "open", "high", "low", "close"]].to_csv(RES / f"vix_daily_{tag}.csv", index=False)
    pd.Series(cmp).to_csv(RES / f"vix_pull_check_{tag}.csv", header=["value"])

    # context: the same rule on the same real prices outside / inside sub-periods, statistics, random directions.
    # Weeks outside the fresh pull read the stored VIX (identical where both exist, checked above).
    Dall = E.load()
    tall = E.all_trades(Dall, 1430, 0.0, stt_dated=True)
    selall = E.pick(tall, vix_sides(Dall, Dall.weeks.d))
    pre = selall[selall.d < start]
    lo, hi = E.month_boot(sel.net.to_numpy(), sel.month.to_numpy())
    rnd = E.random_runs(t, 1000)
    ex = dict(pre_n=len(pre), pre_net=pre.net.sum(), pre_win=(pre.net > 0).mean() if len(pre) else np.nan,
              mean_net=sel.net.mean(), ci_lo=lo, ci_hi=hi,
              rnd_p05=rnd.total.quantile(.05), rnd_p50=rnd.total.median(), rnd_p95=rnd.total.quantile(.95),
              rnd_p_loss=(rnd.total < 0).mean(), rnd_rank=(rnd.total < sel.net.sum()).mean(),
              last6_n=int((sel.d >= LAST6).sum()), last6_net=sel[sel.d >= LAST6].net.sum(),
              first_n=int((sel.d < LAST6).sum()), first_net=sel[sel.d < LAST6].net.sum(),
              weeks=len(weeks), skipped=len(weeks) - len(sel))
    for k, g in sel.groupby("year"):
        ex.update({f"year{k}_n": len(g), f"year{k}_net": g.net.sum(), f"year{k}_win": (g.net > 0).mean()})
    for k, g in sel.groupby("era"):
        kk = "thu" if k.startswith("Thursday") else "tue"
        ex.update({f"era_{kk}_n": len(g), f"era_{kk}_net": g.net.sum(), f"era_{kk}_win": (g.net > 0).mean()})
    pd.DataFrame([ex]).to_csv(RES / f"extras_{tag}_vix_real.csv", index=False)

    # one week's charges, written out by hand
    r = sel[sel.exit != "settle"].iloc[0]
    stt = E.stt_rates(r.d)[0]
    buys = (r.fill_long + r.close_short) * r.qty
    sells = (r.fill_short + r.close_long) * r.qty
    brk, exch, sebi = 80.0, E.EXCH * (buys + sells), E.SEBI * (buys + sells)
    hand = brk + stt * sells + exch + sebi + E.STAMP_BUY * buys + E.GST * (brk + exch + sebi)
    print(f"charges check {r.d.date()}: hand {hand:.2f} engine {r.charges:.2f}")

    if tag == "6m":
        # 2-year report correction: dated STT vs the flat 0.10 % used there (primary settings)
        D2 = E.load()
        t0 = E.all_trades(D2, 1430, 0.25)
        t1 = E.all_trades(D2, 1430, 0.25, stt_dated=True)
        corr = []
        for arm in ("B", "V", "L"):
            sides = (np.full(t0.d.nunique(), -1) if arm == "B" else np.full(t0.d.nunique(), 1) if arm == "L"
                     else vix_sides(D2, t0.d.drop_duplicates()))
            a, b = E.pick(t0, sides).net.sum(), E.pick(t1, sides).net.sum()
            corr.append(dict(arm=arm, net_flat_stt=a, net_dated_stt=b, diff=b - a))
        pd.DataFrame(corr).to_csv(RES / "stt_correction_2y.csv", index=False)
        print(pd.DataFrame(corr).to_string(index=False))
    pd.set_option("display.width", 250)
    print(msum.T.to_string())
    print(pd.Series(ex).to_string())


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "6m")
