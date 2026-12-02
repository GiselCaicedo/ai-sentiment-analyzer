"""Two report sections: the 'Who is the market?' simulator (vanilla JS, data inlined) and the
Oct 29 early-warning replay. Every number shown comes from the pipeline outputs."""
from __future__ import annotations

import json
from html import escape

import pandas as pd

LEAN = {"Bullish": 1, "Neutral": 0, "Bearish": -1}
TOP_CHIPS = 12


def simulator(df: pd.DataFrame, pairs: list[dict]) -> str:
    rows = [[int(i), a, m, LEAN[c], LEAN[t]] for i, a, m, c, t in
            zip(df.ID, df.author_anon, df.Medium, df["Claude Sentiment"], df.teacher_label)]
    counts = df.author_anon.value_counts()
    chips = counts.index[:TOP_CHIPS].tolist()
    lean = df.assign(v=df["Claude Sentiment"].map(LEAN)).groupby("author_anon").v.mean()
    top_bull = lean[counts[counts >= 5].index].idxmax()
    bears = (df[df["Claude Sentiment"] == "Bearish"].author_anon.value_counts().index[:2].tolist())
    dup_ids = [p["ids"] for p in pairs]
    data = {"rows": rows, "chips": [{"a": a, "n": int(counts[a]), "lean": round(float(lean[a]), 2)} for a in chips],
            "presets": {"all": [], "a": [bears[0]], "bears": bears, "bull": [top_bull]},
            "dupes": dup_ids, "others": {"authors": int(len(counts) - len(chips)),
                                         "comments": int(counts.iloc[len(chips):].sum())}}
    pair_html = "".join(
        f"<li><b>{escape(p['authors'][0])}</b> ({p['mediums'][0]}) and <b>{escape(p['authors'][1])}</b> "
        f"({p['mediums'][1]}), {p['dates'][1]}, IDs {p['ids'][0]} &amp; {p['ids'][1]}: "
        f"<q>{escape(p['text'][:90])}…</q></li>" for p in pairs)
    return f"""
<div class="sim" id="sim">
  <div class="sim-top">
    <div class="sim-score"><span class="sim-label">Net sentiment, every comment counts</span>
      <output id="simScore">–</output><span id="simN" class="sim-sub"></span></div>
    <div class="sim-score alt"><span class="sim-label">One vote per author</span>
      <output id="simVote">–</output><span id="simVN" class="sim-sub"></span></div>
  </div>
  <div class="sim-controls" role="group" aria-label="Presets">
    <button data-preset="all" class="on">Everyone</button>
    <button data-preset="a">Mute {escape(bears[0])} (Yahoo)</button>
    <button data-preset="bears">Mute the 2 loudest bears</button>
    <button data-preset="bull">Mute the loudest bull ({escape(top_bull)})</button>
    <span class="seg" role="group" aria-label="Labels"><button data-labels="3" class="on">Claude labels</button><button data-labels="4">Teacher labels</button></span>
  </div>
  <div class="sim-media" id="simMedia"></div>
  <p class="sim-hint">Or switch voices on and off yourself. Chip size = comments; color = lean.</p>
  <div class="chips" id="simChips"></div>
  <p class="sim-sub" id="simOthers"></p>
</div>
<div class="dupes"><b>Same words, different accounts.</b> Digits ignored, these opinion posts are word-for-word identical:<ul>{pair_html}</ul>
Each one counts twice in a per-comment score. Whether it is one person, a copy-paste or coordination, the data cannot tell, and that is the point.</div>
<script>
(() => {{
const D = {json.dumps(data)};
let muted = new Set(), col = 3;
const $ = id => document.getElementById(id);
const fmt = v => isNaN(v) ? "n/a" : (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(1);
const net = (b, r) => b + r === 0 ? NaN : 100 * (b - r) / (b + r);
function tone(el, v) {{ el.dataset.tone = isNaN(v) ? "0" : v > 0 ? "pos" : v < 0 ? "neg" : "0"; }}
function render() {{
  const rows = D.rows.filter(r => !muted.has(r[1]));
  let b = 0, r = 0; const auth = {{}}, med = {{}};
  for (const x of rows) {{
    const v = x[col]; if (v > 0) b++; if (v < 0) r++;
    (auth[x[1]] ||= [0, 0]); auth[x[1]][0] += v > 0; auth[x[1]][1] += v < 0;
    (med[x[2]] ||= [0, 0, 0]); med[x[2]][0] += v > 0; med[x[2]][1] += v < 0; med[x[2]][2]++;
  }}
  const s = net(b, r); $("simScore").textContent = fmt(s); tone($("simScore"), s);
  $("simN").textContent = `${{b}} bullish vs ${{r}} bearish · n = ${{rows.length}} comments`;
  let vb = 0, vr = 0; for (const a in auth) {{ if (auth[a][0] > auth[a][1]) vb++; else if (auth[a][1] > auth[a][0]) vr++; }}
  const vs = net(vb, vr); $("simVote").textContent = fmt(vs); tone($("simVote"), vs);
  $("simVN").textContent = `${{vb}} vs ${{vr}} authors with a lean · ${{Object.keys(auth).length}} authors`;
  $("simMedia").innerHTML = ["StockTwits", "Yahoo Finance", "X"].map(m => {{
    const [mb, mr, mn] = med[m] || [0, 0, 0], v = net(mb, mr), w = isNaN(v) ? 0 : Math.abs(v) / 2;
    return `<div class="mrow"><span>${{m}}</span><div class="mtrack"><i class="${{v < 0 ? "neg" : "pos"}}"
      style="width:${{w}}%;${{v < 0 ? "right:50%" : "left:50%"}}"></i></div><b data-tone="${{isNaN(v) ? 0 : v > 0 ? "pos" : "neg"}}">${{fmt(v)}}</b><small>n=${{mn}}</small></div>`;
  }}).join("");
  document.querySelectorAll("#simChips button").forEach(c => c.setAttribute("aria-pressed", muted.has(c.dataset.a) ? "false" : "true"));
}}
$("simChips").innerHTML = D.chips.map(c => `<button data-a="${{c.a}}" style="--n:${{Math.sqrt(c.n)}};--lean:${{c.lean}}"
  class="chip ${{c.lean > 0.2 ? "bull" : c.lean < -0.2 ? "bear" : "neu"}}" aria-pressed="true">${{c.a}}<small>${{c.n}}</small></button>`).join("");
$("simOthers").textContent = `+ ${{D.others.authors}} other authors with ${{D.others.comments}} comments (always on).`;
$("simChips").addEventListener("click", e => {{ const c = e.target.closest("button"); if (!c) return;
  muted.has(c.dataset.a) ? muted.delete(c.dataset.a) : muted.add(c.dataset.a);
  document.querySelectorAll("[data-preset]").forEach(x => x.classList.remove("on")); render(); }});
document.querySelectorAll("[data-preset]").forEach(btn => btn.addEventListener("click", () => {{
  muted = new Set(D.presets[btn.dataset.preset]);
  document.querySelectorAll("[data-preset]").forEach(x => x.classList.toggle("on", x === btn)); render(); }}));
document.querySelectorAll("[data-labels]").forEach(btn => btn.addEventListener("click", () => {{
  col = +btn.dataset.labels; document.querySelectorAll("[data-labels]").forEach(x => x.classList.toggle("on", x === btn)); render(); }}));
render();
}})();
</script>"""


