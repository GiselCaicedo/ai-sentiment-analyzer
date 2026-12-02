"""Post-process deck_en_base.pptx -> IGC_Investor_Radar_David.pptx (English, 6 slides).

Reuses the helpers from post.py. Adds: real screenshots of the prototype, a native grouped bar
chart for the press releases, pie wedges at the real percentages, and the IGC brand title system.
"""
from __future__ import annotations

import json

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

import post as P

IMG = P.HERE / "img"


def picture(slide, name: str, x: float, y: float, w: float | None = None, h: float | None = None, border=True):
    kw = {}
    if w:
        kw["width"] = Inches(w)
    if h:
        kw["height"] = Inches(h)
    pic = slide.shapes.add_picture(str(IMG / name), Inches(x), Inches(y), **kw)
    if border:
        pic.line.color.rgb = P.LAV
        pic.line.width = Pt(0.75)
    return pic


def cover(s, title: str) -> None:
    for sh in s.shapes:
        if not sh.has_text_frame:
            continue
        txt = sh.text_frame.text.strip()
        if txt == title:
            sh.left, sh.top, sh.width, sh.height = Inches(0.6), Inches(1.35), Inches(4.3), Inches(2.0)
            size, color, bold = 28, P.INDIGO, True
        elif txt.startswith("IGC findings"):
            sh.left, sh.top, sh.width, sh.height = Inches(0.6), Inches(3.55), Inches(4.2), Inches(0.8)
            size, color, bold = 13, P.GRAY, False
        else:
            continue
        sh.text_frame.word_wrap = True
        for p in sh.text_frame.paragraphs:
            p.alignment = PP_ALIGN.LEFT
            for r in p.runs:
                r.font.size, r.font.color.rgb, r.font.bold, r.font.name = Pt(size), color, bold, P.FONT
    bar = s.shapes.add_connector(1, Inches(0.6), Inches(3.42), Inches(2.6), Inches(3.42))
    bar.line.color.rgb, bar.line.width = P.RED, Pt(3)
    if P.LOGO.exists():
        s.shapes.add_picture(str(P.LOGO), Inches(0.6), Inches(0.55), height=Inches(0.45))
    picture(s, "mockup_market.png", 5.0, 1.15, w=4.6)
    P.add_text(s, 5.0, 3.8, 4.6, 0.4, [("Concept mockup with IGC's real numbers: mute one voice and the 'market' flips.",
                                        10, P.GRAY, False)])


def full_image(s, name: str, caption: str) -> None:
    """One large visual under the title, centered, with a one-line caption."""
    h = 3.85
    w = h * 1672 / 941
    picture(s, name, (10 - w) / 2, 1.12, w=w)
    P.add_text(s, (10 - w) / 2, 1.12 + h + 0.05, w, 0.3, [(caption, 10, P.GRAY, False)])


def gap(s) -> None:
    """Make the top of the pyramid (the gap) stand out in red; the served levels in brand blues."""
    levels = sorted([sh for sh in P.walk(s.shapes) if P.prst(sh) in ("triangle", "trapezoid")], key=lambda x: x.top)
    for sh, col in zip(levels, (P.RED, P.INDIGO, P.PURPLE, P.LAV)):
        sh.fill.solid()
        sh.fill.fore_color.rgb = col
    for sh in P.walk(s.shapes):
        if sh.has_text_frame and sh.text_frame.text.strip() in {"Retail insight", "01"}:
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    r.font.color.rgb = P.RED
                    r.font.bold = True
    P.add_text(s, 6.81, 4.85, 2.7, 0.3, [("Top level: the gap. Nobody sells it today.", 11, P.RED, True)])


def releases(s) -> None:
    order = ["2026-09-28", "2026-10-13", "2026-11-05"]
    rr = [P.R[d] for d in order]
    data = CategoryChartData()
    data.categories = ["CALMA enrollment", "PRISM AI platform", "Canadian patent"]
    data.add_series("Reposts of the release", [r["reposts"] for r in rr])
    data.add_series("Investor comments about it", [r["organic_on_release"] for r in rr])
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(4.3), Inches(1.15), Inches(5.3), Inches(3.55), data)
    ch = gf.chart
    ch.has_title = False
    ch.font.name, ch.font.size = P.FONT, Pt(11)
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.TOP
    ch.legend.include_in_layout = False
    plot = ch.plots[0]
    plot.gap_width, plot.overlap = 60, -10
    plot.has_data_labels = True
    plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    plot.data_labels.font.size, plot.data_labels.font.bold = Pt(14), True
    for ser, col in zip(plot.series, (P.LAV, P.RED)):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = col
    va = ch.value_axis
    va.visible, va.has_major_gridlines = False, False
    va.maximum_scale = 25


