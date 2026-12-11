"""Data for the next-week Nifty direction study (read-only Upstox market data; nothing here tests a signal).

- Nifty 50 daily OHLC since 1995, India VIX daily since 2009, NIFTYBEES daily OHLCV since 2002 (volume proxy: the
  index itself has no volume), Nifty 50 15-minute bars since 2022.
- Friday 11 Dec 2026's official daily candle is published overnight; until then its bar is built from today's
  1-minute candles and flagged provisional. The post-close bar is checked against a past day's official close first.
Outputs: research/data_cache/nifty_weekly/ (git-ignored).
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from upstox_client import Upstox  # noqa: E402

OUT = HERE.parent / "data_cache" / "nifty_weekly"
NIFTY, VIX, BEES = "NSE_INDEX|Nifty 50", "NSE_INDEX|India VIX", "NSE_EQ|INF204KB14I2"
END = date(2026, 12, 11)


def naive(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["ts"] = pd.to_datetime(d.ts)
    if d.ts.dt.tz is not None:
        d["ts"] = d.ts.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    return d.sort_values("ts").drop_duplicates("ts").reset_index(drop=True)


def daily(u: Upstox, key: str, start: date) -> pd.DataFrame:
    d = naive(u.candles_v3(key, "days", 1, start, END))
    d["day"] = d.ts.dt.normalize()
    return d[["day", "open", "high", "low", "close", "volume"]]


def today_bar(u: Upstox, key: str) -> tuple[dict, pd.DataFrame]:
    b = u._get(f"/v3/historical-candle/intraday/{quote(key, safe='')}/minutes/1")["data"]["candles"]
    m = naive(pd.DataFrame(b, columns=["ts", "open", "high", "low", "close", "volume", "oi"][: len(b[0])]))
    hm = m.ts.dt.hour * 100 + m.ts.dt.minute
    reg = m[(hm >= 915) & (hm <= 1529)]
    post = m[hm >= 1530]
    bar = dict(day=reg.ts.iloc[0].normalize(), open=reg.open.iloc[0], high=reg.high.max(), low=reg.low.min(),
               close_1529=reg.close.iloc[-1], close_post=post.close.iloc[-1] if len(post) else float("nan"))
    return bar, m


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    u = Upstox()
    nifty = daily(u, NIFTY, date(1995, 1, 1))
    vix = daily(u, VIX, date(2009, 1, 1))
    bees = daily(u, BEES, date(2002, 1, 1))

    # how does the post-close 1-minute bar relate to the official close? check on the last three published days
    chk = []
    for d in nifty.day.iloc[-3:]:
        m = naive(u.candles_v3(NIFTY, "minutes", 1, d.date(), d.date()))
        hm = m.ts.dt.hour * 100 + m.ts.dt.minute
        chk.append(dict(day=d.date(), official=float(nifty.set_index("day").close.loc[d]),
                        last_1529=float(m[hm <= 1529].close.iloc[-1]),
                        last_post=float(m[hm >= 1530].close.iloc[-1]) if (hm >= 1530).any() else float("nan")))
    chk = pd.DataFrame(chk)
    print(chk.to_string(index=False))

    rows = []
    for key, df, name in ((NIFTY, nifty, "nifty"), (VIX, vix, "vix")):
        bar, m = today_bar(u, key)
        m.to_parquet(OUT / f"{name}_1m_today.parquet")
        if bar["day"] > df.day.max():
            # Decided from the check above, before any signal was tested: on 9-10 Dec the post-close bar equalled the
            # official close exactly and on 8 Dec it was ~4 points off, while the 15:29 bar was off by up to 52 points.
            use_post = name == "nifty" and pd.notna(bar["close_post"])
            close = bar["close_post"] if use_post else bar["close_1529"]
            df.loc[len(df)] = [bar["day"], bar["open"], bar["high"], bar["low"], close, 0]
            rows.append(dict(series=name, **bar, used=close, rule="post-close bar" if use_post else "15:29 bar"))
    pd.DataFrame(rows).to_csv(OUT / "provisional_today.csv", index=False)
    print(pd.DataFrame(rows).to_string(index=False))

    # NIFTYBEES today (volume proxy), Nifty futures today (OI), and the live option chain for the next expiry
    b, mb = today_bar(u, BEES)
    vol_today = float(mb[(mb.ts.dt.hour * 100 + mb.ts.dt.minute).between(915, 1529)].volume.sum())
    if b["day"] > bees.day.max():
        bees.loc[len(bees)] = [b["day"], b["open"], b["high"], b["low"], b["close_1529"], vol_today]
    fb, mf = today_bar(u, "NSE_FO|58875")        # NIFTY FUT 29 DEC 26 (key read 10 Dec 2026, macd_bb_vwap/data_prep.py)
    mf.to_parquet(OUT / "nifty_fut_1m_today.parquet")
    chain = u._get("/v2/option/chain", {"instrument_key": NIFTY, "expiry_date": "2026-12-15"})["data"]
    rows_c = []
    for r in chain:
        for side in ("call_options", "put_options"):
            md = (r.get(side) or {}).get("market_data") or {}
            gk = (r.get(side) or {}).get("option_greeks") or {}
            rows_c.append(dict(strike=r["strike_price"], type="CE" if side == "call_options" else "PE",
                               ltp=md.get("ltp"), oi=md.get("oi"), prev_oi=md.get("prev_oi"), volume=md.get("volume"),
                               bid=md.get("bid_price"), ask=md.get("ask_price"), iv=gk.get("iv"),
                               spot=r.get("underlying_spot_price"), pcr=r.get("pcr")))
    pd.DataFrame(rows_c).to_csv(OUT / "option_chain_2026-12-15_snapshot.csv", index=False)

    nifty.to_parquet(OUT / "nifty_daily.parquet")
    vix.to_parquet(OUT / "vix_daily.parquet")
    bees.to_parquet(OUT / "niftybees_daily.parquet")
    m15 = naive(u.candles_v3(NIFTY, "minutes", 15, date(2022, 1, 1), END))
    _, m1 = today_bar(u, NIFTY)
    t15 = m1[(m1.ts.dt.hour * 100 + m1.ts.dt.minute).between(915, 1529)].set_index("ts").resample(
        "15min", origin="start_day", offset="9h15min").agg(dict(open="first", high="max", low="min", close="last"))
    t15 = t15.dropna().reset_index()
    if t15.ts.min() > m15.ts.max():
        m15 = pd.concat([m15, t15], ignore_index=True)
    m15.to_parquet(OUT / "nifty_15m.parquet")
    print("nifty daily", nifty.day.min().date(), nifty.day.max().date(), len(nifty))
    print("vix daily", vix.day.min().date(), vix.day.max().date(), len(vix))
    print("niftybees daily", bees.day.min().date(), bees.day.max().date(), len(bees))
    print("nifty 15m", m15.ts.min(), m15.ts.max(), len(m15))
    print("requests", u.n_requests)


if __name__ == "__main__":
    main()
