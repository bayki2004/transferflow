"""
app.py – Transfer Flow Visualiser
Streamlit + pydeck 3-D arc map of football transfer flows.

Run:  uv run streamlit run app.py
"""

import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

from geo import COUNTRY_COORDS
from queries import (
    get_age_range,
    get_fee_range,
    get_flows,
    get_options,
    get_seasons,
    get_transfers_for_flow,
)

st.set_page_config(page_title="Transfer Flow Visualiser", layout="wide")

# ---------------------------------------------------------------------------
# Sidebar controls
# ---------------------------------------------------------------------------
st.sidebar.title("⚽ Transfer Flows")

FLOW_TYPES = [
    "Country → Country",
    "Country → League",
    "Country → Club",
    "Club → Country",
]
flow_type = st.sidebar.selectbox("Flow type", FLOW_TYPES)

from_countries = st.sidebar.multiselect("From country", get_options("from_country"))
to_countries   = st.sidebar.multiselect("To country",   get_options("to_country"))
from_clubs = (
    st.sidebar.multiselect("From club", get_options("from_club"))
    if flow_type == "Club → Country" else []
)
to_clubs = (
    st.sidebar.multiselect("To club", get_options("to_club"))
    if flow_type == "Country → Club" else []
)

st.sidebar.divider()

# Season range slider
try:
    _raw_seasons = get_seasons()
    season_list = sorted(set(_raw_seasons))  # ascending order for slider
except Exception:
    season_list = []

if len(season_list) >= 2:
    season_from, season_to = st.sidebar.select_slider(
        "Season range",
        options=season_list,
        value=(season_list[0], season_list[-1]),
    )
elif len(season_list) == 1:
    season_from = season_to = season_list[0]
    st.sidebar.caption(f"Season: {season_from}")
else:
    season_from = season_to = "All"

transfer_type = st.sidebar.selectbox("Transfer type", ["All", "Permanent", "Loan"])

st.sidebar.divider()

from_continents = st.sidebar.multiselect(
    "From continent", get_options("from_continent")
)
to_continents = st.sidebar.multiselect(
    "To continent", get_options("to_continent")
)

# Directional tier filter
tier_opts = {"Any": None, "Tier 1 (top flight)": 1, "Tier 2": 2}
from_tier_label = st.sidebar.selectbox("From league tier", list(tier_opts.keys()))
to_tier_label   = st.sidebar.selectbox("To league tier",   list(tier_opts.keys()))
from_tier = tier_opts[from_tier_label]
to_tier   = tier_opts[to_tier_label]

# Youth club filter (from and to separately)
from_youth = st.sidebar.selectbox("From youth club", ["All", "Youth only", "Non-youth only"])
to_youth   = st.sidebar.selectbox("To youth club",   ["All", "Youth only", "Non-youth only"])

st.sidebar.divider()

# Nationality filter
nationalities = st.sidebar.multiselect("Player nationality", get_options("nationality"))

# Age filter
_age_min_db, _age_max_db = get_age_range()
age_min, age_max = st.sidebar.slider(
    "Player age range",
    min_value=_age_min_db,
    max_value=_age_max_db,
    value=(_age_min_db, _age_max_db),
)

st.sidebar.divider()

metric = st.sidebar.radio("Arc thickness =", ["Transfer count", "Total fee (€M)"])

min_n = st.sidebar.slider("Min transfers per flow", min_value=1, max_value=50, value=3)

_fee_min_db, _fee_max_db = get_fee_range()
fee_min_m, fee_max_m = st.sidebar.slider(
    "Transfer fee range (€M)",
    min_value=0.0,
    max_value=_fee_max_db,
    value=(0.0, _fee_max_db),
    step=1.0,
    format="€%.0fM",
)

if flow_type in ("Club → Country", "Country → Club"):
    st.sidebar.caption(
        "ℹ️ Club arcs are plotted at their **country** centroid, "
        "not the club's exact city."
    )

# ---------------------------------------------------------------------------
# Query
# ---------------------------------------------------------------------------
try:
    df = get_flows(
        flow_type, season_from, season_to, transfer_type, min_n,
        fee_min_m, fee_max_m, _fee_max_db,
        from_continents=from_continents or None,
        to_continents=to_continents or None,
        from_tier=from_tier,
        to_tier=to_tier,
        from_youth=from_youth,
        to_youth=to_youth,
        nationalities=nationalities or None,
        age_min=age_min,
        age_max=age_max,
        abs_age_min=_age_min_db,
        abs_age_max=_age_max_db,
    )
except Exception as exc:
    st.error(f"Query error: {exc}")
    st.stop()

# ---------------------------------------------------------------------------
# Additional filter post-processing
# ---------------------------------------------------------------------------
if not df.empty:
    if from_countries:
        df = df[df["source_country"].isin(from_countries)]
    if to_countries:
        df = df[df["target_country"].isin(to_countries)]
    if from_clubs:
        df = df[df["source_name"].isin(from_clubs)]
    if to_clubs:
        df = df[df["target_name"].isin(to_clubs)]

