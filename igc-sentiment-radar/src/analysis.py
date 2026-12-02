"""Steps 3-4 — model comparison and author aggregation. Writes outputs/metrics.json and
outputs/labeled_comments.csv. Every number in the report comes from here or narratives.py.
"""
from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, precision_recall_fscore_support

from common import COMPANY_OR_MEDIA, INTERIM, LABELS3, OUTPUTS, net_score

# Hashtag-only mentions (#AI in a watchlist, ID 99) are not counted as talking about AI.
AI_PATTERN = re.compile(r"(?<![#\w])AI\b|artificial intelligence", re.I)


def load() -> pd.DataFrame:
    t = pd.read_csv(INTERIM / "teacher.csv")
    h = pd.read_csv(INTERIM / "hf_preds.csv")
    df = t.merge(h, on="ID", validate="one_to_one")
    df["user_key"] = df["User"].str.lstrip("@").str.lower()
    return df


def agreement(y_true: pd.Series, y_pred: pd.Series) -> dict:
    return {"n": int(len(y_true)),
            "accuracy": round(float(accuracy_score(y_true, y_pred)), 3),
            "f1_macro": round(float(f1_score(y_true, y_pred, labels=LABELS3, average="macro", zero_division=0)), 3)}


def compare_models(df: pd.DataFrame) -> dict:
    out = {}
    refs = {"claude_sentiment": df["Claude Sentiment"], "teacher": df["teacher_label"]}
    preds = {"finbert_tone": df["finbert_label"], "roberta_stocktwits": df["stocktwits_label"],
             "teacher_llm": df["teacher_label"], "claude_sentiment": df["Claude Sentiment"]}
    for rname, ref in refs.items():
        for pname, pred in preds.items():
            if (rname == "teacher" and pname == "teacher_llm") or (rname == pname):
                continue
            out[f"{pname}_vs_{rname}"] = agreement(ref, pred)
        polar = ref != "Neutral"
        out[f"roberta_stocktwits_vs_{rname}_polar_only"] = {
            "n": int(polar.sum()),
            "accuracy": round(float(accuracy_score(ref[polar], df.loc[polar, "stocktwits_label"])), 3)}
    for name, model_col, teacher_flag in [("hedge", "hedge", df["duda"] != "none"),
                                          ("irony", "irony", df["ironia"] == "y")]:
        p, r, f, _ = precision_recall_fscore_support(teacher_flag, df[model_col], average="binary", zero_division=0)
        out[f"{name}_vs_teacher"] = {"n": int(len(df)), "teacher_positive": int(teacher_flag.sum()),
                                     "model_positive": int(df[model_col].sum()),
                                     "precision": round(float(p), 3), "recall": round(float(r), 3),
                                     "f1": round(float(f), 3)}
    out["teacher_label_distribution"] = df["teacher_label"].value_counts().to_dict()
    out["claude_label_distribution"] = df["Claude Sentiment"].value_counts().to_dict()
    out["finbert_distribution"] = df["finbert_label"].value_counts().to_dict()
    out["stocktwits_distribution"] = df["stocktwits_label"].value_counts().to_dict()
    # Doubt the 3-class models cannot see: implicit-doubt comments by predicted class
    doubt = df["duda"] != "none"
    out["doubt_comments"] = {"n": int(doubt.sum()),
                             "finbert_on_doubt": df.loc[doubt, "finbert_label"].value_counts().to_dict(),
                             "stocktwits_on_doubt": df.loc[doubt, "stocktwits_label"].value_counts().to_dict(),
                             "hedge_model_flags": int(df.loc[doubt, "hedge"].sum())}
    return out


def author_vote(labels: pd.Series) -> str:
    bull, bear = (labels == "Bullish").sum(), (labels == "Bearish").sum()
    return "Bullish" if bull > bear else "Bearish" if bear > bull else "Neutral"


