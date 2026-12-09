"""Oversold-40F daily paper cycle (DESIGN.md sections 6 and 7). It never sends an order to any broker.

Run from the repository root, once a day before 09:00 IST, after the previous session's daily candle is available:

    python research/oversold40/run_daily.py

It fetches about three years of daily candles (read-only), processes every session since the last run (catch-up),
updates the paper ledger in research/oversold40/paper/ and writes the order sheet for the next open.

Options: --dry-run (compute and print, write nothing). Test options: --offline-asof YYYY-MM-DD (stored panel instead of
the network), --paper-dir DIR, --start YYYY-MM-DD, --capital X, --cost X, --fractional.
"""
import argparse
import json
import math
import subprocess
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import core
import data
import evaluate

HERE = Path(__file__).resolve().parent


# ---- ledger files ----------------------------------------------------------------------------------------------------
def git_info():
    try:
        c = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=HERE, capture_output=True, text=True,
                           timeout=10).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "*.py", "config.json", "universe.json"], cwd=HERE,
                               capture_output=True, text=True, timeout=10).stdout.strip()
        return c or "unknown", bool(dirty)
    except Exception:
        return "unknown", True


def append_csv(path, df, cols=None):
    if df is None or not len(df):
        return
    if cols is not None:
        df = df.reindex(columns=cols)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, mode="a", header=not path.exists(), index=False)


def load_state(paper, track):
    f = paper / f"state_{track}.json"
    return json.load(open(f)) if f.exists() else None


def save_state(paper, track, st):
    paper.mkdir(parents=True, exist_ok=True)
    with open(paper / f"state_{track}.json", "w") as fh:
        json.dump(st, fh, indent=1)


def deadline(day):
    """09:00 IST on the next weekday after `day`: an order sheet produced later than this is flagged as late."""
    nxt = day + pd.Timedelta(days=1)
    while nxt.weekday() >= 5:
        nxt += pd.Timedelta(days=1)
    return datetime(nxt.year, nxt.month, nxt.day, 9, 0, tzinfo=data.IST)


EQ_COLS = ["date", "equity", "cash", "invested", "exposure", "positions", "new", "late", "run_at"]
TR_COLS = ["sym", "sig_date", "entry_date", "exit_date", "entry", "exit", "alloc", "units", "hold", "why", "gross",
           "net", "fin", "net_x"]
FILL_COLS = ["date", "sym", "side", "units", "price", "cash_flow", "why"]
EV_COLS = ["date", "sym", "event", "rsi"]
RUN_COLS = ["run_at", "status", "latest", "sessions", "late", "coverage", "missing", "revisions", "decision_revisions",
            "jumps", "commit", "dirty", "config"]


def inputs_frame(frames, syms, day):
    rows = []
    for s in syms:
        d = frames[s]
        r = d[d.date == day]
        if len(r):
            r = r.iloc[0]
            rows.append(dict(sym=s, candle=True, open=r.open, close=r.close, rsi5=r.rsi5, sma200=r.sma200,
                             liq_cr=r.liq / 1e7 if pd.notna(r.liq) else np.nan, liquid=bool(r.liquid), ok=bool(r.ok),
                             mkt_up=bool(r.mkt_up), setup=bool(r.setup), signal=bool(r.signal), seg=int(r.seg)))
        else:
            rows.append(dict(sym=s, candle=False))
    return pd.DataFrame(rows)


def revision_check(paper, last_done, frames, syms):
    """Compare the stored inputs of the last processed session with the fresh fetch (DESIGN.md section 5, step 5)."""
    f = paper / "inputs" / f"{last_done.date()}.csv"
    if last_done is None or not f.exists():
        return pd.DataFrame(), 0
    old = pd.read_csv(f).set_index("sym")
    new = inputs_frame(frames, syms, last_done).set_index("sym")
    rows, flips = [], 0
    for s in syms:
        if s not in old.index or not old.loc[s, "candle"] or not new.loc[s, "candle"]:
            continue
        rc = new.loc[s, "close"] / old.loc[s, "close"]
        ro = new.loc[s, "open"] / old.loc[s, "open"]
        flip = [k for k in ("signal", "setup") if bool(old.loc[s, k]) != bool(new.loc[s, k])]
        if (old.loc[s, "rsi5"] > 50) != (new.loc[s, "rsi5"] > 50):
            flip.append("rsi5>50")
        if abs(rc - 1) > 1e-9 or abs(ro - 1) > 1e-9 or flip:
            rows.append(dict(session=last_done.date(), sym=s, old_close=old.loc[s, "close"],
                             new_close=new.loc[s, "close"], close_ratio=rc, open_ratio=ro,
                             uniform=abs(rc - ro) < 1e-6 and abs(rc - 1) > 1e-6, decision_change=";".join(flip)))
            flips += bool(flip)
    return pd.DataFrame(rows), flips


