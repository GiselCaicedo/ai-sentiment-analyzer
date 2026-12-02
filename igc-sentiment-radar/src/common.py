"""Shared paths and small helpers for the IGC Sentiment Radar pipeline."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
INTERIM = DATA / "interim"
OUTPUTS = ROOT / "outputs"
for _p in (INTERIM, OUTPUTS):
    _p.mkdir(parents=True, exist_ok=True)

MASTER = DATA / "social_master_sep28_nov5.csv"
SOCIAL_ALL = DATA / "social_all.csv"

LABELS3 = ["Bullish", "Neutral", "Bearish"]
COMPANY_OR_MEDIA = {"company", "media"}


def polarity_to_label(p: float) -> str:
    if p > 0:
        return "Bullish"
    if p < 0:
        return "Bearish"
    return "Neutral"


def net_score(labels: pd.Series) -> tuple[float, int, int]:
    """(bull - bear) / (bull + bear) * 100. Returns (score, n_bull, n_bear)."""
    bull = int((labels == "Bullish").sum())
    bear = int((labels == "Bearish").sum())
    score = float("nan") if bull + bear == 0 else 100.0 * (bull - bear) / (bull + bear)
    return score, bull, bear


def load_social() -> pd.DataFrame:
    df = pd.read_csv(SOCIAL_ALL, dtype={"ID": int})
    df["Date"] = pd.to_datetime(df["Date"])
    df["Week Start (Mon)"] = pd.to_datetime(df["Week Start (Mon)"])
    return df
