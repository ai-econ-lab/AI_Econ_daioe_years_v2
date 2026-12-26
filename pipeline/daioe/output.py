"""Assemble the final processed dataset."""

import polars as pl


def build_final_merge(
    scb_lf: pl.LazyFrame,
    daioe_all_levels: pl.LazyFrame,
) -> pl.LazyFrame:
    """
    Join DAIOE aggregates onto the full SCB base table.

    Left-joins on (year, ssyk_code, level) so every SCB row is retained.
    Rows for SSYK codes not present in the DAIOE data will have null exposure columns.

    Parameters
    ----------
    scb_lf : pl.LazyFrame
        Full SCB frame (with age_group already added).
    daioe_all_levels : pl.LazyFrame
        DAIOE aggregates covering all four SSYK levels.

    Returns
    -------
    pl.LazyFrame
        Full merged frame with SCB counts and DAIOE exposure metrics.

    """
    return scb_lf.join(
        daioe_all_levels,
        on=["year", "ssyk_code", "level"],
        how="left",
        validate="m:1",
    )


def build_processed(
    final_lf: pl.LazyFrame,
    changes_lf: pl.LazyFrame,
) -> pl.LazyFrame:
    """
    Join change metrics onto the full dataset and bring key columns to the front.

    Performs a left join so all original rows are preserved regardless of
    whether a change could be computed (e.g. first 1/3/5 years will be null).
    Columns are reordered so identity and analytical columns appear first,
    followed by all remaining DAIOE metric columns.

    Parameters
    ----------
    final_lf : pl.LazyFrame
        The fully merged SCB + DAIOE frame.
    changes_lf : pl.LazyFrame
        Employment change frame produced by ``compute_changes``.

    Returns
    -------
    pl.LazyFrame
        Final processed frame sorted descending by (year, level, ssyk_code, age, sex).

    """
    join_cols = ["year", "level", "ssyk_code", "age", "sex"]
    processed = final_lf.join(
        changes_lf,
        on=join_cols,
        how="left",
        validate="1:1",
    )

    first_cols = [
        "year",
        "level",
        "ssyk_code",
        "occupation",
        "sex",
        "age",
        "age_group",
        "count",
        "weight_sum",
        "chg_1y",
        "chg_3y",
        "chg_5y",
        "pct_chg_1y",
        "pct_chg_3y",
        "pct_chg_5y",
    ]
    schema_cols = list(processed.collect_schema())
    other_cols = [c for c in schema_cols if c not in first_cols]

    return processed.select(first_cols + other_cols).sort(
        join_cols, descending=True, nulls_last=True
    )
