"""Tests for daioe.employment."""

import polars as pl
import pytest

from daioe.config import AGE_MAP
from daioe.employment import (
    add_age_groups,
    build_scb_ssyk4,
    compute_changes,
    drop_unreported_ages,
)


def yearly_counts(
    counts: list[int],
    sex: str = "men",
    age: str = "25-29",
    start: int = 2014,
) -> pl.LazyFrame:
    """Build one occupation's yearly counts from a start year."""
    return pl.LazyFrame({"count": counts}).select(
        pl.lit("SSYK4").alias("level"),
        pl.lit("2511").alias("ssyk_code"),
        pl.lit(age).alias("age"),
        pl.lit(sex).alias("sex"),
        pl.int_range(start, start + len(counts)).alias("year"),
        "count",
    )


def test_build_scb_ssyk4_sums_age_and_sex_for_four_digit_codes() -> None:
    """Only 4-digit codes are kept, summed over age and sex."""
    scb_lf = pl.LazyFrame(
        {
            "year": [2014, 2014, 2014],
            "ssyk_code": ["2511", "2511", "251"],
            "count": [10, 5, 99],
        },
    )

    assert build_scb_ssyk4(scb_lf).collect().rows() == [(2014, "2511", 15)]


def test_add_age_groups_labels_every_scb_age_band() -> None:
    """All ten SCB bands map to a label, and ages 50 and over share one."""
    out = add_age_groups(pl.LazyFrame({"age": list(AGE_MAP)})).collect()

    assert out["age_group"].to_list() == list(AGE_MAP.values())
    senior = out.filter(pl.col("age_group") == "Senior (50+)")["age"].to_list()
    assert senior == ["50-54", "55-59", "60-64", "065-69"]


def test_compute_changes_compares_with_1_3_and_5_years_earlier() -> None:
    """The latest year is compared with the right earlier years."""
    changes = compute_changes(yearly_counts([100, 110, 120, 150, 160, 200]))

    latest = changes.filter(pl.col("year") == 2019).collect().row(0, named=True)

    assert (latest["chg_1y"], latest["chg_3y"], latest["chg_5y"]) == (40, 80, 100)
    assert latest["pct_chg_1y"] == pytest.approx(25.0)
    assert latest["pct_chg_3y"] == pytest.approx(200 / 3)
    assert latest["pct_chg_5y"] == pytest.approx(100.0)


def test_compute_changes_is_null_without_enough_history() -> None:
    """The first years have nothing to compare with."""
    out = compute_changes(yearly_counts([100, 110])).sort("year").collect()

    assert out["chg_1y"].to_list() == [None, 10]
    assert out["chg_3y"].to_list() == [None, None]


def test_compute_changes_keeps_groups_separate() -> None:
    """One group's first year is never compared with another group's last."""
    counts = pl.concat([yearly_counts([100, 110]), yearly_counts([500, 400], "women")])

    out = compute_changes(counts).sort("sex", "year").collect()

    assert out["chg_1y"].to_list() == [None, 10, None, -100]


def test_add_age_groups_rejects_an_unknown_age_band() -> None:
    """A new or renamed SCB band raises an error instead of passing through."""
    with pytest.raises(pl.exceptions.InvalidOperationError):
        add_age_groups(pl.LazyFrame({"age": ["70-74"]})).collect()


def test_compute_changes_from_zero_has_a_change_but_no_percentage() -> None:
    """Growth from a real zero counts as jobs, but has no percentage."""
    out = compute_changes(yearly_counts([0, 40])).sort("year").collect()

    assert out["chg_1y"].to_list() == [None, 40]
    assert out["pct_chg_1y"].to_list() == [None, None]


def test_ages_65_to_69_start_in_their_first_reported_year() -> None:
    """Earlier rows are dropped, so the first reported year is not job growth."""
    oldest = yearly_counts([0, 0, 50, 60], age="065-69", start=2021)
    other = yearly_counts([0, 5], start=2021)

    kept = drop_unreported_ages(pl.concat([oldest, other]))
    out = compute_changes(kept).sort("age", "year").collect()

    assert out.select("age", "year", "chg_1y", "chg_3y").rows() == [
        ("065-69", 2023, None, None),
        ("065-69", 2024, 10, None),
        ("25-29", 2021, None, None),
        ("25-29", 2022, 5, None),
    ]
