"""Tests for daioe.daioe."""

import polars as pl
from polars.testing import assert_frame_equal

from daioe.daioe import (
    derive_ssyk_levels,
    extend_daioe_years,
    flag_carried_forward,
)


def test_derive_ssyk_levels_splits_codes_and_drops_early_years() -> None:
    """Codes are cut to 1-4 digits and years before SSYK 2012 are removed."""
    daioe_lf = pl.LazyFrame(
        {
            "ssyk2012_4": ["2511 Analysts", "2511 Analysts"],
            "ssyk2012_1": ["2", "2"],
            "year": [2013, 2014],
            "daioe_genai": [1.0, 2.0],
        },
    )

    expected = pl.DataFrame(
        {
            "year": [2014],
            "daioe_genai": [2.0],
            "code_1": ["2"],
            "code_2": ["25"],
            "code_3": ["251"],
            "code_4": ["2511"],
        },
    )
    assert_frame_equal(derive_ssyk_levels(daioe_lf).collect(), expected)


def test_derive_ssyk_levels_turns_nan_scores_into_null() -> None:
    """Unscored occupations arrive as NaN and must leave as null."""
    daioe_lf = pl.LazyFrame(
        {
            "ssyk2012_4": ["1111 Legislators"],
            "year": [2014],
            "daioe_genai": [float("nan")],
        },
    )

    assert derive_ssyk_levels(daioe_lf).collect()["daioe_genai"].to_list() == [None]


def test_extend_daioe_years_repeats_last_year_up_to_scb() -> None:
    """Years only SCB has are filled with the latest DAIOE scores."""
    daioe_lf = pl.LazyFrame(
        {"year": [2022, 2023], "code_4": ["2511", "2511"], "daioe_genai": [1.0, 2.0]},
    )
    scb_lf = pl.LazyFrame({"year": [2022, 2025]})

    out = extend_daioe_years(daioe_lf, scb_lf).sort("year").collect()

    assert out["year"].to_list() == [2022, 2023, 2024, 2025]
    assert out["daioe_genai"].to_list() == [1.0, 2.0, 2.0, 2.0]


def test_extend_daioe_years_is_unchanged_when_scb_is_not_ahead() -> None:
    """Nothing is added when DAIOE already covers the latest SCB year."""
    daioe_lf = pl.LazyFrame({"year": [2022, 2023], "daioe_genai": [1.0, 2.0]})

    out = extend_daioe_years(daioe_lf, pl.LazyFrame({"year": [2023]}))

    assert_frame_equal(out.collect(), daioe_lf.collect())


def test_flag_carried_forward_marks_only_copied_years() -> None:
    """Years after the last observed DAIOE year are flagged."""
    observed = pl.LazyFrame({"year": [2022, 2023]})
    levels = pl.LazyFrame({"year": [2022, 2023, 2024]})

    out = flag_carried_forward(levels, observed).collect()

    assert out["daioe_carried_forward"].to_list() == [False, False, True]
