"""Download employment tables from the SCB API and clean them."""

from concurrent.futures import ThreadPoolExecutor
from typing import Any

import polars as pl
from pyscbwrapper import SCB

from src.config import RAW_SORT, UNIDENTIFIED_CODE, TableSpec
from src.log import log

# What a failed download can raise: network errors (requests uses OSError),
# replies that are not JSON or have an unexpected shape, and polars errors.
DOWNLOAD_ERRORS: tuple[type[Exception], ...] = (
    OSError,
    ValueError,
    LookupError,
    TypeError,
    pl.exceptions.PolarsError,
)


def find_key(variables: dict[str, Any], needle: str) -> str:
    """Return the first SCB variable name containing ``needle``, ignoring case."""
    for name in variables:
        if needle.lower() in name.lower():
            return name
    msg = f"No SCB variable contains '{needle}'. Variables: {list(variables)}"
    raise KeyError(msg)


def clean_table(
    rows: list[dict[str, list[str]]],
    occupations: dict[str, str],
    sexes: dict[str, str],
) -> pl.DataFrame:
    """
    Turn SCB's response into one row per occupation, age band, sex and year.

    Parameters
    ----------
    rows : list[dict[str, list[str]]]
        SCB data rows. ``key`` holds code, age, sex and year, in that order;
        ``values`` holds the employment count.
    occupations : dict[str, str]
        Occupation name for each occupation code.
    sexes : dict[str, str]
        Label for each SCB sex code.

    Returns
    -------
    pl.DataFrame
        Columns ``code``, ``occupation``, ``age``, ``sex``, ``year`` and
        ``count``, without the unidentified occupations.

    """
    key = pl.col("key").list
    return (
        pl.from_dicts(rows)
        .select(
            code=key.get(0),
            occupation=key.get(0).replace_strict(occupations),
            age=key.get(1),
            sex=key.get(2).replace_strict(sexes),
            year=key.get(3).cast(pl.Int64),
            count=pl.col("values").list.get(0).cast(pl.Int64),
        )
        .filter(pl.col("code") != UNIDENTIFIED_CODE)
        .sort(RAW_SORT)
    )


def fetch_table(spec: TableSpec) -> pl.DataFrame:
    """
    Download one SCB table for all occupations, ages, sexes and years.

    Education level is left out of the query, so SCB returns totals over it.

    Parameters
    ----------
    spec : TableSpec
        Language and folder path of the table in SCB's database.

    Returns
    -------
    pl.DataFrame
        The cleaned table, see ``clean_table``.

    """
    scb = SCB(*spec)
    variables = scb.get_variables()
    occupation, year, sex, age, observations = (
        find_key(variables, name)
        for name in ("occupation", "year", "sex", "age", "observations")
    )
    scb.set_query(
        **{
            # pyscbwrapper expects variable names without spaces.
            occupation.replace(" ", ""): variables[occupation],
            year: variables[year],
            sex: variables[sex],
            age: variables[age],
            observations: variables[observations][0],
        },
    )

    # The query lists codes in the same order as the labels in variables, and
    # its parts in the order they were set above.
    query = scb.get_query()["query"]
    occupation_codes = query[0]["selection"]["values"]
    sex_codes = query[2]["selection"]["values"]
    return clean_table(
        scb.get_data()["data"],
        occupations=dict(zip(occupation_codes, variables[occupation], strict=True)),
        sexes=dict(zip(sex_codes, variables[sex], strict=True)),
    )


def pull_tables(tables: dict[str, TableSpec]) -> dict[str, pl.DataFrame]:
    """
    Download several SCB tables at the same time.

    If any table fails, its error is raised, so the pipeline never continues
    with missing years.

    Parameters
    ----------
    tables : dict[str, TableSpec]
        Table specifications by name.

    Returns
    -------
    dict[str, pl.DataFrame]
        Cleaned tables by name, in the order given.

    """
    with ThreadPoolExecutor(max_workers=len(tables)) as pool:
        frames = dict(zip(tables, pool.map(fetch_table, tables.values()), strict=True))
    for name, frame in frames.items():
        log(f"Pulled {name}: {frame.height:,} rows")
    return frames


def pull_optional_tables(tables: dict[str, TableSpec]) -> dict[str, pl.DataFrame]:
    """
    Download tables the dataset does not need, and carry on if that fails.

    Parameters
    ----------
    tables : dict[str, TableSpec]
        Table specifications by name.

    Returns
    -------
    dict[str, pl.DataFrame]
        Cleaned tables by name, or no tables at all if any download failed.

    """
    try:
        return pull_tables(tables)
    except DOWNLOAD_ERRORS as error:
        log(f"Skipped optional {list(tables)}: {type(error).__name__}: {error}")
        return {}
