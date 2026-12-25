"""Add up SSYK4 employment to all SSYK levels and attach occupation names."""

from pathlib import Path

import polars as pl

from src.config import OUTPUT_SORT, SSYK_DIGITS


def aggregate_levels(merged: pl.DataFrame) -> pl.DataFrame:
    """
    Sum 4-digit employment to SSYK4, SSYK3, SSYK2 and SSYK1.

    Each broader level is a shorter prefix of the 4-digit code.

    Parameters
    ----------
    merged : pl.DataFrame
        Employment by 4-digit ``code``, ``age``, ``sex`` and ``year``.

    Returns
    -------
    pl.DataFrame
        All levels stacked, with columns ``level``, ``ssyk_code``, ``age``,
        ``sex``, ``year`` and ``count``.

    """
    levels = [
        merged.group_by(
            pl.lit(f"SSYK{digits}").alias("level"),
            pl.col("code").str.slice(0, digits).alias("ssyk_code"),
            "age",
            "sex",
            "year",
        ).agg(pl.col("count").sum())
        for digits in SSYK_DIGITS
    ]
    return pl.concat(levels)


def load_names(path: Path) -> pl.DataFrame:
    """Read the occupation name for every SSYK code, at all four levels."""
    return pl.read_csv(path, schema_overrides={"code": pl.String})


def add_names(levels: pl.DataFrame, names: pl.DataFrame) -> pl.DataFrame:
    """
    Attach occupation names and put the rows in a fixed order.

    Parameters
    ----------
    levels : pl.DataFrame
        Employment at all SSYK levels, from ``aggregate_levels``.
    names : pl.DataFrame
        Columns ``code`` and ``name``, one row per code.

    Returns
    -------
    pl.DataFrame
        Input rows with an ``occupation`` column.

    Raises
    ------
    ValueError
        If a code has no name, which means ``structure_ssyk12.csv`` is out of date.

    """
    named = levels.join(
        names.rename({"name": "occupation"}),
        left_on="ssyk_code",
        right_on="code",
        how="left",
        validate="m:1",
    )
    unnamed = named.filter(pl.col("occupation").is_null())["ssyk_code"].unique()
    if not unnamed.is_empty():
        msg = f"No occupation name for SSYK codes: {sorted(unnamed)}"
        raise ValueError(msg)
    return named.sort(OUTPUT_SORT)
