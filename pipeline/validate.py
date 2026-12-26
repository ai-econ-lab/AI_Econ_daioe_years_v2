"""
validate.py.
------------
Gate for the yearly dataset the app deploys and publishes. The pipeline workflow
runs it before the new dataset replaces the one in data/. Exits non-zero listing
every failed check.

Usage:
    python pipeline/validate.py data/daioe_scb_years_processed.parquet
    python pipeline/validate.py NEW.parquet --previous DEPLOYED.parquet

Add --accept-revisions to allow large changes in employment already deployed.
"""

import argparse
import sys
from pathlib import Path

import polars as pl
import polars.selectors as cs

KEY = ["year", "level", "ssyk_code", "age", "sex"]
EXPECTED_LEVELS = {"SSYK1", "SSYK2", "SSYK3", "SSYK4"}
EXPECTED_SEXES = {"men", "women"}
EXPECTED_AGES = 10
# SCB reports ages 65-69 only from 2023; earlier years must not have the band.
LATE_AGE_BAND = "065-69"
LATE_AGE_BAND_FIRST_YEAR = 2023
EXPECTED_SSYK1_CODES = {str(i) for i in range(1, 10)}
FIRST_YEAR = 2014

# Plausibility bounds for the national total (persons, summed over the nine
# SSYK1 groups, all ages and both sexes). The series runs from about 3.9 to
# 5.0 million; a doubled or halved total falls outside.
TOTAL_EMPLOYMENT_BOUNDS = (3_000_000, 7_000_000)

# The military is excluded, so every SSYK1 group has a DAIOE score. A missing
# one means unscored occupations are propagating again.
GUARD_METRIC = "daioe_allapps_wavg"
CARRIED_FORWARD = "daioe_carried_forward"
REQUIRED = [*KEY, "occupation", "count", "weight_sum", GUARD_METRIC, CARRIED_FORWARD]

# Largest relative change in the employment of an SSYK3 group, in a year already
# deployed, that passes without a person accepting it.
MAX_REVISION = 0.10
# Failures that can affect many groups or columns name only the first few.
EXAMPLES = 5


def check_structure(df: pl.DataFrame) -> list[str]:
    """Check keys, dimensions and year coverage."""
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        return [f"missing required columns: {missing}"]

    failures = []
    duplicates = df.height - df.select(KEY).unique().height
    if duplicates:
        failures.append(f"{duplicates} duplicate rows on key {KEY}")

    levels = set(df["level"].unique())
    if levels != EXPECTED_LEVELS:
        failures.append(
            f"levels are {sorted(levels)}, expected {sorted(EXPECTED_LEVELS)}"
        )

    sexes = set(df["sex"].unique())
    if sexes != EXPECTED_SEXES:
        failures.append(f"sexes are {sorted(sexes)}, expected {sorted(EXPECTED_SEXES)}")

    ages = df["age"].n_unique()
    if ages != EXPECTED_AGES:
        failures.append(f"{ages} age bands, expected {EXPECTED_AGES}")

    codes = set(df.filter(pl.col("level") == "SSYK1")["ssyk_code"].unique())
    if codes != EXPECTED_SSYK1_CODES:
        failures.append(f"SSYK1 codes are {sorted(codes)}, expected 1-9")

    years = sorted(df["year"].unique())
    if years != list(range(years[0], years[-1] + 1)):
        failures.append(f"years are not contiguous: {years}")
    if years[0] != FIRST_YEAR:
        failures.append(f"first year is {years[0]}, expected {FIRST_YEAR}")

    late = pl.col("age") == LATE_AGE_BAND
    late_years = sorted(df.filter(late)["year"].unique())
    if late_years != [year for year in years if year >= LATE_AGE_BAND_FIRST_YEAR]:
        failures.append(
            f"ages {LATE_AGE_BAND} cover {late_years}, "
            f"expected every year from {LATE_AGE_BAND_FIRST_YEAR}"
        )
    for ages_in_part in (df.filter(~late), df.filter(late)):
        if ages_in_part.group_by("year").len()["len"].n_unique() > 1:
            failures.append("years do not all have the same number of rows")
    return failures