def aggregate(df: pd.DataFrame, col: str, top2: list[str]) -> dict:
    s_all, b_all, r_all = net_score(df[col])
    rest = df[~df["user_key"].isin(top2)]
    s_wo, b_wo, r_wo = net_score(rest[col])
    votes = df.groupby("user_key")[col].apply(author_vote)
    s_v, b_v, r_v = net_score(votes)
    n_auth = df.groupby("user_key")["ID"].transform("count")
    w = 1.0 / n_auth
    wb = float((w * (df[col] == "Bullish")).sum())
    wr = float((w * (df[col] == "Bearish")).sum())
    return {
        "per_comment": {"score": round(s_all, 1), "bull": b_all, "bear": r_all, "n": len(df)},
        "without_top2": {"score": round(s_wo, 1), "bull": b_wo, "bear": r_wo, "n": len(rest)},
        "one_vote_per_author": {"score": round(s_v, 1), "bull": b_v, "bear": r_v, "n_authors": int(len(votes))},
        "weighted_1_over_n": {"score": round(100 * (wb - wr) / (wb + wr), 1), "w_bull": round(wb, 2),
                              "w_bear": round(wr, 2), "n_authors": int(len(votes))},
    }


def anonymize(df: pd.DataFrame) -> dict[str, str]:
    """Author A, B, ... by activity; company/media accounts keep their handle."""
    counts = df.groupby("user_key").agg(n=("ID", "count"), first=("ID", "min"),
                                        who=("quien_habla", lambda s: s.mode().iat[0]))
    counts = counts.sort_values(["n", "first"], ascending=[False, True])
    names, k = {}, 0
    for key, row in counts.iterrows():
        if row["who"] in COMPANY_OR_MEDIA:
            names[key] = df.loc[df.user_key == key, "User"].iat[0]
        else:
            names[key] = "Author " + (chr(65 + k) if k < 26 else "A" + chr(65 + k - 26))
            k += 1
    return names


def top_authors(df: pd.DataFrame, names: dict[str, str], n: int = 10) -> list[dict]:
    g = df.groupby("user_key")
    rows = []
    for key, sub in g:
        s, b, r = net_score(sub["Claude Sentiment"])
        st, bt, rt = net_score(sub["teacher_label"])
        rows.append({"author": names[key], "n": len(sub), "mediums": ", ".join(sorted(sub.Medium.unique())),
                     "bull": b, "bear": r, "neutral": len(sub) - b - r,
                     "score_claude": None if np.isnan(s) else round(s, 1),
                     "score_teacher": None if np.isnan(st) else round(st, 1),
                     "mean_polarity": round(float(sub["polaridad"].mean()), 2),
                     "share_of_all": round(100 * len(sub) / len(df), 1)})
    return sorted(rows, key=lambda x: -x["n"])[:n]


def weekly(df: pd.DataFrame, col: str) -> list[dict]:
    rows = []
    for (wk, med), sub in df.groupby(["Week Start (Mon)", "Medium"]):
        s, b, r = net_score(sub[col])
        rows.append({"week": wk, "medium": med, "n": len(sub), "bull": b, "bear": r,
                     "score": None if np.isnan(s) else round(s, 1)})
    for wk, sub in df.groupby("Week Start (Mon)"):
        s, b, r = net_score(sub[col])
        rows.append({"week": wk, "medium": "All", "n": len(sub), "bull": b, "bear": r,
                     "score": None if np.isnan(s) else round(s, 1)})
    return rows


def verified_findings(df: pd.DataFrame, top2: list[str]) -> dict:
    bear = df["Claude Sentiment"] == "Bearish"
    st_bull = (df.Medium == "StockTwits") & (df["Platform Tag"] == "Bullish")
    ai = df["Comment"].str.contains(AI_PATTERN)
    return {
        "bearish_total": int(bear.sum()),
        "bearish_from_top2": int((bear & df.user_key.isin(top2)).sum()),
        "stocktwits_bullish_tag": int(st_bull.sum()),
        "stocktwits_bullish_tag_neutral_text": int((st_bull & (df["Claude Sentiment"] == "Neutral")).sum()),
        "ai_mentions": int(ai.sum()),
        "ai_mentions_neutral": int((ai & (df["Claude Sentiment"] == "Neutral")).sum()),
        "teacher_vs_claude_label_agreement": round(float((df["teacher_label"] == df["Claude Sentiment"]).mean()), 3),
    }


