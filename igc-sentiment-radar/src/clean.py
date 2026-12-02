"""Step 1 — cleaning: near-duplicates (embedding cosine > 0.95), release reposts, no-text posts.

Nothing is deleted: rows get flags so every downstream count can state what it excludes.
Output: data/interim/clean.csv
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

from common import INTERIM, load_social

NEAR_DUP_THRESHOLD = 0.95
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
RELEASE_PATTERNS = [
    r"unveils (new )?(prism|ai platform)", r"completes enrollment", r"receives patent",
    r"accessnewswire|access newswire|benzinga \d", r"to watch|stock watch|stocks in focus|recap",
]


def strip_noise(text: str) -> str:
    t = re.sub(r"\[(image|link)[^\]]*\]", " ", str(text), flags=re.I)
    t = re.sub(r"\$[A-Za-z]+", " ", t)
    t = re.sub(r"https?://\S+|\S+\.(com|io)/\S*", " ", t)
    return " ".join(t.split())


def main() -> None:
    df = load_social()
    df["text_core"] = df["Comment"].map(strip_noise)
    df["no_text"] = df["text_core"].str.len() < 3
    pat = re.compile("|".join(RELEASE_PATTERNS), re.I)
    df["release_repost"] = (df["Type"].eq("News repost") | df["Comment"].str.contains(pat)) & df["Type"].ne("Opinion")

    model = SentenceTransformer(EMBED_MODEL)
    # The master is encoded on its own: batch padding changes the floats slightly, and UMAP/BERTopic
    # on the master must not change when rows from other sources are added.
    is_master = df["origin"] == "luis_master"
    emb = np.vstack([model.encode(df.loc[mask, "Comment"].tolist(), normalize_embeddings=True, show_progress_bar=False)
                     for mask in (is_master, ~is_master) if mask.any()])
    np.save(INTERIM / "embeddings.npy", emb)
    sim = emb @ emb.T
    group = np.arange(len(df))
    for i in range(len(df)):
        for j in range(i):
            if sim[i, j] > NEAR_DUP_THRESHOLD and not df.loc[i, "no_text"]:
                group[i] = group[j]
                break
    df["near_dup_of"] = [int(df.loc[g, "ID"]) if g != i else pd.NA for i, g in enumerate(group)]
    df["near_dup"] = df["near_dup_of"].notna()
    df.to_csv(INTERIM / "clean.csv", index=False)
    print(f"rows={len(df)} no_text={int(df.no_text.sum())} release_repost={int(df.release_repost.sum())} "
          f"near_dup={int(df.near_dup.sum())}")


if __name__ == "__main__":
    main()
