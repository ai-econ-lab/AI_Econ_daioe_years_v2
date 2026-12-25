"""Aggregate DAIOE scores to SSYK1-4 with percentiles and exposure levels."""

import polars as pl

from src.config import QUINTILE_BOUNDS


def merge_daioe_scb(
    daioe_lf: pl.LazyFrame,
    scb_lf_level4: pl.LazyFrame,
) -> pl.LazyFrame:
    """
    Join DAIOE exposure scores with SCB SSYK4 employment totals.

    Left-joins on (year, code_4 = ssyk_code) so all DAIOE rows are retained.
    Rows without a matching SCB count will have null ``total_count``.

    Parameters
    ----------
    daioe_lf : pl.LazyFrame
        DAIOE frame with ``code_4`` and ``year`` columns.
    scb_lf_level4 : pl.LazyFrame
        SCB SSYK4 frame with ``ssyk_code``, ``year``, and ``total_count``.

    Returns
    -------
    pl.LazyFrame
        Joined frame with DAIOE metrics and SCB employment weights.

    """
    return daioe_lf.join(
        scb_lf_level4,
        left_on=["year", "code_4"],
        right_on=["year", "ssyk_code"],
        how="left",
    )


def aggregate_daioe_level(
    lf: pl.LazyFrame,
    code_col: str,
    level_label: str,
    *,
    weight_col: str = "total_count",
    prefix: str = "daioe_",
    add_percentiles: bool = True,
    pct_scale: int = 100,
    descending: bool = False,
) -> pl.LazyFrame:
    """
    Aggregate DAIOE exposure scores to one SSYK level with optional within-year percentile ranks.

    For each (year, ssyk_code) group, computes both a simple mean and an
    employment-weighted mean for every DAIOE metric column. When
    ``add_percentiles=True``, appends within-year percentile ranks (0-100)
    for every avg and wavg column.

    Parameters
    ----------
    lf : pl.LazyFrame
        Input frame containing DAIOE metric columns, a weight column, and ``year``.
    code_col : str
        Column to group by as the SSYK code (e.g. ``"code_4"``).
    level_label : str
        Value written to the ``level`` column (e.g. ``"SSYK4"``).
    weight_col : str
        Column used as the employment weight. Defaults to ``"total_count"``.
    prefix : str
        Column name prefix used to identify DAIOE metric columns.
    add_percentiles : bool
        Whether to append within-year percentile rank columns.
    pct_scale : int
        Scale factor for percentile output (100 -> 0-100 range).
    descending : bool
        If True, higher raw values receive lower percentile ranks.

    Returns
    -------
    pl.LazyFrame
        Aggregated frame with ``level``, ``ssyk_code``, ``year``, ``weight_sum``,
        ``*_avg``, ``*_wavg``, and optionally ``pctl_*`` columns.

    """
    daioe_cols = [c for c in lf.collect_schema().names() if c.startswith(prefix)]
    w = pl.col(weight_col)

    # The weight in the denominator only counts occupations that have a
    # score, otherwise a group with an unscored occupation is biased low.
    weighted_avg_exprs = [
        pl.when(
            (denom := pl.when(pl.col(c).is_not_null()).then(w).otherwise(None).sum())
            > 0,
        )
        .then((pl.col(c) * w).sum() / denom)
        .otherwise(None)
        .alias(f"{c}_wavg")
        for c in daioe_cols
    ]

    out = (
        lf.group_by(["year", code_col])
        .agg(
            w.sum().alias("weight_sum"),
            pl.col(daioe_cols).mean().name.suffix("_avg"),
            *weighted_avg_exprs,
        )
        .with_columns(pl.lit(level_label).alias("level"))
        .rename({code_col: "ssyk_code"})
        # Belt-and-suspenders against float-summation-order drift: group
        # reductions above are parallelised, so a last-ULP difference between
        # runs is possible in principle. Rounding here, before ranking, means
        # a spurious ULP difference can no longer flip which side of a
        # quintile boundary a Level_Exposure bin lands on.
        .with_columns(pl.col(f"^{prefix}.*_(avg|wavg)$").round(10))
    )

    if not add_percentiles:
        return out

    group_keys = ["year", "level"]
    metric_cols = pl.col(f"^{prefix}.*_(avg|wavg)$")
    # count() and rank() both skip nulls, so a missing score gets a null
    # percentile instead of being ranked as the most exposed occupation.
    n_expr = metric_cols.count().over(group_keys)
    rank_expr = metric_cols.rank(method="average", descending=descending).over(
        group_keys,
    )

    return out.with_columns(
        (
            pl.when(n_expr > 1)
            .then((rank_expr - 1) / (n_expr - 1))
            .otherwise(pl.when(rank_expr.is_not_null()).then(0.0))
            * pct_scale
        ).name.prefix("pctl_"),
    )


def build_all_levels(daioe_scb_years: pl.LazyFrame) -> pl.LazyFrame:
    """
    Aggregate DAIOE + SCB data across all four SSYK levels and stack vertically.

    Calls ``aggregate_daioe_level`` for SSYK4/3/2/1 and concatenates the
    results into a single long-format frame sorted by level, year, and code.

    Parameters
    ----------
    daioe_scb_years : pl.LazyFrame
        Joined DAIOE + SCB SSYK4 frame containing ``code_1``-``code_4``.

    Returns
    -------
    pl.LazyFrame
        Long-format frame with a ``level`` column covering all four SSYK levels.

    """
    levels = {
        "code_4": "SSYK4",
        "code_3": "SSYK3",
        "code_2": "SSYK2",
        "code_1": "SSYK1",
    }
    return pl.concat(
        [
            aggregate_daioe_level(daioe_scb_years, col, label)
            for col, label in levels.items()
        ],
        how="diagonal",
    ).sort(["level", "year", "ssyk_code"])


def add_exposure_levels(daioe_all_levels: pl.LazyFrame) -> pl.LazyFrame:
    """
    Convert weighted percentile ranks (0-100) to 1-5 Level Exposure bins.

    Uses ``QUINTILE_BOUNDS = (20, 40, 60, 80)`` to assign each ``pctl_*_wavg``
    column to a discrete 1-5 bin:

        1 = ≤20th percentile (lowest exposure)
        2 = >20 and ≤40th
        3 = >40 and ≤60th
        4 = >60 and ≤80th
        5 = >80th percentile (highest exposure)

    Null percentile values produce null exposure levels.

    Parameters
    ----------
    daioe_all_levels : pl.LazyFrame
        Frame produced by ``build_all_levels`` containing ``pctl_daioe_*_wavg`` columns.

    Returns
    -------
    pl.LazyFrame
        Input frame with additional ``daioe_*_Level_Exposure`` Int8 columns appended.

    """
    pct_cols = [
        c
        for c in daioe_all_levels.collect_schema().names()
        if c.startswith("pctl_daioe_") and c.endswith("_wavg")
    ]
    _q1, _q2, _q3, _q4 = QUINTILE_BOUNDS

    exposure_exprs = []
    for col_name in pct_cols:
        metric = col_name[len("pctl_daioe_") : -len("_wavg")]
        out_col = f"daioe_{metric}_Level_Exposure"
        p = pl.col(col_name)
        exposure_exprs.append(
            pl.when(p.is_null())
            .then(None)
            .when(p <= _q1)
            .then(1)
            .when(p <= _q2)
            .then(2)
            .when(p <= _q3)
            .then(3)
            .when(p <= _q4)
            .then(4)
            .otherwise(5)
            .cast(pl.Int8)
            .alias(out_col),
        )
    return daioe_all_levels.with_columns(exposure_exprs)
