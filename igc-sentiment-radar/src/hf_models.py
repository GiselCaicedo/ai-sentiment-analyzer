"""Step 3 — off-the-shelf Hugging Face models on the same comments.

Each model gets the preprocessing its model card prescribes.
Output: data/interim/hf_preds.csv
"""
from __future__ import annotations

import re

import emoji
import pandas as pd
from transformers import pipeline

from common import INTERIM

BATCH = 16


def prep_stocktwits(t: str) -> str:  # from the zhayunduo model card
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"www.\S+", "", t)
    t = t.replace("&#39;", "'")
    t = re.sub(r"(\#)(\S+)", r"hashtag_\2", t)
    t = re.sub(r"(\$)([A-Za-z]+)", r"cashtag_\2", t)
    t = re.sub(r"(\@)(\S+)", r"mention_\2", t)
    t = emoji.demojize(t, delimiters=("", " "))
    return t.strip()


def prep_tweet(t: str) -> str:  # cardiffnlp convention
    return " ".join("@user" if w.startswith("@") and len(w) > 1 else "http" if w.startswith("http") else w
                    for w in t.split(" "))


def run(model: str, texts: list[str], **kw) -> list[dict]:
    clf = pipeline("text-classification", model=model, truncation=True, max_length=128, **kw)
    return clf(texts, batch_size=BATCH, top_k=None)


def top(scores: list[dict]) -> tuple[str, float]:
    best = max(scores, key=lambda s: s["score"])
    return best["label"], best["score"]


def main() -> None:
    df = pd.read_csv(INTERIM / "clean.csv")
    texts = df["Comment"].astype(str).tolist()
    out = pd.DataFrame({"ID": df["ID"]})

    fin = run("yiyanghkust/finbert-tone", texts)
    finmap = {"Positive": "Bullish", "Negative": "Bearish", "Neutral": "Neutral"}
    out["finbert_label"] = [finmap[top(s)[0]] for s in fin]

    st = run("zhayunduo/roberta-base-stocktwits-finetuned", [prep_stocktwits(t) for t in texts])
    stmap = {"Positive": "Bullish", "Negative": "Bearish"}
    out["stocktwits_label"] = [stmap[top(s)[0]] for s in st]
    out["stocktwits_p_bull"] = [next(x["score"] for x in s if x["label"] == "Positive") for s in st]

    hedge = run("ChrisLiewJY/BERTweet-Hedge", [prep_tweet(t) for t in texts])
    out["hedge_p"] = [next(x["score"] for x in s if x["label"] == "LABEL_1") for s in hedge]
    out["hedge"] = out["hedge_p"] > 0.5

    irony = run("cardiffnlp/twitter-roberta-base-irony", [prep_tweet(t) for t in texts])
    out["irony_p"] = [next(x["score"] for x in s if x["label"] == "irony") for s in irony]
    out["irony"] = out["irony_p"] > 0.5

    out.to_csv(INTERIM / "hf_preds.csv", index=False)
    print(out.describe(include="all").T[["count", "unique", "top", "freq", "mean"]])


if __name__ == "__main__":
    main()
