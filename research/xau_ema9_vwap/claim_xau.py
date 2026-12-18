"""The reel's opening trade: "GOLD sell 0.2, 4468.21 -> 4416.83, +1,027.60, closed 2026.09.07 11:14:31".

Downloads XAUUSD bid/ask minutes for 20 Aug - 8 Sep 2026 (newest first; stops going back once 4468.21 is found),
then reports when gold last traded at 4468.21 before the close, when it traded at 4416.83, how far it moved, and the
primary rules' trades in those days.

    python -I research/xau_ema9_vwap/claim_xau.py   -> results/XAU_claim.json
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import data_xau as D  # noqa: E402
import engine_ev as E  # noqa: E402

SELL, BUY = 4468.21, 4416.83
CLOSE_LATEST = pd.Timestamp("2026-09-07 11:14:31", tz="UTC")       # broker time is UTC+0 to UTC+3: the latest case


def main():
    D.RAW.mkdir(parents=True, exist_ok=True)
    days = [date(2026, 9, 8) - timedelta(k) for k in range(20)]
    days = [d for d in days if d.weekday() != 5]
    frames, found = [], None
    for d in days:
        if found is not None and (found - d).days > 2:           # two extra days of history for the indicators
            break
        for s in ("BID", "ASK"):
            D.fetch(d, s)
        b, a = D.decode(D.RAW / f"{d:%Y%m%d}_BID.bi5", d), D.decode(D.RAW / f"{d:%Y%m%d}_ASK.bi5", d)
        if b is None or a is None:
            continue
        m = b.merge(a, on="ts", suffixes=("", "_a")).rename(
            columns={"o_a": "ao", "h_a": "ah", "l_a": "al", "c_a": "ac", "v_a": "va"})
        m["v"] = m.v + m.va
        frames.append(m[["ts", "o", "h", "l", "c", "ao", "ah", "al", "ac", "v"]])
        lo = np.minimum(m.l, m.al)
        hi = np.maximum(m.h, m.ah)
        if found is None and ((lo <= SELL) & (hi >= SELL) & (m.ts < CLOSE_LATEST) & (m.v > 0)).any():
            found = d
        print(d, "days so far", len(frames), f"sell price seen on {found}" if found else "", flush=True)
    df = pd.concat(frames).sort_values("ts").reset_index(drop=True)
    df = df[df.v > 0].reset_index(drop=True)
    out = dict(days=sorted({str(t.date()) for t in df.ts}))
    lo, hi = np.minimum(df.l, df.al), np.maximum(df.h, df.ah)
    at_sell = df.ts[(lo <= SELL) & (hi >= SELL) & (df.ts < CLOSE_LATEST)]
    out["last_time_at_sell_price"] = str(at_sell.max()) if len(at_sell) else None
    if len(at_sell):
        after = df[df.ts > at_sell.max()]
        hit = after.ts[(np.minimum(after.l, after.al) <= BUY) & (np.maximum(after.h, after.ah) >= BUY)]
        out["first_time_at_buy_price_after"] = str(hit.min()) if len(hit) else None
        seg = df[(df.ts >= at_sell.max()) & (df.ts <= CLOSE_LATEST)]
        out["lowest_bid_between"] = float(seg.l.min())
        out["highest_ask_between"] = float(seg.ah.max())
        out["hours_between_sell_price_and_close"] = (CLOSE_LATEST - at_sell.max()).total_seconds() / 3600
    sep7 = df[(df.ts >= "2026-09-06 21:00") & (df.ts < "2026-09-08 00:00")]
    out["sep7_bid_range"] = [float(sep7.l.min()), float(sep7.h.max())] if len(sep7) else None
    P = E.prepare(df, "XAU")
    t = E.run(P, "A")
    t = t[t.ts_in >= pd.Timestamp("2026-09-03", tz="UTC")]
    out["rules_trades_3_to_8_sep"] = dict(trades=len(t), avg_R=float(t.R.mean()) if len(t) else None,
                                          shorts_near_sell_price=int(((t.side == -1) & (abs(t.fill - SELL) < 5)).sum()),
                                          biggest_target_move=float((abs(t.target - t.fill)).max()) if len(t) else None,
                                          median_stop_distance=float(t.risk.median()) if len(t) else None)
    with open(HERE / "results" / "XAU_claim.json", "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