def corporate_actions(book, day, uni, cleaned):
    """Recorded breaks (universe.json) on held stocks and pending candidates (DESIGN.md section 5)."""
    out = []
    for j in np.flatnonzero(book.held):
        sym = book.syms[j]
        for bd in sorted(pd.Timestamp(x) for x in uni["breaks"].get(sym, [])):
            if bd > day:
                continue
            if book.ent_day[j] < bd:                          # bought before the break: sell at the cum-date close
                d = cleaned[sym]
                prev = d[d.date < bd]
                if len(prev) and book.close_corporate_action(sym, day, prev.date.iloc[-1], prev.close.iloc[-1]):
                    out.append(f"{sym}: closed at the {prev.date.iloc[-1].date()} close before the {bd.date()} break")
                break
    keep = []
    for c in book.cand:
        brk = [pd.Timestamp(x) for x in uni["breaks"].get(book.syms[c[1]], [])]
        if any(c[2] < bd <= day for bd in brk):
            out.append(f"{book.syms[c[1]]}: candidate from {c[2].date()} dropped (break)")
        else:
            keep.append(c)
    book.cand = keep
    return out


# ---- order sheet -----------------------------------------------------------------------------------------------------
def fmt_rs(x):
    return f"₹{x:,.0f}"


def plan_orders(book, frames, syms, day, cfg):
    """What the book will do at the next open, estimated at today's close (whole shares are sized exactly this way)."""
    c2 = book.cost / 2
    last = {s: frames[s][frames[s].date <= day].iloc[-1] if (frames[s].date <= day).any() else None for s in syms}
    sells, held = [], []
    est_cash = book.cash
    for j in np.flatnonzero(book.held):
        s = syms[j]
        px = last[s].close if last[s] is not None else np.nan
        row = dict(sym=s, units=book.units[j], entry_date=book.ent_day[j].date(), entry=book.ent_px[j], close=px,
                   pnl=px / book.ent_px[j] - 1, rsi5=last[s].rsi5 if last[s] is not None else np.nan,
                   sig_date=book.sig_day[j].date())
        if book.pend[j]:
            row["reason"] = {"rsi": "RSI5 closed above 50", "time": "10-session time stop"}[book.pend_why[j]]
            sells.append(row)
            est_cash += book.units[j] * px * (1 - c2)
        else:
            held.append(row)
    free = book.slots - len(held)
    buys = []
    for r, j, sd, c_sig in sorted(book.cand, key=lambda x: (x[0], x[1])):
        s = syms[j]
        alloc = min(book.weight * book.prev_eq, est_cash)
        if book.integer:
            q = math.floor(alloc * (1 - c2) / c_sig) if alloc > 0 else 0
            amount = q * c_sig / (1 - c2)
        else:
            q, amount = alloc * (1 - c2) / c_sig, alloc
        lr = last[s]
        row = dict(sym=s, rsi5=r, close=c_sig, above_sma=c_sig / lr.sma200 - 1, liq_cr=lr.liq / 1e7, qty=q,
                   amount=amount)
        if book.integer and q < 1:
            row["status"] = "price above the allocation: skip"
        elif free <= 0 or len([b for b in buys if b["status"] == "BUY"]) >= book.max_new:
            row["status"] = "no free slot: skip"
        else:
            row["status"] = "BUY"
            free -= 1
            est_cash -= amount
        buys.append(row)
    return sells, buys, held, est_cash


