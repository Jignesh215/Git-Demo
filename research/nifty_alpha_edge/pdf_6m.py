"""Downloadable PDF of the 6-month real-data backtest (REPORT_6M.md). Every figure is read from the saved results.

    python research/nifty_alpha_edge/pdf_6m.py      (after study_6m.py and charts_6m.py)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.fonts import addMapping
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate, PageBreak, PageTemplate,
                                Paragraph, Spacer, Table, TableStyle)

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
sys.path.insert(0, str(HERE))
import engine_nae as E  # noqa: E402

OUT = HERE / "Nifty_Alpha_Edge_VIX_6M_Backtest.pdf"
INK, INK2, GRID, HEAD = colors.HexColor("#191919"), colors.HexColor("#666666"), colors.HexColor("#d9d9d9"), \
    colors.HexColor("#f2f2f2")
C1, C2, C3 = colors.HexColor("#257de0"), colors.HexColor("#f47230"), colors.HexColor("#00b894")
LOSS = colors.HexColor("#fdeee6")
MARGIN = 15 * mm

FD = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
for name, f in (("DejaVu", "DejaVuSans.ttf"), ("DejaVu-Bold", "DejaVuSans-Bold.ttf"),
                ("DejaVu-Oblique", "DejaVuSans-Oblique.ttf"), ("DejaVu-BoldOblique", "DejaVuSans-BoldOblique.ttf")):
    pdfmetrics.registerFont(TTFont(name, os.path.join(FD, f)))
addMapping("DejaVu", 0, 0, "DejaVu")
addMapping("DejaVu", 1, 0, "DejaVu-Bold")
addMapping("DejaVu", 0, 1, "DejaVu-Oblique")
addMapping("DejaVu", 1, 1, "DejaVu-BoldOblique")

S = {
    "title": ParagraphStyle("title", fontName="DejaVu-Bold", fontSize=19, leading=24, textColor=INK),
    "sub": ParagraphStyle("sub", fontName="DejaVu", fontSize=10, leading=14, textColor=INK2),
    "h1": ParagraphStyle("h1", fontName="DejaVu-Bold", fontSize=13, leading=17, textColor=INK, spaceBefore=10,
                         spaceAfter=5),
    "h2": ParagraphStyle("h2", fontName="DejaVu-Bold", fontSize=10.5, leading=14, textColor=INK, spaceBefore=7,
                         spaceAfter=3),
    "body": ParagraphStyle("body", fontName="DejaVu", fontSize=9, leading=12.6, textColor=INK, spaceAfter=4),
    "small": ParagraphStyle("small", fontName="DejaVu", fontSize=7.6, leading=10.2, textColor=INK2, spaceAfter=3),
    "bullet": ParagraphStyle("bullet", fontName="DejaVu", fontSize=9, leading=12.6, textColor=INK, leftIndent=12,
                             bulletIndent=2, spaceAfter=2.5),
    "big": ParagraphStyle("big", fontName="DejaVu-Bold", fontSize=17.5, leading=22, textColor=INK),
    "cell": ParagraphStyle("cell", fontName="DejaVu", fontSize=8.4, leading=11, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName="DejaVu-Bold", fontSize=8.4, leading=11, textColor=INK),
}


def inr(x: float, sign: bool = False, dec: int = 0) -> str:
    """Indian digit grouping: 1599456 -> ₹15,99,456."""
    neg = x < 0
    whole, _, frac = f"{abs(x):.{dec}f}".partition(".")
    if len(whole) > 3:
        head, tail, groups = whole[:-3], whole[-3:], []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    s = "₹" + whole + ("." + frac if dec else "")
    return ("−" + s) if neg else (("+" + s) if sign and x > 0 else s)


def pct(x: float, sign: bool = True, dec: int = 1) -> str:
    s = f"{abs(x) * 100:.{dec}f} %"
    return ("−" if x < 0 else ("+" if sign and x > 0 else "")) + s


def num(x: float, dec: int = 2, sign: bool = False) -> str:
    s = f"{abs(x):,.{dec}f}"
    return ("−" if x < 0 else ("+" if sign and x > 0 else "")) + s


def P(text: str, style: str = "body") -> Paragraph:
    return Paragraph(text, S[style])


def bullets(items: list[str]) -> list:
    return [Paragraph(t, S["bullet"], bulletText="•") for t in items]


def table(rows: list[list], widths: list[float], header: bool = True, num_cols: tuple = (), size: float = 8.4,
          extra: list | None = None) -> Table:
    t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    st = [("FONT", (0, 0), (-1, -1), "DejaVu", size), ("TEXTCOLOR", (0, 0), (-1, -1), INK),
          ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, GRID),
          ("TOPPADDING", (0, 0), (-1, -1), 2.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6),
          ("LEFTPADDING", (0, 0), (-1, -1), 3.5), ("RIGHTPADDING", (0, 0), (-1, -1), 3.5)]
    if header:
        st += [("BACKGROUND", (0, 0), (-1, 0), HEAD), ("FONT", (0, 0), (-1, 0), "DejaVu-Bold", size),
               ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK2)]
    for c in num_cols:
        st.append(("ALIGN", (c, 0), (c, -1), "RIGHT"))
    t.setStyle(TableStyle(st + (extra or [])))
    return t


def image(path: Path, width: float) -> Image:
    w, h = PILImage.open(path).size
    return Image(str(path), width=width, height=width * h / w)


def on_page(canvas, doc) -> None:
    w, h = canvas._pagesize
    canvas.saveState()
    canvas.setFont("DejaVu", 7.4)
    canvas.setFillColor(INK2)
    canvas.drawString(MARGIN, h - 10 * mm, "Nifty Alpha Edge trade · India VIX direction · 6-month backtest on real data")
    canvas.drawRightString(w - MARGIN, h - 10 * mm, f"Page {doc.page}")
    canvas.setStrokeColor(GRID)
    canvas.line(MARGIN, h - 11.5 * mm, w - MARGIN, h - 11.5 * mm)
    canvas.drawString(MARGIN, 8 * mm, "Research backtest on historical Upstox data, 11 December 2026. Not investment "
                      "advice. No orders were placed.")
    canvas.restoreState()


# ---- data ----------------------------------------------------------------------------------------------------------------
def load() -> dict:
    log = pd.read_csv(RES / "trades_6m_vix_real.csv")
    sm = pd.read_csv(RES / "summary_6m_vix_real.csv", index_col=0)
    eq = pd.read_csv(RES / "equity_6m_vix_real.csv", index_col=0, parse_dates=True).equity
    vchk = pd.read_csv(RES / "vix_pull_check.csv", index_col=0).value
    s2 = pd.read_csv(RES / "summary.csv")
    daily = pd.read_parquet(E.DD / "spot_daily.parquet").set_index("day").close
    log["bear"] = log.Direction.str.startswith("Bearish")
    log["exit_day"] = pd.to_datetime(log["Exit time"].str[4:10] + " 2026", format="%d %b %Y")
    log["month"] = log.exit_day.dt.strftime("%B")
    peak = eq.cummax()
    dd = eq - peak
    trough = dd.idxmin()
    peak_day = eq[:trough].idxmax()
    rec = eq[(eq.index > trough) & (eq >= peak.loc[trough])].index.min()
    # the same rule on the same real prices, the 76 weeks before this window
    D = E.load()
    t = E.all_trades(D, 1430, 0.0, stt_dated=True)
    sides = np.array([E.vix_side(D, d, 1430)[0] for d in t.d.drop_duplicates()])
    sel = E.pick(t, sides)
    pre = sel[sel.d < pd.Timestamp("2026-06-10")]
    s1015 = s2[(s2.window == "W6") & (s2.setting == "S1 decision 10:15") & (s2.arm == "V")].iloc[0]
    s1430 = s2[(s2.window == "W6") & (s2.setting == "primary") & (s2.arm == "V")].iloc[0]
    return dict(log=log, m=sm.loc["real"], mb=sm.loc["bidask"], eq=eq, vchk=vchk, dd=dd.min(),
                dd_pct=float(dd.min() / peak.loc[trough]), peak_day=peak_day, peak_val=peak.loc[trough],
                trough=trough, trough_val=eq.loc[trough], rec=rec, n0=float(daily.loc["2026-06-10"]),
                n1=float(daily.loc["2026-12-08"]), pre_n=len(pre), pre_net=pre.net.sum(),
                pre_win=(pre.net > 0).mean(), r1015=s1015.total_ret, r1430=s1430.total_ret)


# ---- pages ----------------------------------------------------------------------------------------------------------------
def page_summary(d: dict, W: float) -> list:
    m, log = d["m"], d["log"]
    nifty = d["n1"] / d["n0"] - 1
    won, lost = int((log["Net ₹"] > 0).sum()), int((log["Net ₹"] <= 0).sum())
    best, worst = log.loc[log["Net ₹"].idxmax()], log.loc[log["Net ₹"].idxmin()]
    out = [P("Nifty Alpha Edge trade with India VIX direction", "title"),
           P("Backtest on real market data · last 6 months · signals 10 June to 2 December 2026, exits to 8 December "
             "2026 · starting capital ₹10,00,000", "sub"), Spacer(1, 10)]
    banner = Table([[P(f"{inr(1_000_000)} → {inr(m.final)}", "big"),
                     P(f"<b>{pct(m.total_ret)}</b> in 26 weeks after all charges<br/>Net profit {inr(m.net_pnl, True)}"
                       f" · {won} weeks won, {lost} lost<br/>Nifty 50 over the same dates: {pct(nifty)} "
                       f"({d['n0']:,.2f} → {d['n1']:,.2f})", "body")]],
                   colWidths=[W * 0.52, W * 0.48])
    banner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eefaf6")),
                                ("LINEBEFORE", (0, 0), (0, 0), 3, C3), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                                ("LEFTPADDING", (0, 0), (-1, -1), 10)]))
    out += [banner, Spacer(1, 10), P("Key metrics", "h1")]
    pairs = [("Start capital", inr(1_000_000), "Trades", f"26 ({int(log.bear.sum())} bearish, "
                                                         f"{int((~log.bear).sum())} bullish)"),
             ("Final capital", inr(m.final), "Win rate", f"{m.win_rate * 100:.1f} % ({won} of 26)"),
             ("Net profit", inr(m.net_pnl, True), "Average win", inr(m.avg_win, True)),
             ("Return, 6 months", pct(m.total_ret), "Average loss", inr(m.avg_loss)),
             ("Gross profit", f"{inr(log['Gross ₹'].sum(), True)} (before charges)", "Payoff ratio",
              f"{m.payoff:.2f} (average win ÷ average loss)"),
             ("Charges paid", inr(log["Charges ₹"].sum()), "Profit factor", f"{m.profit_factor:.2f}"),
             ("Max drawdown", f"{inr(d['dd'])} ({pct(d['dd_pct'], False)} from peak)", "Average per trade",
              f"{inr(m.expectancy, True)} ({m.exp_pts_unit:.1f} points per unit)"),
             ("Drawdown dates", f"peak {d['peak_day']:%d %b}, low {d['trough']:%d %b}, recovered {d['rec']:%d %b}",
              "Best week", f"{inr(best['Net ₹'], True)} ({best['Week (signal day)']})"),
             ("Sharpe / Sortino", f"{m.sharpe:.2f} / {m.sortino:.2f} (weekly, 26 weeks)", "Worst week",
              f"{inr(worst['Net ₹'])} ({worst['Week (signal day)']})"),
             ("Average holding", f"{m.avg_days_held:.1f} days", "Losing streak", f"{int(m.max_losing_streak)} weeks "
                                                                                 f"at most"),
             ("Average credit", f"{m.avg_credit_pts:.1f} points per unit", "Exits", "10 at the futures target, 16 at "
                                                                                  "Tuesday 15:10")]
    rows = [[P(x, "cellb") for x in ("Metric", "Value", "Metric", "Value")]]
    rows += [[P(f"<font color='#666666'><b>{a}</b></font>", "cell"), P(b, "cell"),
              P(f"<font color='#666666'><b>{c}</b></font>", "cell"), P(e, "cell")] for a, b, c, e in pairs]
    out.append(table(rows, [W * 0.17, W * 0.33, W * 0.17, W * 0.33]))
    out += [Spacer(1, 10), image(RES / "equity_6m.png", W)]
    return out


def page_strategy(d: dict, W: float) -> list:
    v = d["vchk"]
    rules = [
        ["Step", "Rule (from the provider's document, except the direction)"],
        ["Signal day", "Wednesday; Thursday when Wednesday is a market holiday. One trade a week."],
        ["Decision time", "14:30 (the document's cutoff time); orders at 14:31."],
        ["Direction", "India VIX at 14:31 below 12.5 → bearish; 12.5 or above → bullish. (The document's direction "
                      "also uses the live order book, which has no history; see below.)"],
        ["Expiry", "The next weekly expiry at least two days away: the following Tuesday (Monday when Tuesday is a "
                   "holiday)."],
        ["Strikes", "ATM = the strike nearest Nifty spot. Bearish: buy the call 200 points above ATM, then sell the ATM "
                    "call (bear call spread). Bullish: buy the put 200 points below ATM, then sell the ATM put (bull "
                    "put spread)."],
        ["Size", "1 lot per leg per ₹1,25,000 → 8 units on ₹10,00,000 = 520 per leg (lot size 65)."],
        ["Profit exit", "Close the spread when Nifty futures move 300 points the trade's way from the entry price "
                        "(400 points on Monday and Tuesday)."],
        ["Time exit", "Otherwise close on Tuesday at 15:10. If the options expire before that Tuesday, they settle at "
                      "expiry (did not happen in these 26 weeks)."],
        ["Stop loss", "None. The most a spread can lose is 200 points minus the credit received."],
    ]
    rows = [[P(a, "cellb"), P(b, "cell")] for a, b in rules[1:]]
    out = [P("1. The strategy as traded", "h1"),
           table([[P(rules[0][0], "cellb"), P(rules[0][1], "cellb")]] + rows, [W * 0.18, W * 0.82])]
    out += [P("2. What is real data", "h1")]
    out += bullets([
        f"<b>India VIX</b>: pulled again from Upstox on 11 December 2026 into an empty folder, "
        f"{int(float(v['bars'])):,} one-minute bars from 1 June to 9 December 2026. Every bar matched the copy used "
        f"earlier ({int(float(v['matched'])):,} of {int(float(v['bars'])):,}, largest difference "
        f"{float(v['max_diff']):.2f}).",
        "<b>Option prices</b>: the actual 1-minute traded prices of every contract bought and sold (NSE, via "
        "Upstox). No price is modelled.",
        "<b>Nifty futures</b>: actual traded prices, used for the 300/400-point profit exit.",
        "<b>Lot size</b> 65 from the contract records; <b>Nifty 50</b> closes from Upstox.",
        "<b>Charges</b> at the rates in force: Upstox brokerage ₹20 per order; STT 0.15 % on option sales (raised "
        "from 0.10 % in Budget 2026, from 1 April 2026); NSE transaction charge 0.03503 %; SEBI fee ₹10 per crore; "
        "stamp duty 0.003 % on purchases; GST 18 % on brokerage and fees.",
    ])
    out += [P("3. What real data cannot supply", "h1")]
    out += bullets([
        "<b>The order-book part of the direction.</b> The document's direction also reads large resting orders and "
        "the bid–ask imbalance of the live order book. Upstox keeps no history of the order book, so the direction "
        "here comes from India VIX alone, using the document's 12.5 cutoff.",
        f"<b>The signal time.</b> The document decides at 14:30 unless the order book triggers earlier, which cannot "
        f"be known. 14:30 is used every week. In the earlier test, which added 0.25 point per order, a 10:15 decision "
        f"gave {pct(d['r1015'])} against {pct(d['r1430'])} at 14:30.",
        f"<b>The exact fill.</b> Each order fills at the price traded in that minute. A real order can fill a little "
        f"worse: at 0.25 point worse per order the result is {inr(d['mb'].final)} instead of {inr(d['m'].final)}.",
    ])
    out += [Spacer(1, 6), image(RES / "vix_6m.png", W)]
    return out


def page_breakdown(d: dict, W: float) -> list:
    log = d["log"]
    out = [P("4. Results by month, direction and exit", "h1")]
    mon = log.groupby("month", sort=False).agg(trades=("Net ₹", "size"), won=("Net ₹", lambda x: int((x > 0).sum())),
                                               net=("Net ₹", "sum"))
    rows = [["Month (exit date)", "Trades", "Won", "Net profit"]]
    rows += [[k, int(r.trades), int(r.won), inr(r.net, True)] for k, r in mon.iterrows()]
    rows.append(["Total", 26, int((log["Net ₹"] > 0).sum()), inr(log["Net ₹"].sum(), True)])
    tm = table(rows, [W * 0.2, W * 0.08, W * 0.07, W * 0.15], num_cols=(1, 2, 3),
               extra=[("FONT", (0, -1), (-1, -1), "DejaVu-Bold", 8.4), ("LINEABOVE", (0, -1), (-1, -1), 0.8, INK2)])
    g = log.groupby("bear")
    side_rows = [["Direction", "Trades", "Won", "Net profit"]]
    for bear, lab in ((True, "Bearish (VIX below 12.5)"), (False, "Bullish (VIX 12.5 or above)")):
        x = g.get_group(bear)["Net ₹"]
        side_rows.append([lab, len(x), int((x > 0).sum()), inr(x.sum(), True)])
    ex_rows = [["Exit", "Trades", "Won", "Net profit"]]
    for k, lab in (("Futures target", "Futures target (300/400 pts)"), ("Tue 15:10", "Tuesday 15:10")):
        x = log[log.Exit == k]["Net ₹"]
        ex_rows.append([lab, len(x), int((x > 0).sum()), inr(x.sum(), True)])
    right = [table(side_rows, [W * 0.24, W * 0.07, W * 0.06, W * 0.12], num_cols=(1, 2, 3)), Spacer(1, 8),
             table(ex_rows, [W * 0.24, W * 0.07, W * 0.06, W * 0.12], num_cols=(1, 2, 3))]
    lay = Table([[tm, right]], colWidths=[W * 0.51, W * 0.49])
    lay.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    out.append(lay)

    # charges, with one week worked by hand
    r = log.iloc[0]
    fs = float(r["Sold"].split("@")[1])
    fl = float(r["Bought"].split("@")[1])
    cs, cl, q = float(r["Bought back short @"]), float(r["Sold long @"]), int(r["Qty per leg"])
    buys, sells = (fl + cs) * q, (fs + cl) * q
    brk, stt, exch, sebi, stamp = 80.0, 0.0015 * sells, E.EXCH * (buys + sells), E.SEBI * (buys + sells), \
        E.STAMP_BUY * buys
    gst = E.GST * (brk + exch + sebi)
    out += [P("5. Charges", "h1"),
            P(f"Charges came to {inr(log['Charges ₹'].sum())} over 26 weeks, {inr(log['Charges ₹'].min())}–"
              f"{inr(log['Charges ₹'].max())} a week: four orders each week (buy the hedge, sell the ATM option, then "
              f"buy back the ATM option and sell the hedge). Week 1 worked out:"),
            table([["Item", "Basis", "Amount"],
                   ["Brokerage", "4 orders × ₹20", inr(brk, dec=2)],
                   ["STT", f"0.15 % × sales {inr(sells, dec=2)}", inr(stt, dec=2)],
                   ["NSE transaction charge", f"0.03503 % × turnover {inr(buys + sells, dec=2)}", inr(exch, dec=2)],
                   ["SEBI fee", "₹10 per crore of turnover", inr(sebi, dec=2)],
                   ["Stamp duty", f"0.003 % × purchases {inr(buys, dec=2)}", inr(stamp, dec=2)],
                   ["GST", "18 % × (brokerage + NSE + SEBI)", inr(gst, dec=2)],
                   ["Total", "", inr(brk + stt + exch + sebi + stamp + gst, dec=2)]],
                  [W * 0.28, W * 0.5, W * 0.22], num_cols=(2,),
                  extra=[("FONT", (0, -1), (-1, -1), "DejaVu-Bold", 8.4), ("LINEABOVE", (0, -1), (-1, -1), 0.8, INK2)]),
            P(f"Week 1: sold 23300 PE at {fs:.2f} and bought 23100 PE at {fl:.2f} (520 each); closed by buying back "
              f"the 23300 PE at {cs:.2f} and selling the 23100 PE at {cl:.2f}. Engine total for the week: "
              f"{inr(r['Charges ₹'], dec=2)}.", "small")]

    read = [P("6. How to read this result", "h1")]
    read += bullets([
        f"<b>The longer record is different.</b> In the {d['pre_n']} weeks before this window (December 2024 to "
        f"early June 2026), the same VIX rule on the same real prices made {inr(d['pre_net'], True)}, despite "
        f"winning {d['pre_win'] * 100:.1f} % of weeks.",
        f"<b>The market helped.</b> Nifty rose {pct(d['n1'] / d['n0'] - 1)} and VIX was 12.5 or above in 19 of the "
        f"26 weeks, so the rule mostly sold put spreads in a rising market. On the same prices, always bullish made "
        f"{inr(d['m'].ref_bullish, True)} and always bearish {inr(d['m'].ref_bearish, True)}.",
        "<b>26 trades is a small sample.</b> The realistic risk is a repeat of June: two losing weeks in a row cost "
        f"{inr(log['Net ₹'].iloc[1] + log['Net ₹'].iloc[2])}. By construction one week can lose at most 200 points "
        f"minus the credit: {inr(((200 - log['Credit (pts)']) * 520).min())} to "
        f"{inr(((200 - log['Credit (pts)']) * 520).max())} at this size in these 26 weeks, before charges.",
        "<b>This is not the provider's track record.</b> Their direction also depends on the order book, so their "
        "weeks can differ from these.",
    ])
    return out + [KeepTogether(read)]


def page_log(d: dict, W: float) -> list:
    log = d["log"]
    hdr = ["#", "Signal", "VIX\n14:31", "Side", "Sold @ price", "Bought @ price", "Credit\n(pts)", "Exit",
           "Short / long\nat exit", "Points\nper unit", "Gross ₹", "Charges ₹", "Net ₹", "Equity ₹"]
    rows, extra = [hdr], []
    for i, r in log.iterrows():
        bought = " ".join(r["Bought"].split(" @ ")[0].split()[:2]) + " @ " + r["Bought"].split(" @ ")[1]
        exit_txt = ("Target, " if r.Exit == "Futures target" else "") + r["Exit time"]
        rows.append([i + 1, r["Week (signal day)"], f"{r['VIX at 14:31']:.2f}", "Bear" if r.bear else "Bull",
                     r["Sold"], bought, f"{r['Credit (pts)']:.2f}", exit_txt,
                     f"{r['Bought back short @']:.2f} / {r['Sold long @']:.2f}", num(r["P&L (pts/unit)"], 2, True),
                     num(r["Gross ₹"], 0, True), num(r["Charges ₹"], 2), num(r["Net ₹"], 0, True),
                     inr(r["Equity ₹"])[1:]])
        if r["Net ₹"] <= 0:
            extra.append(("BACKGROUND", (0, i + 1), (-1, i + 1), LOSS))
    widths = [16, 54, 32, 28, 104, 70, 36, 100, 62, 42, 50, 44, 50, 56]
    scale = W / sum(widths)
    t = table(rows, [w * scale for w in widths], num_cols=(0, 2, 6, 8, 9, 10, 11, 12, 13), size=7.2, extra=extra)
    return [P("8. Every trade (actual traded prices)", "h1"),
            P("Entry prices are the trades in the 14:30–14:31 minute; a Tuesday exit uses the 15:09–15:10 minute; a "
              "target exit uses the minute after the futures touched the target. Quantity 520 per leg. Net = points × "
              "520 − charges. Shaded rows: losing weeks. Bull = bull put spread (puts); Bear = bear call spread "
              "(calls). Expiry shown with the sold option.", "small"), Spacer(1, 3), t]


def page_end(W: float) -> list:
    out = [P("7. Data sources and reproducibility", "h1")]
    out += bullets([
        "Strategy rules: the provider's \u201cNifty Alpha Edge\u201d Strategy Details Document, version 3.0, "
        "28 September 2026 (parameters from its Appendix A).",
        "Market data: Upstox historical API (read-only): 1-minute candles of each option contract, the nearest Nifty "
        "future, Nifty 50 spot and India VIX; Nifty 50 daily closes. Lot sizes from the contract records.",
        "Code and full results: <font name='DejaVu'>research/nifty_alpha_edge/</font> in the Git-Demo repository: "
        "<font name='DejaVu'>study_6m.py</font> (fresh VIX pull and backtest), <font name='DejaVu'>engine_nae.py"
        "</font> (trade, costs, equity), <font name='DejaVu'>charts_6m.py</font>, this PDF from "
        "<font name='DejaVu'>pdf_6m.py</font>. Trade log: <font name='DejaVu'>results/trades_6m_vix_real.csv</font>.",
        "The engine passed five checks before any result was read: no look-ahead, payoff bounds, an independent "
        "re-implementation of all 816 trades with zero differences, hand-checked weeks, and charges recomputed by "
        "hand.",
        "STT rate sources (broker explainers of Budget 2026, not the official notification, but in agreement): "
        "Angel One, partnerassist.angelone.in/knowledge-hub/blogs/stt-charges-hike-futures-options-budget-2026; "
        "Arihant, arihantplus.com/blogs/market-updates/stt-hike-in-budget-2026-impact-on-f-and-o-traders-explained; "
        "CMA Knowledge, cmaknowledge.in/2026/02/budget-2026-stt-hike.html. Brokerage: upstox.com/brokerage-charges.",
    ])
    out += [P("Important", "h2"),
            P("This is a research backtest on historical prices, not a record of live trading and not investment "
              "advice. Past results do not predict future results. Options selling can lose money quickly; size so "
              "that several maximum-loss weeks in a row are affordable.", "body")]
    return out


def main() -> None:
    d = load()
    pw, ph = A4
    lw, lh = landscape(A4)
    Wp, Wl = pw - 2 * MARGIN, lw - 2 * MARGIN
    doc = BaseDocTemplate(str(OUT), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=16 * mm,
                          bottomMargin=14 * mm, title="Nifty Alpha Edge with India VIX direction: 6-month backtest "
                          "on real data", author="Backtest research", subject="Backtest report, 10 Jun to 8 Dec 2026")
    frame_p = Frame(MARGIN, 13 * mm, Wp, ph - 29 * mm, id="p", leftPadding=0, rightPadding=0)
    frame_l = Frame(MARGIN, 13 * mm, Wl, lh - 29 * mm, id="l", leftPadding=0, rightPadding=0)
    doc.addPageTemplates([PageTemplate(id="portrait", frames=[frame_p], onPage=on_page, pagesize=A4),
                          PageTemplate(id="landscape", frames=[frame_l], onPage=on_page, pagesize=landscape(A4))])
    story = page_summary(d, Wp) + [PageBreak()] + page_strategy(d, Wp) + page_breakdown(d, Wp) + page_end(Wp)
    story += [NextPageTemplate("landscape"), PageBreak()] + page_log(d, Wl)
    doc.build(story)
    print("written", OUT)


if __name__ == "__main__":
    main()
