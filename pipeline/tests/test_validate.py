"""Tests for the dataset checks that run before publishing."""

import sys
from pathlib import Path

import polars as pl
import pytest

from checks.previous import check_against_previous, check_revisions
from checks.structure import check_structure
from checks.values import check_values
from validate import main

# The app's data folder in the repository root.
DATA_DIR: Path = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture(scope="module")
def dataset() -> pl.DataFrame:
    """Return the published dataset."""
    return pl.read_parquet(DATA_DIR / "daioe_scb_years_processed.parquet")


def test_published_dataset_passes(dataset: pl.DataFrame) -> None:
    """The dataset in the repository passes every check, also against itself."""
    assert check_structure(dataset) == []
    assert check_values(dataset) == []
    assert check_against_previous(dataset, dataset) == []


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


@pytest.mark.parametrize("column", ["weight_sum", "daioe_carried_forward"])
def test_missing_required_column_fails(dataset: pl.DataFrame, column: str) -> None:
    """Both checks report a missing column instead of crashing on it."""
    shorter = dataset.drop(column)
    assert check_structure(shorter) == [f"missing required columns: ['{column}']"]
    assert check_against_previous(shorter, dataset) == [
        f"columns missing versus the deployed data: ['{column}']"
    ]


def test_weight_sum_must_equal_employment(dataset: pl.DataFrame) -> None:
    """A doubled weight_sum fails, and so does a missing one."""
    doubled = dataset.with_columns(pl.col("weight_sum") * 2)
    occupation = (pl.col("ssyk_code") == "2512") & (pl.col("year") == 2020)
    unmatched = dataset.with_columns(
        pl.when(~occupation).then("weight_sum").alias("weight_sum")
    )
    assert any("weight_sum differs" in failure for failure in check_values(doubled))
    [failure] = check_values(unmatched)
    assert "in 1 occupation-years" in failure
    assert "SSYK4 2512 in 2020: weight_sum None" in failure


def test_levels_must_have_the_same_total(dataset: pl.DataFrame) -> None:
    """Doubled counts for some occupations at one level are reported by year."""
    some = pl.col("ssyk_code").is_in(["2512", "5321"]) & (pl.col("year") == 2020)
    doubled = dataset.with_columns(
        pl.when(some).then(pl.col(column) * 2).otherwise(column).alias(column)
        for column in ("count", "weight_sum")
    )
    assert check_values(doubled) == [
        "the SSYK levels do not add up to the same employment in [2020]"
    ]


def test_lost_scores_fail(dataset: pl.DataFrame) -> None:
    """Scores may not disappear, even when all columns of a metric agree."""
    kept = (pl.col("level") != "SSYK4") | (pl.col("ssyk_code") == "2512")
    scores = [
        column
        for column in dataset.columns
        if "daioe_" in column and column != "daioe_carried_forward"
    ]
    nulled = dataset.with_columns(pl.when(kept).then(pl.col(scores)).name.keep())
    assert check_values(nulled) == []
    [failure] = check_against_previous(nulled, dataset)
    assert failure.startswith(f"{len(scores)} columns lack scores")

    one = dataset.with_columns(
        pl.when(kept).then("daioe_genai_avg").alias("daioe_genai_avg")
    )
    [failure] = check_against_previous(one, dataset)
    assert failure.startswith("1 columns lack scores")
    assert "daioe_genai_avg (" in failure


def test_new_scores_pass(dataset: pl.DataFrame) -> None:
    """Scores that the deployed data lack may appear."""
    fewer = dataset.with_columns(pl.lit(None, pl.Float64).alias("daioe_genai_avg"))
    assert check_against_previous(dataset, fewer) == []


def test_last_observed_year_may_not_go_back(dataset: pl.DataFrame) -> None:
    """Fewer observed DAIOE years than deployed fail, and so do none at all."""
    observed = dataset.filter(~pl.col("daioe_carried_forward"))["year"].max()
    for first_carried, message in (
        (2015, f"last observed DAIOE year 2014 is older than the deployed {observed}"),
        (2014, "no year has observed DAIOE scores"),
    ):
        carried = dataset.with_columns(
            (pl.col("year") >= first_carried).alias("daioe_carried_forward")
        )
        assert check_against_previous(carried, dataset) == [message]


def revise(dataset: pl.DataFrame, factor: float) -> pl.DataFrame:
    """Return the dataset with SSYK3 group 251 multiplied by a factor in 2020."""
    group = (pl.col("ssyk_code") == "251") & (pl.col("year") == 2020)
    revised = (pl.col("count") * factor).round().cast(pl.Int64)
    return dataset.with_columns(
        pl.when(group).then(revised).otherwise("count").alias("count")
    )


def test_large_revisions_need_acceptance(dataset: pl.DataFrame) -> None:
    """A change above 10% fails in either direction unless it is accepted."""
    for factor, change in ((2, "+100%"), (0.8, "-20%")):
        revised = revise(dataset, factor)
        [failure] = check_against_previous(revised, dataset)
        assert "in 1 SSYK3 group-years" in failure
        assert "251 in 2020" in failure
        assert change in failure
        assert check_against_previous(revised, dataset, accept_revisions=True) == []
    assert check_against_previous(revise(dataset, 1.05), dataset) == []


def test_small_groups_may_be_revised(dataset: pl.DataFrame) -> None:
    """A group is checked from 200 deployed people, whatever the new count is."""
    in_group = (pl.col("level") == "SSYK3") & (pl.col("ssyk_code") == "323")
    group = dataset.filter(in_group, pl.col("year") == 2014)
    for people, failures in ((199, 0), (200, 1)):
        # One row holds the whole group, so its size is exact.
        deployed = group.head(1).with_columns(count=pl.lit(people, pl.Int64))
        revised = deployed.with_columns(pl.col("count") * 2)
        assert len(check_revisions(revised, deployed)) == failures


def test_accepting_revisions_skips_nothing_else(dataset: pl.DataFrame) -> None:
    """The other comparisons still run when revisions are accepted."""
    broken = revise(dataset, 2).with_columns(daioe_carried_forward=True)
    assert check_against_previous(broken, dataset, accept_revisions=True) == [
        "no year has observed DAIOE scores"
    ]


def test_command_line_accepts_revisions(
    dataset: pl.DataFrame, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The flag decides whether a consistently revised dataset passes."""
    doubled = pl.col("ssyk_code").str.starts_with("9") & (pl.col("year") == 2020)
    dataset.write_parquet(tmp_path / "old.parquet")
    dataset.with_columns(
        pl.when(doubled).then(pl.col(column) * 2).otherwise(column).alias(column)
        for column in ("count", "weight_sum")
    ).write_parquet(tmp_path / "new.parquet")

    command = ["validate.py", f"{tmp_path}/new.parquet"]
    command += ["--previous", f"{tmp_path}/old.parquet"]
    monkeypatch.setattr(sys, "argv", command)
    with pytest.raises(SystemExit) as stopped:
        main()
    assert stopped.value.code == 1

    monkeypatch.setattr(sys, "argv", [*command, "--accept-revisions"])
    main()