def order_sheet(day, books, cfg, frames, syms, nifty_row, up_today, meta, checks, kill):
    L = []
    L.append(f"# Oversold-40F paper order sheet: for the open after {day.date()}")
    L.append("")
    L.append("**Paper only. No order has been sent to any broker.** Fills are booked at the official open of the next "
             "session (the pre-open auction price).")
    L.append("")
    L.append("| | |")
    L.append("|---|---|")
    L.append(f"| Data as of | close of {day.date()} |")
    L.append(f"| Generated | {meta['run_at']} IST{' (LATE: after the 09:00 deadline)' if meta['late'] else ''} |")
    L.append(f"| Code / config | commit {meta['commit']}{' (uncommitted changes!)' if meta['dirty'] else ''}, "
             f"config {cfg['_hash']} |")
    p = cfg["paper"]
    L.append(f"| Paper account | {fmt_rs(p['capital'])} per track at the start, "
             f"{'whole shares' if p['integer_shares'] else 'fractional units'}, cost {p['cost']:.2%} round trip |")
    L.append(f"| Market filter | Nifty {nifty_row.close:,.2f} vs SMA200 {nifty_row.sma200:,.2f}: "
             f"**{'ON: new entries allowed' if up_today else 'OFF: Nifty below its 200-day average, no new entries'}** "
             f"in the main track |")
    L.append("")
    rows_csv = []
    for tr, b in books.items():
        label = cfg["tracks"][tr]["label"]
        sells, buys, held, est_cash = plan_orders(b, frames, syms, day, cfg)
        L.append(f"## {label}")
        L.append("")
        eqv = b.prev_eq
        inv = eqv - b.cash
        L.append(f"Equity {fmt_rs(eqv)} | cash {fmt_rs(b.cash)} | invested {fmt_rs(inv)} ({inv / eqv:.1%}) | "
                 f"positions {int(b.held.sum())} of {b.slots}")
        L.append("")
        L.append(f"**SELL at the open ({len(sells)})**")
        L.append("")
        if sells:
            L.append("| Stock | Shares | Reason | Bought | Entry | Last close | Open P&L |")
            L.append("|---|---|---|---|---|---|---|")
            for r in sells:
                L.append(f"| {r['sym']} | {r['units']:g} | {r['reason']} | {r['entry_date']} | {r['entry']:,.2f} | "
                         f"{r['close']:,.2f} | {r['pnl']:+.2%} |")
                rows_csv.append(dict(track=tr, side="SELL", rank="", sym=r["sym"], qty=r["units"], ref_price=r["close"],
                                     amount=r["units"] * r["close"], reason=r["reason"], status="SELL"))
        else:
            L.append("None.")
        L.append("")
        n_buy = sum(r["status"] == "BUY" for r in buys)
        L.append(f"**BUY at the open ({n_buy} of {len(buys)} signals)**, lowest RSI5 first")
        L.append("")
        if buys:
            L.append("| # | Stock | RSI5 | Close | Above SMA200 | Liquidity (₹ cr/day) | Shares | Amount | Status |")
            L.append("|---|---|---|---|---|---|---|---|---|")
            for k, r in enumerate(buys, 1):
                q = f"{r['qty']:g}" if b.integer else f"{r['qty']:.4f}"
                L.append(f"| {k} | {r['sym']} | {r['rsi5']:.1f} | {r['close']:,.2f} | {r['above_sma']:+.1%} | "
                         f"{r['liq_cr']:,.0f} | {q} | {fmt_rs(r['amount'])} | {r['status']} |")
                rows_csv.append(dict(track=tr, side="BUY", rank=k, sym=r["sym"], qty=r["qty"], ref_price=r["close"],
                                     amount=r["amount"], reason=f"RSI5 {r['rsi5']:.2f}", status=r["status"]))
        else:
            L.append("None.")
        L.append("")
        L.append(f"**Held and staying ({len(held)})**")
        L.append("")
        if held:
            L.append("| Stock | Shares | Signal | Bought | Entry | Last close | RSI5 | Open P&L |")
            L.append("|---|---|---|---|---|---|---|---|")
            for r in held:
                L.append(f"| {r['sym']} | {r['units']:g} | {r['sig_date']} | {r['entry_date']} | {r['entry']:,.2f} | "
                         f"{r['close']:,.2f} | {r['rsi5']:.1f} | {r['pnl']:+.2%} |")
        else:
            L.append("None.")
        L.append("")
    L.append("## Data checks")
    L.append("")
    L.append(f"- Coverage: {checks['coverage']:.1%} of the 218 stocks have a candle for {day.date()}."
             + (f" Missing: {', '.join(checks['missing'])}." if checks["missing"] else ""))
    L.append(f"- Revisions of the previous session's data: {checks['revisions']}"
             + (f", of which {checks['decision_revisions']} would have changed a decision (kill switch K3)."
                if checks["decision_revisions"] else "."))
    if checks["rescaled"]:
        L.append(f"- Split or bonus re-adjustment applied to held stocks: {', '.join(checks['rescaled'])}.")
    if len(checks["jumps"]):
        L.append("- **Check for a corporate action** (gap or move beyond ±15 %): "
                 + ", ".join(f"{r.sym} (gap {r.gap:+.1%}, day {r.move:+.1%})" for r in checks["jumps"].itertuples())
                 + ". If it is a demerger, record the break in universe.json (README).")
    else:
        L.append("- No gap or daily move beyond ±15 %.")
    for msg in checks["corp"]:
        L.append(f"- Corporate action: {msg}.")
    L.append("")
    L.append("## Kill switches (main track, DESIGN.md section 11)")
    L.append("")
    for k, v in kill.items():
        L.append(f"- {k}: {v}")
    L.append("")
    L.append("Paper only. No order has been sent.")
    return "\n".join(L) + "\n", pd.DataFrame(rows_csv)


