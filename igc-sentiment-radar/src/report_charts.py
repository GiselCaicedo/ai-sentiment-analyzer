"""Inline-SVG charts for the report (no JS, theme-aware through CSS variables)."""
from __future__ import annotations

from html import escape

import pandas as pd

W = 860


def _x(dates: pd.Series, d0: pd.Timestamp, d1: pd.Timestamp, left: int, width: int) -> pd.Series:
    span = (d1 - d0).days or 1
    return left + (pd.to_datetime(dates) - d0).dt.days / span * width


def price_events(prices: pd.DataFrame, events: pd.DataFrame, daily: pd.DataFrame,
                 start: str, end: str) -> str:
    """Close price line, volume bars, comment-volume dots and event markers on one time axis."""
    p = prices[(prices.date >= start) & (prices.date <= end)].copy()
    d0, d1 = pd.Timestamp(start), pd.Timestamp(end)
    left, width, top, ph, vh = 56, W - 80, 24, 150, 50
    xs = _x(p.date, d0, d1, left, width)
    lo, hi = 0.0, max(0.36, float(p.close.max()) * 1.1)
    ys = top + ph - (p.close - lo) / (hi - lo) * ph
    path = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(zip(xs, ys)))
    vmax = float(p.volume.max())
    vbase = top + ph + 20 + vh
    bars = "".join(
        f'<rect x="{x - 2:.1f}" y="{vbase - v / vmax * vh:.1f}" width="4" height="{v / vmax * vh:.1f}" class="vol"/>'
        for x, v in zip(xs, p.volume))
    dx = _x(daily.date, d0, d1, left, width)
    cbase = vbase + 70
    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{cbase - 6}" r="{min(14, 2 + n ** 0.5 * 2):.1f}" '
        f'class="{"bull" if m > 0.05 else "bear" if m < -0.05 else "neu"}-dot"><title>{escape(d)}: '
        f'{n} comments, mean {m:+.2f}</title></circle>'
        for x, n, m, d in zip(dx, daily.n, daily["mean"], daily.date))
    ev = []
    for i, r in enumerate(events.itertuples()):
        x = float(_x(pd.Series([r.date]), d0, d1, left, width).iat[0])
        right = x > left + width * 0.6  # anchor late labels to the left so they stay inside the chart
        tx, anchor = (x - 4, "end") if right else (x + 4, "start")
        ev.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{top - 6}" y2="{cbase + 10}" class="evt"/>'
                  f'<text x="{tx:.1f}" y="{top + 8 + (i % 3) * 13}" class="evt-t" text-anchor="{anchor}">'
                  f'{escape(r.label)}</text>')
    ticks = []
    for m in pd.date_range(d0, d1, freq="W-MON"):
        x = float(_x(pd.Series([m]), d0, d1, left, width).iat[0])
        ticks.append(f'<text x="{x:.1f}" y="{cbase + 26}" class="tick" text-anchor="middle">{m:%b %d}</text>')
    yt = "".join(f'<text x="{left - 8}" y="{top + ph - v / hi * ph + 4:.1f}" class="tick" text-anchor="end">'
                 f'${v:.2f}</text><line x1="{left}" x2="{left + width}" y1="{top + ph - v / hi * ph:.1f}" '
                 f'y2="{top + ph - v / hi * ph:.1f}" class="grid"/>' for v in (0.1, 0.2, 0.3))
    return (f'<svg viewBox="0 0 {W} {cbase + 34}" role="img" aria-label="IGC close price, volume, daily comments '
            f'and events"><g>{yt}{bars}<path d="{path}" class="price"/>{"".join(ev)}{dots}{"".join(ticks)}'
            f'<text x="{left}" y="{vbase + 14}" class="lbl">Volume</text>'
            f'<text x="{left}" y="{cbase - 26}" class="lbl">Comments per day (size = count, color = mean lean)</text>'
            f'</g></svg>')


def author_bars(rows: list[dict], total: int) -> str:
    """Horizontal stacked bars: comments per top author split by bull / neutral / bear."""
    left, bw, rh = 110, W - 340, 26
    max_n = max(r["n"] for r in rows)
    out = []
    for i, r in enumerate(rows):
        y = 10 + i * rh
        x = left
        for key, cls in (("bull", "bull"), ("neutral", "neu"), ("bear", "bear")):
            w = r[key] / max_n * bw
            if w > 0:
                out.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{rh - 8}" class="{cls}" rx="2">'
                           f'<title>{r[key]} {key}</title></rect>')
            x += w
        out.append(f'<text x="{left - 10}" y="{y + 13}" text-anchor="end" class="ax">{escape(r["author"])}</text>'
                   f'<text x="{x + 8:.1f}" y="{y + 13}" class="ax">{r["n"]} '
                   f'<tspan class="muted">({r["share_of_all"]}% · {escape(r["mediums"])})</tspan></text>')
    return f'<svg viewBox="0 0 {W} {20 + len(rows) * rh}" role="img" aria-label="Most active authors">{"".join(out)}</svg>'


def score_slope(aggs: list[tuple[str, float, str]]) -> str:
    """Dot plot of the same data scored four ways, on a -100..+100 axis."""
    left, width, rh = 250, W - 300, 40
    def xp(v: float) -> float:
        return left + (v + 100) / 200 * width
    parts = [f'<line x1="{xp(0):.1f}" x2="{xp(0):.1f}" y1="0" y2="{len(aggs) * rh + 10}" class="zero"/>']
    for v in (-100, -50, 50, 100):
        parts.append(f'<text x="{xp(v):.1f}" y="{len(aggs) * rh + 24}" class="tick" text-anchor="middle">{v:+d}</text>')
    for i, (name, val, note) in enumerate(aggs):
        y = 22 + i * rh
        cls = "bull" if val > 0 else "bear"
        parts.append(f'<line x1="{xp(0):.1f}" x2="{xp(val):.1f}" y1="{y}" y2="{y}" class="stem {cls}-s"/>'
                     f'<circle cx="{xp(val):.1f}" cy="{y}" r="7" class="{cls}"/>'
                     f'<text x="{left - 14}" y="{y - 2}" text-anchor="end" class="ax strong">{escape(name)}</text>'
                     f'<text x="{left - 14}" y="{y + 13}" text-anchor="end" class="ax muted">{escape(note)}</text>'
                     f'<text x="{xp(val) + (12 if val >= 0 else -12):.1f}" y="{y + 5}" class="val" '
                     f'text-anchor="{"start" if val >= 0 else "end"}">{val:+.1f}</text>')
    return f'<svg viewBox="0 0 {W} {len(aggs) * rh + 32}" role="img" aria-label="Net score four ways">{"".join(parts)}</svg>'
