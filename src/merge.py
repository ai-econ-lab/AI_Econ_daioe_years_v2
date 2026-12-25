"""Combine the SSYK 2012 tables into one series without overlapping years."""

import polars as pl

from src.log import log

ID_COLS: list[str] = ["code", "occupation", "age", "year", "sex"]


def merge_tables(tables: list[pl.DataFrame]) -> pl.DataFrame:
    """
    Stack the tables and keep the newest value where they overlap.

    Parameters
    ----------
    tables : list[pl.DataFrame]
        Cleaned SCB tables, newest first.

    Returns
    -------
    pl.DataFrame
        One row per occupation, age band, year and sex, sorted by those columns.

    """
    stacked = pl.concat(
        [
            table.with_columns(pl.lit(rank).alias("source_rank"))
            for rank, table in enumerate(tables)
        ],
    )
    merged = (
        stacked.sort([*ID_COLS, "source_rank"])
        .unique(subset=ID_COLS, keep="first", maintain_order=True)
        .drop("source_rank")
    )
    log(
        f"Merged {stacked.height:,} rows into {merged.height:,}, "
        f"{merged['year'].min()} to {merged['year'].max()}",
    )
    return merged