# ---- main ------------------------------------------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--offline-asof")
    ap.add_argument("--paper-dir")
    ap.add_argument("--start")
    ap.add_argument("--capital", type=float)
    ap.add_argument("--cost", type=float)
    ap.add_argument("--fractional", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    log = (lambda *x: None) if a.quiet else print
    cfg, uni = core.load_config(), core.load_universe()
    p = cfg["paper"]
    if a.start:
        p["start"] = a.start
    if a.capital:
        p["capital"] = a.capital
    if a.cost is not None:
        p["cost"] = a.cost
    if a.fractional:
        p["integer_shares"] = False
    paper = Path(a.paper_dir) if a.paper_dir else HERE / "paper"
    now = data.now_ist()
    commit, dirty = git_info()
    run = dict(run_at=now.strftime("%Y-%m-%d %H:%M:%S"), commit=commit, dirty=dirty, config=cfg["_hash"])

    log(f"Oversold-40F paper cycle, {run['run_at']} IST. No orders are sent.")
    if a.offline_asof:
        nifty, raw = data.fetch_offline(cfg, uni, a.offline_asof)
    else:
        nifty, raw = data.fetch_live(cfg, uni, log=log)
    ok, rep = data.validate(nifty, raw, cfg)
    run.update(latest=rep.get("latest", pd.NaT), coverage=rep.get("coverage", np.nan),
               missing=";".join(rep.get("missing", [])))
    if not ok:
        log("DATA CHECK FAILED, nothing written to the ledger:", "; ".join(rep["problems"]))
        if not a.dry_run:
            run.update(status="fail: " + "; ".join(rep["problems"]))
            append_csv(paper / "runs.csv", pd.DataFrame([run]), RUN_COLS)
        return 2

    frames, cleaned, cal, nifty_c, up = data.prepare(nifty, raw, cfg, uni)
    syms = [s["sym"] for s in uni["stocks"]]
    M = data.matrices(frames, syms, cal)
    states = {tr: load_state(paper, tr) for tr in cfg["tracks"]}
    lasts = {(st or {}).get("last_session") for st in states.values()}
    assert len(lasts) == 1, f"tracks out of step: {lasts}"
    last_done = pd.Timestamp(lasts.pop()) if states["main"] else None
    start = pd.Timestamp(p["start"])
    sessions = [d for d in cal if d >= start and (last_done is None or d > last_done)]
    if not sessions:
        if last_done is None:
            log(f"The first paper session ({start.date()}) is not in the data yet (latest candle: "
                f"{rep['latest'].date()}). Nothing written; run again once it is available.")
        else:
            log(f"No new session since {last_done.date()} (latest candle: {rep['latest'].date()}): nothing to do.")
        return 0

    rev, flips = revision_check(paper, last_done, frames, syms) if last_done is not None else (pd.DataFrame(), 0)
    books = {}
    for tr in cfg["tracks"]:
        books[tr] = (core.Book.from_state(states[tr], syms, cfg) if states[tr] else
                     core.Book(syms, cfg, p["cost"], p["capital"], p["integer_shares"]))
    rescaled = []
    for r in rev.itertuples() if len(rev) else []:
        if r.uniform:
            for b in books.values():
                b.rescale(r.sym, r.close_ratio)
            rescaled.append(f"{r.sym} x{r.close_ratio:.4f}")

    eq_rows = {tr: [] for tr in books}
    corp = []
    late_any = False
    for day in sessions:
        i = cal.get_loc(day)
        late = now > deadline(day) if not a.offline_asof else False
        late_any |= late
        for tr, b in books.items():
            corp += [f"[{tr}] {m}" for m in corporate_actions(b, day, uni, cleaned)]
            S = M["signal"][i] if cfg["tracks"][tr]["market_filter"] else M["setup"][i]

            def n_since(j, sd, day=day):
                own = M["own"][syms[j]]
                return int(np.searchsorted(own, np.datetime64(day), "right")
                           - np.searchsorted(own, np.datetime64(sd), "right"))

            rec = b.session(day, M["open"][i], M["close"][i], M["rsi5"][i], S, M["cf"][i],
                            np.zeros(len(syms), bool), n_since)
            rec.update(late=late, run_at=run["run_at"])
            eq_rows[tr].append(rec)
        if not a.dry_run:
            f = paper / "inputs" / f"{day.date()}.csv"
            f.parent.mkdir(parents=True, exist_ok=True)
            inputs_frame(frames, syms, day).to_csv(f, index=False)

    day = sessions[-1]
    jumps = data.jumps(cleaned, day, cfg["data"]["jump_flag"])
    checks = dict(coverage=rep["coverage"], missing=rep["missing"], revisions=len(rev), decision_revisions=flips,
                  rescaled=rescaled, jumps=jumps, corp=corp)
    run.update(status="ok", sessions=f"{sessions[0].date()}..{day.date()} ({len(sessions)})", late=late_any,
               revisions=len(rev), decision_revisions=flips, jumps=len(jumps))

    # ledger files (append-only, except the state snapshot)
    eq_frames = {}
    for tr, b in books.items():
        eq_new = pd.DataFrame(eq_rows[tr])
        old = paper / f"equity_{tr}.csv"
        eq_frames[tr] = pd.concat([pd.read_csv(old, parse_dates=["date"]), eq_new]) if old.exists() else eq_new
        if a.dry_run:
            continue
        append_csv(paper / f"equity_{tr}.csv", eq_new, EQ_COLS)
        append_csv(paper / f"trades_{tr}.csv", core.trades_frame(b.trades, b.cost, cfg["cash_rate"]), TR_COLS)
        append_csv(paper / f"fills_{tr}.csv", pd.DataFrame(b.fills), FILL_COLS)
        append_csv(paper / f"events_{tr}.csv", pd.DataFrame(b.events), EV_COLS)
        save_state(paper, tr, b.to_state())
    runs_old = pd.read_csv(paper / "runs.csv") if (paper / "runs.csv").exists() else pd.DataFrame(columns=RUN_COLS)
    kill = evaluate.kill_status(eq_frames["main"], cfg, runs_old, flips)

    nrow = nifty_c.assign(sma200=nifty_c.close.rolling(cfg["sma_len"], min_periods=cfg["sma_len"]).mean())
    nrow = nrow[nrow.date == day].iloc[0]
    meta = dict(run_at=run["run_at"], late=late_any, commit=commit, dirty=dirty)
    md, csv = order_sheet(day, books, cfg, frames, syms, nrow, bool(up.get(day, False)), meta, checks, kill)
    if a.dry_run:
        log(md)
        return 0
    od = paper / "orders"
    od.mkdir(parents=True, exist_ok=True)
    (od / f"after_{day.date()}.md").write_text(md)
    csv.to_csv(od / f"after_{day.date()}.csv", index=False)
    if len(rev):
        append_csv(paper / "revisions.csv", rev)
    append_csv(paper / "runs.csv", pd.DataFrame([run]), RUN_COLS)
    log(f"Processed {run['sessions']}. Order sheet: {od / f'after_{day.date()}.md'}")
    for tr, b in books.items():
        log(f"  {cfg['tracks'][tr]['label']}: equity {b.prev_eq:,.2f}, positions {int(b.held.sum())}, "
            f"candidates {len(b.cand)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
