"""Data for the OI + CPR + EMA 20 study. Read-only Upstox GET requests; the token comes from UPSTOX_ACCESS_TOKEN.

1. Nifty 50 spot 5-minute bars: stored panel (to 2026-12-04) spliced with a live fetch from 2026-12-01; the overlap
   must match exactly.
2. Nifty option open interest: for every window session d, the nearest weekly expiry strictly after d, strikes at the
   money (previous official close rounded to 50) +/- 10 strikes, calls and puts, 5-minute candles with OI, from a week
   before the first session that uses the expiry to the last one. Expired contracts come from the expired-instruments
   API (Upstox Plus); the expiry still live on the last days comes from the live contract list.
Outputs (gitignored): research/data_cache/oi_cpr/NIFTY_5m.parquet, research/data_cache/oi_cpr/opt_<expiry>.parquet.
Summary: research/oi_cpr/results/data_check.csv and oi_plan.csv.
Run from the repository root:  python research/oi_cpr/data_prep.py
"""
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH))
from upstox_client import Upstox  # noqa: E402

OUT = RESEARCH / "data_cache" / "oi_cpr"
UND = "NSE_INDEX|Nifty 50"
STEP, NSTR = 50, 10
# Probed 10 Dec 2026 (results/oi_probe.csv): of 105 expiries in the window, only this monthly expiry returns no candles
# for any contract, interval or date range. Sessions that would use it take the next expiry instead.
NO_DATA = {"2024-12-26"}
WIN_START, WIN_END = pd.Timestamp("2024-12-10"), pd.Timestamp("2026-12-09")


def patient(fn, *args, tries=60):
    """Retry through Upstox rate limiting (HTTP 429): wait a minute and try again, up to `tries` times."""
    for k in range(tries):
        try:
            return fn(*args)
        except RuntimeError as e:
            if "Exhausted retries" not in str(e) or k == tries - 1:
                raise
            print(f"    rate limited; waiting 60 s (attempt {k + 1})", flush=True)
            time.sleep(60)


def spot(u):
    stored = pd.read_parquet(RESEARCH / "ema_pullback" / "panel" / "NIFTY_5m.parquet")
    live = u.candles_v3(UND, "minutes", 5, date(2026, 12, 1), date(2026, 12, 9))
    px = ["open", "high", "low", "close"]
    m = stored.merge(live, on="ts", suffixes=("_s", "_l"))
    bad = int((m[[f"{c}_s" for c in px]].to_numpy() != m[[f"{c}_l" for c in px]].to_numpy()).any(axis=1).sum())
    out = pd.concat([stored, live[live.ts > stored.ts.max()]]).drop_duplicates("ts").sort_values("ts")
    out.reset_index(drop=True).to_parquet(OUT / "NIFTY_5m.parquet", index=False)
    return dict(item="NIFTY 5-minute spot", overlap=len(m), mismatched=bad, added=int((live.ts > stored.ts.max()).sum()),
                last=str(out.ts.max())[:16])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (HERE / "results").mkdir(exist_ok=True)
    u = Upstox(min_interval_s=0.12)
    u.limits = [(60.0, 400), (1800.0, 1700)]  # below Upstox's 500/min and 2,000/30 min, leaving room for other calls
    checks = [patient(spot, u)]
    daily = pd.read_parquet(RESEARCH / "data_cache" / "ema_system" / "NIFTY.parquet").set_index("date")
    prev_close = daily.close.shift(1)
    days = daily.index[(daily.index >= WIN_START) & (daily.index <= WIN_END)]
    expired = sorted(patient(u.expiries, UND))
    live_con = pd.DataFrame(patient(u._get, "/v2/option/contract", {"instrument_key": UND})["data"])
    live = sorted(set(live_con.expiry))
    all_exp = sorted(set(expired) | set(live))
    plan = {}
    for d in days:
        e = min(x for x in all_exp if x > d.strftime("%Y-%m-%d") and x not in NO_DATA)
        atm = round(prev_close[d] / STEP) * STEP
        p = plan.setdefault(e, {"days": [], "strikes": set(), "atm": []})
        p["days"].append(d)
        p["atm"].append(atm)
        p["strikes"].update(atm + STEP * k for k in range(-NSTR, NSTR + 1))
    rows, t0, n_req0 = [], time.time(), u.n_requests
    for i, (e, p) in enumerate(sorted(plan.items())):
        f = OUT / f"opt_{e}.parquet"
        src = "expired" if e in expired else "live"
        if not f.exists():
            con = patient(u.expired_option_contracts, UND, e) if src == "expired" else live_con[live_con.expiry == e]
            con = con[con.strike_price.isin(p["strikes"]) & con.instrument_type.isin(["CE", "PE"])]
            start, end = (min(p["days"]) - timedelta(days=7)).date(), max(p["days"]).date()
            frames = []
            for r in con.itertuples():
                if src == "expired":
                    df = patient(u.expired_candles, r.instrument_key, "5minute", start, end)
                else:
                    df = patient(u.candles_v3, r.instrument_key, "minutes", 5, start, end)
                if len(df):
                    df = df.assign(strike=float(r.strike_price), type=r.instrument_type, key=r.instrument_key,
                                   lot=int(r.lot_size))
                    frames.append(df)
            pd.concat(frames).assign(expiry=e).to_parquet(f, index=False)
        x = pd.read_parquet(f)
        rows.append(dict(expiry=e, source=src, first_day=min(p["days"]).date(), last_day=max(p["days"]).date(),
                         sessions=len(p["days"]), strikes_needed=len(p["strikes"]), contracts=x.key.nunique(),
                         rows=len(x), atm_min=min(p["atm"]), atm_max=max(p["atm"])))
        if (i + 1) % 5 == 0:
            print(f"  {i + 1}/{len(plan)} expiries, {u.n_requests - n_req0} requests, {time.time() - t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_csv(HERE / "results" / "oi_plan.csv", index=False)
    pd.DataFrame(checks).to_csv(HERE / "results" / "data_check.csv", index=False)
    print(f"DONE: {len(plan)} expiries, {sum(r['contracts'] for r in rows)} contracts, "
          f"{u.n_requests - n_req0} requests, {time.time() - t0:.0f}s; spot check {checks[0]}", flush=True)


if __name__ == "__main__":
    main()
