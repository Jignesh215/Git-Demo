"""Data for the Nifty Alpha Edge structure benchmark (read-only Upstox market data).

Fetches, for every signal week from 11 Dec 2024 to 2 Dec 2026:
- 1-minute candles of the four option legs (call at ATM and ATM + 200, put at ATM and ATM - 200) of the traded weekly
  expiry, for the ATM at both pre-registered decision times (14:30 and 10:15);
- 1-minute candles of the nearest Nifty future that is still listed on the last day of the hold;
plus 1-minute Nifty 50 spot and India VIX, and daily Nifty 50 closes (expiry settlement).

Nothing here computes a trade or a result. Outputs go to research/data_cache/nae (git-ignored).
"""
from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH))
from upstox_client import Upstox  # noqa: E402  (GET market-data endpoints only)

OUT = RESEARCH / "data_cache" / "nae"
UND = "NSE_INDEX|Nifty 50"
VIX = "NSE_INDEX|India VIX"
# The December 2026 future was still live on 10 Dec 2026; its key was read that day from Upstox's public instrument
# list (see macd_bb_vwap/data_prep.py).
LIVE_FUT = {"2026-12-29": "NSE_FO|58875"}
FIRST_WED, LAST_WED = pd.Timestamp("2024-12-11"), pd.Timestamp("2026-12-02")
DECISIONS = {"1430": 1430, "1015": 1015}
WIDTH = 200


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Regular-session 1-minute bars stamped 09:15..15:29 on whole minutes, IST wall clock, no duplicates."""
    if not len(df):
        return df
    d = df.copy()
    d["ts"] = pd.to_datetime(d.ts)
    if d.ts.dt.tz is not None:
        d["ts"] = d.ts.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    hm = d.ts.dt.hour * 100 + d.ts.dt.minute
    d = d[(hm >= 915) & (hm <= 1529) & (d.ts.dt.second == 0)]
    return d.drop_duplicates("ts").sort_values("ts").reset_index(drop=True)


def atm(spot: float, step: float = 50.0) -> float:
    """Nearest strike on the 50-point grid; a tie goes to the lower strike (Definition 3.3)."""
    lo = np.floor(spot / step) * step
    return float(lo if spot - lo <= lo + step - spot else lo + step)


def ltp_before(bars: pd.DataFrame, instant: pd.Timestamp) -> tuple[float, pd.Timestamp | None]:
    """Last traded price at a whole-minute instant: close of the latest bar stamped before it, same session."""
    b = bars[(bars.ts < instant) & (bars.ts >= instant.normalize())]
    if not len(b):
        return np.nan, None
    return float(b.close.iloc[-1]), b.ts.iloc[-1]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    u = Upstox()
    start, end = FIRST_WED - timedelta(days=10), pd.Timestamp("2026-12-09")

    spot = clean(u.candles_v3(UND, "minutes", 1, start.date(), end.date()))
    vix = clean(u.candles_v3(VIX, "minutes", 1, start.date(), end.date()))
    daily = u.candles_v3(UND, "days", 1, start.date(), end.date())
    daily["ts"] = pd.to_datetime(daily.ts)
    if daily.ts.dt.tz is not None:
        daily["ts"] = daily.ts.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    daily["day"] = daily.ts.dt.normalize()
    spot.to_parquet(OUT / "spot_1m.parquet")
    vix.to_parquet(OUT / "vix_1m.parquet")
    daily[["day", "open", "high", "low", "close"]].to_parquet(OUT / "spot_daily.parquet")
    tdays = set(daily.day)

    exps = sorted(pd.Timestamp(e) for e in u.expiries(UND))
    # monthly futures expiries: the last listed weekly expiry of each calendar month
    mexp = sorted({max(e for e in exps if (e.year, e.month) == ym) for ym in {(e.year, e.month) for e in exps}})
    futs = {}
    for e in mexp:
        fc = u.expired_future_contracts(UND, e.strftime("%Y-%m-%d"))
        if len(fc):
            futs[e] = fc.instrument_key.iloc[0]
    for e, k in LIVE_FUT.items():
        futs[pd.Timestamp(e)] = k

    weeks, opt_parts, fut_parts = [], [], []
    for wed in pd.date_range(FIRST_WED, LAST_WED, freq="W-WED"):
        d = wed if wed in tdays else (wed + timedelta(days=1) if wed + timedelta(days=1) in tdays else None)
        if d is None:
            weeks.append(dict(wed=wed, d=pd.NaT, note="no signal day (Wed and Thu closed)"))
            continue
        after = [e for e in exps if e > d]
        e_star = after[1] if (after[0] - d).days <= 1 and len(after) > 1 else after[0]
        tue = d + timedelta(days=(1 - d.weekday()) % 7)            # the Tuesday following d
        sched = tue in tdays and tue <= e_star                       # scheduled 15:10 exit happens
        data_end = tue if sched else e_star                          # otherwise the legs reach expiry settlement
        fut_e = min(e for e in futs if e >= data_end)
        row = dict(wed=wed, d=d, e_star=e_star, tue=tue, sched_exit=sched, data_end=data_end,
                   fut_expiry=fut_e, fut_key=futs[fut_e], note="")
        sd = spot[spot.ts.dt.normalize() == d]
        cons = u.expired_option_contracts(UND, e_star.strftime("%Y-%m-%d"))
        cons = cons[["instrument_key", "strike_price", "instrument_type", "lot_size"]]
        legs = set()
        for tag, hm in DECISIONS.items():
            tf = d + pd.Timedelta(hours=hm // 100, minutes=hm % 100 + 1)   # orders go out one minute after the decision
            s, _ = ltp_before(sd, tf)
            a = atm(s)
            row[f"spot_{tag}"], row[f"atm_{tag}"] = s, a
            legs |= {(a, "CE"), (a + WIDTH, "CE"), (a, "PE"), (a - WIDTH, "PE")}
        for k, typ in sorted(legs):
            c = cons[(cons.strike_price == k) & (cons.instrument_type == typ)]
            if not len(c):
                row["note"] += f" missing {typ}{k:.0f};"
                continue
            key, lot = c.instrument_key.iloc[0], int(c.lot_size.iloc[0])
            row["lot"] = lot
            b = clean(u.expired_candles(key, "1minute", d.date(), data_end.date()))
            opt_parts.append(b.assign(key=key, strike=k, type=typ, expiry=e_star, d=d, lot=lot))
        fk = futs[fut_e]
        if fk in LIVE_FUT.values():
            fb = clean(u.candles_v3(fk, "minutes", 1, d.date(), data_end.date()))
        else:
            fb = clean(u.expired_candles(fk, "1minute", d.date(), data_end.date()))
        fut_parts.append(fb.assign(key=fk, d=d))
        weeks.append(row)
        print(d.date(), e_star.date(), "sched" if sched else "settle", row.get("atm_1430"), row["note"], u.n_requests,
              flush=True)

    pd.DataFrame(weeks).to_csv(OUT / "weeks.csv", index=False)
    pd.concat(opt_parts).reset_index(drop=True).to_parquet(OUT / "opt_1m.parquet")
    pd.concat(fut_parts).reset_index(drop=True).to_parquet(OUT / "fut_1m.parquet")
    print("requests", u.n_requests)


if __name__ == "__main__":
    main()
