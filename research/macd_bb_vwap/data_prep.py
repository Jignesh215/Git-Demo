"""Index futures data for the MACD + Bollinger + VWAP study (read-only Upstox GET requests).

Nifty and Bank Nifty futures, 5-minute candles with volume. For every window session d the front month is used: the
nearest monthly expiry strictly after d (so an expiry day trades the next month). Expired contracts come from the
expired-instruments API (Upstox Plus). The December 2026 contracts were still live; their keys were read on
10 December 2026 from Upstox's public instrument list (assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz):
NIFTY FUT 29 DEC 26 = NSE_FO|58875, BANKNIFTY FUT 29 DEC 26 = NSE_FO|58872.
Each contract is fetched from 10 calendar days before its first front-month session (indicator warm-up) to its last.
Stocks reuse research/data_cache/vp_fvg (checked there). Output: research/data_cache/macd_bb/<INDEX>_<expiry>.parquet
and results/futures_plan.csv. Run from the repository root:  python research/macd_bb_vwap/data_prep.py
"""
import sys
from datetime import timedelta
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH))
from upstox_client import Upstox  # noqa: E402

OUT = RESEARCH / "data_cache" / "macd_bb"
WIN_START, WIN_END = pd.Timestamp("2024-12-10"), pd.Timestamp("2026-12-09")
UND = {"NIFTY": "NSE_INDEX|Nifty 50", "BANKNIFTY": "NSE_INDEX|Nifty Bank"}
LIVE = {"NIFTY": ("2026-12-29", "NSE_FO|58875"), "BANKNIFTY": ("2026-12-29", "NSE_FO|58872")}
# Found on the first run (10 Dec 2026): these expired contracts return no candles at all; their sessions use the next
# month's contract instead (NIFTY 10-24 Dec 2024; BANKNIFTY 27 Feb - 26 Mar 2025).
NO_DATA = {("NIFTY", "2024-12-26"), ("BANKNIFTY", "2025-03-27")}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    u = Upstox(min_interval_s=0.15)
    u.limits = [(60.0, 400), (1800.0, 1700)]
    days = pd.read_parquet(RESEARCH / "data_cache" / "ema_system" / "NIFTY.parquet").date
    days = days[(days >= WIN_START) & (days <= WIN_END)]
    rows = []
    for name, und in UND.items():
        futs = {}
        for e in sorted(u.expiries(und)):
            if "2024-11-01" <= e <= "2026-12-31":
                f = u.expired_future_contracts(und, e)
                if len(f):
                    futs[e] = (f.instrument_key.iloc[0], "expired")
        futs[LIVE[name][0]] = (LIVE[name][1], "live")
        exps = sorted(e for e in futs if (name, e) not in NO_DATA)
        plan = {}
        for d in days:
            e = min(x for x in exps if x > d.strftime("%Y-%m-%d"))
            plan.setdefault(e, []).append(d)
        for e, ds in sorted(plan.items()):
            key, src = futs[e]
            start, end = (min(ds) - timedelta(days=10)).date(), max(ds).date()
            f = OUT / f"{name}_{e}.parquet"
            if not f.exists():
                df = u.expired_candles(key, "5minute", start, end) if src == "expired" else \
                    u.candles_v3(key, "minutes", 5, start, end)
                df.assign(expiry=e, key=key).to_parquet(f, index=False)
            x = pd.read_parquet(f)
            got = set(pd.to_datetime(x.ts).dt.tz_localize(None).dt.normalize())
            rows.append(dict(index=name, expiry=e, key=key, source=src, first_session=min(ds).date(),
                             last_session=max(ds).date(), sessions=len(ds), rows=len(x),
                             sessions_missing=sum(d not in got for d in ds), volume=int(x.volume.sum())))
    p = pd.DataFrame(rows)
    p.to_csv(HERE / "results" / "futures_plan.csv", index=False)
    print(p.groupby("index").agg(contracts=("expiry", "size"), sessions=("sessions", "sum"),
                                 missing=("sessions_missing", "sum")).to_string())
    print("requests:", u.n_requests)


if __name__ == "__main__":
    main()
