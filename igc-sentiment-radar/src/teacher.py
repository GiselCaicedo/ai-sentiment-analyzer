"""Step 2 — teacher LLM labels with the JSON schema, validated.

Two sources, same schema and same validation:
  * API mode (`python src/teacher.py --api`): calls the Anthropic API with the key from
    ANTHROPIC_API_KEY (never hardcoded), temperature 0, JSON output.
  * File mode (default): reads data/labels/teacher_labels_claude_code.tsv. On 2026-12-01 no
    API key was available, so these labels were written by Claude Code reading each comment.
Validation: enums, polarity range, and `evidencia` must be an exact substring of the comment.
Output: data/interim/teacher.csv
"""
from __future__ import annotations

import argparse
import json
import os

import pandas as pd

from common import DATA, INTERIM, polarity_to_label

TEMAS = {"clinical": "CALMA clinical efficacy", "safety": "Safety", "cash": "Cash / dilution",
         "trading": "Price / trading", "regulation": "Regulation / IP / listing",
         "ai": "AI platforms", "management": "Management", "other": "Other"}
QUIEN = {"company", "media", "retail", "analyst", "other"}
DUDA = {"none", "implicit", "explicit"}
ACCION = {"none", "clarify", "reinforce", "correct", "escalate"}
TSV = DATA / "labels" / "teacher_labels_claude_code.tsv"
API_MODEL = os.environ.get("TEACHER_MODEL", "claude-opus-5-5")

PROMPT = """You label investor comments about IGC Pharma (NYSE American: IGC), which awaits topline
results of its Phase 2 CALMA trial (IGC-AD1, agitation in Alzheimer's). Return ONLY a JSON object:
{{"tema": one of {temas}, "quien_habla": one of {quien}, "polaridad": integer -2..2 (view on the stock),
"duda": one of {duda}, "ironia": "y" or "n", "evidencia": exact quote copied from the comment,
"accion_sugerida": one of {accion}}}
Comment (author type hint: {tipo}): {text}"""


def validate(row: dict, comment: str) -> list[str]:
    errs = []
    if row["tema"] not in TEMAS:
        errs.append(f"tema={row['tema']}")
    if row["quien_habla"] not in QUIEN:
        errs.append(f"quien={row['quien_habla']}")
    if int(row["polaridad"]) not in (-2, -1, 0, 1, 2):
        errs.append(f"polaridad={row['polaridad']}")
    if row["duda"] not in DUDA:
        errs.append(f"duda={row['duda']}")
    if row["ironia"] not in ("y", "n"):
        errs.append(f"ironia={row['ironia']}")
    if row["accion_sugerida"] not in ACCION:
        errs.append(f"accion={row['accion_sugerida']}")
    if str(row["evidencia"]) not in str(comment):
        errs.append("evidencia not a substring")
    return errs


def label_with_api(df: pd.DataFrame) -> pd.DataFrame:
    import anthropic  # imported lazily: only needed in API mode

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    rows = []
    for _, r in df.iterrows():
        msg = client.messages.create(
            model=API_MODEL, max_tokens=400, temperature=0,
            messages=[{"role": "user", "content": PROMPT.format(
                temas=list(TEMAS), quien=sorted(QUIEN), duda=sorted(DUDA), accion=sorted(ACCION),
                tipo=r["Type"], text=r["Comment"])}])
        out = json.loads(msg.content[0].text)
        out["id"] = int(r["ID"])
        rows.append(out)
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", action="store_true")
    args = ap.parse_args()
    df = pd.read_csv(INTERIM / "clean.csv")
    if args.api:
        lab = label_with_api(df)
        source = f"anthropic_api:{API_MODEL}"
    else:
        lab = pd.read_csv(TSV, sep="|", dtype={"evidencia": str}, keep_default_na=False)
        source = "claude_code_manual_2026-12-01"
    lab = lab.rename(columns={"id": "ID"})
    merged = df.merge(lab, on="ID", how="left", validate="one_to_one")
    missing = merged["tema"].isna().sum()
    errors = {int(r.ID): validate(r._asdict(), r.Comment) for r in merged.itertuples() if pd.notna(r.tema)}
    errors = {k: v for k, v in errors.items() if v}
    merged["teacher_valid"] = ~merged["ID"].isin(errors.keys()) & merged["tema"].notna()
    merged["teacher_source"] = source
    merged["polaridad"] = merged["polaridad"].astype(float)
    merged["teacher_label"] = merged["polaridad"].map(polarity_to_label)
    merged["tema_name"] = merged["tema"].map(TEMAS)
    if "evidencia" in merged:
        merged["evidencia_start"] = [str(c).find(str(e)) for c, e in zip(merged.Comment, merged.evidencia)]
    merged.to_csv(INTERIM / "teacher.csv", index=False)
    print(f"labels={len(lab)} missing={missing} invalid={len(errors)} source={source}")
    for k, v in errors.items():
        print("  invalid", k, v)


if __name__ == "__main__":
    main()