def check_totals(df: pl.DataFrame) -> list[str]:
    """Check that employment agrees with weight_sum and between the SSYK levels."""
    failures = []

    groups = df.with_columns(
        pl.col("count").sum().over("year", "level", "ssyk_code").alias("employment")
    )
    wrong = (
        groups.filter(pl.col("weight_sum").ne_missing(pl.col("employment")))
        .select("year", "level", "ssyk_code", "weight_sum", "employment")
        .unique()
        # SSYK4 first: it names the occupation behind mismatches in its groups.
        .sort("level", "year", "ssyk_code", descending=[True, False, False])
    )
    if wrong.height:
        examples = "; ".join(
            f"{level} {code} in {year}: weight_sum {weight}, employment {employment}"
            for year, level, code, weight, employment in wrong.head(EXAMPLES).rows()
        )
        failures.append(
            f"weight_sum differs from the summed count in {wrong.height} "
            f"occupation-years; either the counts are wrong or SCB has an "
            f"occupation that DAIOE lacks ({examples})"
        )

    totals = df.group_by("year", "level").agg(pl.col("count").sum())
    unequal = (
        totals.group_by("year")
        .agg(pl.col("count").n_unique().alias("totals"))
        .filter(pl.col("totals") > 1)
    )
    if unequal.height:
        failures.append(
            "the SSYK levels do not add up to the same employment in "
            f"{sorted(unequal['year'])}"
        )
    return failures


def check_values(df: pl.DataFrame) -> list[str]:
    """Check for NaN/inf, range violations, totals and the exposure null pattern."""
    failures = []

    for column in df.select(cs.float()).columns:
        bad = df.select(
            (pl.col(column).is_nan() | pl.col(column).is_infinite()).sum(),
        ).item()
        if bad:
            failures.append(f"{column}: {bad} NaN/inf values")

    if df["count"].null_count():
        failures.append(f"count: {df['count'].null_count()} null values")
    if (df["count"] < 0).any():
        failures.append("count has negative values")

    low, high = TOTAL_EMPLOYMENT_BOUNDS
    totals = (
        df.filter(pl.col("level") == "SSYK1")
        .group_by("year")
        .agg(pl.col("count").sum().alias("total"))
    )
    outside = totals.filter((pl.col("total") < low) | (pl.col("total") > high))
    if outside.height:
        worst = outside.sort("total")["total"].to_list()
        failures.append(
            f"{outside.height} years have a national total outside {low:,}-{high:,} "
            f"(range {worst[0]:,}-{worst[-1]:,})",
        )

    for column in df.select(cs.starts_with("pctl_")).columns:
        lo, hi = df[column].min(), df[column].max()
        if lo is not None and not (0 <= lo and hi <= 100):
            failures.append(f"{column}: outside 0-100 (min {lo}, max {hi})")

    for column in df.select(cs.ends_with("_Level_Exposure")).columns:
        lo, hi = df[column].min(), df[column].max()
        if lo is not None and not (1 <= lo and hi <= 5):
            failures.append(f"{column}: outside 1-5 (min {lo}, max {hi})")

    # A percentile and level exist exactly when the score does. A percentile
    # on a null score is how unscored occupations got ranked as most exposed.
    for wavg in df.select(cs.ends_with("_wavg") & cs.starts_with("daioe_")).columns:
        metric = wavg[len("daioe_") : -len("_wavg")]
        for derived in (f"pctl_daioe_{metric}_wavg", f"daioe_{metric}_Level_Exposure"):
            if derived not in df.columns:
                continue
            mismatch = df.select(
                (pl.col(wavg).is_null() != pl.col(derived).is_null()).sum(),
            ).item()
            if mismatch:
                failures.append(
                    f"{derived}: null pattern differs from {wavg} in {mismatch} rows",
                )

    unscored = df.filter(pl.col("level") == "SSYK1")[GUARD_METRIC].null_count()
    if unscored:
        failures.append(f"{GUARD_METRIC}: {unscored} SSYK1 rows have no score")

    return failures + check_totals(df)