# ---------------------------------------------------------------------------
# Attach coordinates
# ---------------------------------------------------------------------------
if not df.empty:
    df["source_coords"] = df["source_country"].map(COUNTRY_COORDS)
    df["target_coords"] = df["target_country"].map(COUNTRY_COORDS)
    df = df.dropna(subset=["source_coords", "target_coords"])
    df["src_lat"] = df["source_coords"].apply(lambda c: c[0])
    df["src_lng"] = df["source_coords"].apply(lambda c: c[1])
    df["tgt_lat"] = df["target_coords"].apply(lambda c: c[0])
    df["tgt_lng"] = df["target_coords"].apply(lambda c: c[1])
    # Drop rows where source == target position (no visible arc)
    df = df[
        (df["src_lat"] != df["tgt_lat"]) | (df["src_lng"] != df["tgt_lng"])
    ]

# ---------------------------------------------------------------------------
# Summary metrics
# ---------------------------------------------------------------------------
col1, col2, col3 = st.columns(3)
col1.metric("Flows shown", len(df))
col2.metric("Total transfers", int(df["n_transfers"].sum()) if not df.empty else 0)
col3.metric(
    "Total fees (€M)",
    f"{df['total_fee_m'].sum():.1f}" if not df.empty else "0.0",
)

# ---------------------------------------------------------------------------
# Map
# ---------------------------------------------------------------------------
if df.empty:
    st.info(
        "No flows match the current filters. "
        "Try lowering the **Min transfers** slider or changing the season.",
        icon="🗺️",
    )
else:
    # Normalise 0→1 based on selected metric
    metric_col = "n_transfers" if metric == "Transfer count" else "total_fee_m"
    vals = df[metric_col].astype(float)
    v_min, v_max = vals.min(), vals.max()
    t = (vals - v_min) / (v_max - v_min) if v_max > v_min else vals * 0 + 0.5

    df["line_width"] = 1 + 5 * t

    # Per-row colour: thin=faded blue → thick=bright white
    # alpha: 25 (barely visible) → 230 (solid)
    def lerp(a, b, ti):
        return int(a + (b - a) * ti)

    df["line_color"] = [
        [lerp(80, 255, ti), lerp(140, 255, ti), lerp(255, 255, ti), lerp(25, 230, ti)]
        for ti in t
    ]

    # Build arrowhead triangles (flat polygon at the target end)
    def make_arrowhead(row, size=0.8):
        dx = row["tgt_lng"] - row["src_lng"]
        dy = row["tgt_lat"] - row["src_lat"]
        length = np.sqrt(dx**2 + dy**2)
        if length < 1e-6:
            return None
        ux, uy = dx / length, dy / length   # unit direction
        px, py = -uy, ux                     # perpendicular
        tip  = [row["tgt_lng"], row["tgt_lat"]]
        left = [row["tgt_lng"] - ux*size - px*size*0.45,
                row["tgt_lat"] - uy*size - py*size*0.45]
        right= [row["tgt_lng"] - ux*size + px*size*0.45,
                row["tgt_lat"] - uy*size + py*size*0.45]
        return [tip, left, right]

    df["arrowhead"] = df.apply(make_arrowhead, axis=1)

    line_layer = pdk.Layer(
        "LineLayer",
        data=df,
        get_source_position=["src_lng", "src_lat"],
        get_target_position=["tgt_lng", "tgt_lat"],
        get_color="line_color",
        get_width="line_width",
        width_scale=1,
        width_min_pixels=1,
        pickable=True,
        auto_highlight=True,
    )

    arrow_layer = pdk.Layer(
        "PolygonLayer",
        data=df.dropna(subset=["arrowhead"]),
        get_polygon="arrowhead",
        get_fill_color="line_color",
        filled=True,
        pickable=False,
    )

    view_state = pdk.ViewState(
        latitude=20, longitude=10, zoom=1.3, pitch=0
    )

    tooltip = {
        "html": (
            "<b>{source_name}</b> → <b>{target_name}</b><br/>"
            "Transfers: {n_transfers}<br/>"
            "Fees: €{total_fee_m}M"
        ),
        "style": {"backgroundColor": "steelblue", "color": "white"},
    }

    deck = pdk.Deck(
        layers=[line_layer, arrow_layer],
        initial_view_state=view_state,
        map_style="dark",
        tooltip=tooltip,
    )

    st.pydeck_chart(deck, use_container_width=True)

# ---------------------------------------------------------------------------
# Flow summary table + drill-down
# ---------------------------------------------------------------------------
with st.expander("Flow summary", expanded=False):
    if not df.empty:
        display_cols = [
            "source_name", "source_country",
            "target_name", "target_country",
            "n_transfers", "total_fee_m",
        ]
        summary_df = df[display_cols].reset_index(drop=True)
        sel = st.dataframe(
            summary_df,
            use_container_width=True,
            on_select="rerun",
            selection_mode="single-row",
            key="flow_table",
        )
        selected_rows = sel.selection.rows
        if selected_rows:
            idx = selected_rows[0]
            row = df.iloc[idx]
            st.markdown(
                f"**{row['source_name']} → {row['target_name']}** "
                f"— {int(row['n_transfers'])} individual transfers"
            )
            detail = get_transfers_for_flow(
                flow_type,
                row["source_name"],
                row["target_name"],
                season_from,
                season_to,
                transfer_type,
            )
            if detail.empty:
                st.info("No individual transfer records found for this flow.")
            else:
                st.dataframe(detail, use_container_width=True)
    else:
        st.write("No data.")
