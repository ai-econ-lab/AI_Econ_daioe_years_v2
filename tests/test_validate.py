"""Tests for the dataset checks that run before publishing."""

import polars as pl
import pytest

from pipeline.validate import check_against_previous, check_structure
from src.data import DATA_DIR


@pytest.fixture(scope="module")
def dataset() -> pl.DataFrame:
    """Return the published dataset."""
    return pl.read_parquet(DATA_DIR / "daioe_scb_years_processed.parquet")


def test_published_dataset_passes(dataset: pl.DataFrame) -> None:
    """The dataset in the repository has the expected structure."""
    assert check_structure(dataset) == []


def test_ages_65_to_69_must_start_in_2023(dataset: pl.DataFrame) -> None:
    """The band may not appear earlier, nor be missing later."""
    oldest = pl.col("age") == "065-69"
    early = dataset.filter(oldest, pl.col("year") == 2023).with_columns(year=2022)
    too_early = pl.concat([dataset, early.cast(dataset.schema)])
    too_late = dataset.filter(~(oldest & (pl.col("year") == 2023)))
    assert any("065-69" in failure for failure in check_structure(too_early))
    assert any("065-69" in failure for failure in check_structure(too_late))


def test_incomplete_year_fails(dataset: pl.DataFrame) -> None:
    """A year with a missing row is reported, for either set of age bands."""
    for age in ("16-24", "065-69"):
        row = dataset.with_row_index().filter(
            pl.col("age") == age, pl.col("year") == 2024
        )["index"][0]
        shorter = dataset.with_row_index().filter(pl.col("index") != row)
        assert any("number of rows" in f for f in check_structure(shorter))


def test_only_lost_employment_counts_as_a_loss(dataset: pl.DataFrame) -> None:
    """Rows without employment may be dropped; rows with employment may not."""
    employed = pl.col("count") > 0
    assert check_against_previous(dataset.filter(employed), dataset) == []
    shorter = dataset.filter(employed).slice(1)
    assert check_against_previous(shorter, dataset) == [
        "1 deployed rows with employment are missing"
    ]