QUOTES = [  # (ID, quote, who) from the Oct 29 digest; anonymized authors
    (118, "Bad results coming. Someone unloaded 400k shares", "Author E · StockTwits"),
    (147, "NO word from our company", "Author A · Yahoo Finance"),
    (129, "someone other than any of us knows something", "2 accounts · StockTwits and Yahoo, same text"),
]


def radar(s) -> None:
    picture(s, "early_warning.png", 0.5, 1.12, w=6.4)
    d = P.EW["2026-10-29"]
    P.add_text(s, 7.1, 1.15, 2.4, 2.3, [
        ("Oct 29", 14, P.GRAY, True),
        (f"{d['volume_x']:.0f}×", 40, P.RED, True),
        ("normal comment volume", 11, P.GRAY, False),
        (f"{d['escalate']}", 32, P.INDIGO, True),
        ("investors asked the company to respond", 11, P.GRAY, False),
    ])
    for k, (cid, q, who) in enumerate(QUOTES):
        x = 0.5 + k * 3.05
        box = s.shapes.add_shape(1, Inches(x), Inches(3.62), Inches(2.9), Inches(1.15))
        box.fill.solid()
        box.fill.fore_color.rgb = P.RGBColor.from_string("E9EBF5")
        box.line.fill.background()
        tf = box.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = Inches(0.12)
        for j, (txt, size, col, bold) in enumerate([(f"“{q}”", 12, P.INDIGO, True), (f"{who} · ID {cid}", 9, P.GRAY, False)]):
            p = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
            p.alignment = PP_ALIGN.LEFT
            r = p.add_run()
            r.text = txt
            r.font.size, r.font.color.rgb, r.font.bold, r.font.name = Pt(size), col, bold, P.FONT
    P.add_text(s, 0.5, 4.85, 9.0, 0.3, [(
        "Day-level replay of a working prototype with one fixed rule: it fires on 2 of 34 days (Oct 13, Oct 29). "
        "Threshold still to be validated.", 10, P.GRAY, False)])


def plan(s) -> None:
    needs = [["Human check of 100 labels", "Reproducible pipeline"],
             ["Newswire reports + data license", "2 h a week from PR"],
             ["Go / no-go to explore", "Vendor demos to confirm gap"]]
    shapes = sorted([sh for sh in s.shapes if sh.has_table], key=lambda sh: sh.left)
    for sh, (a, b) in zip(shapes, needs):
        P.fill(sh.table, [["Needs:", None], ["1.", a], ["2.", b]])


def main() -> None:
    prs = Presentation(P.HERE / "deck_en_base.pptx")
    plan_json = json.loads((P.HERE / "plan_en.json").read_text(encoding="utf-8"))
    titles = [sl["titulo"] for sl in plan_json["slides"]]
    S = prs.slides
    P.slide_concentration(S[2])
    for sh in P.walk(S[2].shapes):
        if sh.has_text_frame and sh.text_frame.text.strip() in {"80%", "23%", "67%"}:
            col = {"80%": P.INDIGO, "23%": P.RED, "67%": P.PURPLE}[sh.text_frame.text.strip()]
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    r.font.color.rgb = col
    # English labels for the score box added by slide_concentration
    for sh in S[2].shapes:
        if sh.has_text_frame and sh.text_frame.text.startswith("Puntaje neto"):
            rep = {"Puntaje neto": "Net score", "con los 186 comentarios": "all 186 comments",
                   "sin esos 2 autores (n = 130)": "without those 2 (n = 130)"}
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    r.text = rep.get(r.text, r.text.replace(",", ".").replace("−", "−"))
    gap(S[1])
    full_image(S[3], "mockup_scorecard.png",
               "Concept mockup (GPT) with IGC's real numbers; window = release day + 3 days. Price lines are illustrative.")
    radar(S[4])
    full_image(S[5], "mockup_flow.png",
               "Concept mockup (GPT). The system informs; it never posts or replies. Every action is a person's decision.")
    plan(S[6])
    P.brand_titles(prs, titles)
    cover(S[0], titles[0])
    out = P.HERE / "IGC_Investor_Radar_David.pptx"
    prs.save(out)
    print("saved", out)


if __name__ == "__main__":
    main()
