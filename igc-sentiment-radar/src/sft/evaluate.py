"""Evaluate the base model and a LoRA adapter on the 186 held-out master comments.

    .venv-gpu/Scripts/python src/sft/evaluate.py                      # base model only
    .venv-gpu/Scripts/python src/sft/evaluate.py --adapter outputs/sft/stage1
Reports accuracy and macro F1 against Claude Sentiment and the teacher labels.
Output: outputs/sft/eval_<name>.csv and eval_summary.json (appended).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from train_lora import DEFAULT_BASE, IGC_INSTRUCTION, OUT, ROOT, prompt  # noqa: E402

LABELS = ["Bullish", "Neutral", "Bearish"]


def parse(answer: str) -> str:
    a = answer.lower()
    for key, lab in (("negative", "Bearish"), ("positive", "Bullish"), ("neutral", "Neutral")):
        if key in a:
            return lab
    return "Neutral"


def scores(y: pd.Series, p: pd.Series) -> dict:
    acc = float((y == p).mean())
    f1s = []
    for c in LABELS:
        tp = ((p == c) & (y == c)).sum()
        prec = tp / max((p == c).sum(), 1)
        rec = tp / max((y == c).sum(), 1)
        f1s.append(0.0 if prec + rec == 0 else 2 * prec * rec / (prec + rec))
    return {"n": int(len(y)), "accuracy": round(acc, 3), "f1_macro": round(float(sum(f1s) / 3), 3)}


def main() -> None:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=DEFAULT_BASE)
    ap.add_argument("--adapter", default=None)
    args = ap.parse_args()
    tok = AutoTokenizer.from_pretrained(args.base)
    tok.pad_token = tok.pad_token or tok.eos_token
    tok.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(args.base, torch_dtype=torch.bfloat16).cuda().eval()
    if args.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, args.adapter).eval()

    df = pd.read_csv(ROOT / "outputs" / "labeled_comments.csv")
    df = df[df["origin"] == "luis_master"].reset_index(drop=True)  # held-out test set
    prompts = [prompt(IGC_INSTRUCTION, t) for t in df["Comment"].astype(str)]
    answers = []
    for i in range(0, len(prompts), 16):
        enc = tok(prompts[i:i + 16], return_tensors="pt", padding=True).to("cuda")
        with torch.no_grad():
            gen = model.generate(**enc, max_new_tokens=4, do_sample=False, pad_token_id=tok.pad_token_id)
        answers += tok.batch_decode(gen[:, enc["input_ids"].shape[1]:], skip_special_tokens=True)
    name = Path(args.adapter).name if args.adapter else "base"
    df["sft_answer"], df["sft_label"] = answers, [parse(a) for a in answers]
    OUT.mkdir(parents=True, exist_ok=True)
    df[["ID", "Comment", "Claude Sentiment", "teacher_label", "sft_answer", "sft_label"]].to_csv(
        OUT / f"eval_{name}.csv", index=False)
    res = {"model": name, "base": args.base,
           "vs_claude_sentiment": scores(df["Claude Sentiment"], df["sft_label"]),
           "vs_teacher": scores(df["teacher_label"], df["sft_label"]),
           "pred_distribution": df["sft_label"].value_counts().to_dict()}
    summ_path = OUT / "eval_summary.json"
    summ = json.loads(summ_path.read_text()) if summ_path.exists() else {}
    summ[name] = res
    summ_path.write_text(json.dumps(summ, indent=2))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
