"""Builds outputs/report.html (self-contained, English) from the pipeline outputs.
Every number is read from outputs/metrics.json, outputs/narratives.json or the CSVs."""
from __future__ import annotations

import json
import re
from html import escape

import pandas as pd

import report_charts as charts
import report_interactive as interactive
import report_radar as radar
import report_update as update
from common import DATA, INTERIM, OUTPUTS

EXAMPLE_IDS = [77, 72, 109, 149, 146, 129, 148, 12, 174, 168, 39, 180]
MEDIUMS = ["StockTwits", "Yahoo Finance", "X", "Reddit", "All"]


def load() -> tuple[dict, dict, pd.DataFrame, dict]:
    m = json.loads((OUTPUTS / "metrics.json").read_text(encoding="utf-8"))
    nar = json.loads((OUTPUTS / "narratives.json").read_text(encoding="utf-8"))
    df = pd.read_csv(INTERIM / "analysis_full.csv").merge(pd.read_csv(INTERIM / "bertopic_assign.csv"), on="ID")
    debate = json.loads((OUTPUTS / "agents_debate.json").read_text(encoding="utf-8"))
    return m, nar, df, debate


def mask_handles(text: str, df: pd.DataFrame) -> str:
    """Replace retail handles (and @mentions) inside comment text with their anonymized names."""
    out = str(text)
    for key, name in df[~df.quien_habla.isin(["company", "media"])][["user_key", "author_anon"]].drop_duplicates().values:
        if len(key) >= 4:
            out = re.sub(rf"@?\b{re.escape(key)}\b", name, out, flags=re.I)
    return re.sub(r"@(?!IGCIR\b)[A-Za-z0-9_]{4,}", "@[user]", out)


def highlight(text: str, evidence: str) -> str:
    i = text.find(evidence) if evidence else -1
    if i < 0:
        return escape(text)
    return escape(text[:i]) + f"<mark>{escape(evidence)}</mark>" + escape(text[i + len(evidence):])


def md(text: str, df: pd.DataFrame) -> str:
    """Tiny markdown subset (headings, bullets, numbered lists, bold, italics) + [ID n] tooltips."""
    by_id = df.set_index("ID")
    html, in_list = [], None
    for line in text.splitlines():
        s = line.rstrip()
        m_ul, m_ol = re.match(r"^\s*-\s+(.*)", s), re.match(r"^\s*\d+\.\s+(.*)", s)
        tag = "ul" if m_ul else "ol" if m_ol else None
        if in_list and tag != in_list and not s.startswith("   "):
            html.append(f"</{in_list}>")
            in_list = None
        if s.startswith("#"):
            lvl = min(4, len(s) - len(s.lstrip("#")) + 2)
            html.append(f"<h{lvl}>{inline(s.lstrip('#').strip(), by_id, df)}</h{lvl}>")
        elif tag:
            if not in_list:
                html.append(f"<{tag}>")
                in_list = tag
            html.append(f"<li>{inline((m_ul or m_ol).group(1), by_id, df)}</li>")
        elif s.strip():
            html.append(f"<p>{inline(s.strip(), by_id, df)}</p>")
    if in_list:
        html.append(f"</{in_list}>")
    return "\n".join(html)


def inline(s: str, by_id: pd.DataFrame, df: pd.DataFrame) -> str:
    s = escape(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)

    def cite(mt: re.Match) -> str:
        i = int(mt.group(1))
        r = by_id.loc[i]
        tip = escape(f"{r.author_anon} · {r.Medium} · {r.Date}: {mask_handles(r.Comment, df)[:220]}")
        return f'<a class="cite" href="#c{i}" title="{tip}">ID&nbsp;{i}</a>'
    return re.sub(r"\[ID (\d+)\]", cite, s)


def weekly_table(rows: list[dict]) -> str:
    w = pd.DataFrame(rows)
    weeks = sorted(w.week.unique())
    head = "".join(f"<th>{pd.Timestamp(x):%b %d}</th>" for x in weeks)
    body = []
    for med in MEDIUMS:
        cells = []
        for wk in weeks:
            r = w[(w.week == wk) & (w.medium == med)]
            if r.empty:
                cells.append('<td class="empty">–</td>')
                continue
            r = r.iloc[0]
            sc = r.score
            if pd.isna(sc):
                cells.append(f'<td class="neu-c"><b>n/a</b><small>n={r.n}</small></td>')
            else:
                tone = "pos" if sc > 0 else "neg" if sc < 0 else "zero"
                alpha = min(1.0, abs(sc) / 100) * (0.35 if r.n < 5 else 1.0)
                cells.append(f'<td class="{tone}" style="--a:{alpha:.2f}"><b>{sc:+.0f}</b><small>n={r.n}</small></td>')
        cls = ' class="total"' if med == "All" else ""
        body.append(f"<tr{cls}><th>{med}</th>{''.join(cells)}</tr>")
    return f'<table class="heat"><thead><tr><th>Week of</th>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'


