"""Streamlit view of the same panels as outputs/report.html. Run: streamlit run app.py
Reads only pipeline outputs (anonymized), so it can be shown on screen."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

OUT = Path(__file__).parent / "outputs"
DATA = Path(__file__).parent / "data"

st.set_page_config(page_title="IGC Sentiment Radar", layout="wide")
m = json.loads((OUT / "metrics.json").read_text(encoding="utf-8"))
nar = json.loads((OUT / "narratives.json").read_text(encoding="utf-8"))
df = pd.read_csv(OUT / "labeled_comments.csv")

st.title("IGC Sentiment Radar")
st.caption(f"{m['n_comments']} comments · {m['n_authors']} authors · {m['date_min']} to {m['date_max']}")

label_set = st.radio("Labels", ["aggregation_claude", "aggregation_teacher"], horizontal=True,
                     format_func=lambda k: "Claude Sentiment" if k.endswith("claude") else "Teacher (this pipeline)")
agg = m[label_set]
c = st.columns(4)
c[0].metric("Per comment", f"{agg['per_comment']['score']:+.1f}", f"n={agg['per_comment']['n']}", delta_color="off")
c[1].metric("Without 2 loudest bears", f"{agg['without_top2']['score']:+.1f}", f"n={agg['without_top2']['n']}", delta_color="off")
c[2].metric("One vote per author", f"{agg['one_vote_per_author']['score']:+.1f}",
            f"{agg['one_vote_per_author']['bull']} vs {agg['one_vote_per_author']['bear']} authors", delta_color="off")
c[3].metric("Weighted 1/n", f"{agg['weighted_1_over_n']['score']:+.1f}", f"n={agg['weighted_1_over_n']['n_authors']} authors",
            delta_color="off")

tab1, tab2, tab3, tab4, tab5 = st.tabs(["Authors", "Timeline", "Themes", "Models", "Comments"])
with tab1:
    st.dataframe(pd.DataFrame(m["top_authors"]), width="stretch", hide_index=True)
with tab2:
    w = pd.DataFrame(m["weekly_claude"])
    st.dataframe(w.pivot(index="medium", columns="week", values="score"), width="stretch")
    prices = pd.read_csv(DATA / "igc_prices.csv").set_index("date")
    st.line_chart(prices.loc["2026-09-21":"2026-11-12", "close"])
    st.dataframe(pd.read_csv(DATA / "events.csv"), hide_index=True)
    st.write("Change points:", nar["change_points_all"], "without top 2:", nar["change_points_without_top2"])
with tab3:
    st.dataframe(pd.DataFrame(m["topics_teacher"]), hide_index=True, width="stretch")
    st.dataframe(pd.DataFrame(nar["bertopic_topics"]), hide_index=True, width="stretch")
with tab4:
    st.json(m["models"])
with tab5:
    f = st.multiselect("Theme", sorted(df.tema_name.unique()))
    view = df[df.tema_name.isin(f)] if f else df
    st.dataframe(view[["ID", "Date", "Medium", "author_anon", "Comment", "teacher_label", "tema_name", "duda",
                       "evidencia", "accion_sugerida", "finbert_label", "stocktwits_label"]],
                 hide_index=True, width="stretch")
st.info((OUT / "memo_for_ram.md").read_text(encoding="utf-8"))
