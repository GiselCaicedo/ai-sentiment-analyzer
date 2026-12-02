"""Step 5 — narratives over time: BERTopic topics, topics_over_time by week, and change points
(ruptures) on the daily sentiment series and per teacher topic. Output: outputs/narratives.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import ruptures as rpt

try:  # BERTopic's optional OpenAI backend needs openai>=1; this machine has 0.28 for another
    import openai  # project. We don't use that backend, so a placeholder (this process only) suffices.
    if not hasattr(openai, "OpenAI"):
        openai.OpenAI = type("OpenAI", (), {})
except ImportError:
    pass
from bertopic import BERTopic  # noqa: E402
from hdbscan import HDBSCAN
from sklearn.feature_extraction.text import CountVectorizer
from umap import UMAP

from common import INTERIM, OUTPUTS

SEED = 42
MIN_TOPIC = 4


def fit_topics(df: pd.DataFrame) -> tuple[BERTopic, list[int]]:
    docs = df["text_core"].fillna("").tolist()
    emb = np.load(INTERIM / "embeddings.npy")
    emb = emb[pd.read_csv(INTERIM / "clean.csv")["ID"].isin(df["ID"]).to_numpy()]  # rows analyzed here
    model = BERTopic(
        umap_model=UMAP(n_neighbors=5, n_components=5, min_dist=0.0, metric="cosine", random_state=SEED),
        hdbscan_model=HDBSCAN(min_cluster_size=MIN_TOPIC, metric="euclidean", prediction_data=True),
        vectorizer_model=CountVectorizer(stop_words="english", ngram_range=(1, 2), min_df=2),
        min_topic_size=MIN_TOPIC, calculate_probabilities=False)
    topics, _ = model.fit_transform(docs, emb)
    return model, topics


def daily_series(df: pd.DataFrame, col: str) -> pd.DataFrame:
    d = df.assign(v=df[col].map({"Bullish": 1, "Bearish": -1, "Neutral": 0}))
    g = d.groupby(d["Date"].str[:10]).agg(n=("ID", "count"), mean=("v", "mean"))
    return g.reset_index().rename(columns={"Date": "date"})


def change_points(values: np.ndarray) -> dict:
    """Pelt with a BIC-style penalty (2·log n·var) is the confirmatory test; Binseg with
    2 breaks is exploratory (it always returns breaks, so it only says *where* a shift would be)."""
    if len(values) < 9:  # Binseg with 2 breaks and min_size 3 needs >= 9 points
        return {"pelt_bic": [], "binseg_2": [], "penalty": None}
    x = values.reshape(-1, 1)
    pen = float(2 * np.log(len(values)) * values.var())
    pelt = rpt.Pelt(model="l2", min_size=3).fit(x).predict(pen=pen)[:-1]
    bins = rpt.Binseg(model="l2", min_size=3).fit(x).predict(n_bkps=2)[:-1]
    return {"pelt_bic": [int(i) for i in pelt], "binseg_2": [int(i) for i in bins], "penalty": round(pen, 2)}


def to_dates(cp: dict, dates: pd.Series) -> dict:
    return {"pelt_bic": [dates.iat[i] for i in cp["pelt_bic"]],
            "binseg_2": [dates.iat[i] for i in cp["binseg_2"]], "penalty": cp["penalty"]}


def main() -> None:
    df = pd.read_csv(INTERIM / "analysis_full.csv")
    model, topics = fit_topics(df)
    df["bertopic"] = topics
    info = model.get_topic_info()
    topic_rows = []
    for _, r in info.iterrows():
        sub = df[df.bertopic == r.Topic]
        topic_rows.append({"topic": int(r.Topic), "n": int(r.Count),
                           "words": [w for w, _ in model.get_topic(r.Topic)[:6]] if r.Topic != -1 else [],
                           "mean_polarity": round(float(sub.polaridad.mean()), 2),
                           "teacher_topic_mode": sub.tema_name.mode().iat[0],
                           "example_ids": sub.ID.head(4).tolist()})
    tot = model.topics_over_time(df["text_core"].fillna("").tolist(), df["Week Start (Mon)"].tolist(),
                                 nr_bins=None)
    tot["Timestamp"] = tot["Timestamp"].astype(str)

    daily = daily_series(df, "teacher_label")
    cps = change_points(daily["mean"].to_numpy())
    # Exclude the two most prolific bearish authors to see if the break survives.
    top2 = json.loads((OUTPUTS / "metrics.json").read_text())["top2_bearish_authors_anon"]
    daily_wo = daily_series(df[~df.author_anon.isin(top2)], "teacher_label")
    cps_wo = change_points(daily_wo["mean"].to_numpy())

    theme_week = (df.groupby(["Week Start (Mon)", "tema_name"])
                    .agg(n=("ID", "count"), mean_pol=("polaridad", "mean")).round(2).reset_index())
    theme_cps = {}
    for tema, sub in df.groupby("tema_name"):
        s = daily_series(sub, "teacher_label")
        if len(s) >= 9:
            theme_cps[tema] = to_dates(change_points(s["mean"].to_numpy()), s["date"])

    out = {"bertopic_topics": topic_rows, "topics_over_time": tot.to_dict("records"),
           "daily": daily.round(3).to_dict("records"),
           "change_points_all": to_dates(cps, daily["date"]),
           "daily_without_top2": daily_wo.round(3).to_dict("records"),
           "change_points_without_top2": to_dates(cps_wo, daily_wo["date"]),
           "theme_week": theme_week.to_dict("records"), "theme_change_points": theme_cps,
           "params": {"min_topic_size": MIN_TOPIC, "seed": SEED}}
    (OUTPUTS / "narratives.json").write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    df[["ID", "bertopic"]].to_csv(INTERIM / "bertopic_assign.csv", index=False)
    print(json.dumps(topic_rows, indent=1))
    print("cps all:", out["change_points_all"], "| without top2:", out["change_points_without_top2"])
    print("theme cps:", theme_cps)


if __name__ == "__main__":
    main()
