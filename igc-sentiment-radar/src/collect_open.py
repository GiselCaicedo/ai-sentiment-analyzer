"""Collect IGC data from open sources that answer without credentials.

Social:  Bluesky public search, Mastodon public tag timeline, Reddit search JSON (one try).
News:    Google News RSS, Yahoo Finance RSS.
Official: SEC EDGAR submissions, ClinicalTrials.gov, FINRA daily short volume, Europe PMC.
One request at a time with pauses; any non-200 answer ends that source (never circumvented).
Output: data/raw/open_*.csv and data/raw/collect_log.json (status and row count per source).
"""
from __future__ import annotations

import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape

import pandas as pd
import requests

from common import DATA

RAW = DATA / "raw"
HEADERS = {"User-Agent": "sentiment-research/1.0"}
PAUSE_SECONDS = 1.5
TIMEOUT = 40
START = "2026-09-01"
CIK = "0001326205"
NCT = "NCT05543681"
BSKY_PAGE = 100
BSKY_QUERIES = ['"IGC Pharma"', '"IGC-AD1"', '"$IGC"']
# $IGC alone is ambiguous: keep a post only if it is about the company.
RELEVANT = re.compile(r"IGC[ -]?Pharma|IGC-AD1|\$IGC\b|NYSE(?: American)?: ?[#$]?IGC\b", re.I)


class SourceError(RuntimeError):
    """A source answered with something other than 200."""


def get(url: str, params: dict | None = None) -> requests.Response:
    resp = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
    time.sleep(PAUSE_SECONDS)
    if resp.status_code != 200:
        raise SourceError(f"HTTP {resp.status_code}")
    return resp


