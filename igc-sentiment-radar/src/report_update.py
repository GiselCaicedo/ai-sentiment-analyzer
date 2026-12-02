"""Report section 'What changed since Nov 5'. Numbers come from outputs/official_update.json."""
from __future__ import annotations

import json
from html import escape

import pandas as pd

from common import OUTPUTS


def _usd(v: int) -> str:
    sign = "−" if v < 0 else ""
    return f"{sign}${abs(v) / 1e6:.2f}M" if abs(v) >= 1e6 else f"{sign}${abs(v) / 1e3:.0f}k"


def _s(d: dict) -> str:
    return "n/a" if d["score"] is None else f"<b>{d['score']:+.1f}</b> <small>({d['bull']} vs {d['bear']}; n={d['n']})</small>"


def november() -> str:
    """Nov 6 - Dec 1 against Sep 28 - Nov 5, same teacher labels. Numbers from outputs/november.json."""
    u = json.loads((OUTPUTS / "november.json").read_text(encoding="utf-8"))
    a, b = u["before"], u["after"]
    wa, wb = a["without_top_author"], b["without_top_author"]
    rows = [("Every opinion counts", _s(a["per_comment"]), _s(b["per_comment"])),
            ("One vote per author", _s(a["one_vote_per_author"]), _s(b["one_vote_per_author"])),
            ("Weighted 1 / opinions per author", f"<b>{a['weighted']:+.1f}</b> <small>(n={a['authors']} authors)</small>",
             f"<b>{b['weighted']:+.1f}</b> <small>(n={b['authors']} authors)</small>"),
            ("Without the most active author", f"{_s(wa)} <small>{wa['author']}</small>", f"{_s(wb)} <small>{wb['author']}</small>"),
            ("Opinions with doubt", f"{a['doubt']} of {a['opinions']}", f"{b['doubt']} of {b['opinions']}"),
            ("Questions to the company", f"{a['asks']} of {a['opinions']}", f"{b['asks']} of {b['opinions']}")]
    body = "".join(f"<tr><th>{n}</th><td>{x}</td><td>{y}</td></tr>" for n, x, y in rows)
    top = "".join(f"<tr><td>{escape(t['author'])}</td><td>{t['n']} ({t['share']}%)</td><td>{_s(t)}</td></tr>" for t in b["top_authors"])
    rel = "".join(f"<tr><td>{pd.Timestamp(r['date']):%b %d}</td><td>{escape(r['title'])}</td><td>{r['reposts']}</td><td>{_s(r)}</td>"
                  f"<td>{escape(str(r['top_author']))} <small>{r['top_author_n']} of {r['n']}</small></td><td>{r['asks']}</td></tr>"
                  for r in u["releases"])
    asks = "".join(f"<li>ID {q['ID']} · {escape(q['author_anon'])} · {escape(q['Medium'])} · {q['Date'][:10]}: <q>{escape(q['evidencia'])}</q></li>"
                   for q in u["asks"])
    al, f = u["alerts"], u["finbert_vs_teacher"]
    media = "; ".join(f"{m} {_s(s)}" for m, s in b["by_medium"].items())
    return f"""
<h3>Investor opinions, {b['from']} to {b['to']}</h3>
<p class="big">Counted per comment, the mood jumped from {a['per_comment']['score']:+.1f} to {b['per_comment']['score']:+.1f}. Counted per person, it did not move: {a['one_vote_per_author']['score']:+.1f} to {b['one_vote_per_author']['score']:+.1f}.</p>
<table class="topics"><thead><tr><th>Net score (teacher labels)</th><th>{a['from']} to {a['to']}</th><th>{b['from']} to {b['to']}</th></tr></thead><tbody>{body}</tbody></table>
<p class="note">{b['posts']} new posts read on screen in StockTwits, Yahoo Finance and X; {b['opinions']} are opinions from {b['authors']} authors (reposts, company posts and posts without text excluded, which is why the first column differs from the −2.8 of section 1). By medium: {media}.
The earlier period was a hand-collected sample and the later one is the full visible StockTwits stream, so compare direction, not volume. Teacher labels are not human-validated.</p>
<p>Much of the jump is a change in who posts most. In the first period the loudest was bearish ({escape(a['top_authors'][0]['author'])}, {a['top_authors'][0]['share']}% of opinions); in the second it is bullish ({escape(b['top_authors'][0]['author'])}, {b['top_authors'][0]['share']}%). {escape(a['top_authors'][0]['author'])} also softened, from {_s(a['top_authors'][0])} to {_s(u['loudest_before_now'])}, on few posts. Only {u['authors_in_both']} authors appear in both periods, so the per-person scores compare different groups.</p>
<table class="topics"><thead><tr><th>Most active authors, Nov 6 – Dec 1</th><th>Opinions</th><th>Net score</th></tr></thead><tbody>{top}</tbody></table>
<h3>Opinions in the 3 days after each November release</h3>
<table class="topics"><thead><tr><th>Date</th><th>Release</th><th>Reposts</th><th>Net score</th><th>Loudest voice</th><th>Questions</th></tr></thead><tbody>{rel}</tbody></table>
<h3>What investors asked in November</h3><ul>{asks}</ul>
<p class="note">Of {u['tag_check']['bullish_tag']} StockTwits posts tagged «Bullish» in this period, {u['tag_check']['neutral_text']} have neutral text. FinBERT agrees with the teacher on {f['accuracy']:.0%} (macro F1 {f['f1_macro']:.2f}, n={f['n']}).
The Oct 29 alert rule, with thresholds fixed beforehand, fires on {len(al['ALERT'])} of {al['days']} new days ({', '.join(al['ALERT']) or 'none'}) and puts {len(al['watch'])} on watch. Collection differs between periods, so this is not a clean validation.
X searches for $IGC returned mostly posts about an unrelated crypto token and stock-tip spam; those were not collected.</p>
<h3>Official data and news</h3>"""


