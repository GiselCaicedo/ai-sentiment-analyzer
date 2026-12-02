"""Early-warning backtest at DAY level (the source data has dates, not times).

For each day with comments, compare *organic* volume (excluding press-release reposts and
posts without text) with the median of the previous active days, and look at what people ask
for (teacher `accion_sugerida`, `duda`). A fixed rule, written before looking at Oct 29 alone,
is replayed over every day so the report can show where it fires and where it stays quiet.

Also finds the same opinion text posted by different accounts (digits ignored, word-shingle
Jaccard >= 0.8), which embedding near-duplicates miss when numbers differ (IDs 129 / 148).
Output: outputs/early_warning.json
"""
from __future__ import annotations

import json
import re

import pandas as pd

from common import DATA, INTERIM, OUTPUTS

BASELINE_DAYS = 10
ALERT_VOLUME_X = 3.0
WATCH_VOLUME_X = 2.0
ALERT_MIN_ESCALATE = 2
ALERT_MIN_DOUBT_SHARE = 0.25
# Set on 2026-12-01 after seeing this data (3 comments vs a baseline of 1 fired on Oct 1):
# thresholds are illustrative, not validated on held-out days.
ALERT_MIN_ORGANIC = 8
SHINGLE = 3
SAME_TEXT_JACCARD = 0.8


def daily_signals(df: pd.DataFrame) -> pd.DataFrame:
    df = df.assign(organic=~df.release_repost & ~df.no_text,
                   doubt=df.duda != "none", esc=df.accion_sugerida == "escalate",
                   ask=df.accion_sugerida.isin(["escalate", "clarify", "correct"]),
                   bear=df.teacher_label == "Bearish", bull=df.teacher_label == "Bullish")
    g = df.groupby("Date").agg(n=("ID", "count"), organic=("organic", "sum"), releases=("release_repost", "sum"),
                               escalate=("esc", "sum"), asks=("ask", "sum"), doubt=("doubt", "sum"),
                               bear=("bear", "sum"), bull=("bull", "sum"),
                               authors=("author_anon", "nunique")).reset_index()
    base = g["organic"].shift(1).rolling(BASELINE_DAYS, min_periods=3).median()
    g["baseline"] = base
    g["volume_x"] = (g["organic"] / base).round(1)
    g["doubt_share"] = (g["doubt"] / g["organic"].clip(lower=1)).round(2)

    def level(r: pd.Series) -> str:
        if pd.isna(r.volume_x):
            return "no baseline"
        hot = r.escalate >= ALERT_MIN_ESCALATE or r.doubt_share >= ALERT_MIN_DOUBT_SHARE
        if r.volume_x >= ALERT_VOLUME_X and r.organic >= ALERT_MIN_ORGANIC and hot:
            return "ALERT"
        if r.volume_x >= WATCH_VOLUME_X or r.escalate >= 1:
            return "watch"
        return "quiet"
    g["level"] = g.apply(level, axis=1)
    return g


def shingles(text: str) -> set[str]:
    t = re.sub(r"\$[A-Za-z]+|\d+([.,]\d+)?", " ", str(text).lower())
    w = re.findall(r"[a-z']+", t)
    return {" ".join(w[i:i + SHINGLE]) for i in range(max(0, len(w) - SHINGLE + 1))}


def same_text_pairs(df: pd.DataFrame) -> list[dict]:
    cand = df[~df.release_repost & ~df.no_text].reset_index(drop=True)
    sh = [shingles(t) for t in cand.Comment]
    pairs = []
    for i in range(len(cand)):
        for j in range(i):
            if cand.author_anon[i] == cand.author_anon[j] or len(sh[i]) < 3 or len(sh[j]) < 3:
                continue
            jac = len(sh[i] & sh[j]) / len(sh[i] | sh[j])
            if jac >= SAME_TEXT_JACCARD:
                pairs.append({"ids": [int(cand.ID[j]), int(cand.ID[i])],
                              "authors": [cand.author_anon[j], cand.author_anon[i]],
                              "mediums": [cand.Medium[j], cand.Medium[i]],
                              "dates": [cand.Date[j], cand.Date[i]], "jaccard": round(jac, 2),
                              "label": cand.teacher_label[i], "text": cand.Comment[i][:140]})
    return pairs


def main() -> None:
    df = pd.read_csv(INTERIM / "analysis_full.csv")
    g = daily_signals(df)
    prices = pd.read_csv(DATA / "igc_prices.csv").set_index("date")
    vol_base = prices["volume"].shift(1).rolling(20, min_periods=5).median()
    g["close"] = g["Date"].map(prices["close"]).round(3)
    g["low"] = g["Date"].map(prices["low"]).round(3)
    g["share_volume_x"] = g["Date"].map((prices["volume"] / vol_base).round(1))
    oct29 = df[df.Date == "2026-10-29"]
    flagged = oct29[oct29.accion_sugerida.isin(["escalate", "clarify"]) | (oct29.duda != "none")]
    out = {
        "rule": {"baseline_days": BASELINE_DAYS, "alert_volume_x": ALERT_VOLUME_X,
                 "watch_volume_x": WATCH_VOLUME_X, "alert_min_escalate": ALERT_MIN_ESCALATE,
                 "alert_min_doubt_share": ALERT_MIN_DOUBT_SHARE,
                 "alert_min_organic": ALERT_MIN_ORGANIC, "thresholds_set_after_seeing_data": True},
        "days": g.where(pd.notna(g), None).to_dict("records"),
        "alerts": g.loc[g.level == "ALERT", "Date"].tolist(),
        "watch": g.loc[g.level == "watch", "Date"].tolist(),
        "oct29_flagged": flagged[["ID", "author_anon", "Medium", "tema_name", "duda", "accion_sugerida",
                                  "teacher_label", "evidencia"]].to_dict("records"),
        "oct29_theme_counts": oct29.tema_name.value_counts().to_dict(),
        "same_text_pairs": same_text_pairs(df),
    }
    (OUTPUTS / "early_warning.json").write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    cols = ["Date", "n", "organic", "releases", "baseline", "volume_x", "escalate", "asks", "doubt_share",
            "level", "close", "low", "share_volume_x"]
    print(g[cols].to_string())
    print("alerts:", out["alerts"], "watch:", out["watch"])
    print(json.dumps(out["same_text_pairs"], indent=1))


if __name__ == "__main__":
    main()