def strip_html(text: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", text)).split())


def bluesky() -> pd.DataFrame:
    """First page of each search only: unauthenticated pagination is refused, so it is not attempted.
    If a query is refused, stop and keep the posts already served."""
    rows: dict[str, dict] = {}
    for query in BSKY_QUERIES:
        try:
            data = get("https://api.bsky.app/xrpc/app.bsky.feed.searchPosts",
                       {"q": query, "limit": BSKY_PAGE, "sort": "latest", "since": f"{START}T00:00:00Z"}).json()
        except SourceError as exc:
            print(f"bluesky {query}: {exc}; stopping", flush=True)
            break
        if data.get("cursor"):
            print(f"bluesky {query}: more results exist but were not paged", flush=True)
        for p in data.get("posts", []):
            text = p["record"].get("text", "")
            if RELEVANT.search(text):
                handle = p["author"]["handle"]
                rows[p["uri"]] = {"date": p["record"]["createdAt"][:10], "created_at": p["record"]["createdAt"],
                                  "user": handle, "text": text,
                                  "link": f"https://bsky.app/profile/{handle}/post/{p['uri'].rsplit('/', 1)[-1]}"}
    if not rows:
        raise SourceError("no posts served")
    return pd.DataFrame(rows.values())


def mastodon() -> pd.DataFrame:
    rows = []
    for tag in ("IGC", "IGCPharma"):
        for s in get(f"https://mastodon.social/api/v1/timelines/tag/{tag}", {"limit": 40}).json():
            text = strip_html(s.get("content", ""))
            if RELEVANT.search(text) and s["created_at"][:10] >= START:
                rows.append({"date": s["created_at"][:10], "created_at": s["created_at"],
                             "user": s["account"]["acct"], "text": text, "link": s["url"]})
    return pd.DataFrame(rows)


def reddit() -> pd.DataFrame:
    rows = []
    for q in ('"IGC Pharma"', '"$IGC"'):
        for c in get("https://www.reddit.com/search.json", {"q": q, "sort": "new", "limit": 100}).json()["data"]["children"]:
            d = c["data"]
            date = datetime.fromtimestamp(d["created_utc"], timezone.utc)
            text = f"{d.get('title', '')} {d.get('selftext', '')}".strip()
            if RELEVANT.search(text) and f"{date:%Y-%m-%d}" >= START:
                rows.append({"date": f"{date:%Y-%m-%d}", "created_at": date.isoformat(), "user": d["author"],
                             "text": text, "link": "https://www.reddit.com" + d["permalink"]})
    return pd.DataFrame(rows)


def rss(url: str, params: dict) -> pd.DataFrame:
    rows = []
    for it in ET.fromstring(get(url, params).content).iter("item"):
        rows.append({"date": f"{parsedate_to_datetime(it.findtext('pubDate')):%Y-%m-%d}",
                     "title": it.findtext("title"), "source": it.findtext("source") or "", "link": it.findtext("link")})
    df = pd.DataFrame(rows)
    return df if df.empty else df[df["date"] >= START].sort_values("date")


def google_news() -> pd.DataFrame:
    frames = [rss("https://news.google.com/rss/search", {"q": f"{q} after:{START}", "hl": "en-US", "gl": "US",
                                                        "ceid": "US:en"}) for q in ('"IGC Pharma"', '"IGC-AD1"')]
    return pd.concat(frames).drop_duplicates(["date", "title"]).sort_values("date")


def yahoo_news() -> pd.DataFrame:
    df = rss("https://feeds.finance.yahoo.com/rss/2.0/headline", {"s": "IGC", "region": "US", "lang": "en-US"})
    return df if df.empty else df[df["title"].str.contains(r"\bIGC\b", na=False)]


def sec_filings() -> pd.DataFrame:
    r = get(f"https://data.sec.gov/submissions/CIK{CIK}.json").json()["filings"]["recent"]
    df = pd.DataFrame({k: r[k] for k in ("filingDate", "reportDate", "form", "items", "accessionNumber")})
    return df[df["filingDate"] >= START].sort_values("filingDate")


FACTS = [("us-gaap", "CashAndCashEquivalentsAtCarryingValue", "USD"),
         ("us-gaap", "NetCashProvidedByUsedInOperatingActivities", "USD"),
         ("dei", "EntityCommonStockSharesOutstanding", "shares")]


def sec_facts() -> pd.DataFrame:
    facts = get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{CIK}.json").json()["facts"]
    rows = [{"tag": tag, "unit": unit, "start": x.get("start"), "end": x["end"], "value": x["val"],
             "form": x["form"], "filed": x["filed"]}
            for ns, tag, unit in FACTS for x in facts[ns][tag]["units"][unit] if x["end"] >= "2025-12-31"]
    return pd.DataFrame(rows).drop_duplicates(["tag", "start", "end"], keep="last").sort_values(["tag", "end"])


def trial() -> pd.DataFrame:
    s = get(f"https://clinicaltrials.gov/api/v2/studies/{NCT}").json()
    st = s["protocolSection"]["statusModule"]
    return pd.DataFrame([{"nct": NCT, "status": st["overallStatus"], "has_results": s["hasResults"],
                          "enrollment": s["protocolSection"]["designModule"]["enrollmentInfo"]["count"],
                          "primary_completion": st["primaryCompletionDateStruct"]["date"],
                          "last_update": st["lastUpdatePostDateStruct"]["date"]}])


def finra_short() -> pd.DataFrame:
    """Daily consolidated short-sale volume. FINRA's copy covers off-exchange trades only."""
    rows = []
    for day in pd.bdate_range(START, pd.Timestamp.today().normalize() - pd.Timedelta(days=1)):
        resp = requests.get(f"https://cdn.finra.org/equity/regsho/daily/CNMSshvol{day:%Y%m%d}.txt",
                            headers=HEADERS, timeout=TIMEOUT)
        time.sleep(PAUSE_SECONDS)
        if resp.status_code in (403, 404):  # market holiday: the CDN has no file for that day
            rows.append({"date": f"{day:%Y-%m-%d}", "short_volume": None, "total_volume": None})
            continue
        if resp.status_code != 200:
            raise SourceError(f"HTTP {resp.status_code}")
        line = next((x for x in resp.text.splitlines() if x.split("|")[1:2] == ["IGC"]), None)
        if line:
            f = line.split("|")
            rows.append({"date": f"{day:%Y-%m-%d}", "short_volume": float(f[2]), "total_volume": float(f[4])})
    df = pd.DataFrame(rows)
    return df.assign(short_share=(df["short_volume"] / df["total_volume"]).round(3))


def europe_pmc() -> pd.DataFrame:
    res = get("https://www.ebi.ac.uk/europepmc/webservices/rest/search",
              {"query": '"IGC-AD1" OR "IGC Pharma"', "format": "json", "pageSize": 100}).json()
    return pd.DataFrame([{"date": r.get("firstPublicationDate"), "title": r.get("title"),
                          "source": r.get("source"), "doi": r.get("doi")}
                         for r in res["resultList"]["result"]])


SOURCES = {"bluesky": bluesky, "mastodon": mastodon, "reddit": reddit, "google_news": google_news,
           "yahoo_news": yahoo_news, "sec_filings": sec_filings, "sec_facts": sec_facts, "trial": trial, "europe_pmc": europe_pmc,
           "finra_short": finra_short}


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    log = {}
    for name, fn in SOURCES.items():
        try:
            df = fn()
            df.to_csv(RAW / f"open_{name}.csv", index=False)
            log[name] = {"status": "ok", "rows": len(df)}
        except (SourceError, requests.RequestException, ET.ParseError, KeyError, ValueError) as exc:
            log[name] = {"status": f"{type(exc).__name__}: {str(exc)[:120]}", "rows": 0}
        print(name, log[name], flush=True)
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (RAW / "collect_log.json").write_text(json.dumps({"collected_at": stamp, "sources": log}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
