"""Last 6 months on real data: the PDF's weekly trade, direction set by India VIX at 14:31 (pulled fresh).

- India VIX is pulled again from Upstox into an empty cache folder, so no earlier download is reused, and compared
  minute by minute with the stored copy.
- Every price is an actual traded price (1-minute candles from Upstox): no slippage is added in the main result.
- Charges at the rates in force on each trade date (STT 0.15 % on option sales from 1 April 2026).
Run from the repository root with UPSTOX_ACCESS_TOKEN set:  python research/nifty_alpha_edge/study_6m.py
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
START, END = pd.Timestamp("2026-06-10"), pd.Timestamp("2026-12-09")


def pull_vix() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    u = Upstox()
    m1 = DN.clean(u.candles_v3(DN.VIX, "minutes", 1, date(2026, 6, 1), END.date()))
    dy = u.candles_v3(DN.VIX, "days", 1, date(2026, 6, 1), END.date())
    dy["ts"] = pd.to_datetime(dy.ts)
    if dy.ts.dt.tz is not None:
        dy["ts"] = dy.ts.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    old = pd.read_parquet(E.DD / "vix_1m.parquet")
    mg = m1.merge(old[["ts", "close"]], on="ts", how="left", suffixes=("", "_stored"))
    cmp = dict(requests=u.n_requests, bars=len(m1), first=m1.ts.min(), last=m1.ts.max(),
               matched=int(mg.close_stored.notna().sum()), max_diff=float((mg.close - mg.close_stored).abs().max()))
    m1.to_parquet(E.DD / "vix_1m_fresh_6m.parquet")
    return m1, dy, cmp


def fmt_contract(k: float, typ: str, e: pd.Timestamp) -> str:
    return f"{k:.0f} {typ} {e:%d %b}"


def run() -> None:
    vix1m, vixd, cmp = pull_vix()
    print("VIX pull:", cmp)
    D = E.load()
    D.vix = E.Series1m.of(vix1m)               # decisions read the fresh VIX only
    weeks = D.weeks[D.weeks.d >= START].reset_index(drop=True)
    D6 = E.Data(weeks, D.opt, D.fut, D.spot, D.vix, D.close, D.lot)
    days = pd.DatetimeIndex(np.unique(D.spot.ts.astype("datetime64[D]")))
    out = {}
    for name, slip in (("real", 0.0), ("bidask", 0.25)):
        t = E.all_trades(D6, 1430, slip, mark_days=True, stt_dated=True)
        sides = np.array([E.vix_side(D6, d, 1430)[0] for d in weeks.d])
        sel = E.pick(t, sides)
        eq = E.daily_equity(sel, days[(days >= START) & (days <= sel.exit_t.max().normalize())])
        m = E.metrics(sel, eq)
        ref = {arm: E.pick(t, np.full(len(weeks), s)).net.sum() for arm, s in (("bearish", -1), ("bullish", 1))}
        out[name] = (t, sel, eq, m, ref)

    t, sel, eq, m, ref = out["real"]
    e_star = weeks.set_index("d").e_star
    log = []
    cum = E.CAPITAL
    for r in sel.itertuples(index=False):
        v, _ = D6.vix.ltp(E.order_instant(r.d, 1430))
        cum += r.net
        log.append({
            "Week (signal day)": f"{r.d:%a %d %b}",
            "VIX at 14:31": round(v, 2),
            "Direction": "Bearish (bear call)" if r.side == -1 else "Bullish (bull put)",
            "Sold": f"{fmt_contract(r.k_short, r.typ, e_star[r.d])} @ {r.fill_short:.2f}",
            "Bought": f"{fmt_contract(r.k_long, r.typ, e_star[r.d])} @ {r.fill_long:.2f}",
            "Credit (pts)": round(r.credit, 2),
            "Futures at entry": round(r.f0, 2),
            "Exit": {"target": "Futures target", "scheduled": "Tue 15:10", "settle": "Expiry settlement"}[r.exit],
            "Exit time": f"{r.exit_t:%a %d %b %H:%M}",
            "Bought back short @": round(r.close_short, 2),
            "Sold long @": round(r.close_long, 2),
            "P&L (pts/unit)": round(r.pts, 2),
            "Qty per leg": int(r.qty),
            "Gross ₹": round(r.gross, 2),
            "Charges ₹": round(r.charges, 2),
            "Net ₹": round(r.net, 2),
            "Equity ₹": round(cum, 2),
        })
    pd.DataFrame(log).to_csv(RES / "trades_6m_vix_real.csv", index=False)
    msum = pd.DataFrame({k: v[3] for k, v in out.items()}).T
    msum["ref_bearish"] = [v[4]["bearish"] for v in out.values()]
    msum["ref_bullish"] = [v[4]["bullish"] for v in out.values()]
    msum.to_csv(RES / "summary_6m_vix_real.csv")
    eq.rename("equity").to_frame().to_csv(RES / "equity_6m_vix_real.csv")
    vixd[["ts", "open", "high", "low", "close"]].to_csv(RES / "vix_daily_6m.csv", index=False)
    pd.Series(cmp).to_csv(RES / "vix_pull_check.csv", header=["value"])

    # one week's charges, written out by hand
    r = sel.iloc[0]
    buys = (r.fill_long + r.close_short) * r.qty
    sells = (r.fill_short + r.close_long) * r.qty
    brk, exch, sebi = 80.0, E.EXCH * (buys + sells), E.SEBI * (buys + sells)
    hand = brk + 0.0015 * sells + exch + sebi + E.STAMP_BUY * buys + E.GST * (brk + exch + sebi)
    print(f"charges check {r.d.date()}: hand {hand:.2f} engine {r.charges:.2f}")

    # 2-year report correction: dated STT vs the flat 0.10 % used there (primary settings)
    D2 = E.load()
    t0 = E.all_trades(D2, 1430, 0.25)
    t1 = E.all_trades(D2, 1430, 0.25, stt_dated=True)
    corr = []
    for arm in ("B", "V", "L"):
        sides = (np.full(t0.d.nunique(), -1) if arm == "B" else np.full(t0.d.nunique(), 1) if arm == "L"
                 else np.array([E.vix_side(D2, d, 1430)[0] for d in t0.d.drop_duplicates()]))
        a, b = E.pick(t0, sides).net.sum(), E.pick(t1, sides).net.sum()
        corr.append(dict(arm=arm, net_flat_stt=a, net_dated_stt=b, diff=b - a))
    pd.DataFrame(corr).to_csv(RES / "stt_correction_2y.csv", index=False)
    print(pd.DataFrame(corr).to_string(index=False))
    pd.set_option("display.width", 250)
    print(msum.T.to_string())
    print(pd.DataFrame(log).to_string(index=False))


if __name__ == "__main__":
    run()