def check_scores(df: pl.DataFrame, previous: pl.DataFrame) -> list[str]:
    """Check that no deployed score or observed DAIOE year has been lost."""
    failures = []

    scores = [
        column
        for column in previous.select(cs.starts_with("daioe_", "pctl_daioe_")).columns
        if column in df.columns and column != CARRIED_FORWARD
    ]
    matched = previous.select(*KEY, *scores).join(
        df.select(*KEY, *scores), on=KEY, suffix="_new"
    )
    counts = matched.select(
        (pl.col(score).is_not_null() & pl.col(f"{score}_new").is_null())
        .sum()
        .alias(score)
        for score in scores
    ).row(0, named=True)
    lost = [f"{score} ({rows} rows)" for score, rows in counts.items() if rows]
    if lost:
        more = len(lost) - EXAMPLES
        failures.append(
            f"{len(lost)} columns lack scores the deployed data have: "
            + ", ".join(lost[:EXAMPLES])
            + (f" and {more} more" if more > 0 else "")
        )

    observed = ~pl.col(CARRIED_FORWARD)
    last_year = df.filter(observed)["year"].max()
    deployed_last_year = previous.filter(observed)["year"].max()
    if last_year is None:
        failures.append("no year has observed DAIOE scores")
    elif last_year < deployed_last_year:
        failures.append(
            f"last observed DAIOE year {last_year} is older than the deployed "
            f"{deployed_last_year}"
        )
    return failures


def check_revisions(df: pl.DataFrame, previous: pl.DataFrame) -> list[str]:
    """Check that employment in the deployed years has not changed a lot."""
    deployed, new = (
        data.filter(pl.col("level") == "SSYK3")
        .group_by("year", "ssyk_code")
        .agg(pl.col("count").sum())
        for data in (previous, df)
    )
    revised = (
        deployed.filter(pl.col("count") > 0)
        .join(new, on=["year", "ssyk_code"], suffix="_new")
        .with_columns(
            ((pl.col("count_new") - pl.col("count")) / pl.col("count")).alias("change")
        )
        .filter(pl.col("change").abs() > MAX_REVISION)
        .sort(
            pl.col("change").abs(), "year", "ssyk_code", descending=[True, False, False]
        )
    )
    if revised.is_empty():
        return []
    largest = "; ".join(
        f"{code} in {year}: {old:,} to {revised_to:,} ({change:+.0%})"
        for year, code, old, revised_to, change in revised.head(EXAMPLES).rows()
    )
    message = (
        f"employment changed by more than {MAX_REVISION:.0%} in {revised.height} "
        f"SSYK3 group-years already deployed, largest first: {largest}. If SCB "
        'revised its figures, start the workflow "Update the data" by hand with '
        '"Accept revised employment" ticked (--accept-revisions)'
    )
    return [message]


def check_against_previous(
    df: pl.DataFrame, previous: pl.DataFrame, *, accept_revisions: bool = False
) -> list[str]:
    """
    Check the new dataset against the deployed one.

    Parameters
    ----------
    df : pl.DataFrame
        New dataset.
    previous : pl.DataFrame
        Dataset deployed now.
    accept_revisions : bool
        Whether to allow large changes in employment already deployed.

    Returns
    -------
    list[str]
        One message per failed check.
    """
    failures = []

    lost = sorted(set(previous.columns) - set(df.columns))
    if lost:
        failures.append(f"columns missing versus the deployed data: {lost}")
    # check_structure reports these; the comparisons below need them.
    if not set(REQUIRED) <= set(df.columns):
        return failures
    # Rows without employment may go, such as age bands SCB did not report.
    gone = previous.filter(pl.col("count") > 0).join(df, on=KEY, how="anti")
    if gone.height:
        failures.append(f"{gone.height} deployed rows with employment are missing")
    if df["year"].max() < previous["year"].max():
        failures.append(
            f"latest year {df['year'].max()} is older than the deployed "
            f"{previous['year'].max()}",
        )
    failures += check_scores(df, previous)
    if not accept_revisions:
        failures += check_revisions(df, previous)
    return failures


def main() -> None:
    """Validate a dataset and exit non-zero if any check fails."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("path", type=Path, help="parquet file to validate")
    parser.add_argument("--previous", type=Path, help="currently deployed parquet")
    parser.add_argument(
        "--accept-revisions",
        action="store_true",
        help="allow large changes in employment already deployed",
    )
    args = parser.parse_args()

    df = pl.read_parquet(args.path)
    failures = check_structure(df)
    if not failures:
        failures = check_values(df)
    if args.previous is not None:
        failures += check_against_previous(
            df,
            pl.read_parquet(args.previous),
            accept_revisions=args.accept_revisions,
        )

    if failures:
        print(f"FAILED: {len(failures)} check(s) on {args.path}")
        for failure in failures:
            print(f"  - {failure}")
        sys.exit(1)
    print(f"OK: {args.path} passed all checks ({df.height} rows)")


if __name__ == "__main__":
    main()
