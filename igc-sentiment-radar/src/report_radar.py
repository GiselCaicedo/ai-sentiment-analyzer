"""Report section 'From report to radar': measuring what each press release does across IGC's
channels, and the daily human-in-the-loop process around it. Numbers come from
outputs/release_impact.json, data/email_metrics.csv and the pipeline outputs."""
from __future__ import annotations

from html import escape

import pandas as pd

from common import DATA

WINDOW_DAYS = 3
SOURCES = [
    ("Axios (Nov 2025): companies court retail investors on non-traditional platforms",
     "https://www.axios.com/2025/11/13/retail-investor-comms-shift"),
    ("S&P Global, IR in Focus: retail investors and engagement",
     "https://www.spglobal.com/market-intelligence/en/news-insights/podcasts/ir-in-focus/ir-in-focus-season-3-episode-5-retail-investors-understanding-investment-patterns-and-engagement-strategies"),
    ("Quartr × StockTwits API partnership (licensed data access exists)",
     "https://quartr.com/newsroom/press-release/quartr-partners-with-stocktwits-announces-one-of-its-largest-api-deals-to-date"),
    ("StockTwits IR tools for public companies (older launch post)",
     "https://www.howardlindzon.com/p/stocktwits-launches-investor-relations-solution-public-companies"),
    ("Example of a NYSE American §401(d) response to unusual market activity",
     "https://www.barchart.com/story/news/1811276/amaze-holdings-inc-comments-on-unusual-market-activity"),
    ("SEC 2013 report (Netflix): social media and Regulation FD",
     "https://www.sec.gov/litigation/investreport/34-69279.htm"),
    ("Reuters Events: social media and adverse-event reporting criteria",
     "https://www.reutersevents.com:443/pharma/commercial/patients-social-media-and-adverse-event-reporting"),
    ("Meltwater vs Muck Rack (vendor view of journalist databases and pitch tracking)",
     "https://www.meltwater.com/en/blog/meltwater-vs-muck-rack"),
]


def email_stats() -> dict:
    e = pd.read_csv(DATA / "email_metrics.csv", thousands=",")

    def agg(mask: pd.Series) -> dict:
        s = e[mask][["Recipients", "Opened", "Clicked"]].sum()
        return {"open": 100 * s.Opened / s.Recipients, "click": 100 * s.Clicked / s.Recipients,
                "clicks": int(s.Clicked), "sends": int(mask.sum())}
    return {"inf": agg(e.Audience.eq("Influencers")), "inst": agg(e.Audience.eq("Institutional Investors")),
            "inf_list": int(e[e.Audience.eq("Influencers")].Recipients.max())}


def flow_svg() -> str:
    stages = [("1 · Collect", ["ACCESS Newswire pickup report", "Press-release email stats",
                               "StockTwits · Yahoo · X · Reddit", "IGC's own social posts", "Price & volume"],
               "per release + every morning"),
              ("2 · Understand", ["Who repeated it, who discussed it", "Theme · doubt · evidence",
                                  "Opinion counted per person", "Same-text accounts", "Safety-language flag"],
               "LLM teacher + local model"),
              ("3 · Decide (a person)", ["72 h scorecard → PR, Ram", "07:00 digest → PR / IR", "Alert → IR + counsel",
                                         "Safety flag → safety team"], "no automatic posting"),
              ("4 · Learn", ["Which releases moved people?", "Which questions repeat?", "Which audiences engage?",
                             "Checked labels → retrain"], "next release is better")]
    W, bw, gap, top = 860, 196, 25, 10
    parts = []
    for i, (title, items, foot) in enumerate(stages):
        x = 10 + i * (bw + gap)
        parts.append(f'<rect x="{x}" y="{top}" width="{bw}" height="200" rx="8" '
                     f'class="{"flow-hot" if i == 2 else "flow-box"}"/>'
                     f'<text x="{x + 14}" y="{top + 28}" class="flow-t">{escape(title)}</text>')
        for k, it in enumerate(items):
            parts.append(f'<text x="{x + 14}" y="{top + 56 + k * 24}" class="flow-i">{escape(it)}</text>')
        parts.append(f'<text x="{x + 14}" y="{top + 190}" class="flow-f">{escape(foot)}</text>')
        if i < 3:
            ax = x + bw + 3
            parts.append(f'<path d="M{ax},{top + 100} l{gap - 8},0" class="flow-a"/>'
                         f'<path d="M{ax + gap - 12},{top + 94} l6,6 l-6,6" class="flow-a"/>')
    parts.append(f'<path d="M{10 + 3 * (bw + gap) + bw / 2},{top + 202} v18 H{10 + bw / 2} v-16" class="flow-a dash"/>'
                 f'<text x="{W / 2}" y="{top + 236}" class="flow-f" text-anchor="middle">'
                 f'feedback: what each release taught us shapes the next one</text>')
    return f'<svg viewBox="0 0 {W} 256" role="img" aria-label="Release radar process">{"".join(parts)}</svg>'


