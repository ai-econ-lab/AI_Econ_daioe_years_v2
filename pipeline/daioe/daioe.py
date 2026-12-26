"""Prepare the DAIOE scores: SSYK levels and year coverage."""

import polars as pl
import polars.selectors as cs

from common import log
from daioe.config import SSYK12_MIN_YEAR


def derive_ssyk_levels(daioe_lf: pl.LazyFrame) -> pl.LazyFrame:
    """
    Derive SSYK1-4 prefix columns from the 4-digit SSYK code and filter to SSYK12 era.

    Slices the ``ssyk2012_4`` column at 1, 2, 3, and 4 characters to produce
    ``code_1`` through ``code_4``, then drops the original ``ssyk2012_*`` columns
    and filters to years from ``SSYK12_MIN_YEAR`` onward.

    Parameters
    ----------
    daioe_lf : pl.LazyFrame
        DAIOE source frame containing ``ssyk2012_4`` and ``year``.

    Returns
    -------
    pl.LazyFrame
        Frame with ``code_1``-``code_4`` columns, filtered to the SSYK12 era.

    """
    return (
        # Unscored occupations must be null, as they are in the source parquet.
        # NaN would propagate through every mean/sum and rank as the highest
        # score, so guard against it before anything is aggregated.
        daioe_lf.with_columns((cs.starts_with("daioe_") & cs.float()).fill_nan(None))
        .with_columns(
            pl.col("ssyk2012_4").str.slice(0, 1).alias("code_1"),
            pl.col("ssyk2012_4").str.slice(0, 2).alias("code_2"),
            pl.col("ssyk2012_4").str.slice(0, 3).alias("code_3"),
            pl.col("ssyk2012_4").str.slice(0, 4).alias("code_4"),
        )
        .drop(pl.col("^ssyk2012.*$"))
        .filter(pl.col("year") >= SSYK12_MIN_YEAR)
    )


def extend_daioe_years(
    daioe_lf: pl.LazyFrame,
    scb_lf: pl.LazyFrame,
) -> pl.LazyFrame:
    """
    Extend DAIOE forward to match the latest SCB year by repeating the last year's values.

    SCB is updated annually and typically has more recent years than DAIOE.
    Rather than dropping those years from the final dataset, we carry the last
    observed DAIOE values forward so the SCB employment counts can still be joined.

    Parameters
    ----------
    daioe_lf : pl.LazyFrame
        DAIOE frame already filtered to the SSYK12 era.
    scb_lf : pl.LazyFrame
        SCB frame used only to determine the latest available year.

    Returns
    -------
    pl.LazyFrame
        DAIOE frame extended through the SCB max year, if needed.

    """
    daioe_max = daioe_lf.select(pl.max("year")).collect().item()
    scb_max = scb_lf.select(pl.max("year")).collect().item()
    missing = list(range(daioe_max + 1, scb_max + 1))

    if not missing:
        return daioe_lf

    log(f"Extend DAIOE: carrying {daioe_max} values forward to cover {missing}")
    extension = (
        daioe_lf.filter(pl.col("year") == daioe_max)
        .drop("year")
        .join(pl.LazyFrame({"year": missing}), how="cross")
        .select(daioe_lf.collect_schema().names())
    )
    return pl.concat([daioe_lf, extension], how="vertical")


def flag_carried_forward(
    daioe_all_levels: pl.LazyFrame,
    daioe_lf: pl.LazyFrame,
) -> pl.LazyFrame:
    """
    Mark years whose DAIOE scores are copies of the last observed year.

    Parameters
    ----------
    daioe_all_levels : pl.LazyFrame
        DAIOE aggregates that include the years added by ``extend_daioe_years``.
    daioe_lf : pl.LazyFrame
        DAIOE frame before it was extended, used to find the last observed year.

    Returns
    -------
    pl.LazyFrame
        Input frame with an additional boolean ``daioe_carried_forward`` column.

    """
    last_observed = daioe_lf.select(pl.max("year")).collect().item()
    return daioe_all_levels.with_columns(
        (pl.col("year") > last_observed).alias("daioe_carried_forward"),
    )