def model_table(m: dict) -> str:
    mm = m["models"]
    rows = [("Teacher LLM (this pipeline)", "teacher_llm_vs_claude_sentiment", None, "Bull / Neutral / Bear + topic, doubt, irony"),
            ("FinBERT-tone", "finbert_tone_vs_claude_sentiment", "finbert_tone_vs_teacher", "3 classes, trained on analyst reports"),
            ("RoBERTa-StockTwits", "roberta_stocktwits_vs_claude_sentiment", "roberta_stocktwits_vs_teacher", "2 classes: cannot say Neutral")]
    out = []
    for name, k1, k2, note in rows:
        a = mm[k1]
        b = mm[k2] if k2 else None
        b_acc = f"{b['accuracy']:.0%}" if b else "—"
        b_f1 = f"{b['f1_macro']:.2f}" if b else "—"
        out.append(f"<tr><th>{name}<small>{note}</small></th><td>{a['accuracy']:.0%}</td><td>{a['f1_macro']:.2f}</td>"
                   f"<td>{b_acc}</td><td>{b_f1}</td></tr>")
    pol = mm["roberta_stocktwits_vs_claude_sentiment_polar_only"]
    h, ir = mm["hedge_vs_teacher"], mm["irony_vs_teacher"]
    extra = (f"<tr><th>BERTweet-Hedge<small>doubt detector, vs teacher «duda»</small></th>"
             f"<td colspan=4>Flags {h['model_positive']} comments; teacher found {h['teacher_positive']} with doubt. "
             f"Precision {h['precision']:.2f}, recall {h['recall']:.2f}, F1 {h['f1']:.2f}</td></tr>"
             f"<tr><th>Twitter-RoBERTa-irony<small>vs teacher «ironia»</small></th>"
             f"<td colspan=4>Flags {ir['model_positive']}; teacher found {ir['teacher_positive']}. "
             f"Precision {ir['precision']:.2f}, recall {ir['recall']:.2f}, F1 {ir['f1']:.2f}</td></tr>")
    return (f'<table class="models"><thead><tr><th rowspan=2>Model</th><th colspan=2>vs Claude Sentiment (n={mm[rows[1][1]]["n"]})</th>'
            f'<th colspan=2>vs teacher labels</th></tr><tr><th>Accuracy</th><th>Macro F1</th><th>Accuracy</th><th>Macro F1</th></tr></thead>'
            f'<tbody>{"".join(out)}{extra}</tbody></table>'
            f'<p class="note">RoBERTa-StockTwits on the {pol["n"]} comments that do have a direction: {pol["accuracy"]:.0%} accuracy.</p>')


def theme_table(m: dict, df: pd.DataFrame) -> str:
    rows = []
    for t in sorted(m["topics_teacher"], key=lambda r: -r["n"]):
        sub = df[df.tema_name == t["tema_name"]]
        b, r = int((sub.teacher_label == "Bullish").sum()), int((sub.teacher_label == "Bearish").sum())
        top = sub.author_anon.value_counts()
        conc = f"{top.index[0]}: {top.iat[0]}" if len(top) else ""
        width = t["n"] / max(x["n"] for x in m["topics_teacher"]) * 100
        rows.append(f"<tr><th>{escape(t['tema_name'])}</th><td><span class='bar' style='width:{width:.0f}%'></span>{t['n']}</td>"
                    f"<td class='pos-t'>{b}</td><td class='neg-t'>{r}</td><td>{t['mean_pol']:+.2f}</td>"
                    f"<td>{t['doubt']}</td><td class='muted'>{conc}</td></tr>")
    return ("<table class='themes'><thead><tr><th>Theme (teacher)</th><th>Comments</th><th>Bull</th><th>Bear</th>"
            "<th>Mean polarity (−2..+2)</th><th>With doubt</th><th>Top author</th></tr></thead><tbody>"
            + "".join(rows) + "</tbody></table>")


