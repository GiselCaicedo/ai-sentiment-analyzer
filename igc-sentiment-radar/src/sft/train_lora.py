"""LoRA SFT for a small sentiment student model, on the local GPU.

Stage 1: public FinGPT/fingpt-sentiment-train (instruction + input -> label).
Stage 2: IGC comments labeled by the teacher, EXCLUDING every ID in the 186-comment master,
         which is reserved as the held-out test set and never used for training.
         (No such training file exists yet: data/sft/igc_train.csv must be collected first.)

Uses its own venv (.venv-gpu, CUDA PyTorch):
    .venv-gpu/Scripts/python src/sft/train_lora.py --stage 1 --max-steps 30   # smoke test
    .venv-gpu/Scripts/python src/sft/train_lora.py --stage 1                  # full epoch
Loss is computed only on the answer tokens (prompt tokens are masked with -100).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
MASTER = ROOT / "data" / "social_master_sep28_nov5.csv"
IGC_TRAIN = ROOT / "data" / "sft" / "igc_train.csv"
OUT = ROOT / "outputs" / "sft"
DEFAULT_BASE = "Qwen/Qwen2.5-1.5B-Instruct"
MAX_LEN = 256
IGC_INSTRUCTION = ("What is the sentiment of this investor comment about IGC Pharma? "
                   "Please choose an answer from {negative/neutral/positive}.")
LABEL_MAP = {"Bullish": "positive", "Neutral": "neutral", "Bearish": "negative"}


def prompt(instruction: str, text: str) -> str:
    return f"Instruction: {instruction}\nInput: {text}\nAnswer: "


def held_out_ids() -> set[int]:
    return set(pd.read_csv(MASTER)["ID"].astype(int))


def stage1_pairs(limit: int | None) -> list[tuple[str, str]]:
    from datasets import load_dataset

    raw = load_dataset("FinGPT/fingpt-sentiment-train", split="train")
    if limit:
        raw = raw.shuffle(seed=42).select(range(min(limit, len(raw))))
    return [(prompt(r["instruction"], r["input"]), r["output"].strip()) for r in raw]


def stage2_pairs() -> list[tuple[str, str]]:
    if not IGC_TRAIN.exists():
        raise FileNotFoundError(f"{IGC_TRAIN} not found: collect and teacher-label new IGC comments first.")
    df = pd.read_csv(IGC_TRAIN)
    leaked = set(df["ID"].astype(int)) & held_out_ids()
    if leaked:
        raise ValueError(f"{len(leaked)} master test IDs found in the training file; refusing to train.")
    return [(prompt(IGC_INSTRUCTION, t), LABEL_MAP[lab]) for t, lab in zip(df["Comment"], df["teacher_label"])]


def encode(pairs: list[tuple[str, str]], tok) -> list[dict]:
    rows = []
    for p, a in pairs:
        p_ids = tok(p, add_special_tokens=False)["input_ids"]
        a_ids = tok(a + tok.eos_token, add_special_tokens=False)["input_ids"]
        ids = (p_ids + a_ids)[-MAX_LEN:]
        n_ans = min(len(a_ids), len(ids))
        rows.append({"input_ids": ids, "labels": [-100] * (len(ids) - n_ans) + ids[-n_ans:]})
    return rows


def collate(batch: list[dict], pad_id: int) -> dict:
    import torch

    n = max(len(b["input_ids"]) for b in batch)
    ids = torch.full((len(batch), n), pad_id)
    lab = torch.full((len(batch), n), -100)
    att = torch.zeros((len(batch), n), dtype=torch.long)
    for i, b in enumerate(batch):
        k = len(b["input_ids"])
        ids[i, :k] = torch.tensor(b["input_ids"])
        lab[i, :k] = torch.tensor(b["labels"])
        att[i, :k] = 1
    return {"input_ids": ids, "labels": lab, "attention_mask": att}


def main() -> None:
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer, Trainer, TrainingArguments

    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=DEFAULT_BASE)
    ap.add_argument("--stage", type=int, choices=(1, 2), required=True)
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--max-steps", type=int, default=-1)
    ap.add_argument("--limit", type=int, default=None, help="subsample stage-1 examples")
    args = ap.parse_args()
    if not torch.cuda.is_available():
        raise SystemExit("CUDA not available: run with .venv-gpu/Scripts/python")

    tok = AutoTokenizer.from_pretrained(args.base)
    tok.pad_token = tok.pad_token or tok.eos_token
    pairs = stage1_pairs(args.limit) if args.stage == 1 else stage2_pairs()
    data = encode(pairs, tok)
    print(f"stage {args.stage}: {len(data)} examples")

    model = AutoModelForCausalLM.from_pretrained(args.base, torch_dtype=torch.bfloat16)
    model.gradient_checkpointing_enable()
    model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                                             target_modules=["q_proj", "k_proj", "v_proj", "o_proj"]))
    model.print_trainable_parameters()
    out = OUT / (f"stage{args.stage}" + ("" if args.max_steps < 0 else "_smoke"))
    trainer = Trainer(
        model=model, train_dataset=data, data_collator=lambda b: collate(b, tok.pad_token_id),
        args=TrainingArguments(output_dir=str(out), num_train_epochs=args.epochs, max_steps=args.max_steps,
                               per_device_train_batch_size=16, gradient_accumulation_steps=2,
                               learning_rate=2e-4, lr_scheduler_type="cosine", warmup_ratio=0.03,
                               bf16=True, logging_steps=10, save_strategy="steps", save_steps=500,
                               save_total_limit=2, report_to="none", seed=42,
                               dataloader_num_workers=0, remove_unused_columns=False))
    trainer.train()
    model.save_pretrained(out)
    tok.save_pretrained(out)
    print(f"saved adapter -> {out}")


if __name__ == "__main__":
    main()
