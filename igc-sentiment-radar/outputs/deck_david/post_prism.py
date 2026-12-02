"""Post-process deck_prism_base.pptx -> IGC_Investor_Radar.pptx, in the PRISM 2.0 visual family.

Swaps the mint-AD / PRISM logos for the IGC logo, places the GPT concept mockups and the real
prototype screens, and lays out the Oct 29 slide. Numbers come from outputs/*.json (via post.py).
"""
from __future__ import annotations

from pptx import Presentation
from pptx.util import Inches

import post as P
import post_en as E

P.FONT = "Inter"  # match the PRISM 2.0 deck typography for text added here
OUT_NAME = "IGC_Investor_Radar.pptx"


def swap_logos(prs) -> None:
    for i, s in enumerate(prs.slides):
        for sh in [x for x in s.shapes if x.shape_type == 13 and x.top > Inches(5.1)]:
            sh._element.getparent().remove(sh._element)
        if i == 0:
            pic = s.shapes.add_picture(str(P.LOGO), 0, Inches(1.0), height=Inches(1.0))
            pic.left = int((prs.slide_width - pic.width) / 2)
        else:
            pic = s.shapes.add_picture(str(P.LOGO), 0, Inches(5.26), height=Inches(0.24))
            pic.left = Inches(9.55) - pic.width


def by_text(s, start: str):
    return next(sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.startswith(start))


def place(sh, x, y, w, h=None) -> None:
    sh.left, sh.top, sh.width = Inches(x), Inches(y), Inches(w)
    if h:
        sh.height = Inches(h)


def two_views(s) -> None:
    w = 4.45
    E.picture(s, "mockup_market.png", 0.45, 1.4, w=w)
    E.picture(s, "mockup_scorecard.png", 5.1, 1.4, w=w)
    h = w * 941 / 1672
    place(by_text(s, "Who is the market"), 0.45, 1.0, w)
    place(by_text(s, "Mute one voice"), 0.45, 1.45 + h, w, 0.7)
    place(by_text(s, "What each release"), 5.1, 1.0, w)
    place(by_text(s, "PRISM was reposted"), 5.1, 1.45 + h, w, 0.8)


def benchmark(s) -> None:
    w = 4.6
    E.picture(s, "pyramid.png", 0.45, 1.05, w=w, border=False)
    place(by_text(s, "Bottom to top"), 0.45, 1.05 + w * 657 / 1136 + 0.05, w, 0.4)


def flow(s) -> None:
    E.picture(s, "mockup_flow.png", 0.45, 1.15, w=5.6)
    place(by_text(s, "One routine"), 6.3, 1.15, 3.25)
    place(by_text(s, "Collect newswire"), 6.3, 1.5, 3.25, 1.6)
    place(by_text(s, "What it never does"), 6.3, 3.2, 3.25)
    place(by_text(s, "It never posts"), 6.3, 3.55, 3.25, 1.4)


def main() -> None:
    prs = Presentation(P.HERE / "deck_prism_base.pptx")
    S = prs.slides
    two_views(S[2])
    benchmark(S[3])
    E.radar(S[4])
    flow(S[5])
    swap_logos(prs)
    prs.save(P.HERE / OUT_NAME)
    print("saved", P.HERE / OUT_NAME)


if __name__ == "__main__":
    main()
