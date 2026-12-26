"""Check that the values in a dataset are possible and agree with each other."""

import polars as pl
import polars.selectors as cs

from checks import EXAMPLES, GUARD_METRIC

# Plausibility bounds for the national total (persons, summed over the nine
# SSYK1 groups, all ages and both sexes). The series runs from about 3.9 to
# 5.0 million; a doubled or halved total falls outside.
TOTAL_EMPLOYMENT_BOUNDS = (3_000_000, 7_000_000)


def check_values(df: pl.DataFrame) -> list[str]:
    """Check employment, value ranges, missing scores and totals."""
    return (
        check_ranges(df)
        + check_employment(df)
        + check_missing_scores(df)
        + check_totals(df)
    )


def check_ranges(df: pl.DataFrame) -> list[str]:
    """Check for NaN/inf, and for percentiles and levels outside their range."""
    failures = []

    for column in df.select(cs.float()):
        bad = (column.is_nan() | column.is_infinite()).sum()
        if bad:
            failures.append(f"{column.name}: {bad} NaN/inf values")

    for columns, low, high in (
        (cs.starts_with("pctl_"), 0, 100),
        (cs.ends_with("_Level_Exposure"), 1, 5),
    ):
        for column in df.select(columns):
            lo, hi = column.min(), column.max()
            if lo is not None and not (low <= lo and hi <= high):
                failures.append(
                    f"{column.name}: outside {low}-{high} (min {lo}, max {hi})"
                )
    return failures


def check_employment(df: pl.DataFrame) -> list[str]:
    """Check for missing or negative counts and an implausible national total."""
    failures = []

    if df["count"].null_count():
        failures.append(f"count: {df['count'].null_count()} null values")
    if (df["count"] < 0).any():
        failures.append("count has negative values")

    low, high = TOTAL_EMPLOYMENT_BOUNDS
    totals = (
        df.filter(pl.col("level") == "SSYK1")
        .group_by("year")
        .agg(pl.col("count").sum())
    )["count"]
    outside = totals.filter((totals < low) | (totals > high))
    if len(outside):
        failures.append(
            f"{len(outside)} years have a national total outside {low:,}-{high:,} "
            f"(range {outside.min():,}-{outside.max():,})"
        )
    return failures


def check_missing_scores(df: pl.DataFrame) -> list[str]:
    """Check that percentiles and levels are missing exactly when scores are."""
    failures = []

    # A percentile on a null score is how unscored occupations got ranked as
    # most exposed.
    for wavg in df.select(cs.ends_with("_wavg") & cs.starts_with("daioe_")).columns:
        level = wavg.removesuffix("_wavg") + "_Level_Exposure"
        for derived in (f"pctl_{wavg}", level):
            if derived not in df.columns:
                continue
            mismatch = (df[wavg].is_null() != df[derived].is_null()).sum()
            if mismatch:
                failures.append(
                    f"{derived}: null pattern differs from {wavg} in {mismatch} rows"
                )

    unscored = df.filter(pl.col("level") == "SSYK1")[GUARD_METRIC].null_count()
    if unscored:
        failures.append(f"{GUARD_METRIC}: {unscored} SSYK1 rows have no score")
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
