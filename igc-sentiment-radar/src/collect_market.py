"""Daily IGC close/volume from yfinance and the event timeline.

Events: company press releases. The IR site and ACCESS Newswire were not reachable
(404/403), so press-release dates come from reposts inside the collected social data
(each one cites a newswire timestamp) plus yfinance headlines when available.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

# Every entry cites the comment ID that documents it (see social_master).
EVENTS = [
    ("2026-09-28", "PR: CALMA Phase 2 enrollment complete (168 pts)", "press_release", "ID 1"),
    ("2026-10-13", "PR: PRISM AI platform unveiled", "press_release", "IDs 30, 47"),
    ("2026-10-26", "Proxy: item 4, 5M-share grant", "corporate", "ID 108"),
    ("2026-10-29", "Intraday flash crash to ~$0.08", "market", "IDs 129-152"),
    ("2026-11-05", "PR: Canadian patent for IGC-AD1", "press_release", "IDs 181-182"),
    ("2026-11-09", "PR: Q3 2026 results", "press_release", "Yahoo Finance RSS"),
    ("2026-11-18", "PR: CALMA dosing complete", "press_release", "Yahoo Finance RSS"),
    ("2026-11-23", "PR: Ascendiant target raised", "press_release", "Yahoo Finance RSS"),
]


def fetch_prices(start: str = "2026-08-01", end: str | None = None) -> pd.DataFrame:
    end = end or str(pd.Timestamp.today().date())  # exclusive: today is still trading
    raw = yf.download("IGC", start=start, end=end, progress=False, auto_adjust=False)
    if raw.empty:
        raise RuntimeError("yfinance returned no rows for IGC")
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    out = raw[["Open", "High", "Low", "Close", "Volume"]].reset_index()
    out.columns = ["date", "open", "high", "low", "close", "volume"]
    out["date"] = pd.to_datetime(out["date"]).dt.date.astype(str)
    return out


def fetch_news() -> pd.DataFrame:
    try:
        items = yf.Ticker("IGC").get_news(count=50)
    except Exception as exc:  # network / schema changes
        print(f"yfinance news unavailable: {exc}")
        return pd.DataFrame(columns=["date", "title", "provider"])
    rows = []
    for it in items:
        c = it.get("content", it)
        rows.append({
            "date": str(c.get("pubDate", ""))[:10],
            "title": c.get("title", ""),
            "provider": (c.get("provider") or {}).get("displayName", ""),
        })
    return pd.DataFrame(rows)


def main() -> None:
    prices = fetch_prices()
    prices.to_csv(DATA / "igc_prices.csv", index=False)
    print(f"prices: {len(prices)} days {prices.date.min()} -> {prices.date.max()}")
    news = fetch_news()
    news.to_csv(DATA / "raw" / "yfinance_news.csv", index=False)
    print(f"yfinance news items: {len(news)}")
    print(news.head(30).to_string())
    ev = pd.DataFrame(EVENTS, columns=["date", "label", "kind", "source"])
    ev.to_csv(DATA / "events.csv", index=False)


if __name__ == "__main__":
    main()
