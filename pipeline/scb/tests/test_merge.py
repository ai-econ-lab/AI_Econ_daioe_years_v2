"""Tests for src.merge."""

import polars as pl

from src.merge import merge_tables


def table(counts: dict[int, int]) -> pl.DataFrame:
    """Build one occupation's table from counts by year."""
    return pl.DataFrame({"year": list(counts), "count": list(counts.values())}).select(
        pl.lit("2511").alias("code"),
        pl.lit("Analysts").alias("occupation"),
        pl.lit("25-29").alias("age"),
        pl.lit("men").alias("sex"),
        "year",
        "count",
    )


def test_merge_keeps_the_newest_value_for_overlapping_years() -> None:
    """The first table wins where years overlap, whether higher or lower."""
    newest = table({2020: 50, 2021: 10})
    older = table({2019: 1, 2020: 20, 2021: 30})

    out = merge_tables([newest, older])

    assert dict(out.select("year", "count").iter_rows()) == {
        2019: 1,
        2020: 50,
        2021: 10,
    }
    assert out.columns == newest.columns


def test_merge_keeps_every_year_of_separate_tables() -> None:
    """Tables without overlap are stacked and sorted by year."""
    out = merge_tables([table({2016: 3}), table({2014: 1, 2015: 2})])

    assert out["year"].to_list() == [2014, 2015, 2016]
