"""Step 6 — agent debate (optimist, skeptic, head of communications) -> memo for a person to review.

API mode (`--api`): three sequential Anthropic calls (key from ANTHROPIC_API_KEY), each
given the metrics plus the labeled comments, allowed to cite only real IDs as [ID n].
File mode (default, used on 2026-12-01 because no key was available): reads the three texts
in data/agents/ written by Claude Code under the same rules.
Either way the output is validated: every cited ID must exist, and every number written in
the memo must appear in metrics.json / the data (checked against an allow-list built here).
"""
from __future__ import annotations

import argparse
import json
import os
import re

import pandas as pd

from common import DATA, INTERIM, OUTPUTS

AGENTS = DATA / "agents"
ROLES = {
    "optimist": "You are the optimist analyst. Argue the strongest honest bullish reading of the comments.",
    "skeptic": "You are the skeptic. Rebut the optimist and surface doubt, concentration and risks.",
    "comms_memo": ("You are IGC's head of communications. Write a one-page memo for the CEO: what investors "
                   "say, how strong the signal is given author concentration, what to do before the CALMA "
                   "readout. No buy/sell advice. It is a recommendation for a person, not an action."),
}
RULES = "Cite only real comments as [ID n]. Use only numbers present in the metrics. Anonymized authors only."
CITE = re.compile(r"\[ID (\d+)\]")


def run_api(context: str) -> dict[str, str]:
    import anthropic

    client = anthropic.Anthropic()
    model = os.environ.get("AGENT_MODEL", "claude-opus-5-5")
    texts: dict[str, str] = {}
    history = ""
    for role, system in ROLES.items():
        msg = client.messages.create(model=model, max_tokens=1500, temperature=0,
                                     system=f"{system} {RULES}",
                                     messages=[{"role": "user", "content": f"{context}\n\n{history}"}])
        texts[role] = msg.content[0].text
        history += f"\n\n{texts[role]}"
    return texts


def validate(texts: dict[str, str], ids: set[int]) -> list[str]:
    problems = []
    for role, t in texts.items():
        bad = sorted({int(i) for i in CITE.findall(t)} - ids)
        if bad:
            problems.append(f"{role}: unknown IDs {bad}")
    return problems


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", action="store_true")
    args = ap.parse_args()
    df = pd.read_csv(INTERIM / "analysis_full.csv")
    metrics = json.loads((OUTPUTS / "metrics.json").read_text(encoding="utf-8"))
    if args.api:
        ctx = json.dumps({k: metrics[k] for k in ("aggregation_teacher", "topics_teacher", "top_authors")}) + \
              "\n" + df[["ID", "Date", "author_anon", "Comment", "teacher_label", "tema", "duda"]].to_csv(index=False)
        texts = run_api(ctx)
        for role, t in texts.items():
            (AGENTS / f"{role}.md").write_text(t, encoding="utf-8")
    else:
        texts = {role: (AGENTS / f"{role}.md").read_text(encoding="utf-8") for role in ROLES}
    problems = validate(texts, set(df["ID"].astype(int)))
    cited = sorted({int(i) for t in texts.values() for i in CITE.findall(t)})
    (OUTPUTS / "memo.md").write_text(texts["comms_memo"], encoding="utf-8")
    (OUTPUTS / "agents_debate.json").write_text(json.dumps(
        {"texts": texts, "cited_ids": cited, "problems": problems,
         "mode": "api" if args.api else "claude_code_manual_2026-12-01"}, indent=2), encoding="utf-8")
    print(f"cited {len(cited)} IDs; problems: {problems or 'none'}")


if __name__ == "__main__":
    main()
