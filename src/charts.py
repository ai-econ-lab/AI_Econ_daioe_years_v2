"""The style shared by the Plotly figures, and the employment line charts."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from .brand import BODY_FONT, HEADING_COLOR, HEADING_FONT, TEXT_COLOR

TRANSPARENT = "rgba(0,0,0,0)"
GRID_COLOR = "#E5E5E5"
BASE_LAYOUT: dict = {
    "paper_bgcolor": TRANSPARENT,
    "plot_bgcolor": TRANSPARENT,
    "font": {"family": BODY_FONT, "color": TEXT_COLOR, "size": 13},
    "title_font": {"family": HEADING_FONT, "color": HEADING_COLOR, "size": 15},
    "hoverlabel": {"font": {"family": BODY_FONT, "size": 12}},
    "margin": {"l": 20, "r": 20, "t": 45, "b": 20},
}


def left_title(text: str) -> dict[str, str | float]:
    """Return the settings for a left-aligned chart title."""
    return {"text": text, "x": 0.01, "xanchor": "left"}


def bottom_legend(y: float) -> dict[str, str | float | None]:
    """Return the settings for a horizontal legend below the chart."""
    return {
        "orientation": "h",
        "yanchor": "bottom",
        "y": y,
        "xanchor": "center",
        "x": 0.5,
        "title": None,
    }


def message_figure(text: str = "No data available") -> go.Figure:
    """Return a blank figure with a centered message."""
    fig = go.Figure()
    fig.add_annotation(
        text=text,
        showarrow=False,
        font={"size": 16, "color": "#999"},
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
    )
    fig.update_layout(
        **BASE_LAYOUT,
        xaxis={"visible": False},
        yaxis={"visible": False},
    )
    return fig


def _line_chart(
    df: pd.DataFrame,
    y: str,
    y_label: str,
    color: str,
    title: str,
    hover: str,
) -> go.Figure:
    """Build a yearly line chart; ``hover`` can use both count and percentage."""
    df = df.assign(
        pct_label=[
            "N/A" if pd.isna(value) else f"{value:.1f}%" for value in df["pct_chg_1y"]
        ],
    )
    fig = px.line(
        df,
        x="year",
        y=y,
        color=color,
        markers=True,
        custom_data=["count", "pct_label"],
        labels={"year": "Year", y: y_label},
    )
    fig.update_traces(
        line={"width": 3},
        marker={"size": 8},
        hovertemplate=f"<b>%{{fullData.name}}</b><br>Year: %{{x}}<br>{hover}"
        "<extra></extra>",
    )
    fig.update_layout(
        **BASE_LAYOUT,
        title=left_title(title),
        legend=bottom_legend(-0.35),
    )
    fig.update_xaxes(gridcolor=GRID_COLOR, zeroline=False, dtick=1)
    fig.update_yaxes(gridcolor=GRID_COLOR, zeroline=False)
    return fig


def build_change_chart(df: pd.DataFrame, color: str, title: str) -> go.Figure:
    """
    Build a line chart of the 1-year percentage change in employment.

    Parameters
    ----------
    df : pd.DataFrame
        Columns ``year``, ``count``, ``pct_chg_1y`` and the one in ``color``.
    color : str
        Column with one line per value.
    title : str
        Chart title.

    Returns
    -------
    go.Figure
        The chart, or a message when there is no data.

    """
    if df.empty:
        return message_figure()
    fig = _line_chart(
        df,
        y="pct_chg_1y",
        y_label="Employment change (%)",
        color=color,
        title=title,
        hover="Change: %{customdata[1]}<br>Employment: %{customdata[0]:,}",
    )
    fig.update_traces(connectgaps=True)
    fig.add_hline(y=0, line_color="grey", line_width=1)
    fig.update_layout(yaxis_ticksuffix="%")
    return fig


def build_count_chart(df: pd.DataFrame, occupation: str) -> go.Figure:
    """Build a line chart of the number of employees by age group."""
    if df.empty:
        return message_figure()
    return _line_chart(
        df,
        y="count",
        y_label="Employees",
        color="series",
        title=f"Annual Employment of {occupation} in Sweden",
        hover="Employment: %{customdata[0]:,}<br>1-yr Change: %{customdata[1]}",
    )
