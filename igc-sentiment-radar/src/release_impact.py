"""Press-release impact: for each IGC release in the window, what happened in the next days
across the channels IGC uses (email by audience, social reposts, investor opinion, price/volume).

Window: release day + WINDOW_DAYS calendar days. Baseline: the same number of days before.
Output: outputs/release_impact.json
"""
from __future__ import annotations

import json

import pandas as pd

from common import DATA, INTERIM, OUTPUTS, net_score

WINDOW_DAYS = 3
KEYWORDS = {"2026-09-28": r"enroll|phase ?(?:2|ii|two)|calma|trial|readout",
            "2026-10-13": r"prism|ai|platform", "2026-11-05": r"patent"}
DATA_END = "2026-11-05"
RELEASES = [  # dated from newswire reposts in the data (IDs 1, 30/47, 181/182)
    {"date": "2026-09-28", "title": "CALMA Phase 2 enrollment complete", "email_week": "2026-09-28"},
    {"date": "2026-10-13", "title": "PRISM AI platform unveiled", "email_week": "2026-10-12"},
    {"date": "2026-11-05", "title": "Canadian patent for IGC-AD1", "email_week": None},
]


def window(df: pd.DataFrame, start: pd.Timestamp, days: int) -> pd.DataFrame:
    return df[(df.Date >= start) & (df.Date <= start + pd.Timedelta(days=days))]


def price_move(prices: pd.DataFrame, day: pd.Timestamp) -> dict:
    p = prices.set_index(pd.to_datetime(prices.date))
    before = p[p.index < day].iloc[-1]
    after = p[p.index <= day + pd.Timedelta(days=WINDOW_DAYS)].iloc[-1]
    on = p[p.index >= day].iloc[0]
    med = p[p.index < day].volume.tail(20).median()
    return {"close_before": round(float(before.close), 3), "close_after": round(float(after.close), 3),
            "change_pct": round(100 * (after.close / before.close - 1), 1),
            "volume_x_day0": round(float(on.volume / med), 1)}


def email(week: str | None) -> list[dict]:
    if not week:
        return []
    e = pd.read_csv(DATA / "email_metrics.csv", thousands=",")
    e = e[(e["Week Start (Mon)"] == week) & ~e.Audience.str.contains("Internal|Segment|Not spec")]
    return [{"audience": r.Audience, "recipients": int(r.Recipients),
             "open_pct": float(r["Open rate"].rstrip("%")), "click_pct": float(r["Click rate"].rstrip("%"))}
            for _, r in e.iterrows()]


def main() -> None:
    df = pd.read_csv(INTERIM / "analysis_full.csv")
    df["Date"] = pd.to_datetime(df["Date"])
    prices = pd.read_csv(DATA / "igc_prices.csv")
    out = []
    for rel in RELEASES:
        d0 = pd.Timestamp(rel["date"])
        w = window(df, d0, WINDOW_DAYS)
        pre = window(df, d0 - pd.Timedelta(days=WINDOW_DAYS + 1), WINDOW_DAYS)
        org = w[~w.release_repost & ~w.no_text]
        s, b, r = net_score(org["Claude Sentiment"])
        top = org.author_anon.value_counts()
        asks = org[org.accion_sugerida.isin(["escalate", "clarify", "correct"])]
        mentions_release = org[org.Comment.str.contains(
            KEYWORDS[rel["date"]], case=False, regex=True)]
        days_covered = min(WINDOW_DAYS, (pd.Timestamp(DATA_END) - d0).days) + 1
        out.append({
            **rel,
            "days_covered": int(days_covered), "comments": int(len(w)), "comments_before": int(len(pre)),
            "reposts": int(w.release_repost.sum()),
            "repost_accounts": int(w[w.release_repost].author_anon.nunique()),
            "repost_mediums": w[w.release_repost].Medium.value_counts().to_dict(),
            "organic": int(len(org)), "organic_on_release": int(len(mentions_release)),
            "net_score": None if pd.isna(s) else round(s, 1), "bull": b, "bear": r,
            "top_author": top.index[0] if len(top) else None, "top_author_n": int(top.iat[0]) if len(top) else 0,
            "doubt": int((org.duda != "none").sum()),
            "themes": org.tema_name.value_counts().head(3).to_dict(),
            "asks": int(len(asks)),
            "example_ids": org.sort_values("polaridad").ID.head(2).tolist() + org.sort_values("polaridad").ID.tail(1).tolist(),
            "price": price_move(prices, d0),
            "email": email(rel["email_week"]),
        })
    (OUTPUTS / "release_impact.json").write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    for o in out:
        print(json.dumps({k: v for k, v in o.items() if k != "email"}, default=str))
        for e in o["email"]:
            print("   ", e)


if __name__ == "__main__":
    main()