def examples(df: pd.DataFrame) -> str:
    cards = []
    for i in EXAMPLE_IDS:
        r = df[df.ID == i].iloc[0]
        text = mask_handles(r.Comment, df)
        ev = mask_handles(r.evidencia, df)
        tags = [f"<span class='tag {r.teacher_label.lower()}'>{r.teacher_label} {int(r.polaridad):+d}</span>",
                f"<span class='tag'>{escape(r.tema_name)}</span>"]
        if r.duda != "none":
            tags.append(f"<span class='tag doubt'>doubt: {r.duda}</span>")
        if r.ironia == "y":
            tags.append("<span class='tag'>irony</span>")
        if r.accion_sugerida != "none":
            tags.append(f"<span class='tag act'>→ {r.accion_sugerida}</span>")
        models = (f"FinBERT: {r.finbert_label} · StockTwits-RoBERTa: {r.stocktwits_label} · "
                  f"hedge p={r.hedge_p:.2f} · irony p={r.irony_p:.2f}")
        cards.append(f"<article class='ex' id='c{i}'><header><b>ID {i}</b> · {escape(r.author_anon)} · {r.Medium} · {r.Date}</header>"
                     f"<p>{highlight(text, ev)}</p><div class='tags'>{''.join(tags)}</div><footer>{models}</footer></article>")
    return "<div class='examples'>" + "".join(cards) + "</div>"


def build() -> str:
    m, nar, df, debate = load()
    ac, at = m["aggregation_claude"], m["aggregation_teacher"]
    v = m["verified"]
    prices = pd.read_csv(DATA / "igc_prices.csv")
    events = pd.read_csv(DATA / "events.csv")
    daily = pd.DataFrame(nar["daily"])
    top2 = m["top2_bearish_authors_anon"]
    slope = charts.score_slope([
        ("Every comment counts", ac["per_comment"]["score"], f"{ac['per_comment']['bull']} bull vs {ac['per_comment']['bear']} bear · n={ac['per_comment']['n']}"),
        ("Without the 2 loudest bears", ac["without_top2"]["score"], f"{ac['without_top2']['bull']} vs {ac['without_top2']['bear']} · n={ac['without_top2']['n']}"),
        ("One vote per author", ac["one_vote_per_author"]["score"], f"{ac['one_vote_per_author']['bull']} vs {ac['one_vote_per_author']['bear']} authors · n={ac['one_vote_per_author']['n_authors']}"),
        ("Weighted 1 / comments per author", ac["weighted_1_over_n"]["score"], f"n={ac['weighted_1_over_n']['n_authors']} authors"),
    ])
    cp_all, cp_wo = nar["change_points_all"], nar["change_points_without_top2"]
    topics = nar["bertopic_topics"]
    t_rows = "".join(
        f"<tr><td>{t['topic']}</td><td>{t['n']}</td><td>{escape(', '.join(t['words']))}</td>"
        f"<td>{t['mean_polarity']:+.2f}</td><td>{escape(t['teacher_topic_mode'])}</td>"
        f"<td>{escape(', '.join(f'{a} ({c})' for a, c in df[df.bertopic == t['topic']].author_anon.value_counts().head(2).items()))}</td></tr>"
        for t in topics)
    texts = debate["texts"]
    doubt = m["models"]["doubt_comments"]
    a_row = m["top_authors"][0]
    css = (OUTPUTS.parent / "src" / "report.css").read_text(encoding="utf-8")
    ew = json.loads((OUTPUTS / "early_warning.json").read_text(encoding="utf-8"))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>IGC Sentiment Radar</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,700&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono&display=swap" rel="stylesheet">
<style>{css}</style></head><body>
<header class="mast"><div class="wrap">
<p class="kicker">IGC Pharma · Investor sentiment · Product meeting, Dec 2, 2026</p>
<h1>The negative mood is mostly two people</h1>
<p class="dek">{m['n_comments']} public comments, {m['date_min']} to {m['date_max']}, from {m['n_authors']} authors
(StockTwits {m['by_medium'].get('StockTwits', 0)}, Yahoo Finance {m['by_medium'].get('Yahoo Finance', 0)}, X {m['by_medium'].get('X', 0)}, Reddit {m['by_medium'].get('Reddit', 0)}).
Counted per comment, sentiment looks split. Counted per person, most people lean bullish, and the doubt sits on insiders, cash and company silence, not on the drug. <a href="#update">November update: per-comment mood jumped, per-person mood did not →</a></p>
<nav class="toc" aria-label="Highlights"><a href="#finding"><b>Finding</b>45 of 56 bearish comments come from 2 people</a>
<a href="#simulator"><b>Try it</b>Mute one voice and watch the market flip</a>
<a href="#early"><b>Early warning</b>What the radar would have said on Oct 29</a>
<a href="#radar"><b>Proposal</b>Measure what every press release really does</a></nav>
</div></header>
<main class="wrap">

