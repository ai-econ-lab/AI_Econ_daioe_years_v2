"""Tests for daioe.output."""

import polars as pl
import pytest

from daioe.employment import compute_changes
from daioe.output import build_final_merge, build_processed


@pytest.fixture
def scb_lf() -> pl.LazyFrame:
    """Two years of employment for one occupation."""
    return pl.LazyFrame(
        {
            "level": ["SSYK4", "SSYK4"],
            "ssyk_code": ["2511", "2511"],
            "age": ["25-29", "25-29"],
            "sex": ["men", "men"],
            "year": [2014, 2015],
            "count": [10, 15],
            "occupation": ["Analysts", "Analysts"],
            "age_group": ["Early Career 2 (25-29)"] * 2,
        },
    )


@pytest.fixture
def daioe_levels() -> pl.LazyFrame:
    """Aggregated scores that cover 2014 only."""
    return pl.LazyFrame(
        {
            "year": [2014],
            "ssyk_code": ["2511"],
            "level": ["SSYK4"],
            "weight_sum": [10],
            "daioe_x_wavg": [1.5],
        },
    )


def test_final_merge_keeps_every_scb_row(
    scb_lf: pl.LazyFrame,
    daioe_levels: pl.LazyFrame,
) -> None:
    """SCB rows without a score stay in the data with a null score."""
    out = build_final_merge(scb_lf, daioe_levels).sort("year").collect()

    assert out["count"].to_list() == [10, 15]
    assert out["daioe_x_wavg"].to_list() == [1.5, None]


def test_final_merge_rejects_duplicate_scores(
    scb_lf: pl.LazyFrame,
    daioe_levels: pl.LazyFrame,
) -> None:
    """Duplicate score rows raise an error instead of duplicating employment."""
    duplicated = pl.concat([daioe_levels, daioe_levels])

    with pytest.raises(pl.exceptions.ComputeError):
        build_final_merge(scb_lf, duplicated).collect()


def test_build_processed_adds_changes_newest_first(
    scb_lf: pl.LazyFrame,
    daioe_levels: pl.LazyFrame,
) -> None:
    """Rows are kept, sorted newest first, with score columns at the end."""
    final_lf = build_final_merge(scb_lf, daioe_levels)

    out = build_processed(final_lf, compute_changes(final_lf)).collect()

    assert out["year"].to_list() == [2015, 2014]
    assert out["chg_1y"].to_list() == [5, None]
    assert out.columns[:4] == ["year", "level", "ssyk_code", "occupation"]
    assert out.columns[-1] == "daioe_x_wavg"


def test_build_processed_rejects_duplicate_changes(
    scb_lf: pl.LazyFrame,
    daioe_levels: pl.LazyFrame,
) -> None:
    """Duplicate change rows raise an error instead of duplicating employment."""
    final_lf = build_final_merge(scb_lf, daioe_levels)
    changes_lf = compute_changes(final_lf)

    with pytest.raises(pl.exceptions.ComputeError):
        build_processed(final_lf, pl.concat([changes_lf, changes_lf])).collect()
