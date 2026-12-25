"""Tests for the charts."""

import pandas as pd

from src.charts import build_change_chart, build_count_chart
from src.constants import AI_PCTL_COLS
from src.exposure_charts import build_exposure_bar, build_exposure_radar


def _trend() -> pd.DataFrame:
    """Return two years of one series, the first without a change."""
    return pd.DataFrame(
        {
            "year": [2023, 2024],
            "series": ["Young", "Young"],
            "count": [100, 150],
            "pct_chg_1y": [None, 50.0],
        },
    )


def _exposure(percentile: float | None) -> pd.DataFrame:
    """Return one AI sub-domain with the given percentile."""
    return pd.DataFrame(
        {
            "domain": ["Translation"],
            "score": [percentile],
            "level": [3],
            "level_label": ["Medium"],
            "percentile": [percentile],
        },
    )


def _ranks(**scores: float | None) -> pd.DataFrame:
    """Return percentile ranks for occupations, the same in every sub-domain."""
    rows = [
        {"occupation": name} | dict.fromkeys(AI_PCTL_COLS, score)
        for name, score in scores.items()
    ]
    return pd.DataFrame(rows).astype(dict.fromkeys(AI_PCTL_COLS, float))


def test_line_charts_show_their_own_column() -> None:
    """One chart draws the change, the other the count."""
    change = build_change_chart(_trend(), "series", "Title")
    count = build_count_chart(_trend(), "Cooks")
    assert change.data[0].y[1] == 50
    assert list(count.data[0].y) == [100, 150]
    assert list(count.data[0].customdata[:, 1]) == ["N/A", "50.0%"]


def test_empty_data_gives_a_message() -> None:
    """Every chart explains that there is nothing to draw."""
    empty = pd.DataFrame()
    for figure in (
        build_change_chart(empty, "series", "Title"),
        build_count_chart(empty, "Cooks"),
        build_exposure_bar(empty, "Cooks", 2024),
        build_exposure_radar(empty),
    ):
        assert not figure.data
        assert figure.layout.annotations[0].text


def test_bar_does_not_draw_a_missing_score_as_zero() -> None:
    """An occupation without scores gets a message that names it."""
    assert build_exposure_bar(_exposure(40.0), "Cooks", 2024).data[0].x[0] == 40
    figure = build_exposure_bar(_exposure(None), "Kings", 2024)
    assert not figure.data
    assert "Kings" in figure.layout.annotations[0].text


def test_radar_names_occupations_without_scores() -> None:
    """Scored occupations are drawn as closed shapes, the others are named."""
    figure = build_exposure_radar(_ranks(Cooks=40.0, Kings=None))
    assert [trace.name for trace in figure.data] == ["Cooks"]
    assert len(figure.data[0].r) == len(AI_PCTL_COLS) + 1
    assert "Kings" in figure.layout.title.text
    assert not build_exposure_radar(_ranks(Kings=None)).data
