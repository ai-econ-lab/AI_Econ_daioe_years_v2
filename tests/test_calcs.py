"""Tests for the employment and exposure queries."""

import polars as pl
import pytest

from src.calcs import (
    get_compare_all,
    get_occ_core,
    get_occ_employment_by_age,
    sum_employment,
)
from src.constants import AI_LEVEL_COLS, AI_PCTL_COLS, AI_WAVG_COLS


@pytest.fixture
def lf() -> pl.LazyFrame:
    """Two occupations, one without AI scores, for two sexes and two years."""
    rows = [
        # level, occupation, year, sex, age_group, count, change, score
        ("SSYK4", "Cooks", 2023, "men", "Young", 100, None, 1.0),
        ("SSYK4", "Cooks", 2023, "women", "Young", 50, None, 1.0),
        ("SSYK4", "Cooks", 2024, "men", "Young", 150, 50, 1.0),
        ("SSYK4", "Cooks", 2024, "women", "Young", 60, 10, 1.0),
        ("SSYK4", "Cooks", 2024, "men", "Old", 40, -10, 1.0),
        ("SSYK3", "Cooks", 2024, "men", "Young", 999, 9, 5.0),
        ("SSYK4", "Kings", 2024, "men", "Old", 7, 7, None),
    ]
    names = ["level", "occupation", "year", "sex", "age_group", "count", "chg_1y"]
    df = pl.DataFrame(rows, schema=[*names, "score"], orient="row")
    return df.with_columns(
        *[pl.col("chg_1y").alias(f"chg_{lag}y") for lag in (3, 5)],
        *[pl.col("score").alias(c) for c in AI_WAVG_COLS + AI_PCTL_COLS],
        *[pl.col("score").cast(pl.Int64).alias(c) for c in AI_LEVEL_COLS],
    ).lazy()


def test_percent_change_uses_summed_counts(lf: pl.LazyFrame) -> None:
    """A group's change is relative to its earlier total."""
    young = lf.filter(pl.col("age_group") == "Young", pl.col("level") == "SSYK4")
    result = sum_employment(young, ["year"]).collect()
    assert result["count"].to_list() == [150, 210]
    assert result["chg_1y"].to_list() == [None, 60]
    assert result["pct_chg_1y"].to_list() == [None, 40.0]


def test_percent_change_from_zero_is_null(lf: pl.LazyFrame) -> None:
    """Growth from zero has no percentage."""
    kings = lf.filter(pl.col("occupation") == "Kings")
    assert sum_employment(kings, ["year"]).collect()["pct_chg_1y"].item() is None


def test_occ_core(lf: pl.LazyFrame) -> None:
    """The summary covers all ages and sexes at the selected level only."""
    summary, exposure = get_occ_core(lf, "SSYK4", "Cooks", 2024)
    assert summary["employment"] == 250
    assert summary["pct_5y"] == pytest.approx(25)
    assert exposure.height == len(AI_WAVG_COLS)
    assert exposure["level_label"].unique().to_list() == ["Very Low"]


def test_occ_core_without_data(lf: pl.LazyFrame) -> None:
    """A year without data gives no summary; no score gives nulls, not zeros."""
    summary, exposure = get_occ_core(lf, "SSYK4", "Kings", 2023)
    assert summary is None
    assert exposure.is_empty()
    exposure = get_occ_core(lf, "SSYK4", "Kings", 2024)[1]
    assert exposure["percentile"].null_count() == len(AI_WAVG_COLS)


def test_employment_by_age(lf: pl.LazyFrame) -> None:
    """Each age group is a series; chosen sexes are added next to the total."""
    args = (lf, "SSYK4", "Cooks", (2024, 2024), ["Young", "Old"])
    total = get_occ_employment_by_age(*args)
    assert total.select("series", "count").rows() == [("Old", 40), ("Young", 210)]
    by_sex = get_occ_employment_by_age(*args, ("women",))
    assert dict(by_sex.select("series", "count").iter_rows()) == {
        "Young (All)": 210,
        "Old (All)": 40,
        "Young (Women)": 60,
    }


def test_compare_all(lf: pl.LazyFrame) -> None:
    """Occupations stay apart by level, and ages do not affect AI exposure."""
    pairs = [("SSYK4", "Cooks"), ("SSYK3", "Cooks"), ("SSYK4", "Kings")]
    trend, summary, radar = get_compare_all(lf, pairs, ["Young"], 2024)
    assert summary.select("level", "count").rows() == [("SSYK3", 999), ("SSYK4", 210)]
    assert trend.height == 3
    assert radar.select("level", "occupation").rows() == [
        ("SSYK3", "Cooks"),
        ("SSYK4", "Cooks"),
        ("SSYK4", "Kings"),
    ]