def sft_sentence() -> str:
    """Local-model result read from outputs/sft/eval_summary.json (held-out 186 comments)."""
    import json

    from common import OUTPUTS
    path = OUTPUTS / "sft" / "eval_summary.json"
    if not path.exists():
        return "a small open model running on a laptop GPU (evaluation pending)."
    s = json.loads(path.read_text())
    base, tuned = s["base"]["vs_claude_sentiment"], s.get("stage1", {}).get("vs_claude_sentiment")
    text = (f"a small open 1.5B model on a laptop GPU agrees with the labels {base['accuracy']:.1%} of the time "
            f"untuned (macro F1 {base['f1_macro']:.2f})")
    if tuned:
        text += (f", and {tuned['accuracy']:.1%} (F1 {tuned['f1_macro']:.2f}) after one epoch of LoRA training on "
                 f"public financial-sentiment data, versus 48% for the standard finance model (n={tuned['n']}, "
                 f"held-out comments never used for training). Its main error: calling neutral reposts bullish. "
                 f"Training on human-checked IGC comments is the next step.")
    return text


def _email(r: dict, audience: str, key: str) -> str:
    v = next((e[key] for e in r["email"] if e["audience"] == audience), None)
    if v is None:
        return "—"
    return f"{v:.2f}%" if v < 1 else f"{v:.1f}%"


def _net(r: dict) -> str:
    if r["net_score"] is None:
        return "n/a"
    cls = "pos-t" if r["net_score"] > 0 else "neg-t"
    return f"<b class='{cls}'>{r['net_score']:+.0f}</b> <small>({r['bull']} vs {r['bear']})</small>"


def release_table(rel: list[dict]) -> str:
    rows = [
        ("Comments in the window", lambda r: f"{r['comments']} <small>{r['days_covered']} day(s) of data</small>"),
        ("Reposts of the release", lambda r: f"{r['reposts']} <small>by {r['repost_accounts']} accounts</small>"),
        ("Investor opinions", lambda r: f"{r['organic']} <small>{r['organic_on_release']} about the release itself</small>"),
        ("Net opinion", _net),
        ("Loudest voice", lambda r: f"{escape(str(r['top_author']))} <small>{r['top_author_n']} of {r['organic']}</small>"),
        ("Questions to the company", lambda r: str(r["asks"])),
        ("Close: day before → +3 days", lambda r: f"${r['price']['close_before']:.2f} → ${r['price']['close_after']:.2f} "
                                                  f"<small>{r['price']['change_pct']:+.1f}%</small>"),
        ("Share volume, release day", lambda r: f"{r['price']['volume_x_day0']}× <small>20-day median</small>"),
        ("Email opens: institutional", lambda r: _email(r, "Institutional Investors", "open_pct")),
        ("Email clicks: influencers", lambda r: _email(r, "Influencers", "click_pct")),
    ]
    head = "".join(f"<th>{pd.Timestamp(r['date']):%b %d}<small>{escape(r['title'])}</small></th>" for r in rel)
    body = "".join(f"<tr><th>{label}</th>" + "".join(f"<td>{fn(r)}</td>" for r in rel) + "</tr>"
                   for label, fn in rows)
    return f"<table class='releases'><thead><tr><th></th>{head}</tr></thead><tbody>{body}</tbody></table>"


