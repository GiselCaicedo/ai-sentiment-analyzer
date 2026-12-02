"""Post-process deck_v5_base.pptx -> IGC_Investor_Radar.pptx.

From PRISM 2.0 it keeps only the cover, the gradient header and the colors. Content components
come from the template library (Timeline + List packs). This script: adds the PRISM header to the
imported slides, sets the ring sizes to the real percentages, places the GPT mockup and the real
prototype screen, swaps logos for IGC's, and unifies title typography.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

import post as P
import post_en as E

HERE = Path(__file__).parent
BASE = Path.home() / "deckkit" / "plantillas" / "propias" / "PRISM_2.0_Proposal.pptx"
HEADER_H = Emu(749808)
TITLE_FONT = "Montserrat SemiBold"
P.FONT = "Inter"
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PURPLE = RGBColor.from_string("43187C")
RED = RGBColor.from_string("D51F3B")
IMPORTED = [1, 2, 5, 6, 7]  # slide indexes that need the PRISM header


def header_xml():
    s = Presentation(BASE).slides[2]
    return next(sh._element for sh in s.shapes if sh.shape_id == 112)


def apply_header(slide, title: str, hdr) -> None:
    slide.shapes._spTree.insert(2, copy.deepcopy(hdr))
    for sh in slide.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip() == title:
            sh.left, sh.top, sh.width, sh.height = Inches(0.45), 0, Inches(9.1), HEADER_H
            tf = sh.text_frame
            tf.word_wrap = True
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf.margin_left = tf.margin_right = 0
            for p in tf.paragraphs:
                p.alignment = PP_ALIGN.LEFT
                for r in p.runs:
                    r.font.name, r.font.size, r.font.bold = TITLE_FONT, Pt(22), False
                    r.font.color.rgb = WHITE
            return


def rings(slide) -> None:
    """Inner circle diameter = outer diameter x share (the template draws 20% / 60% / 100%)."""
    v, agg = P.M["verified"], P.M["aggregation_claude"]["one_vote_per_author"]
    shares = {543: v["bearish_from_top2"] / v["bearish_total"],
              544: P.M["top_authors"][0]["n"] / P.M["n_comments"],
              545: agg["bull"] / (agg["bull"] + agg["bear"])}
    outer = {478: 543, 520: 544, 500: 545}
    shapes = {sh.shape_id: sh for sh in slide.shapes}
    for oid, iid in outer.items():
        o, i = shapes[oid], shapes[iid]
        d = int(o.width * max(shares[iid], 0.12))
        cx, cy = o.left + o.width // 2, o.top + o.height // 2
        i.width = i.height = d
        i.left, i.top = cx - d // 2, cy - d // 2
    for sh in slide.shapes:  # the template greys out the 2nd list item as "not done"; make it readable
        if sh.has_text_frame and sh.text_frame.text.startswith("Author C"):
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    r.font.color.rgb = RGBColor.from_string("434343")


def scorecard(slide) -> None:
    h = 4.15
    w = h * 1672 / 941
    E.picture(slide, "mockup_scorecard.png", (10 - w) / 2, 0.98, w=w)
    P.add_text(slide, (10 - w) / 2, 0.98 + h + 0.02, w, 0.25, [(
        "Concept mockup (GPT) built on IGC's real numbers; window = release day + 3 days; price lines illustrative.",
        9, P.GRAY, False)])


def oct29(slide) -> None:
    E.picture(slide, "early_warning.png", 0.45, 1.05, w=6.3)
    d = P.EW["2026-10-29"]
    P.add_text(slide, 7.0, 1.0, 2.6, 2.2, [
        ("Oct 29", 13, P.GRAY, True),
        (f"{d['volume_x']:.0f}×", 40, RED, True),
        ("normal comment volume", 11, P.GRAY, False),
        (f"{d['escalate']}", 32, PURPLE, True),
        ("investors asked IGC to respond", 11, P.GRAY, False),
    ])
    for k, (cid, q, who) in enumerate(E.QUOTES):
        P.add_text(slide, 0.45 + k * 3.1, 3.45, 2.95, 1.0, [
            (f"“{q}”", 13, PURPLE, True), (f"{who} · ID {cid}", 9, P.GRAY, False)])
    P.add_text(slide, 0.45, 4.75, 7.2, 0.4, [(
        "Real screen from the working prototype: a day-level replay with one fixed rule fires on 2 of 34 days "
        "(Oct 13 and Oct 29). Threshold still to be validated.", 9, P.GRAY, False)])


def logos(prs) -> None:
    for i, s in enumerate(prs.slides):
        for sh in [x for x in s.shapes if x.shape_type == 13 and x.top > Inches(5.1)]:
            sh._element.getparent().remove(sh._element)
        if i == 0:
            pic = s.shapes.add_picture(str(P.LOGO), 0, Inches(1.0), height=Inches(1.0))
            pic.left = int((prs.slide_width - pic.width) / 2)
        else:
            pic = s.shapes.add_picture(str(P.LOGO), 0, Inches(5.27), height=Inches(0.22))
            pic.left = Inches(9.55) - pic.width


def main() -> None:
    prs = Presentation(HERE / "deck_v5_base.pptx")
    titles = [s["titulo"] for s in json.loads((HERE / "plan_v5.json").read_text(encoding="utf-8"))["slides"]]
    hdr = header_xml()
    for i in IMPORTED:
        apply_header(prs.slides[i], titles[i], hdr)
    rings(prs.slides[1])
    scorecard(prs.slides[3])
    oct29(prs.slides[4])
    logos(prs)
    out = HERE / "IGC_Investor_Radar_v5.pptx"
    prs.save(out)
    print("saved", out)


if __name__ == "__main__":
    main()
