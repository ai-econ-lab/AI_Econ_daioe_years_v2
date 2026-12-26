"""Tests for daioe.exposure."""

import polars as pl
import pytest

from daioe.exposure import (
    add_exposure_levels,
    aggregate_daioe_level,
    build_all_levels,
    merge_daioe_scb,
)


def scored(
    codes: list[str],
    scores: list[float | None],
    weights: list[int],
) -> pl.LazyFrame:
    """Build a one-year joined DAIOE and SCB frame with a single metric."""
    return pl.LazyFrame(
        {"code_4": codes, "daioe_x": scores, "total_count": weights},
        schema_overrides={"daioe_x": pl.Float64},
    ).with_columns(
        pl.lit(2014).alias("year"),
        *[pl.col("code_4").str.slice(0, n).alias(f"code_{n}") for n in (1, 2, 3)],
    )


def test_merge_daioe_scb_keeps_occupations_without_employment() -> None:
    """A DAIOE code missing from SCB stays, with a null weight."""
    daioe_lf = pl.LazyFrame({"year": [2014, 2014], "code_4": ["2511", "2512"]})
    scb_lf = pl.LazyFrame(
        {"year": [2014], "ssyk_code": ["2511"], "total_count": [10]},
    )

    out = merge_daioe_scb(daioe_lf, scb_lf).sort("code_4").collect()

    assert out["total_count"].to_list() == [10, None]


def test_merge_daioe_scb_rejects_a_repeated_occupation() -> None:
    """A repeated DAIOE code would count its employment twice, so it is an error."""
    daioe_lf = pl.LazyFrame({"year": [2014, 2014], "code_4": ["2511", "2511"]})
    scb_lf = pl.LazyFrame(
        {"year": [2014], "ssyk_code": ["2511"], "total_count": [10]},
    )

    with pytest.raises(pl.exceptions.ComputeError, match="1:1"):
        merge_daioe_scb(daioe_lf, scb_lf).collect()


def test_aggregate_computes_simple_and_weighted_means() -> None:
    """The weighted mean follows employment; the simple mean ignores it."""
    lf = scored(["2511", "2512"], [1.0, 3.0], [30, 10])

    row = aggregate_daioe_level(lf, "code_3", "SSYK3").collect().row(0, named=True)

    assert (row["level"], row["ssyk_code"], row["weight_sum"]) == ("SSYK3", "251", 40)
    assert row["daioe_x_avg"] == pytest.approx(2.0)
    assert row["daioe_x_wavg"] == pytest.approx(1.5)


def test_aggregate_ignores_the_weight_of_unscored_occupations() -> None:
    """An unscored occupation must not pull its group's weighted mean down."""
    lf = scored(["2511", "2512"], [2.0, None], [10, 90])

    row = aggregate_daioe_level(lf, "code_3", "SSYK3").collect().row(0, named=True)

    assert row["daioe_x_wavg"] == pytest.approx(2.0)


def test_unscored_occupation_gets_no_percentile_or_level() -> None:
    """An unscored occupation is left out of the ranking, not ranked highest."""
    lf = scored(["1111", "2511", "2512", "2513"], [None, 1.0, 2.0, 3.0], [1, 1, 1, 1])

    ranked = aggregate_daioe_level(lf, "code_4", "SSYK4")
    out = add_exposure_levels(ranked).sort("ssyk_code").collect()

    assert out["pctl_daioe_x_wavg"].to_list() == [None, 0.0, 50.0, 100.0]
    assert out["daioe_x_Level_Exposure"].to_list() == [None, 1, 3, 5]


def test_percentiles_are_ranked_within_each_year() -> None:
    """Each year has its own ranking from 0 to 100."""
    first = scored(["2511", "2512"], [1.0, 2.0], [1, 1])
    second = scored(["2511", "2512"], [9.0, 8.0], [1, 1]).with_columns(year=2015)
    lf = pl.concat([first, second], how="vertical_relaxed")

    out = aggregate_daioe_level(lf, "code_4", "SSYK4").sort("year", "ssyk_code")

    assert out.collect()["pctl_daioe_x_wavg"].to_list() == [0.0, 100.0, 100.0, 0.0]


def test_build_all_levels_stacks_the_four_ssyk_levels() -> None:
    """Each level holds its own codes, and total employment is the same in all."""
    lf = scored(["2511", "2512", "3111"], [1.0, 2.0, 3.0], [10, 20, 30])

    out = build_all_levels(lf).collect()

    codes = {
        level: out.filter(pl.col("level") == level)["ssyk_code"].to_list()
        for level in ("SSYK1", "SSYK2", "SSYK3", "SSYK4")
    }
    assert codes == {
        "SSYK1": ["2", "3"],
        "SSYK2": ["25", "31"],
        "SSYK3": ["251", "311"],
        "SSYK4": ["2511", "2512", "3111"],
    }
    totals = out.group_by("level").agg(pl.col("weight_sum").sum())
    assert totals["weight_sum"].to_list() == [60, 60, 60, 60]


def test_exposure_levels_include_the_upper_bound() -> None:
    """A percentile exactly on a boundary belongs to the lower level."""
    percentiles = [0.0, 20.0, 20.1, 40.0, 60.0, 80.0, 80.1, 100.0, None]
    lf = pl.LazyFrame({"pctl_daioe_x_wavg": percentiles})

    out = add_exposure_levels(lf).collect()

    levels = out["daioe_x_Level_Exposure"].to_list()
    assert levels == [1, 1, 2, 2, 3, 4, 5, 5, None]