def section(digest_html: str, rel: list[dict]) -> str:
    em = email_stats()
    by = {r["date"]: r for r in rel}
    prism, calma = by["2026-10-13"], by["2026-09-28"]
    src = "".join(f'<li><a href="{u}" target="_blank" rel="noopener">{escape(t)}</a></li>' for t, u in SOURCES)
    return f"""
<p class="big">Where this fits best today: <b>measuring what each press release actually does</b>, across every channel IGC uses.</p>
<p>That is PR's own read after reviewing the project. Journalist outreach is just starting (a handful of personal, embargo-based pitches), so there is not enough data there yet.
Press releases, on the other hand, go out through ACCESS Newswire to roughly 600 outlets (about 30 of them real newsrooms, the rest reposting sites), plus email lists and social media.
Every release produces data on all those channels, and today nobody puts it together.</p>

<h3>The three releases in this dataset, side by side</h3>
<div class="figure">{release_table(rel)}
<p class="cap">Window: release day + {WINDOW_DAYS} days. The Nov 5 window has only the release day (the data ends Nov 5) and no email data.
Net opinion counts investor comments, not reposts (Claude Sentiment labels).</p></div>
<ul class="cols">
 <li><b>Reach is not resonance.</b> PRISM was the most repeated release ({prism['reposts']} reposts by {prism['repost_accounts']} accounts), yet only {prism['organic_on_release']} of {prism['organic']} investor comments discussed it.
 The conversation was the price ({prism['price']['change_pct']:+.1f}% in three days) and one bearish voice ({escape(str(prism['top_author']))}, {prism['top_author_n']} of {prism['organic']}).</li>
 <li><b>CALMA is the story investors engage with.</b> The enrollment release had far fewer reposts ({calma['reposts']}) but a positive conversation (net {calma['net_score']:+.0f}; {calma['bull']} vs {calma['bear']}).</li>
 <li><b>Email audiences behave very differently.</b> Institutional investors open and click (~{em['inst']['open']:.0f}% opens, {em['inst']['click']:.1f}% clicks); the Influencers list (~{em['inf_list']:,} contacts) produced {em['inf']['clicks']} clicks in {em['inf']['sends']} sends.</li>
 <li><b>What a scorecard adds.</b> Today each of these facts lives in a different tool. Put together 72 hours after every release, they tell PR which messages to repeat, which audiences to rebuild and what to clarify next.</li>
</ul>
<p class="note">Three releases are an illustration, not a pattern. The scorecard becomes evidence after 10+ releases, which is also when the newswire pickup data makes it much richer.</p>

<h3>The process</h3>
<div class="figure wide">{flow_svg()}</div>
<div class="rhythm">
 <div class="war"><b>Release + 72 h</b><span>Scorecard to PR and Ram: reach (newswire pickup, reposts), resonance (who discussed it, with what doubts), email by audience, price and volume, compared with past releases.</span></div>
 <div><b>07:00 daily</b><span>One-screen digest to PR / IR: mood counted per person, new questions, facts being misquoted, safety flags.</span></div>
 <div><b>Any time</b><span>Alert only when the rule fires (volume spike + people asking the company to respond). Goes to IR + counsel.</span></div>
 <div><b>CALMA day</b><span>War-room mode: hourly refresh on readout day, a live list of what investors and outlets ask, feeding IR's Q&amp;A.</span></div>
</div>

<h3>The daily digest PR would have received on Oct 29</h3>
<div class="digest-doc">{digest_html}</div>
<p class="note">Generated by <code>src/daily_digest.py</code> from the labeled data. It already runs on manual exports like this dataset; with licensed API access it runs every morning.</p>

<h3>Later, when the volume is there</h3>
<ul class="cols">
 <li><b>Journalists.</b> When outreach grows beyond a few pitches a week, the same labeling can help rank PR's hand-curated journalist list (recent coverage of Alzheimer's and neurodegenerative disease, role, audience) and track who picks up each release.</li>
 <li><b>Investor conversations.</b> Transcripts of investor calls, if they exist and with consent, could show which questions repeat before and after each release.</li>
</ul>

<h3>What larger companies do, and where IGC can be different</h3>
<ul class="cols">
 <li><b>Listening is standard.</b> IR teams now spend time on retail platforms because that is where retail investors are; analysts also watch Reddit and X sentiment.</li>
 <li><b>They buy tools.</b> Monitoring suites and media databases (Meltwater, Cision, Muck Rack) for press; licensed StockTwits data for retail chatter.</li>
 <li><b>They respond through filings, not threads.</b> NYSE American companies answer unusual market activity with a §401(d) statement; the SEC accepts social channels for disclosure only when investors were told in advance which ones.</li>
 <li><b>Pharma adds a duty.</b> Monitoring drug talk can surface possible adverse-event reports, so listening programs route those to the safety team.</li>
</ul>
<p><b>Where IGC's own pipeline adds what generic tools don't:</b> joining newswire, email, social and price for each release; counting <i>people</i> instead of posts; detecting doubt with the exact evidence; spotting the same text across accounts; and a pharma-specific safety flag.
A local model is an option at near-zero cost per post: {sft_sentence()}</p>

<h3>Guardrails (non-negotiable)</h3>
<ul class="guard">
 <li>The system never posts, replies or contacts anyone. Every action is a person's decision.</li>
 <li>Material information goes out only through filings and press releases (Regulation FD).</li>
 <li>Unusual market activity: IR and counsel decide on any statement; the radar only informs.</li>
 <li>Possible adverse-event language about IGC-AD1 goes to the safety/regulatory team the same day. Confirm the reporting obligations with regulatory counsel before launch.</li>
 <li>Licensed or official data access only; no scraping. Usernames anonymized in anything shared.</li>
 <li>Monthly human check of ~100 labels; every number carries its sample size.</li>
</ul>

<h3>Plan and ask</h3>
<div class="plan">
 <div><b>Next release</b><span>Run the 72 h scorecard by hand on IGC's next release (newswire report + email stats + social export). PR checks 100 labels.</span></div>
 <div><b>Through CALMA readout</b><span>Daily digest from manual exports; war-room mode ready for readout day; scorecard for the readout release.</span></div>
 <div><b>After</b><span>Licensed StockTwits access and newswire report export; scheduled runs; journalist scoring once outreach scales.</span></div>
</div>
<p class="big">The ask: ACCESS Newswire pickup reports for past releases, a StockTwits data license, and two hours a week from PR to check labels.</p>
<details class="sources"><summary>Sources for this section</summary><ul>{src}</ul></details>"""
