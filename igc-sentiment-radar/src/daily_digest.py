"""The daily product: a short digest for IR / PR (Jennifer) built from one day of labeled comments.

    python src/daily_digest.py 2026-10-29 [2026-11-05 ...]
Output: outputs/digests/<date>.md

Today it runs on the labeled CSV (manual exports, like Luis's). With licensed API access the
same function runs every morning on the last 24 h. It never posts or replies anywhere: it is a
briefing for a person. Usernames are anonymized.
"""
from __future__ import annotations

import json
import re
import sys

import pandas as pd

from common import INTERIM, OUTPUTS

# Possible adverse-event language about the drug: routed to the safety team, never answered by IR.
SAFETY_TERMS = re.compile(r"side effect|adverse|hospital|dizz|nause|fall(?:s|ing)? |seizure|died|death|"
                          r"overdose|reaction|sedat|somnolen", re.I)
DIGEST_DIR = OUTPUTS / "digests"


def concentration(sub: pd.DataFrame) -> str:
    top = sub.author_anon.value_counts()
    if top.empty:
        return ""
    share = 100 * top.iat[0] / len(sub)
    return f"{top.index[0]} wrote {top.iat[0]} of {len(sub)} ({share:.0f}%)"


def digest(date: str, df: pd.DataFrame, ew: dict) -> str:
    day = next((d for d in ew["days"] if d["Date"] == date), None)
    sub = df[df.Date == date]
    if day is None or sub.empty:
        return f"# IGC investor radar · {date}\n\nNo comments collected for this day.\n"
    org = sub[~sub.release_repost & ~sub.no_text]
    bull, bear = int((org.teacher_label == "Bullish").sum()), int((org.teacher_label == "Bearish").sum())
    asks = org[org.accion_sugerida.isin(["escalate", "clarify", "correct"])]
    safety = sub[sub.Comment.str.contains(SAFETY_TERMS, na=False) & sub.tema.isin(["clinical", "safety"])]
    dupes = [p for p in ew["same_text_pairs"] if date in p["dates"]]
    level = {"ALERT": "🔴 ALERT", "watch": "🟡 Watch", "quiet": "⚪ Quiet"}.get(day["level"], day["level"])
    lines = [f"# IGC investor radar · {date}", "",
             f"**{level}** · {day['organic']} organic comments ({day['volume_x']}× the recent median) "
             f"+ {day['releases']} press-release reposts · {day['authors']} authors"
             + (f" · close ${day['close']:.2f}, low ${day['low']:.2f}" if day.get("close") else ""), "",
             "## Mood",
             f"- {bull} bullish / {bear} bearish among organic comments. Concentration: {concentration(org)}.",
             f"- Themes: " + ", ".join(f"{k} ({v})" for k, v in org.tema_name.value_counts().head(3).items()) + ".",
             f"- Comments with doubt: {int((org.duda != 'none').sum())}."]
    if len(asks):
        lines += ["", "## Investors asking the company for something"]
        for r in asks.itertuples():
            lines.append(f"- **{r.accion_sugerida}** · {r.tema_name} · {r.author_anon} ({r.Medium}, ID {r.ID}): "
                         f"“{r.evidencia}”")
    if dupes:
        lines += ["", "## Same text, different accounts"]
        lines += [f"- IDs {p['ids'][0]} & {p['ids'][1]} ({p['mediums'][0]} / {p['mediums'][1]}): “{p['text'][:80]}…”"
                  for p in dupes]
    lines += ["", "## Safety check (possible adverse-event language about IGC-AD1)",
              f"- {len(safety)} comment(s) flagged." + (" Route to the safety/regulatory team today." if len(safety)
                                                       else " Nothing to route.")]
    lines += ["", "## Suggested next step (for a person to decide)"]
    if day["level"] == "ALERT" and day["escalate"] >= 2:
        lines.append("- IR + counsel: decide whether a holding statement is appropriate. Do not engage in threads.")
    elif len(asks):
        lines.append("- Note the factual questions for the next routine communication (public information only).")
    else:
        lines.append("- No action. Keep listening.")
    lines += ["", "_Automated briefing from public posts. Labels are model output, not verified. "
              "Not investment advice; no posts or replies are made by this system._", ""]
    return "\n".join(lines)


def main() -> None:
    dates = sys.argv[1:] or ["2026-10-13", "2026-10-29", "2026-11-05"]
    df = pd.read_csv(INTERIM / "analysis_full.csv")
    ew = json.loads((OUTPUTS / "early_warning.json").read_text(encoding="utf-8"))
    DIGEST_DIR.mkdir(parents=True, exist_ok=True)
    for d in dates:
        (DIGEST_DIR / f"{d}.md").write_text(digest(d, df, ew), encoding="utf-8")
        print(f"digest -> outputs/digests/{d}.md")


if __name__ == "__main__":
    main()
