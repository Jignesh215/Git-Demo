"""1-minute candles of every option contract any variant could trade (read-only Upstox GET requests).

Setups are found on the Nifty chart only (no exit is evaluated here); for each setup's entry instant the ATM strike and
both expiry rules (next expiry, and same-day expiry) are fetched for that day.

    python research/ema915_sweep/data_opt.py      (needs UPSTOX_ACCESS_TOKEN)
"""
import gzip
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import engine_sw as W  # noqa: E402
from upstox_client import Upstox  # noqa: E402
from study_sw import VARIANTS  # noqa: E402
sys.path.insert(0, str(HERE.parent / "nifty_alpha_edge"))
from data_nae import clean  # noqa: E402

UND = "NSE_INDEX|Nifty 50"
LIVE = ["2026-12-15"]                     # expiries still trading on 11 Dec 2026


def live_contracts() -> pd.DataFrame:
    """NIFTY option contracts of the live expiries, from Upstox's public instrument list."""
    f = W.DD / "NSE.json.gz"
    if not f.exists():
        r = requests.get("https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz", timeout=120)
        r.raise_for_status()
        f.write_bytes(r.content)
    d = json.load(gzip.open(f, "rt", encoding="utf-8"))
    ist = timezone(timedelta(hours=5, minutes=30))
    rows = [dict(expiry=pd.Timestamp(datetime.fromtimestamp(x["expiry"] / 1000, ist).date()), strike=float(x["strike_price"]),
                 type=x["instrument_type"], key=x["instrument_key"], lot=int(x["lot_size"]))
            for x in d if x.get("segment") == "NSE_FO" and x.get("underlying_symbol") == "NIFTY"
            and x.get("instrument_type") in ("CE", "PE")]
    df = pd.DataFrame(rows)
    return df[df.expiry.isin([pd.Timestamp(e) for e in LIVE])]


def main():
    u = Upstox(min_interval_s=0.15)
    spot = W.load_spot()
    sp = W.Spot(spot)
    exps = sorted({pd.Timestamp(e) for e in (W.DD / "expiries.txt").read_text().split()} | {pd.Timestamp(e) for e in LIVE})
    need = set()
    for name, ch in VARIANTS.items():
        p = dict(W.PRIMARY, **ch)
        S = W.setups(W.candles(spot, p["tf"]), p)
        for r in S.itertuples(index=False):
            k = W.atm(sp.ltp(r.entry_ts))
            typ = "CE" if r.side == 1 else "PE"
            for z in (False, True):
                need.add((r.day, W.choose_expiry(r.day, exps, z), k, typ))
        print(f"{name}: {len(S)} setups", flush=True)
    live = live_contracts()
    cons = {}
    parts = []
    for day, e, k, typ in sorted(need):
        if e in set(live.expiry):
            c = live[(live.expiry == e) & (live.strike == k) & (live.type == typ)]
            if not len(c):
                print("missing live", day.date(), e.date(), k, typ)
                continue
            key, lot = c.key.iloc[0], int(c.lot.iloc[0])
            b = clean(u.candles_v3(key, "minutes", 1, day.date(), day.date()))
        else:
            if e not in cons:
                cons[e] = u.expired_option_contracts(UND, e.strftime("%Y-%m-%d"))
            c = cons[e]
            c = c[(c.strike_price == k) & (c.instrument_type == typ)]
            if not len(c):
                print("missing expired", day.date(), e.date(), k, typ)
                continue
            key, lot = c.instrument_key.iloc[0], int(c.lot_size.iloc[0])
            b = clean(u.expired_candles(key, "1minute", day.date(), day.date()))
        parts.append(b.assign(key=key, day=day, expiry=e, strike=k, type=typ, lot=lot))
    opt = pd.concat(parts, ignore_index=True)
    opt.to_parquet(W.DD / "opt_1m.parquet", index=False)
    print("contracts", len(need), "fetched", len(parts), "rows", len(opt), "requests", u.n_requests)


if __name__ == "__main__":
    main()