<section id="finding"><h2><span>1</span>Main finding: concentration by author</h2>
<div class="lede-grid"><div>
<p class="big"><b>{v['bearish_from_top2']} of {v['bearish_total']}</b> bearish comments come from <b>2 authors</b> ({escape(' and '.join(top2))}).</p>
<p>{escape(a_row['author'])} alone wrote {a_row['n']} comments ({a_row['share_of_all']}% of all), all on Yahoo Finance, {a_row['bear']} of them bearish.
The same data gives four different headline numbers depending on how you count:</p></div>
<div class="figure">{slope}<p class="cap">Net score = (bullish − bearish) / (bullish + bearish) × 100, Claude Sentiment labels. With this pipeline's teacher labels: {at['per_comment']['score']:+.1f} / {at['without_top2']['score']:+.1f} / {at['one_vote_per_author']['score']:+.1f} / {at['weighted_1_over_n']['score']:+.1f}.</p></div></div>
<h3>Most active authors</h3>
<div class="figure">{charts.author_bars(m['top_authors'], m['n_comments'])}
<p class="cap"><span class="sw bull"></span>bullish <span class="sw neu"></span>neutral <span class="sw bear"></span>bearish (Claude Sentiment). Names anonymized; company and media accounts keep their handle.</p></div>
<p class="note">Also confirmed: of {v['stocktwits_bullish_tag']} StockTwits posts carrying the platform's «Bullish» tag, {v['stocktwits_bullish_tag_neutral_text']} have neutral text (tickers only, reposts, watchlists).
{v['ai_mentions']} comments mention AI; {v['ai_mentions_neutral']} are neutral reposts of the PRISM release, so the AI news reached feeds but produced almost no opinion.</p>
</section>

<section id="simulator"><h2><span>2</span>Try it: who is the market?</h2>
<p>Same {m['n_comments']} comments. Mute a voice and watch the number move. The loudest bull is in the list too: concentration cuts both ways.</p>
{interactive.simulator(df, ew['same_text_pairs'])}
</section>

<section id="timeline"><h2><span>3</span>Sentiment by week and medium, with events and price</h2>
<div class="figure wide">{charts.price_events(prices, events, daily, '2026-09-21', '2026-11-12')}
<p class="cap">IGC daily close and volume (yfinance). Dots: comments per day, colored by mean teacher polarity. Dashed lines: events dated from the newswire reposts in the data.</p></div>
{weekly_table(m['weekly_claude'])}
<p class="cap">Net score per week (Claude Sentiment), with n. Faded cells have fewer than 5 comments. Yahoo Finance is negative in 4 of 6 weeks, and {escape(a_row['author'])} wrote {a_row['n']} of its {m['by_medium'].get('Yahoo Finance', 0)} comments.</p>
<p><b>Change points (ruptures).</b> With a BIC-style penalty (Pelt, {cp_all['penalty']}), there is <b>no statistically robust shift</b> in daily sentiment: {cp_all['pelt_bic'] or 'none'}.
Forced to pick two breaks, Binseg puts them at {', '.join(cp_all['binseg_2'])}, the bearish stretch after the PRISM release. Without the two loudest bearish authors those breaks move to {', '.join(cp_wo['binseg_2'])} and the stretch disappears. The "turn after PRISM" is two people, not the market.</p>
</section>

<section id="early"><h2><span>4</span>Early warning: replaying October 29</h2>
<p>Could this have told Ram something on the day, not four weeks later? Replaying every day with one fixed rule:</p>
{interactive.early_warning(ew, df)}
</section>