def section() -> str:
    u = json.loads((OUTPUTS / "official_update.json").read_text(encoding="utf-8"))
    c0, c1 = u["cash"]
    s0, s1 = u["shares_outstanding"]
    growth = 100 * (s1["value"] / s0["value"] - 1)
    ocf, t, p, n = u["operating_cash_flow_2026_ytd"], u["trial"], u["price_since_master"], u["new_posts"]
    releases = "".join(
        f"<tr><td>{pd.Timestamp(r['date']):%b %d}</td><td>{escape(r['title'])}</td>"
        f"<td>${r['price']['close_before']:.2f} → ${r['price']['close_after']:.2f} "
        f"<small>{r['price']['change_pct']:+.1f}%</small></td><td>{r['price']['volume_x_day0']}×</td></tr>"
        for r in u["releases_after_master"])
    short = "; ".join(f"{pd.Timestamp(m['month']):%b} {m['share']:.0%} ({m['days']} days)" for m in u["short_by_month"])
    src = "".join(f"<tr><td>{escape(k.replace('_', ' '))}</td><td>{escape(v['status'])}</td><td>{v['rows']}</td></tr>"
                  for k, v in u["collect_log"]["sources"].items())
    return november() + f"""
<p>Sources updated without credentials (collected {u['collect_log']['collected_at'][:10]}).</p>
<ul class="cols">
 <li><b>Cash, from the 10-Q.</b> {_usd(c1['value'])} at {c1['end']} ({_usd(c0['value'])} at {c0['end']}); operating cash flow {_usd(ocf['value'])} for the year to {ocf['end']}.
 A commenter worried about $354k on Yahoo Finance (<a class="cite" href="#c12">ID&nbsp;12</a>); another post called that figure wrong (ID 27). The official figures are of the same order.</li>
 <li><b>Share count.</b> {s0['value'] / 1e6:.1f}M ({s0['end']}) → {s1['value'] / 1e6:.1f}M ({s1['end']}), {growth:+.1f}%. The dilution worry has a factual basis.</li>
 <li><b>CALMA registry ({t['nct']}).</b> {escape(t['status'].replace('_', ' ').lower())}; results posted: {'yes' if t['has_results'] else 'no'}; primary completion {t['primary_completion']} (estimate); last update {t['last_update']}.</li>
 <li><b>New social posts.</b> {n['n']} on Bluesky from {n['accounts']} accounts ({n['from']} to {n['to']}); {n['reposts']} are news reposts and {n['after_master']} are after Nov 5. No clear investor opinion, so they are not in the sentiment scores.</li>
</ul>
<h3>Company releases after Nov 5</h3>
<table class="topics"><thead><tr><th>Date</th><th>Title (Yahoo Finance feed)</th><th>Close: day before → +3 days</th><th>Volume, release day vs 20-day median</th></tr></thead><tbody>{releases}</tbody></table>
<p class="note">Close ${p['close_from']:.2f} ({p['from']}) → ${p['close_to']:.2f} ({p['to']}). Price moves are shown next to releases; they are not evidence that a release caused them.
Short-sale share of off-exchange volume reported to FINRA: {short}. This is daily short <i>volume</i>, not short interest.</p>
<details class="sources"><summary>Sources tried in this round</summary><table class="topics"><thead><tr><th>Source</th><th>Result</th><th>Rows</th></tr></thead><tbody>{src}</tbody></table>
<p class="note">Sources that refused the request were left out; no block was worked around. The table lists the automated collection; the November posts above were read on screen in a signed-in browser. Reddit was not available there either.</p></details>"""
