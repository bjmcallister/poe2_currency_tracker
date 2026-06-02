"""
POE2 Currency Tracker – Streamlit Dashboard
Run: streamlit run app.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import streamlit as st
import pandas as pd

from src.fetcher import (
    get_current_league,
    get_leagues,
    get_all_currencies,
    get_currency_price_history,
    clear_cache,
    _league_short,
    _league_display,
)
from src.analyzer import score_currency, analyze_all
import plotly.express as px
import plotly.graph_objects as go
from src.grapher import (
    price_history_chart,
    recommendation_table_chart,
    scatter_score_vs_change,
)

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="POE2 Currency Tracker",
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Sidebar ───────────────────────────────────────────────────────────────────
st.sidebar.title("POE2 Currency Tracker")
st.sidebar.markdown("---")

# League selection
@st.cache_data(ttl=300)
def cached_leagues():
    try:
        return get_leagues()
    except Exception as e:
        return []

leagues_raw = cached_leagues()
# Build list of (display_name, short_name) pairs
league_options = [
    (_league_display(l), _league_short(l))
    for l in leagues_raw
] if leagues_raw else [("Standard", "standard")]

league_display_names = [o[0] for o in league_options]

# Default to first IsCurrent non-HC league
try:
    current_league_obj = next(
        l for l in leagues_raw
        if l.get("IsCurrent") and "hc" not in l.get("ShortName", "").lower()
    )
    default_idx = league_display_names.index(_league_display(current_league_obj))
except (StopIteration, ValueError):
    default_idx = 0

selected_display = st.sidebar.selectbox("League", league_display_names, index=default_idx)
selected_short = dict(league_options)[selected_display]

if st.sidebar.button("Refresh Data"):
    clear_cache()
    st.cache_data.clear()
    st.rerun()

st.sidebar.markdown("---")
st.sidebar.markdown(
    "Data sourced from [poe2scout.com](https://poe2scout.com) · "
    "Not affiliated with GGG."
)

# ── Load data ─────────────────────────────────────────────────────────────────
@st.cache_data(ttl=300, show_spinner="Fetching currency list…")
def load_currencies(league: str):
    return get_all_currencies(league)


@st.cache_data(ttl=300, show_spinner="Fetching price histories…")
def load_histories(league: str, currency_ids: tuple):
    history_map = {}
    for cid in currency_ids:
        try:
            history_map[cid] = get_currency_price_history(league, cid)
        except Exception:
            history_map[cid] = []
    return history_map


st.title(f"POE2 Currency Tracker — {selected_display}")

with st.spinner("Loading currencies…"):
    try:
        currencies = load_currencies(selected_short)
    except Exception as e:
        st.error(f"Failed to load currencies: {e}")
        st.stop()

if not currencies:
    st.warning("No currency data found for this league.")
    st.stop()

currency_ids = tuple(
    item.get("ApiId") or item.get("id") or item.get("name")
    for item in currencies
)

with st.spinner("Fetching price histories…"):
    history_map = load_histories(selected_short, currency_ids)

# Build analysis dataframe
df_analysis = analyze_all(currencies, history_map)

# ── Tabs ──────────────────────────────────────────────────────────────────────
tab_overview, tab_invest, tab_detail, tab_charts = st.tabs(
    ["Overview & Recommendations", "Investment Planner", "Currency Detail", "Charts"]
)

# ── Tab 1: Overview ────────────────────────────────────────────────────────────
with tab_overview:
    st.subheader("Recommendations")

    # Summary cards
    rec_counts = df_analysis["recommendation"].value_counts()
    cols = st.columns(5)
    for col, label in zip(
        cols, ["STRONG BUY", "BUY", "HOLD", "SELL", "STRONG SELL"]
    ):
        col.metric(label, int(rec_counts.get(label, 0)))

    st.markdown("---")

    # Filter controls
    col_f1, col_f2 = st.columns([2, 1])
    with col_f1:
        rec_filter = st.multiselect(
            "Filter by Recommendation",
            options=["STRONG BUY", "BUY", "HOLD", "SELL", "STRONG SELL"],
            default=["STRONG BUY", "BUY", "HOLD", "SELL", "STRONG SELL"],
        )
    with col_f2:
        cat_filter = st.multiselect(
            "Filter by Category",
            options=sorted(df_analysis["category"].unique()),
            default=sorted(df_analysis["category"].unique()),
        )

    df_view = df_analysis[
        df_analysis["recommendation"].isin(rec_filter)
        & df_analysis["category"].isin(cat_filter)
    ].reset_index(drop=True)

    rec_color_map = {
        "STRONG BUY": "#00c853",
        "BUY": "#69f0ae",
        "HOLD": "#ffd740",
        "SELL": "#ff6d00",
        "STRONG SELL": "#d50000",
    }
    rec_text_map = {
        "STRONG BUY": "black",
        "BUY": "black",
        "HOLD": "black",
        "SELL": "black",
        "STRONG SELL": "white",
    }

    def highlight_rec(row):
        styles = ["" for _ in row.index]
        if "recommendation" in row.index:
            idx = list(row.index).index("recommendation")
            rec = row["recommendation"]
            bg = rec_color_map.get(rec, "")
            fg = rec_text_map.get(rec, "white")
            styles[idx] = f"background-color: {bg}; color: {fg}; font-weight: bold"
        return styles

    display_cols = ["name", "category", "current_price", "change_7d", "score", "recommendation", "confidence"]
    display_cols = [c for c in display_cols if c in df_view.columns]

    st.dataframe(
        df_view[display_cols].style.apply(highlight_rec, axis=1).format(
            {
                "current_price": lambda v: f"{v:.2f}" if v is not None and v == v else "N/A",
                "change_7d": lambda v: f"{v:+.1f}%" if v is not None and v == v else "N/A",
                "score": "{:.4f}",
            }
        ),
        use_container_width=True,
        height=500,
    )

    st.markdown("### Recommendation Bar Chart")
    st.plotly_chart(recommendation_table_chart(df_view), use_container_width=True, key="rec_bar_overview")

# ── Tab 2: Investment Planner ──────────────────────────────────────────────────
with tab_invest:
    st.subheader("Investment Planner")
    st.markdown("Enter your budget and get an exact allocation across the best buy opportunities.")

    col_in1, col_in2, col_in3 = st.columns([1, 1, 1])
    with col_in1:
        budget_ex = st.number_input("Budget (Exalted Orbs)", min_value=1.0, value=20.0, step=10.0)
    with col_in2:
        max_picks = st.slider("Max different currencies to invest in", min_value=1, max_value=20, value=5)
    with col_in3:
        min_score = st.slider("Minimum score threshold", min_value=0.000, max_value=0.200, value=0.010, step=0.001, format="%.3f")

    col_in4, col_in5 = st.columns([1, 2])
    with col_in4:
        min_price = st.number_input("Minimum price (ex)", min_value=0.0, value=2.0, step=1.0,
                                    help="Filter out low-value items like shards that aren't practical investments")
    with col_in5:
        exclude_junk = st.checkbox(
            "Exclude shards, leveled items, and flux",
            value=True,
            help="Removes Transmutation Shards, items with '(Level' in the name, Flux items, and other market-manipulated low-value currencies"
        )

    # Junk patterns nobody realistically invests in
    JUNK_PATTERNS = ["shard", "(level", "flux", "splinter"]

    def is_junk(name: str) -> bool:
        n = name.lower()
        return any(p in n for p in JUNK_PATTERNS)

    # Only consider BUY / STRONG BUY above threshold with a known price you can afford at least 1 of
    mask = (
        df_analysis["recommendation"].isin(["STRONG BUY", "BUY"])
        & (df_analysis["score"] >= min_score)
        & df_analysis["current_price"].notna()
        & (df_analysis["current_price"] >= min_price)
        & (df_analysis["current_price"] <= budget_ex)
    )
    if exclude_junk:
        mask = mask & ~df_analysis["name"].apply(is_junk)

    df_buys = df_analysis[mask].head(max_picks).copy()

    if df_buys.empty:
        st.warning(
            f"No currencies you can afford (≤ {budget_ex:,.0f} ex) qualify as BUY opportunities "
            f"with a score ≥ {min_score:.3f}. Try increasing your budget, lowering the minimum score, "
            f"or increasing the max picks."
        )
    else:
        # Allocate budget proportionally by score
        total_score = df_buys["score"].sum()
        df_buys["alloc_ex"] = (df_buys["score"] / total_score * budget_ex).round(2)
        df_buys["qty"] = (df_buys["alloc_ex"] / df_buys["current_price"]).apply(lambda x: int(x))
        df_buys = df_buys[df_buys["qty"] > 0].copy()
        df_buys["actual_cost_ex"] = (df_buys["qty"] * df_buys["current_price"]).round(2)

        total_spent = df_buys["actual_cost_ex"].sum()
        leftover = round(budget_ex - total_spent, 2)

        mc1, mc2, mc3 = st.columns(3)
        mc1.metric("Budget", f"{budget_ex:,.0f} ex")
        mc2.metric("Total Spent", f"{total_spent:,.2f} ex")
        mc3.metric("Leftover", f"{leftover:,.2f} ex", delta=f"{leftover/budget_ex*100:.1f}% unspent")

        st.markdown("---")

        bar_colors = [rec_color_map.get(r, "#888") for r in df_buys["recommendation"]]

        # ── Summary: horizontal bar with name on left ──────────────────────────
        fig_alloc = go.Figure(go.Bar(
            y=df_buys["name"],
            x=df_buys["actual_cost_ex"],
            orientation="h",
            marker_color=bar_colors,
            text=[f"{v:,.2f} ex  ×{int(q)}" for v, q in zip(df_buys["actual_cost_ex"], df_buys["qty"])],
            textposition="outside",
            hovertemplate="<b>%{y}</b><br>Cost: %{x:,.2f} ex<br>Qty: %{customdata}<extra></extra>",
            customdata=df_buys["qty"].astype(int),
        ))
        fig_alloc.update_layout(
            title=dict(text="Budget Allocation  (cost in ex  ×  quantity)", font=dict(size=16, color="#fafafa")),
            xaxis=dict(title="Exalted Orbs", color="#aaa", gridcolor="#333"),
            yaxis=dict(title="", color="#fafafa", autorange="reversed", tickfont=dict(size=13)),
            paper_bgcolor="#0e1117", plot_bgcolor="#1a1d2e",
            font=dict(color="#fafafa"), height=max(300, len(df_buys) * 52),
            margin=dict(l=200, r=120, t=60, b=40),
        )
        st.plotly_chart(fig_alloc, use_container_width=True, key="invest_alloc_bar")

        st.markdown("---")
        st.markdown("### Price History per Currency")

        # ── One line chart per recommended currency ────────────────────────────
        for _, r in df_buys.iterrows():
            cid_inv = r["id"]
            logs = history_map.get(cid_inv) or [
                l for l in next(
                    (it.get("PriceLogs", []) for it in currencies if (it.get("ApiId") or it.get("id")) == cid_inv),
                    []
                ) if l is not None
            ]

            col_name, col_chart = st.columns([1, 4])
            rec = r["recommendation"]
            rc = rec_color_map.get(rec, "#888")
            rt = rec_text_map.get(rec, "white")
            col_name.markdown(
                f"<div style='margin-top:40px'>"
                f"<div style='font-size:17px; font-weight:bold; color:#fafafa'>{r['name']}</div>"
                f"<div style='color:#aaa; font-size:12px'>{r['category']}</div>"
                f"<div style='margin-top:6px; padding:4px 8px; background:{rc}; color:{rt}; "
                f"border-radius:5px; font-weight:bold; font-size:12px; display:inline-block'>{rec}</div>"
                f"<div style='color:#aaa; font-size:12px; margin-top:4px'>"
                f"Price: {r['current_price']:.2f} ex<br>"
                f"Qty: {int(r['qty']):,} &nbsp;|&nbsp; Cost: {r['actual_cost_ex']:,.2f} ex<br>"
                f"Score: {r['score']:.4f}</div>"
                f"</div>",
                unsafe_allow_html=True,
            )

            with col_chart:
                if logs:
                    df_log = pd.DataFrame(logs)
                    df_log["ts"] = pd.to_datetime(df_log["Time"] if "Time" in df_log.columns else df_log.index, utc=True, errors="coerce")
                    df_log["price"] = pd.to_numeric(df_log["Price"] if "Price" in df_log.columns else df_log.get("price", 0), errors="coerce")
                    df_log = df_log.dropna(subset=["ts", "price"]).sort_values("ts")

                    fig_line = go.Figure()
                    fig_line.add_trace(go.Scatter(
                        x=df_log["ts"], y=df_log["price"],
                        mode="lines+markers",
                        line=dict(color=rc, width=2),
                        marker=dict(size=6, color=rc),
                        fill="tozeroy",
                        fillcolor="rgba(124,131,253,0.15)",
                        hovertemplate="%{x|%b %d}<br>%{y:.2f} ex<extra></extra>",
                    ))
                    fig_line.update_layout(
                        paper_bgcolor="#0e1117", plot_bgcolor="#1a1d2e",
                        xaxis=dict(color="#aaa", gridcolor="#2a2a2a", showgrid=True),
                        yaxis=dict(color="#aaa", gridcolor="#2a2a2a", showgrid=True),
                        font=dict(color="#fafafa"), height=180,
                        margin=dict(l=10, r=10, t=10, b=30),
                        showlegend=False,
                    )
                    st.plotly_chart(fig_line, use_container_width=True, key=f"invest_line_{cid_inv}")
                else:
                    st.markdown(
                        "<div style='color:#666; margin-top:60px; text-align:center'>No price history available</div>",
                        unsafe_allow_html=True,
                    )
            st.markdown("---")

# ── Tab 2: Currency Detail ─────────────────────────────────────────────────────
with tab_detail:
    currency_names = df_analysis["name"].tolist()
    selected_name = st.selectbox("Select a currency to inspect", currency_names)

    row = df_analysis[df_analysis["name"] == selected_name].iloc[0]
    cid = row["id"]  # ApiId string e.g. "divine"

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Current Price", f"{row['current_price']:.2f}" if row["current_price"] else "N/A")
    col2.metric("7-Day Change", f"{row['change_7d']:.1f}%" if row["change_7d"] is not None else "N/A")
    col3.metric("Trend Score", f"{row['score']:.4f}")
    col4.metric(
        "Recommendation",
        row["recommendation"],
        delta=row["confidence"] + " confidence",
    )

    history = history_map.get(cid, [])
    st.plotly_chart(price_history_chart(history, selected_name), use_container_width=True, key=f"hist_{selected_name}")

    with st.expander("Raw price history data"):
        st.json(history[:20] if history else [])

# ── Tab 3: Charts ──────────────────────────────────────────────────────────────
with tab_charts:
    st.markdown("### Score vs 7-Day Change")
    st.plotly_chart(scatter_score_vs_change(df_analysis), use_container_width=True, key="scatter_score")

    st.markdown("### Full Recommendation Chart")
    st.plotly_chart(recommendation_table_chart(df_analysis), use_container_width=True, key="rec_bar_full")
