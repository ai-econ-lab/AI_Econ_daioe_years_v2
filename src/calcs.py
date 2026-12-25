"""Polars queries behind the app's charts and tables, without any UI."""

import polars as pl

from .constants import (
    AI_LABELS,
    AI_LEVEL_COLS,
    AI_PCTL_COLS,
    AI_WAVG_COLS,
    EXPOSURE_LABELS,
)


def _sum_change(lag: int) -> pl.Expr:
    """Sum a change column, giving null (not 0) when the whole group is null."""
    change = pl.col(f"chg_{lag}y")
    return pl.when(change.is_not_null().any()).then(change.sum())


def _percent_change(lag: int) -> pl.Expr:
    """Turn a group's summed change into a percentage of its earlier count."""
    change = pl.col(f"chg_{lag}y")
    earlier = pl.col("count") - change
    return pl.when(earlier != 0).then(change / earlier * 100)


def sum_employment(
    lf: pl.LazyFrame,
    by: list[str],
    lags: tuple[int, ...] = (1,),
) -> pl.LazyFrame:
    """
    Sum employment by group and work out its change over 1, 3 or 5 years.

    Percentages come from the summed counts, not from averaging the rows'
    own percentages.

    Parameters
    ----------
    lf : pl.LazyFrame
        Dataset rows with ``count`` and ``chg_<lag>y`` columns. Every age band
        must be reported in all years, or the percentages are wrong.
    by : list[str]
        Columns to group by.
    lags : tuple[int, ...]
        Number of years to look back.

    Returns
    -------
    pl.LazyFrame
        The group columns, ``count``, and ``chg_<lag>y`` and ``pct_chg_<lag>y``
        for every lag.

    """
    return (
        lf.group_by(by)
        .agg(
            pl.col("count").sum(),
            *[_sum_change(lag).alias(f"chg_{lag}y") for lag in lags],
        )
        .with_columns(_percent_change(lag).alias(f"pct_chg_{lag}y") for lag in lags)
        .sort(by)
    )


def _one_occupation(lf: pl.LazyFrame, level: str, occupation: str) -> pl.LazyFrame:
    """Keep the rows of one occupation; names can repeat across SSYK levels."""
    return lf.filter(pl.col("level") == level, pl.col("occupation") == occupation)


def _exposure_by_domain(row: dict[str, float | int | None]) -> pl.DataFrame:
    """Turn one occupation's exposure columns into one row per AI sub-domain."""
    columns = zip(AI_WAVG_COLS, AI_LEVEL_COLS, AI_PCTL_COLS, strict=True)
    return pl.DataFrame(
        [
            {
                "domain": AI_LABELS[score],
                "score": row[score],
                "level": row[level],
                "level_label": EXPOSURE_LABELS.get(row[level]),
                "percentile": row[percentile],
            }
            for score, level, percentile in columns
        ],
        schema_overrides={"score": pl.Float64, "percentile": pl.Float64},
    ).sort("score")


def get_occ_core(
    lf: pl.LazyFrame,
    level: str,
    occupation: str,
    year: int,
) -> tuple[dict | None, pl.DataFrame]:
    """
    Get one occupation's employment summary and AI exposure for a year.

    Parameters
    ----------
    lf : pl.LazyFrame
        The app's dataset.
    level, occupation, year
        The selected SSYK level, occupation name and year.

    Returns
    -------
    tuple[dict | None, pl.DataFrame]
        The summary (``employment``, ``pct_1y``, ``pct_3y``, ``pct_5y`` and
        ``year``), or None without data; and the exposure with columns
        ``domain``, ``score``, ``level``, ``level_label`` and ``percentile``.

    """
    rows = _one_occupation(lf, level, occupation).filter(pl.col("year") == year)
    summary, exposure = pl.collect_all(
        [
            sum_employment(rows, ["year"], lags=(1, 3, 5)),
            rows.select(AI_WAVG_COLS + AI_LEVEL_COLS + AI_PCTL_COLS).head(1),
        ],
    )
    if summary.is_empty():
        return None, pl.DataFrame()

    row = summary.row(0, named=True)
    return {
        "employment": row["count"],
        "pct_1y": row["pct_chg_1y"],
        "pct_3y": row["pct_chg_3y"],
        "pct_5y": row["pct_chg_5y"],
        "year": year,
    }, _exposure_by_domain(exposure.row(0, named=True))


def get_occ_employment_by_age(
    lf: pl.LazyFrame,
    level: str,
    occupation: str,
    year_range: tuple[int, int],
    age_groups: list[str],
    extra_sexes: tuple[str, ...] = (),
) -> pl.DataFrame:
    """
    Get yearly employment per age group for one occupation.

    Parameters
    ----------
    lf : pl.LazyFrame
        The app's dataset.
    level, occupation
        The selected SSYK level and occupation name.
    year_range : tuple[int, int]
        First and last year to include.
    age_groups : list[str]
        Age groups to include.
    extra_sexes : tuple[str, ...]
        Sexes to add as separate series next to the total.

    Returns
    -------
    pl.DataFrame
        Columns ``year``, ``age_group``, ``count``, ``chg_1y``, ``pct_chg_1y``,
        ``sex`` and ``series`` (the name shown in the charts).

    """
    rows = _one_occupation(lf, level, occupation).filter(
        pl.col("age_group").is_in(age_groups),
        pl.col("year").is_between(*year_range),
    )
    parts = {"All": rows} | {
        sex.capitalize(): rows.filter(pl.col("sex") == sex) for sex in extra_sexes
    }
    series = pl.format("{} ({})", "age_group", "sex") if extra_sexes else "age_group"
    return pl.concat(
        pl.collect_all(
            [
                sum_employment(part, ["age_group", "year"]).with_columns(
                    pl.lit(label).alias("sex"),
                )
                for label, part in parts.items()
            ],
        ),
    ).with_columns(pl.format("{}", series).alias("series"))


def get_compare_all(
    lf: pl.LazyFrame,
    occ_pairs: list[tuple[str, str]],
    age_groups: list[str],
    year: int,
) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """
    Get the trend, summary and AI exposure of several occupations.

    Parameters
    ----------
    lf : pl.LazyFrame
        The app's dataset.
    occ_pairs : list[tuple[str, str]]
        Selected occupations as (level, name).
    age_groups : list[str]
        Age groups to add up; does not affect AI exposure.
    year : int
        Year of the summary and AI exposure.

    Returns
    -------
    tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]
        Yearly employment, the year's employment summary, and AI percentiles,
        each with ``level`` and ``occupation``.

    """
    pairs = pl.LazyFrame(
        occ_pairs,
        schema={"level": pl.String, "occupation": pl.String},
        orient="row",
    )
    names = ["level", "occupation"]
    rows = lf.join(pairs, on=names, how="semi")
    in_year = pl.col("year") == year
    of_age = rows.filter(pl.col("age_group").is_in(age_groups))
    return tuple(
        pl.collect_all(
            [
                sum_employment(of_age, [*names, "year"]),
                sum_employment(of_age.filter(in_year), names, lags=(1, 3, 5)),
                rows.filter(in_year).select(*names, *AI_PCTL_COLS).unique().sort(names),
            ],
        ),
    )
