"""Post-process deck_base.pptx -> Radar_IGC_David.pptx.

Fills template tables with the project's real numbers (read from outputs/*.json), sets the pie
wedges to the real percentages, inserts a native (editable) bar chart, and applies the IGC brand
title system (left-aligned indigo title, thin lavender rule, small logo top right).
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

HERE = Path(__file__).parent
OUT = HERE.parent
LOGO = Path.home() / "deckkit" / "marcas" / "igc-pharma" / "logo-igcpharma.png"
INDIGO, RED, PURPLE, LAV, GRAY = (RGBColor.from_string(c) for c in ("191585", "D9303A", "5C2299", "ACACC6", "767676"))
FONT = "Arial"

M = json.loads((OUT / "metrics.json").read_text(encoding="utf-8"))
R = {r["date"]: r for r in json.loads((OUT / "release_impact.json").read_text(encoding="utf-8"))}
EW = {d["Date"]: d for d in json.loads((OUT / "early_warning.json").read_text(encoding="utf-8"))["days"]}
SFT = json.loads((OUT / "sft" / "eval_summary.json").read_text())


def pct(x: float, nd: int = 1) -> str:
    return f"{x:.{nd}f}".replace(".", ",") + " %"


def signed(x: float) -> str:
    return ("+" if x > 0 else "−" if x < 0 else "") + f"{abs(x):.0f}"


def set_cell(cell, text: str) -> None:
    """Replace a cell's text keeping the first run's formatting."""
    tf = cell.text_frame
    p0 = tf.paragraphs[0]
    runs = p0.runs
    if runs:
        runs[0].text = text
        for r in runs[1:]:
            r._r.getparent().remove(r._r)
    else:
        p0.add_run().text = text
    for p in tf.paragraphs[1:]:
        p._p.getparent().remove(p._p)
    for r in p0.runs:
        r.font.name = FONT


def fill(table, rows: list[list[str | None]]) -> None:
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            if val is not None:
                set_cell(table.cell(i, j), val)


def tables(slide) -> list:
    return [sh.table for sh in slide.shapes if sh.has_table]


def add_text(slide, x, y, w, h, parts: list[tuple[str, int, RGBColor, bool]], align=PP_ALIGN.LEFT):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for k, (txt, size, color, bold) in enumerate(parts):
        p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
        p.alignment = align
        r = p.add_run()
        r.text = txt
        r.font.size, r.font.bold, r.font.name = Pt(size), bold, FONT
        r.font.color.rgb = color
    return tb


def slide_concentration(s) -> None:
    v = M["verified"]
    agg = M["aggregation_claude"]
    shares = [v["bearish_from_top2"] / v["bearish_total"],
              M["top_authors"][0]["n"] / M["n_comments"],
              agg["one_vote_per_author"]["bull"] / (agg["one_vote_per_author"]["bull"] + agg["one_vote_per_author"]["bear"])]
    pies = []
    for sh in s.shapes:
        if sh.shape_type == 6:
            for c in sh.shapes:
                geom = c._element.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}prstGeom")
                if geom is not None and geom.get("prst") == "pie":
                    pies.append(c)
    pies.sort(key=lambda c: c.top)
    for c, share, col in zip(pies, shares, (INDIGO, RED, PURPLE)):
        # PIE angles are stored in 60000ths of a degree; python-pptx exposes raw/100000,
        # so degrees must be multiplied by 0.6. Start at 12 o'clock (270°), clockwise.
        start = 270.0
        c.adjustments[0] = start * 0.6
        c.adjustments[1] = ((start + 360 * share) % 360) * 0.6
        c.fill.solid()
        c.fill.fore_color.rgb = col
    for sh in s.shapes:
        if sh.shape_type == 6:
            for c in sh.shapes:
                if prst(c) == "ellipse":
                    c.fill.solid()
                    c.fill.fore_color.rgb = RGBColor.from_string("E9EBF5")
    add_text(s, 0.45, 1.6, 1.95, 2.6, [
        ("Puntaje neto", 14, GRAY, True),
        (f"{agg['per_comment']['score']:+.1f}".replace(".", ",").replace("-", "−"), 40, RED, True),
        (f"con los {agg['per_comment']['n']} comentarios", 12, GRAY, False),
        (f"{agg['without_top2']['score']:+.1f}".replace(".", ","), 40, INDIGO, True),
        (f"sin esos 2 autores (n = {agg['without_top2']['n']})", 12, GRAY, False),
    ])


def slide_releases(s) -> None:
    order = ["2026-09-28", "2026-10-13", "2026-11-05"]
    rr = [R[d] for d in order]

    def clicks(r):
        v = next((e["click_pct"] for e in r["email"] if e["audience"] == "Influencers"), None)
        return "sin dato" if v is None else pct(v, 2)
    fill(tables(s)[0], [
        ["Impacto de cada comunicado en sus primeros 3 días", None, None, None],
        ["", "CALMA · 28-sep", "PRISM · 13-oct", "Patente · 5-nov"],
        ["Reposts del comunicado"] + [str(r["reposts"]) for r in rr],
        ["Opiniones sobre el comunicado"] + [f"{r['organic_on_release']} de {r['organic']}" for r in rr],
        ["Sentimiento neto"] + [signed(r["net_score"]) for r in rr],
        ["Precio a 3 días"] + [pct(r["price"]["change_pct"]) for r in rr],
        ["Clics de influencers (correo)"] + [clicks(r) for r in rr],
        ["Lectura", "Hablan del ensayo", "Difusión sin conversación", "Solo hay 1 día de datos"],
    ])


def slide_alert(s) -> None:
    d = EW["2026-10-29"]
    fill(tables(s)[0], [
        ["Señales del 29 de octubre", None, "Contra un día normal", None],
        ["Comentarios orgánicos", str(d["organic"]), "Base de días previos", f"{d['baseline']:.1f}".replace(".", ",")],
        ["Autores distintos", str(d["authors"]), "Volumen de acciones", f"{d['share_volume_x']:.1f}×".replace(".", ",")],
        ["Piden respuesta a la empresa", str(d["escalate"]), "Mismo texto, 2 cuentas", "IDs 129 y 148"],
        ["Comentarios con duda", pct(100 * d["doubt_share"], 0), "Conversación", f"{d['volume_x']:.0f}×"],
        ["Mínimo del precio en el día", f"${d['low']:.2f}".replace(".", ","), None, None],
    ])
    n_days = len(EW)
    add_text(s, 0.5, 4.45, 9.0, 0.7, [
        (f"Repitiendo cada día con la misma regla, la alerta se dispara en 2 de {n_days} días: "
         "13-oct (reacción a PRISM, nadie pide respuesta) y 29-oct (5 piden que la empresa hable).", 13, INDIGO, True),
        ("Repetición por día: los datos no tienen hora. Umbral fijado con estos datos; falta validarlo.", 10, GRAY, False),
    ])


def slide_model(s) -> None:
    fin = M["models"]["finbert_tone_vs_claude_sentiment"]["accuracy"] * 100
    base = SFT["base"]["vs_claude_sentiment"]["accuracy"] * 100
    tuned = SFT["stage1"]["vs_claude_sentiment"]["accuracy"] * 100
    data = CategoryChartData()
    data.categories = ["FinBERT", "Qwen base", "Qwen + LoRA"]
    data.add_series("Exactitud", (round(fin, 1), round(base, 1), round(tuned, 1)))
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(4.55), Inches(1.15), Inches(4.9), Inches(3.15), data)
    ch = gf.chart
    ch.has_legend = False
    ch.has_title = False
    ch.font.name, ch.font.size = FONT, Pt(11)
    plot = ch.plots[0]
    plot.gap_width = 90
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format, dl.number_format_is_linked = '0.0"%"', False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size, dl.font.bold = Pt(14), True
    for i, col in enumerate((LAV, LAV, INDIGO)):
        pt = plot.series[0].points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = col
    va = ch.value_axis
    va.maximum_scale, va.minimum_scale = 70, 0
    va.has_major_gridlines = False
    va.visible = False
    ch.category_axis.tick_labels.font.size = Pt(12)
    # chips under the bars become redundant with data labels; keep them as accuracy chips (same values)


def slide_gap(s) -> None:
    fill(tables(s)[0], [
        ["Capacidad", "Monitoreo de medios", "Datos de StockTwits", "Radar IGC"],
        ["Sentimiento general", "Sí", "Sí", "Sí"],
        ["Cuenta personas, no posts", "No visto", "No visto", "Sí"],
        ["Duda con frase de evidencia", "No visto", "No visto", "Sí"],
        ["Une comunicado, correo, redes y precio", "Prensa y redes", "Solo redes", "Sí"],
        ["Reglas de farma y bolsa", "No visto", "No visto", "Sí"],
        ["Pensado para", "Equipos grandes", "Traders", "Small caps"],
    ])
    add_text(s, 0.5, 4.95, 9.0, 0.35, [(
        "No visto = no aparece en el material público revisado (por confirmar en demos). "
        "Monitoreo de medios: Meltwater, Cision, Muck Rack.", 10, GRAY, False)])


def slide_plan(s) -> None:
    needs = [["Reportes de ACCESS Newswire", "2 h por semana de PR"],
             ["Licencia de StockTwits", "Visto bueno de legal"],
             ["Decisión de producto", "Validar demanda y precio"]]
    shapes = sorted([sh for sh in s.shapes if sh.has_table], key=lambda sh: sh.left)
    for sh, (a, b) in zip(shapes, needs):
        fill(sh.table, [["Necesita:", None], ["1.", a], ["2.", b]])


def slide_ask(s) -> None:
    fill(tables(s)[0], [
        ["Lo que pedimos", None, None, None],
        ["Piloto con IGC hasta el resultado de CALMA", None, None, None],
        ["Datos", None, "Tiempo", None],
        ["Reportes de ACCESS Newswire y licencia de StockTwits", None, "2 h por semana de PR para revisar etiquetas", None],
        ["Reglas", None, "Decisión", None],
        ["Visto bueno de legal y seguridad", None, "¿Exploramos el radar como producto?", None],
    ])


A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def prst(sh) -> str | None:
    g = sh._element.find(f".//{A_NS}prstGeom")
    return None if g is None else g.get("prst")


def walk(shapes):
    for sh in shapes:
        yield sh
        if sh.shape_type == 6:
            yield from walk(sh.shapes)


def compact_table(table, size: int, row_h: float, header_size: int | None = None) -> None:
    for i, row in enumerate(table.rows):
        row.height = Inches(row_h)
        for c in row.cells:
            c.margin_top = c.margin_bottom = Inches(0.03)
            for p in c.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(header_size if (i == 0 and header_size) else size)


def no_wrap_numbers(s) -> None:
    for sh in walk(s.shapes):
        if sh.has_text_frame and sh.text_frame.text.strip() in {"01", "02", "03", "04"}:
            sh.text_frame.word_wrap = False


def brand_titles(prs, titles: list[str]) -> None:
    for idx, s in enumerate(prs.slides):
        if idx == 0:
            continue
        logo_left = Inches(9.5)
        if LOGO.exists():
            pic = s.shapes.add_picture(str(LOGO), 0, Inches(0.36), height=Inches(0.34))
            pic.left = Inches(9.5) - pic.width
            logo_left = pic.left
        want = titles[idx]
        for sh in s.shapes:
            if sh.has_text_frame and sh.text_frame.text.strip() == want:
                sh.left, sh.top = Inches(0.5), Inches(0.22)
                sh.width, sh.height = logo_left - Inches(0.5) - Inches(0.2), Inches(0.7)
                tf = sh.text_frame
                tf.word_wrap = True
                tf.margin_left = tf.margin_right = 0
                for p in tf.paragraphs:
                    p.alignment = PP_ALIGN.LEFT
                    for r in p.runs:
                        r.font.size, r.font.bold, r.font.name = Pt(20), True, FONT
                        r.font.color.rgb = INDIGO
                break
        line = s.shapes.add_connector(1, Inches(0.5), Inches(0.98), Inches(9.5), Inches(0.98))
        line.line.color.rgb = LAV
        line.line.width = Pt(1)
        no_wrap_numbers(s)


def cover(s, title: str) -> None:
    for sh in s.shapes:
        if not sh.has_text_frame:
            continue
        txt = sh.text_frame.text.strip()
        if txt == title:
            sh.left, sh.top, sh.width, sh.height = Inches(0.85), Inches(1.45), Inches(8.3), Inches(1.7)
            size, color, bold = 34, INDIGO, True
        elif txt.startswith("Hallazgos"):
            sh.left, sh.top, sh.width, sh.height = Inches(0.85), Inches(3.3), Inches(8.3), Inches(0.5)
            size, color, bold = 16, GRAY, False
        else:
            continue
        sh.text_frame.word_wrap = True
        for p in sh.text_frame.paragraphs:
            p.alignment = PP_ALIGN.LEFT
            for r in p.runs:
                r.font.size, r.font.color.rgb, r.font.bold, r.font.name = Pt(size), color, bold, FONT
    bar = s.shapes.add_connector(1, Inches(0.85), Inches(3.2), Inches(4.0), Inches(3.2))
    bar.line.color.rgb, bar.line.width = RED, Pt(3)
    if LOGO.exists():
        s.shapes.add_picture(str(LOGO), Inches(0.85), Inches(0.6), height=Inches(0.5))


def process_circles(s) -> None:
    """Put the real figure of each step inside the large circles left after removing $ icons."""
    big = sorted([sh for sh in walk(s.shapes) if prst(sh) == "ellipse" and sh.width > Inches(0.9)],
                 key=lambda sh: sh.left)
    figures = [f"{M['n_comments']}", "7", "4", f"{M['n_authors']}"]
    captions = ["comentarios", "campos", "modelos", "autores"]
    for sh, fig, cap in zip(big, figures, captions):
        tf = sh.text_frame
        tf.word_wrap = False
        tf.text = fig
        p2 = tf.add_paragraph()
        p2.text = cap
        for k, p in enumerate(tf.paragraphs):
            p.alignment = PP_ALIGN.CENTER
            for r in p.runs:
                r.font.name, r.font.bold = FONT, k == 0
                r.font.size = Pt(24 if k == 0 else 10)
                r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)


def main() -> None:
    prs = Presentation(HERE / "deck_base.pptx")
    plan = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
    titles = [sl["titulo"] for sl in plan["slides"]]
    S = prs.slides
    for sh in [x for x in S[2].shapes if prst(x) == "ellipse"]:  # leftover icon disc over the table header
        sh._element.getparent().remove(sh._element)
    for sh in [x for x in S[9].shapes if x.shape_type in (5, 6, 13)]:  # remaining $ icons (groups/pictures/freeforms)
        sh._element.getparent().remove(sh._element)
    for sh in walk(S[1].shapes):  # % labels in the same color as their pie
        if sh.has_text_frame and sh.text_frame.text.strip() in {"80 %", "23 %", "67 %"}:
            col = {"80 %": INDIGO, "23 %": RED, "67 %": PURPLE}[sh.text_frame.text.strip()]
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    r.font.color.rgb = col
    slide_concentration(S[1])
    slide_releases(S[2])
    compact_table(tables(S[2])[0], 12, 0.4, header_size=15)
    slide_alert(S[3])
    compact_table(tables(S[3])[0], 13, 0.5, header_size=15)
    process_circles(S[5])
    slide_model(S[6])
    slide_gap(S[7])
    compact_table(tables(S[7])[0], 12, 0.44, header_size=13)
    slide_plan(S[8])
    slide_ask(S[9])
    brand_titles(prs, titles)
    cover(S[0], titles[0])
    prs.save(HERE / "Radar_IGC_David.pptx")
    print("saved", HERE / "Radar_IGC_David.pptx")


if __name__ == "__main__":
    main()
