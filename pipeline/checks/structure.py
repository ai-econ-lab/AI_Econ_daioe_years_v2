"""Check that a dataset has the expected columns, groups and years."""

import polars as pl

from checks import KEY, REQUIRED

# Repeats values from the stages' config files on purpose, so this check does not
# share their mistakes.
EXPECTED_LEVELS = {"SSYK1", "SSYK2", "SSYK3", "SSYK4"}
EXPECTED_SEXES = {"men", "women"}
EXPECTED_SSYK1_CODES = {str(i) for i in range(1, 10)}
EXPECTED_AGES = 10
FIRST_YEAR = 2014
# SCB reports ages 65-69 only from 2023; earlier years must not have the band.
LATE_AGE_BAND = "065-69"
LATE_AGE_BAND_FIRST_YEAR = 2023


def check_structure(df: pl.DataFrame) -> list[str]:
    """Check columns, keys, groups and years."""
    missing = [column for column in REQUIRED if column not in df.columns]
    if missing:
        return [f"missing required columns: {missing}"]
    return check_groups(df) + check_years(df)


def check_groups(df: pl.DataFrame) -> list[str]:
    """Check for duplicate rows and for missing or unknown groups."""
    failures = []

    duplicates = df.height - df.select(KEY).unique().height
    if duplicates:
        failures.append(f"{duplicates} duplicate rows on key {KEY}")

    ssyk1_codes = df.filter(pl.col("level") == "SSYK1")["ssyk_code"]
    for name, column, expected in (
        ("levels", df["level"], EXPECTED_LEVELS),
        ("sexes", df["sex"], EXPECTED_SEXES),
        ("SSYK1 codes", ssyk1_codes, EXPECTED_SSYK1_CODES),
    ):
        found = set(column.unique())
        if found != expected:
            failures.append(f"{name} are {sorted(found)}, expected {sorted(expected)}")

    ages = df["age"].n_unique()
    if ages != EXPECTED_AGES:
        failures.append(f"{ages} age bands, expected {EXPECTED_AGES}")
    return failures


def check_years(df: pl.DataFrame) -> list[str]:
    """Check that no year is missing or incomplete, also for ages 65-69."""
    failures = []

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
