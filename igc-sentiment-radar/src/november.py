"""Nov 6 - Dec 1 compared with Sep 28 - Nov 5, using the same teacher labels for both periods.
Press-release reposts, company posts and posts without text are excluded from the scores.
Output: outputs/november.json
"""
from __future__ import annotations

import json

import pandas as pd
from sklearn.metrics import accuracy_score, f1_score

from analysis import author_vote
from common import DATA, INTERIM, LABELS3, OUTPUTS, net_score
from early_warning import daily_signals
from release_impact import WINDOW_DAYS, price_move, window

MASTER_END = "2026-11-05"
NEW_ORIGINS = ["stocktwits_browser", "yahoo_browser", "x_browser"]
RELEASES = [("2026-11-09", "Q3 2026 results"), ("2026-11-18", "CALMA dosing complete"),
            ("2026-11-23", "Analyst target raised to $6.25")]


def opinions(df: pd.DataFrame) -> pd.DataFrame:
    return df[~df.release_repost & ~df.no_text & ~df.quien_habla.isin(["company", "media"])]


def score(labels: pd.Series) -> dict:
    s, b, r = net_score(labels)
    return {"score": None if pd.isna(s) else round(s, 1), "bull": b, "bear": r, "n": int(len(labels))}


def period(df: pd.DataFrame, top2: list[str]) -> dict:
    op = opinions(df)
    counts = op.author_anon.value_counts()
    votes = op.groupby("author_anon").teacher_label.apply(author_vote)
    w = 1 / op.groupby("author_anon").ID.transform("count")
    wb, wr = float(w[op.teacher_label == "Bullish"].sum()), float(w[op.teacher_label == "Bearish"].sum())
    top = [{"author": a, "n": int(n), "share": round(100 * n / len(op), 1), **score(op[op.author_anon == a].teacher_label)}
           for a, n in counts.head(6).items()]
    return {"from": df.Date.min()[:10], "to": df.Date.max()[:10], "posts": len(df), "opinions": len(op),
            "authors": int(op.author_anon.nunique()),
            "per_comment": score(op.teacher_label),
            "one_vote_per_author": score(votes),
            "weighted": round(100 * (wb - wr) / (wb + wr), 1),
            "without_top2_bears": score(op[~op.author_anon.isin(top2)].teacher_label),
            "without_top_author": {"author": counts.index[0], **score(op[op.author_anon != counts.index[0]].teacher_label)},
            "by_medium": {m: score(g.teacher_label) for m, g in op.groupby("Medium")},
            "top_authors": top, "doubt": int((op.duda != "none").sum()),
            "asks": int(op.accion_sugerida.isin(["clarify", "escalate", "correct"]).sum()),
            "themes": {t: {**score(g.teacher_label), "doubt": int((g.duda != "none").sum())}
                       for t, g in op.groupby("tema_name")}}


def release_window(df: pd.DataFrame, prices: pd.DataFrame, date: str, title: str) -> dict:
    d = df.assign(Date=pd.to_datetime(df.Date))
    w = window(d, pd.Timestamp(date), WINDOW_DAYS)
    op = opinions(w)
    top = op.author_anon.value_counts()
    return {"date": date, "title": title, "posts": len(w), "reposts": int(w.release_repost.sum()), **score(op.teacher_label),
            "top_author": top.index[0] if len(top) else None, "top_author_n": int(top.iat[0]) if len(top) else 0,
            "asks": int(op.accion_sugerida.isin(["clarify", "escalate", "correct"]).sum()),
            "price": price_move(prices, pd.Timestamp(date))}


def main() -> None:
    old = pd.read_csv(INTERIM / "analysis_full.csv")
    extra = pd.read_csv(INTERIM / "analysis_new.csv")
    new = extra[extra.origin.isin(NEW_ORIGINS) & (extra.Date > MASTER_END)]
    top2 = json.loads((OUTPUTS / "metrics.json").read_text(encoding="utf-8"))["top2_bearish_authors_anon"]
    prices = pd.read_csv(DATA / "igc_prices.csv")
    st_bull = new[(new.Medium == "StockTwits") & (new["Platform Tag"] == "Bullish")]
    # The alert thresholds were fixed on the master, so these days are out of sample. Collection differs
    # (hand sample before, full StockTwits stream after), so volume multiples are not comparable.
    days = daily_signals(pd.concat([old, new], ignore_index=True))
    fresh = days[days.Date > MASTER_END]
    asks = opinions(new)
    asks = asks[asks.accion_sugerida.isin(["clarify", "escalate"])]
    out = {
        "before": period(old, top2), "after": period(new, top2), "top2_bears": top2,
        "authors_in_both": len(set(opinions(old).author_anon) & set(opinions(new).author_anon)),
        "loudest_before_now": score(opinions(new[new.author_anon == period(old, top2)["top_authors"][0]["author"]]).teacher_label),
        "tag_check": {"bullish_tag": len(st_bull), "neutral_text": int((st_bull.teacher_label == "Neutral").sum())},
        "finbert_vs_teacher": {"n": len(new), "accuracy": round(float(accuracy_score(new.teacher_label, new.finbert_label)), 3),
                               "f1_macro": round(float(f1_score(new.teacher_label, new.finbert_label, labels=LABELS3,
                                                                average="macro", zero_division=0)), 3)},
        "alerts": {"days": len(fresh), "ALERT": fresh.loc[fresh.level == "ALERT", "Date"].tolist(),
                   "watch": fresh.loc[fresh.level == "watch", "Date"].tolist()},
        "releases": [release_window(new, prices, d, t) for d, t in RELEASES],
        "weekly": [{"week": wk[:10], **score(opinions(g).teacher_label)}
                   for wk, g in new.groupby("Week Start (Mon)")],
        "asks": asks[["ID", "Date", "Medium", "author_anon", "tema_name", "evidencia"]].to_dict("records"),
    }
    (OUTPUTS / "november.json").write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
