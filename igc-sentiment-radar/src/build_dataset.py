"""Merge all sources into data/social_all.csv with the master schema + `origin`.

Sources: the hand-collected master CSV (master), the StockTwits public stream
(stocktwits_api, if collected) and Reddit (reddit_api, if collected).
Dedup key: normalized text + user + date.
"""
from __future__ import annotations

import pandas as pd

from common import DATA, MASTER, SOCIAL_ALL

COLUMNS = ["ID", "Date", "Week Start (Mon)", "Medium", "User", "Type", "Platform Tag",
           "Comment", "Claude Sentiment", "Confidence", "Rationale", "Link", "origin"]


def week_start(d: pd.Series) -> pd.Series:
    d = pd.to_datetime(d)
    return (d - pd.to_timedelta(d.dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")


def load_stocktwits(next_id: int) -> pd.DataFrame:
    path = DATA / "raw" / "stocktwits_igc.csv"
    if not path.exists():
        return pd.DataFrame(columns=COLUMNS)
    st = pd.read_csv(path)
    if st.empty:
        return pd.DataFrame(columns=COLUMNS)
    date = pd.to_datetime(st["created_at"]).dt.strftime("%Y-%m-%d")
    out = pd.DataFrame({
        "ID": range(next_id, next_id + len(st)),
        "Date": date,
        "Week Start (Mon)": week_start(date),
        "Medium": "StockTwits",
        "User": st["username"],
        "Type": "",
        "Platform Tag": st["sentiment"].fillna("").replace("", "Unlabeled"),
        "Comment": st["body"],
        "Claude Sentiment": "",
        "Confidence": "",
        "Rationale": "",
        "Link": "https://stocktwits.com/" + st["username"] + "/message/" + st["id"].astype(str),
        "origin": "stocktwits_api",
    })
    return out


def norm(text: str) -> str:
    return " ".join(str(text).lower().split())


def main() -> None:
    master = pd.read_csv(MASTER)
    master["origin"] = "master"
    st = load_stocktwits(int(master["ID"].max()) + 1)
    frames = [master[COLUMNS]] + ([st[COLUMNS]] if len(st) else [])
    allrows = pd.concat(frames, ignore_index=True)
    key = allrows["Comment"].map(norm) + "|" + allrows["User"].str.lower().str.lstrip("@") + "|" + allrows["Date"].astype(str)
    before = len(allrows)
    allrows = allrows.loc[~key.duplicated()].reset_index(drop=True)
    allrows.to_csv(SOCIAL_ALL, index=False)
    print(f"social_all: {len(allrows)} rows (dropped {before - len(allrows)} exact dups)")
    print(allrows["origin"].value_counts().to_string())


if __name__ == "__main__":
    main()
