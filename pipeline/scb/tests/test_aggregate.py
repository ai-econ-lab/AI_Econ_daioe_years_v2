"""Tests for src.aggregate."""

import polars as pl
import pytest

from src.aggregate import add_names, aggregate_levels, load_names
from src.config import NAMES_PATH


@pytest.fixture
def merged() -> pl.DataFrame:
    """Employment for three 4-digit occupations in one year."""
    return pl.DataFrame(
        {
            "code": ["2511", "2512", "3111"],
            "age": ["25-29"] * 3,
            "sex": ["men"] * 3,
            "year": [2014] * 3,
            "count": [10, 20, 5],
        },
    )


def test_aggregate_levels_sums_by_code_prefix(merged: pl.DataFrame) -> None:
    """Every level holds the same total, split by shorter codes."""
    out = aggregate_levels(merged)

    counts = {
        (level, code): count
        for level, code, count in out.select("level", "ssyk_code", "count").iter_rows()
    }
    assert counts == {
        ("SSYK4", "2511"): 10,
        ("SSYK4", "2512"): 20,
        ("SSYK4", "3111"): 5,
        ("SSYK3", "251"): 30,
        ("SSYK3", "311"): 5,
        ("SSYK2", "25"): 30,
        ("SSYK2", "31"): 5,
        ("SSYK1", "2"): 30,
        ("SSYK1", "3"): 5,
    }


def test_aggregate_levels_keeps_age_sex_and_year_apart(merged: pl.DataFrame) -> None:
    """Groups are only added up within the same age, sex and year."""
    other = merged.head(1)
    rows = [
        other,
        other.with_columns(age=pl.lit("30-34")),
        other.with_columns(sex=pl.lit("women")),
        other.with_columns(year=pl.lit(2015, dtype=pl.Int64)),
    ]

    out = aggregate_levels(pl.concat(rows)).filter(pl.col("level") == "SSYK1")

    assert out["count"].to_list() == [10, 10, 10, 10]


def test_add_names_labels_and_sorts_rows(merged: pl.DataFrame) -> None:
    """Each code gets its name, and rows follow the fixed order."""
    names = pl.DataFrame({"code": ["2", "3"], "name": ["Advanced", "Higher"]})
    levels = aggregate_levels(merged).filter(pl.col("level") == "SSYK1")

    out = add_names(levels.sort("ssyk_code", descending=True), names)

    assert out.select("ssyk_code", "occupation").rows() == [
        ("2", "Advanced"),
        ("3", "Higher"),
    ]


def test_add_names_reports_codes_without_a_name(merged: pl.DataFrame) -> None:
    """A code missing from the names file is an error, not an empty name."""
    names = pl.DataFrame({"code": ["2"], "name": ["Advanced"]})
    levels = aggregate_levels(merged).filter(pl.col("level") == "SSYK1")

    with pytest.raises(ValueError, match="3"):
        add_names(levels, names)


def test_names_file_has_one_name_per_code_and_all_parents() -> None:
    """The real names file is complete at every SSYK level."""
    names = load_names(NAMES_PATH)
    codes = set(names["code"])

    assert names.columns == ["code", "name"]
    assert names.height == len(codes)
    assert names["name"].null_count() == 0
    assert names["name"].equals(names["name"].str.strip_chars())
    assert {code[:digits] for code in codes for digits in (1, 2, 3)} <= codes
