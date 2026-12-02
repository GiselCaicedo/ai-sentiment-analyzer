"""What is new after the master's last day (Nov 5): company releases, official filings, short volume
and open-network posts. Every figure is read from data/raw/open_*.csv and data/igc_prices.csv.
Output: outputs/official_update.json
"""
from __future__ import annotations

import json

import pandas as pd

from common import DATA, INTERIM, OUTPUTS
from release_impact import price_move

RAW = DATA / "raw"
MASTER_END = "2026-11-05"


def last_two(facts: pd.DataFrame, tag: str) -> list[dict]:
    rows = facts[facts.tag == tag].sort_values("end").tail(2)
    return [{"end": r.end, "value": int(r.value), "form": r.form, "filed": r.filed} for r in rows.itertuples()]


def main() -> None:
    facts = pd.read_csv(RAW / "open_sec_facts.csv")
    prices = pd.read_csv(DATA / "igc_prices.csv")
    news = pd.read_csv(RAW / "open_yahoo_news.csv")
    short = pd.read_csv(RAW / "open_finra_short.csv").dropna()
    new = pd.read_csv(INTERIM / "analysis_new.csv")
    new = new[new.origin == "bluesky_api"]
    trial = pd.read_csv(RAW / "open_trial.csv").iloc[0]
    ocf = facts[(facts.tag == "NetCashProvidedByUsedInOperatingActivities") & (facts.start == "2026-01-01")]
    after = news[news.date > MASTER_END]
    after_prices = prices[prices.date > MASTER_END]
    by_month = short.assign(month=short.date.str[:7]).groupby("month")
    out = {
        "cash": last_two(facts, "CashAndCashEquivalentsAtCarryingValue"),
        "shares_outstanding": last_two(facts, "EntityCommonStockSharesOutstanding"),
        "operating_cash_flow_2026_ytd": {"end": ocf.sort_values("end").end.iat[-1],
                                         "value": int(ocf.sort_values("end").value.iat[-1])},
        "trial": {"nct": trial.nct, "status": trial.status, "has_results": bool(trial.has_results),
                  "primary_completion": trial.primary_completion, "last_update": trial.last_update},
        "releases_after_master": [{"date": r.date, "title": r.title, "link": r.link,
                                   "price": price_move(prices, pd.Timestamp(r.date))} for r in after.itertuples()],
        "price_since_master": {"from": MASTER_END, "close_from": round(float(prices[prices.date == MASTER_END].close.iat[0]), 3),
                               "to": after_prices.date.iat[-1], "close_to": round(float(after_prices.close.iat[-1]), 3)},
        "short_by_month": [{"month": m, "days": len(g),
                            "share": round(float(g.short_volume.sum() / g.total_volume.sum()), 3)} for m, g in by_month],
        "new_posts": {"n": len(new), "from": new.Date.min()[:10], "to": new.Date.max()[:10],
                      "after_master": int((new.Date > MASTER_END).sum()), "reposts": int((new.Type == "News repost").sum()),
                      "accounts": int(new.user_key.nunique()),
                      "by_label": new.teacher_label.value_counts().to_dict()},
        "collect_log": json.loads((RAW / "collect_log.json").read_text(encoding="utf-8")),
    }
    (OUTPUTS / "official_update.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "collect_log"}, indent=1))


if __name__ == "__main__":
    main()