def main() -> None:
    df = load()
    bear_by_author = df[df["Claude Sentiment"] == "Bearish"].groupby("user_key").size().sort_values(ascending=False)
    top2 = bear_by_author.index[:2].tolist()
    master = df[df["origin"] == "luis_master"]
    names = anonymize(master)  # letters are fixed by the master; authors seen later get their own labels
    later = df[~df["user_key"].isin(names)].drop_duplicates("user_key")
    for i, r in enumerate(later.itertuples(), 1):
        names[r.user_key] = r.User if r.quien_habla in COMPANY_OR_MEDIA else f"New author {i}"
    df["author_anon"] = df["user_key"].map(names)
    # Personal Bluesky accounts get their own labels, so the master's Author A, B, ... never shift.
    personal = df.loc[df["User"].str.endswith(".bsky.social"), "user_key"].unique()
    bsky_names = {k: f"Bluesky account {i}" for i, k in enumerate(personal, 1)}
    df["author_anon"] = df["user_key"].map(bsky_names).fillna(df["author_anon"])
    everything, df = df, df[df["origin"] == "luis_master"].copy()  # only the master has Claude Sentiment
    metrics = {
        "n_comments": len(df), "n_authors": int(df.user_key.nunique()),
        "date_min": str(df.Date.min())[:10], "date_max": str(df.Date.max())[:10],
        "by_medium": df.Medium.value_counts().to_dict(),
        "top2_bearish_authors_anon": [names[k] for k in top2],
        "verified": verified_findings(df, top2),
        "aggregation_claude": aggregate(df, "Claude Sentiment", top2),
        "aggregation_teacher": aggregate(df, "teacher_label", top2),
        "top_authors": top_authors(df, names),
        "weekly_claude": weekly(df, "Claude Sentiment"),
        "weekly_teacher": weekly(df, "teacher_label"),
        "models": compare_models(df),
        "topics_teacher": df.groupby("tema_name").agg(n=("ID", "count"), mean_pol=("polaridad", "mean"),
                                                     doubt=("duda", lambda s: int((s != "none").sum())))
                            .round(2).reset_index().to_dict("records"),
        "doubt_counts": df["duda"].value_counts().to_dict(),
        "irony_count_teacher": int((df.ironia == "y").sum()),
        "actions": df["accion_sugerida"].value_counts().to_dict(),
        "quien": df["quien_habla"].value_counts().to_dict(),
        "flags": {"no_text": int(df.no_text.sum()), "release_repost": int(df.release_repost.sum()),
                  "near_dup": int(df.near_dup.sum())},
    }
    (OUTPUTS / "metrics.json").write_text(json.dumps(metrics, indent=2, default=str), encoding="utf-8")
    cols = ["ID", "Date", "Week Start (Mon)", "Medium", "author_anon", "Type", "Platform Tag", "Comment",
            "origin", "no_text", "release_repost", "near_dup", "near_dup_of",
            "Claude Sentiment", "tema", "tema_name", "quien_habla", "polaridad", "teacher_label", "duda",
            "ironia", "evidencia", "evidencia_start", "accion_sugerida", "teacher_source", "teacher_valid",
            "finbert_label", "stocktwits_label", "stocktwits_p_bull", "hedge", "hedge_p", "irony", "irony_p"]
    everything[cols].to_csv(OUTPUTS / "labeled_comments.csv", index=False)
    everything[everything["origin"] != "luis_master"].to_csv(INTERIM / "analysis_new.csv", index=False)
    df.to_csv(INTERIM / "analysis_full.csv", index=False)  # includes real handles; not for distribution
    print(json.dumps({k: metrics[k] for k in ["verified", "aggregation_claude", "aggregation_teacher",
                                              "top2_bearish_authors_anon"]}, indent=1))
    print(json.dumps(metrics["models"], indent=1))
    print(json.dumps(metrics["top_authors"][:6], indent=1))
    print(metrics["topics_teacher"], metrics["doubt_counts"], metrics["actions"])


if __name__ == "__main__":
    main()