def _bars(days: list[dict]) -> str:
    """Organic comments per day, colored by alert level, baseline as a step line."""
    W, H, left, top, ph = 860, 230, 40, 30, 150
    n = len(days)
    bw = (W - left - 20) / n
    # headroom so the escalation dots stacked above the tallest bar stay inside the chart
    vmax = max(d["organic"] for d in days) * 1.4
    y = lambda v: top + ph - v / vmax * ph  # noqa: E731
    parts = []
    for v in (10, 20, 30):
        parts.append(f'<line x1="{left}" x2="{W - 20}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="grid"/>'
                     f'<text x="{left - 6}" y="{y(v) + 4:.1f}" class="tick" text-anchor="end">{v}</text>')
    base_pts = []
    for i, d in enumerate(days):
        x = left + i * bw
        cls = {"ALERT": "lv-alert", "watch": "lv-watch"}.get(d["level"], "lv-quiet")
        parts.append(f'<rect x="{x + 2:.1f}" y="{y(d["organic"]):.1f}" width="{bw - 4:.1f}" '
                     f'height="{ph - (y(d["organic"]) - top):.1f}" class="{cls}" rx="2"><title>{d["Date"]}: '
                     f'{d["organic"]} organic comments, {d["escalate"]} asking the company to respond, '
                     f'level {d["level"]}</title></rect>')
        for k in range(int(d["escalate"])):
            parts.append(f'<circle cx="{x + bw / 2:.1f}" cy="{y(d["organic"]) - 8 - k * 9:.1f}" r="3.5" class="esc"/>')
        if d["baseline"] is not None:
            base_pts.append(f"{x + 2:.1f},{y(d['baseline']):.1f} {x + bw - 2:.1f},{y(d['baseline']):.1f}")
        if d["level"] == "ALERT":
            parts.append(f'<text x="{x + bw / 2:.1f}" y="{top + ph + 30}" class="evt-t" text-anchor="middle">'
                         f'{pd.Timestamp(d["Date"]):%b %d}</text>')
        if i % 5 == 0 and d["level"] != "ALERT":
            parts.append(f'<text x="{x + bw / 2:.1f}" y="{top + ph + 16}" class="tick" text-anchor="middle">'
                         f'{pd.Timestamp(d["Date"]):%b %d}</text>')
    parts.append(f'<polyline points="{" ".join(base_pts)}" class="baseline"/>')
    return (f'<svg viewBox="0 0 {W} {H + 10}" role="img" aria-label="Daily organic comments with alert levels">'
            f'{"".join(parts)}</svg>')


