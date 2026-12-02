"""Collect the public StockTwits stream for $IGC, paginating backwards with `max`.

Respects rate limits with a pause between calls and stops on any non-200 response
(no attempt to circumvent blocks). Output: data/raw/stocktwits_igc.csv
"""
from __future__ import annotations

import csv
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

URL = "https://api.stocktwits.com/api/2/streams/symbol/IGC.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (sentiment-research script)"}
PAUSE_SECONDS = 3.0
MAX_PAGES = 80
STOP_BEFORE = datetime(2026, 8, 1, tzinfo=timezone.utc)
OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "stocktwits_igc.csv"
FIELDS = ["id", "created_at", "username", "sentiment", "body", "likes", "symbols"]


def parse(msg: dict) -> dict:
    sentiment = ((msg.get("entities") or {}).get("sentiment") or {}).get("basic") or ""
    return {
        "id": msg["id"],
        "created_at": msg["created_at"],
        "username": msg["user"]["username"],
        "sentiment": sentiment,
        "body": msg.get("body", ""),
        "likes": (msg.get("likes") or {}).get("total", 0),
        "symbols": " ".join(s.get("symbol", "") for s in msg.get("symbols", [])),
    }


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows: dict[int, dict] = {}
    max_id = None
    for page in range(MAX_PAGES):
        params = {"max": max_id} if max_id else {}
        resp = requests.get(URL, params=params, headers=HEADERS, timeout=30)
        if resp.status_code != 200:
            print(f"page {page}: HTTP {resp.status_code}; stopping (not circumventing).")
            break
        data = resp.json()
        msgs = data.get("messages", [])
        if not msgs:
            break
        for m in msgs:
            rows[m["id"]] = parse(m)
        oldest = msgs[-1]
        oldest_dt = datetime.fromisoformat(oldest["created_at"].replace("Z", "+00:00"))
        print(f"page {page}: {len(msgs)} msgs, oldest {oldest_dt:%Y-%m-%d}, total {len(rows)}")
        if oldest_dt < STOP_BEFORE or not (data.get("cursor") or {}).get("more"):
            break
        max_id = oldest["id"] - 1
        time.sleep(PAUSE_SECONDS)

    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(sorted(rows.values(), key=lambda r: r["id"]))
    print(f"saved {len(rows)} messages -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
