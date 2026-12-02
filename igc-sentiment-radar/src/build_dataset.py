"""Merge all sources into data/social_all.csv with the master schema + `origin`.

Sources: Luis's master CSV (luis_master), the StockTwits public stream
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


BSKY_FIRST_ID = 1001  # own ID range, so teacher labels stay attached if StockTwits rows arrive later
NEWS_LINK = r"accessnewswire|stocktitan|openpr|wsnext|thestreetreports|youtube|financial results"


def load_bluesky() -> pd.DataFrame:
    path = DATA / "raw" / "open_bluesky.csv"
    if not path.exists():
        return pd.DataFrame(columns=COLUMNS)
    b = pd.read_csv(path).sort_values("created_at").reset_index(drop=True)
    is_news = b["text"].str.contains(NEWS_LINK, case=False)
    return pd.DataFrame({
        "ID": range(BSKY_FIRST_ID, BSKY_FIRST_ID + len(b)), "Date": b["date"],
        "Week Start (Mon)": week_start(b["date"]), "Medium": "Bluesky", "User": b["user"],
        "Type": is_news.map({True: "News repost", False: "Opinion"}), "Platform Tag": "Unlabeled",
        "Comment": b["text"], "Claude Sentiment": "", "Confidence": "", "Rationale": "",
        "Link": b["link"], "origin": "bluesky_api"})


def load_browser() -> pd.DataFrame:
    """Posts after Nov 5 read on screen in the user's signed-in browser (StockTwits, Yahoo, X)."""
    path = DATA / "raw" / "browser_nov.csv"
    if not path.exists():
        return pd.DataFrame(columns=COLUMNS)
    b = pd.read_csv(path)
    return pd.DataFrame({
        "ID": b["ID"], "Date": b["date"], "Week Start (Mon)": week_start(b["date"]), "Medium": b["medium"],
        "User": b["user"], "Type": b["type"], "Platform Tag": b["tag"], "Comment": b["text"],
        "Claude Sentiment": "", "Confidence": "", "Rationale": "", "Link": b["link"], "origin": b["origin"]})


def norm(text: str) -> str:
    return " ".join(str(text).lower().split())


def main() -> None:
    master = pd.read_csv(MASTER)
    master["origin"] = "luis_master"
    st = load_stocktwits(int(master["ID"].max()) + 1)
    bsky = load_bluesky()
    frames = [master[COLUMNS]] + [f[COLUMNS] for f in (st, bsky, load_browser()) if len(f)]
    allrows = pd.concat(frames, ignore_index=True)
    key = allrows["Comment"].map(norm) + "|" + allrows["User"].str.lower().str.lstrip("@") + "|" + allrows["Date"].astype(str)
    before = len(allrows)
    allrows = allrows.loc[~key.duplicated()].reset_index(drop=True)
    allrows.to_csv(SOCIAL_ALL, index=False)
    print(f"social_all: {len(allrows)} rows (dropped {before - len(allrows)} exact dups)")
    print(allrows["origin"].value_counts().to_string())


if __name__ == "__main__":
    main()