def early_warning(ew: dict, df: pd.DataFrame) -> str:
    days = ew["days"]
    by = {d["Date"]: d for d in days}
    d29, d13 = by["2026-10-29"], by["2026-10-13"]
    s13 = df[df.Date == "2026-10-13"]
    top13 = s13[~s13.release_repost].author_anon.value_counts()
    f29 = pd.DataFrame(ew["oct29_flagged"])
    esc = f29[f29.accion_sugerida == "escalate"]
    themes = ", ".join(f"{k.lower()} ({v})" for k, v in list(ew["oct29_theme_counts"].items())[:3])
    quotes = "".join(f"<li><a class='cite' href='#c{r.ID}'>ID&nbsp;{r.ID}</a> {escape(r.author_anon)} · "
                     f"<q>{escape(r.evidencia)}</q></li>" for r in esc.itertuples())
    rule = ew["rule"]
    n_alert, n_watch = len(ew["alerts"]), len(ew["watch"])
    return f"""
<div class="figure wide">{_bars(days)}
<p class="cap"><span class="sw lv-alert"></span>alert <span class="sw lv-watch"></span>watch <span class="sw lv-quiet"></span>quiet
· bars: organic comments per day (press-release reposts excluded) · dotted line: median of the previous {rule['baseline_days']} active days
· <span class="sw esc-sw"></span> one dot per comment asking the company to respond.</p></div>
<div class="ew-grid">
 <article class="ew-card"><header>Oct 13 · alert</header>
  <p><b>{d13['n']} comments</b>, but {d13['releases']} are reposts of the PRISM release. Of the {d13['organic']} organic ones,
  {top13.iat[0]} come from {escape(top13.index[0])}. Volume {d13['volume_x']}× baseline, {d13['escalate']} requests for the company to speak.</p>
  <p class="verdict">Reading: a loud reaction to the price dipping on good news. Worth a look, no action needed.</p></article>
 <article class="ew-card hot"><header>Oct 29 · alert</header>
  <p><b>{d29['organic']} organic comments, {d29['volume_x']}× the baseline</b>, from {d29['authors']} authors,
  the day the price printed an intraday low of ${d29['low']:.2f} on {d29['share_volume_x']}× normal share volume.
  {int(d29['doubt_share'] * 100)}% of them carry doubt; {d29['escalate']} ask the company to respond. Main themes: {escape(themes)}.</p>
  <ul class="ew-quotes">{quotes}</ul>
  <p class="verdict">Reading: the only day in six weeks where investors explicitly asked management to speak.</p></article>
</div>
<div class="digest"><span class="kicker">What the radar would have sent Ram that evening (generated from the data above)</span>
<p><b>Oct 29 · Investor chatter alert.</b> {d29['organic']} comments, {d29['volume_x']}× normal, after the intraday drop to ${d29['low']:.2f}.
{d29['escalate']} investors ask the company to comment; one narrative reads the drop as a leak of bad trial results; the same text appeared on two platforms.
Suggested: IR and counsel decide whether a holding statement is appropriate. Sentiment itself is split ({d29['bull']} bullish / {d29['bear']} bearish).</p></div>
<p class="note"><b>How honest is this?</b> The data has dates, not times, so this is a day-level replay, not a live alert.
The rule (alert = organic volume ≥ {rule['alert_volume_x']:.0f}× baseline, at least {rule['alert_min_organic']} organic comments, and ≥ {rule['alert_min_escalate']} escalations or ≥ {int(rule['alert_min_doubt_share'] * 100)}% doubt)
fires on {n_alert} of {len(days)} days and puts {n_watch} more on watch. The minimum-volume threshold was chosen tonight after seeing this data, so treat it as an illustration of the mechanism; it needs to be validated on new weeks before anyone relies on it.</p>"""
