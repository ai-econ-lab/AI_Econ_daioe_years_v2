"""Load the DAIOE and SCB sources and drop military occupations."""

from pathlib import Path

import polars as pl


def load_sources(
    daioe_url: str,
    scb_url: str | Path,
) -> tuple[pl.LazyFrame, pl.LazyFrame]:
    """
    Load the DAIOE exposure and SCB aggregated parquets as LazyFrames.

    Parameters
    ----------
    daioe_url : str
        URL of the translated DAIOE SSYK2012 parquet file.
    scb_url : str
        URL of the aggregated SCB parquet on the daioe_pull branch.

    Returns
    -------
    tuple[pl.LazyFrame, pl.LazyFrame]
        ``(daioe_lf, scb_lf)`` — both as lazy frames for deferred execution.

    """
    return pl.scan_parquet(daioe_url), pl.scan_parquet(scb_url)


def remove_military(
    daioe_lf: pl.LazyFrame,
    scb_lf: pl.LazyFrame,
) -> tuple[pl.LazyFrame, pl.LazyFrame]:
    """
    Remove military occupation rows (codes starting with "0") from both sources.

    Military occupations carry null DAIOE exposure values and are excluded from
    all analyses. The filter is applied lazily and does not trigger execution.

    Parameters
    ----------
    daioe_lf : pl.LazyFrame
        DAIOE source frame with a ``ssyk2012_4`` column.
    scb_lf : pl.LazyFrame
        SCB source frame with a ``ssyk_code`` column.

    Returns
    -------
    tuple[pl.LazyFrame, pl.LazyFrame]
        Filtered ``(daioe_lf, scb_lf)``.

    """
    daioe_lf = daioe_lf.filter(pl.col("ssyk2012_4").str.starts_with("0").not_())
    scb_lf = scb_lf.filter(pl.col("ssyk_code").str.starts_with("0").not_())
    return daioe_lf, scb_lf
