"""Compare a new dataset with the deployed one, for validate.py."""

import polars as pl
import polars.selectors as cs

# validate.py uses these too.
KEY = ["year", "level", "ssyk_code", "age", "sex"]
# The military is excluded, so every SSYK1 group has a DAIOE score. A missing
# one means unscored occupations are propagating again.
GUARD_METRIC = "daioe_allapps_wavg"
CARRIED_FORWARD = "daioe_carried_forward"
REQUIRED = [*KEY, "occupation", "count", "weight_sum", GUARD_METRIC, CARRIED_FORWARD]
# Failures that can affect many groups or columns name only the first few.
EXAMPLES = 5

# Largest relative change in the employment of an SSYK3 group, in a year already
# deployed, that passes without a person accepting it.
MAX_REVISION = 0.10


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
