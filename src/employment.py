"""Prepare SCB employment: SSYK4 weights, age groups and changes."""

import polars as pl

from src.config import (
    AGE_MAP,
    OLDEST_AGE_BAND,
    OLDEST_AGE_BAND_FIRST_YEAR,
    SSYK4_CODE_LEN,
)


def build_scb_ssyk4(scb_lf: pl.LazyFrame) -> pl.LazyFrame:
    """
    Aggregate SCB employment counts to the year x SSYK4 level.

    Filters to rows where ``ssyk_code`` is exactly 4 characters, then sums
    ``count`` across age and sex within each (year, ssyk_code) group.

    Parameters
    ----------
    scb_lf : pl.LazyFrame
        Full SCB frame containing ``level``, ``ssyk_code``, ``year``, and ``count``.

    Returns
    -------
    pl.LazyFrame
        Frame with columns ``year``, ``ssyk_code``, ``total_count``.

    """
    return (
        scb_lf.filter(pl.col("ssyk_code").str.len_chars() == SSYK4_CODE_LEN)
        .group_by(["year", "ssyk_code"])
        .agg(pl.col("count").sum().alias("total_count"))
    )


def add_age_groups(scb_lf: pl.LazyFrame) -> pl.LazyFrame:
    """
    Map raw SCB age bands to career-stage labels and append as ``age_group``.

    An age band missing from ``AGE_MAP`` raises an error.

    Parameters
    ----------
    scb_lf : pl.LazyFrame
        SCB frame containing an ``age`` column with raw band strings (e.g. ``"25-29"``).

    Returns
    -------
    pl.LazyFrame
        Input frame with an additional ``age_group`` string column.

    """
    return scb_lf.with_columns(pl.col("age").replace_strict(AGE_MAP).alias("age_group"))


def compute_changes(final_lf: pl.LazyFrame) -> pl.LazyFrame:
    """
    Compute 1, 3, and 5-year absolute and percent employment changes.

    Groups by (level, ssyk_code, age, sex) and uses window shifts over the
    sorted year series to derive changes relative to prior years.

    When the prior count is zero, the absolute change is kept but the percent
    change is null, because growth from zero has no meaningful percentage.
    Both are null for ages 65-69 when the prior year is before 2023, since
    SCB did not report that band then and its zeros are not real counts.

    Parameters
    ----------
    final_lf : pl.LazyFrame
        The fully merged SCB + DAIOE frame containing ``count``, ``level``,
        ``ssyk_code``, ``age``, ``sex``, and ``year``.

    Returns
    -------
    pl.LazyFrame
        Frame keyed by (level, ssyk_code, age, sex, year) with columns
        ``chg_1y``, ``chg_3y``, ``chg_5y``, ``pct_chg_1y``, ``pct_chg_3y``,
        ``pct_chg_5y``.

    """
    keys = ["level", "ssyk_code", "age", "sex"]
    count = pl.col("emp_count")

    changes = []
    for lag in (1, 3, 5):
        reported = (pl.col("age") != OLDEST_AGE_BAND) | (
            pl.col("year") - lag >= OLDEST_AGE_BAND_FIRST_YEAR
        )
        prior = pl.when(reported).then(count.shift(lag).over(keys))
        changes += [
            (count - prior).alias(f"chg_{lag}y"),
            ((count / prior.replace(0, None) - 1) * 100).alias(f"pct_chg_{lag}y"),
        ]

    return (
        final_lf.group_by([*keys, "year"])
        .agg(pl.col("count").sum().alias("emp_count"))
        .sort([*keys, "year"])
        .with_columns(changes)
        .drop("emp_count")
    )
