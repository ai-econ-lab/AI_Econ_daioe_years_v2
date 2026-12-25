"""Plotly figures of AI exposure: the sub-domain bars and the radar."""

from typing import TYPE_CHECKING

import plotly.graph_objects as go

from .charts import (
    BASE_LAYOUT,
    GRID_COLOR,
    TRANSPARENT,
    bottom_legend,
    left_title,
    message_figure,
)
from .constants import AI_PCTL_COLS, METRICS

if TYPE_CHECKING:
    import pandas as pd


def build_exposure_bar(df: pd.DataFrame, occupation: str, year: int) -> go.Figure:
    """
    Build a bar chart of an occupation's percentile rank per AI sub-domain.

    Parameters
    ----------
    df : pd.DataFrame
        Columns ``domain``, ``score``, ``level``, ``level_label`` and
        ``percentile``, from ``get_occ_core``.
    occupation : str
        Occupation name for the title.
    year : int
        Year for the title.

    Returns
    -------
    go.Figure
        The chart, or a message when the occupation has no DAIOE score.

    """
    if df.empty:
        return message_figure()
    if df["percentile"].isna().all():
        return message_figure(f"DAIOE has no AI exposure score for {occupation}")

    fig = go.Figure(
        go.Bar(
            x=df["percentile"],
            y=df["domain"],
            orientation="h",
            marker={
                "color": df["percentile"],
                "colorscale": "Blues",
                "colorbar": {"title": "Percentile Rank"},
                "showscale": True,
                "cmin": 0,
                "cmax": 100,
            },
            customdata=df[["level_label", "level", "score"]],
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Percentile Rank: %{x:.0f}<br>"
                "Exposure Level: %{customdata[0]} (%{customdata[1]}/5)<br>"
                "Index Score: %{customdata[2]:.3f}<extra></extra>"
            ),
        ),
    )
    fig.update_layout(
        **BASE_LAYOUT,
        title=left_title(f"{occupation} Level of AI Exposure ({year})"),
        xaxis={"title": "Percentile Rank", "range": [0, 100]},
    )
    fig.update_xaxes(gridcolor=GRID_COLOR, zeroline=False)
    fig.update_yaxes(gridcolor=GRID_COLOR, zeroline=False)
    return fig


def build_exposure_radar(df: pd.DataFrame) -> go.Figure:
    """
    Build a radar chart of AI percentile ranks for several occupations.

    Occupations without a DAIOE score are named below the title, not drawn.

    Parameters
    ----------
    df : pd.DataFrame
        One row per occupation, with ``occupation`` and the percentile columns.

    Returns
    -------
    go.Figure
        The chart, or a message when there is nothing to draw.

    """
    if df.empty:
        return message_figure()
    unscored = df[AI_PCTL_COLS].isna().all(axis=1)
    note = "No AI exposure score: " + ", ".join(df.loc[unscored, "occupation"])
    if unscored.all():
        return message_figure(note)

    fig = go.Figure()
    corners = list(METRICS.values())
    for _, row in df[~unscored].iterrows():
        ranks = row[AI_PCTL_COLS].to_list()
        fig.add_trace(
            go.Scatterpolar(
                r=[*ranks, ranks[0]],
                theta=[*corners, corners[0]],
                fill="toself",
                name=row["occupation"],
                hovertemplate="%{theta}: %{r:.1f}<extra></extra>",
            ),
        )
    fig.update_layout(
        **BASE_LAYOUT,
        polar={
            "bgcolor": TRANSPARENT,
            "radialaxis": {"visible": True, "range": [0, 100]},
        },
        showlegend=True,
        legend=bottom_legend(-0.25),
    )
    if unscored.any():
        fig.update_layout(title=left_title(note))
    return fig
