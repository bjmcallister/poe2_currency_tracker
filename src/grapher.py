"""
Builds Plotly charts for currency price history and recommendation summaries.
"""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# Colour map for recommendations
REC_COLORS = {
    "STRONG BUY": "#00c853",
    "BUY": "#69f0ae",
    "HOLD": "#ffd740",
    "SELL": "#ff6d00",
    "STRONG SELL": "#d50000",
}


def price_history_chart(history: list[dict], name: str) -> go.Figure:
    """Line chart of price history with a linear-regression trend line."""
    import numpy as np
    from sklearn.linear_model import LinearRegression

    df = pd.DataFrame(history)
    if df.empty:
        fig = go.Figure()
        fig.update_layout(
            title=f"{name} – No data available",
            paper_bgcolor="#0e1117",
            plot_bgcolor="#1a1d2e",
            font=dict(color="#fafafa"),
        )
        return fig

    # Normalise columns
    for ts_col in ("Time", "timestamp", "date", "createdAt", "time"):
        if ts_col in df.columns:
            df["ts"] = pd.to_datetime(df[ts_col], utc=True, errors="coerce")
            break
    else:
        df["ts"] = pd.to_datetime(df.index, unit="s", utc=True)

    for price_col in ("Price", "chaosValue", "divineValue", "value", "price", "mean", "exaltedValue"):
        if price_col in df.columns:
            df["price"] = pd.to_numeric(df[price_col], errors="coerce")
            break

    df = df.dropna(subset=["ts", "price"]).sort_values("ts").reset_index(drop=True)

    fig = go.Figure()

    # Actual price line
    fig.add_trace(
        go.Scatter(
            x=df["ts"],
            y=df["price"],
            mode="lines+markers",
            name="Price",
            line=dict(color="#7c83fd", width=2),
            marker=dict(size=4),
        )
    )

    # Trend line
    if len(df) >= 2:
        x_num = np.arange(len(df)).reshape(-1, 1)
        model = LinearRegression().fit(x_num, df["price"].values.reshape(-1, 1))
        trend = model.predict(x_num).flatten()
        fig.add_trace(
            go.Scatter(
                x=df["ts"],
                y=trend,
                mode="lines",
                name="Trend",
                line=dict(color="#ff9800", width=2, dash="dash"),
            )
        )

    fig.update_layout(
        title=dict(text=f"{name} – Price History", font=dict(size=18, color="#fafafa")),
        xaxis=dict(title="Date", color="#aaa", gridcolor="#333"),
        yaxis=dict(title="Price", color="#aaa", gridcolor="#333"),
        paper_bgcolor="#0e1117",
        plot_bgcolor="#1a1d2e",
        font=dict(color="#fafafa"),
        legend=dict(orientation="h", y=-0.25, font=dict(color="#fafafa")),
        hovermode="x unified",
        height=420,
    )
    return fig


def recommendation_table_chart(df_analysis: pd.DataFrame) -> go.Figure:
    """Coloured bar chart showing each currency's score with recommendation colouring."""
    if df_analysis.empty:
        return go.Figure()

    colors = [REC_COLORS.get(r, "#888") for r in df_analysis["recommendation"]]

    fig = go.Figure(
        go.Bar(
            x=df_analysis["name"],
            y=df_analysis["score"],
            marker_color=colors,
            text=df_analysis["recommendation"],
            textposition="outside",
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Score: %{y:.4f}<br>"
                "Recommendation: %{text}<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        title=dict(text="Currency Recommendations (sorted by score)", font=dict(size=18, color="#fafafa")),
        xaxis=dict(title="Currency", color="#aaa", gridcolor="#333", tickangle=-45, tickfont=dict(size=11)),
        yaxis=dict(title="Score", color="#aaa", gridcolor="#333"),
        paper_bgcolor="#0e1117",
        plot_bgcolor="#1a1d2e",
        font=dict(color="#fafafa"),
        height=500,
        margin=dict(b=140),
    )
    return fig


def scatter_score_vs_change(df_analysis: pd.DataFrame) -> go.Figure:
    """Scatter of trend score vs 7-day % change."""
    df = df_analysis.dropna(subset=["change_7d", "score"])
    if df.empty:
        return go.Figure()

    colors = [REC_COLORS.get(r, "#888") for r in df["recommendation"]]

    fig = go.Figure(
        go.Scatter(
            x=df["change_7d"],
            y=df["score"],
            mode="markers+text",
            text=df["name"],
            textposition="top center",
            marker=dict(color=colors, size=10, line=dict(width=1, color="white")),
            hovertemplate="<b>%{text}</b><br>7d change: %{x:.1f}%<br>Score: %{y:.4f}<extra></extra>",
        )
    )
    fig.update_layout(
        title=dict(text="Trend Score vs 7-Day Price Change", font=dict(size=18, color="#fafafa")),
        xaxis=dict(title="7-Day Change (%)", color="#aaa", gridcolor="#333", zerolinecolor="#555"),
        yaxis=dict(title="Score", color="#aaa", gridcolor="#333", zerolinecolor="#555"),
        paper_bgcolor="#0e1117",
        plot_bgcolor="#1a1d2e",
        font=dict(color="#fafafa"),
        height=480,
    )
    return fig