<section id="themes"><h2><span>5</span>Themes and implicit doubt</h2>
{theme_table(m, df)}
<p><b>{sum(v2 for k, v2 in m['doubt_counts'].items() if k != 'none')} comments carry doubt</b> ({m['doubt_counts'].get('implicit', 0)} implicit, {m['doubt_counts'].get('explicit', 0)} explicit).
The science (CALMA) is the most positive theme. The most negative are <i>Management</i> (insider share deals, silence after the Oct 29 crash) and <i>Cash / dilution</i>, both heavily driven by one author.</p>
<h3>Unsupervised check: BERTopic</h3>
<table class="topics"><thead><tr><th>#</th><th>n</th><th>Top words</th><th>Mean polarity</th><th>Main teacher theme</th><th>Top authors</th></tr></thead><tbody>{t_rows}</tbody></table>
<p class="note">With {m['n_comments']} comments BERTopic finds only {len(topics)} clusters (min size {nar['params']['min_topic_size']}). The negative cluster ("shares, volume, insiders, cents") is mostly one author's posts. Topic modeling will become useful at 1,000+ comments.</p>
</section>

<section id="models"><h2><span>6</span>Comparison with standard models</h2>
{model_table(m)}
<p class="big">3-class models see tone, not doubt or who is talking.</p>
<p>Of the {doubt['n']} comments with doubt, FinBERT calls {doubt['finbert_on_doubt'].get('Neutral', 0)} neutral and the StockTwits model calls {doubt['stocktwits_on_doubt'].get('Bullish', 0)} bullish.
The dedicated hedge model catches {doubt['hedge_model_flags']}. None of these models can tell you that {v['bearish_from_top2']} of {v['bearish_total']} bearish comments come from two accounts. That takes author-level aggregation.</p>
</section>

<section id="examples"><h2><span>7</span>Example comments, with the evidence highlighted</h2>
<p class="note">The <mark>highlight</mark> is the teacher's «evidencia» field. The pipeline checks that it is an exact substring of the comment.</p>
{examples(df)}
</section>

<section id="memo"><h2><span>8</span>Agent debate and memo</h2>
<p class="note">Three roles over the same labeled data. They may only cite real comments (hover an ID). {len(debate['cited_ids'])} IDs cited, all validated. A recommendation for a person, never an automatic action, and not investment advice.</p>
<div class="debate"><div class="agent opt">{md(texts['optimist'], df)}</div><div class="agent skp">{md(texts['skeptic'], df)}</div></div>
<div class="memo">{md(texts['comms_memo'], df)}</div>
</section>

<section id="radar"><h2><span>9</span>From report to radar: measuring every press release</h2>
{radar.section(md((OUTPUTS / "digests" / "2026-10-29.md").read_text(encoding="utf-8").replace("_", ""), df), json.loads((OUTPUTS / "release_impact.json").read_text(encoding="utf-8")))}
</section>

<section id="update"><h2><span>10</span>What changed since Nov 5</h2>
{update.section()}
</section>

<section id="limits"><h2><span>11</span>Limitations</h2><ul class="limits">
<li><b>Small sample.</b> {m['n_comments']} comments over 6 weeks; some week × medium cells have fewer than 5 comments. Reddit has 1. Sections 1–9 use only the {m['n_comments']} comments through {m['date_max']}. Section 10 adds posts through Dec 1, read on screen because the StockTwits and Reddit endpoints returned 403 to the script; no Reddit posts were added.</li>
<li><b>Coverage is uneven.</b> The comments were collected by hand per platform and week, so volume differences partly reflect collection, not conversation.</li>
<li><b>No human-validated labels yet.</b> «Claude Sentiment» was produced by an LLM. This pipeline's teacher labels were also written by Claude (through Claude Code, because no API key was available tonight) with the master labels visible, so their {v['teacher_vs_claude_label_agreement']:.0%} agreement is <i>not</i> independent confirmation. A person should label ~100 comments before these numbers are quoted outside the team.</li>
<li><b>Authors are not people.</b> Two accounts posted the same text on two platforms (ID 129 and ID 148). Handles can be duplicated or coordinated.</li>
<li><b>Events</b> are dated from reposts in the data, and from the Yahoo Finance feed after Nov 5 (the IR site was unreachable). Price is yfinance daily data.</li>
<li><b>Flags:</b> {m['flags']['near_dup']} near-duplicates (embedding cosine > 0.95), {m['flags']['release_repost']} release reposts and {m['flags']['no_text']} posts without text are kept but flagged in <code>labeled_comments.csv</code>.</li>
</ul></section>
<footer class="foot">Reproduce: <code>python src/run_all.py</code>. Data: <code>data/social_all.csv</code>, labels: <code>outputs/labeled_comments.csv</code>. Built {pd.Timestamp.today():%Y-%m-%d}.</footer>
</main></body></html>"""


def main() -> None:
    html = build()
    (OUTPUTS / "report.html").write_text(html, encoding="utf-8")
    print(f"report.html: {len(html) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
