"""Prepare SCB employment: SSYK4 weights, age groups and changes."""

import polars as pl

from src.config import AGE_MAP, SSYK4_CODE_LEN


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

    Parameters
    ----------
    scb_lf : pl.LazyFrame
        SCB frame containing an ``age`` column with raw band strings (e.g. ``"25-29"``).

    Returns
    -------
    pl.LazyFrame
        Input frame with an additional ``age_group`` string column.

    """
    return scb_lf.with_columns(pl.col("age").replace(AGE_MAP).alias("age_group"))


def compute_changes(final_lf: pl.LazyFrame) -> pl.LazyFrame:
    """
    Compute 1, 3, and 5-year absolute and percent employment changes.

    Groups by (level, ssyk_code, age, sex) and uses window shifts over the
    sorted year series to derive changes relative to prior years.

    Zero prior-year counts are replaced with null before dividing to avoid
    ``inf`` in the percent change columns — a group going from 0 → N has no
    meaningful percentage baseline, so null is more honest than infinity, which
    would otherwise propagate silently into downstream aggregations and plots.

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
    return (
        final_lf.group_by([*keys, "year"])
        .agg(pl.col("count").sum().alias("emp_count"))
        .sort([*keys, "year"])
        .with_columns(
            # Guard: replace zero prior-year counts with null before dividing.
            pl.col("emp_count").shift(1).over(keys).replace(0, None).alias("_prev1"),
            pl.col("emp_count").shift(3).over(keys).replace(0, None).alias("_prev3"),
            pl.col("emp_count").shift(5).over(keys).replace(0, None).alias("_prev5"),
        )
        .with_columns(
            (pl.col("emp_count") - pl.col("_prev1")).alias("chg_1y"),
            (pl.col("emp_count") - pl.col("_prev3")).alias("chg_3y"),
            (pl.col("emp_count") - pl.col("_prev5")).alias("chg_5y"),
            ((pl.col("emp_count") / pl.col("_prev1") - 1) * 100).alias("pct_chg_1y"),
            ((pl.col("emp_count") / pl.col("_prev3") - 1) * 100).alias("pct_chg_3y"),
            ((pl.col("emp_count") / pl.col("_prev5") - 1) * 100).alias("pct_chg_5y"),
        )
        .drop("emp_count", "_prev1", "_prev3", "_prev5")
    )
