"""Load the dataset and derive the frames and input choices the app uses."""

from pathlib import Path

import polars as pl

from .constants import (
    AGE_ORDER,
    LEVEL_LABELS,
    SENIOR_IN_APP,
    SENIOR_IN_DATASET,
    UNREPORTED_AGE_BAND,
)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MD_DIR = BASE_DIR / "md_files"


def label_shared_names(df: pl.DataFrame) -> pl.DataFrame:
    """
    Add the SSYK code to occupation names that two codes share.

    The app selects occupations by name, so two codes with the same name at
    the same level would otherwise be added together.

    Parameters
    ----------
    df : pl.DataFrame
        Dataset with ``level``, ``ssyk_code`` and ``occupation``.

    Returns
    -------
    pl.DataFrame
        Same rows, where each name at a level belongs to one code.

    """
    names = df.select("level", "ssyk_code", "occupation").unique()
    shared = names.filter(pl.len().over("level", "occupation") > 1)["ssyk_code"]
    with_code = pl.format("{} ({})", "occupation", "ssyk_code")
    return df.with_columns(
        pl.when(pl.col("ssyk_code").is_in(shared.implode()))
        .then(with_code)
        .otherwise("occupation")
        .alias("occupation"),
    )


def keep_comparable_ages(df: pl.DataFrame) -> pl.DataFrame:
    """Drop ages 65-69, which SCB only reports from 2023, and relabel ages 50+."""
    return df.filter(pl.col("age") != UNREPORTED_AGE_BAND).with_columns(
        pl.col("age_group").replace(SENIOR_IN_DATASET, SENIOR_IN_APP),
    )


def _read_by_code(filename: str, column: str) -> dict[str, str]:
    """Read one column of a CSV in data/, keyed by SSYK code."""
    df = pl.read_csv(DATA_DIR / filename, schema_overrides={"ssyk_code": pl.String})
    return dict(df.select("ssyk_code", column).iter_rows())


def build_occupation_options(df: pl.DataFrame) -> dict[str, list[dict[str, str]]]:
    """
    Build the searchable occupation options for each SSYK level.

    Parameters
    ----------
    df : pl.DataFrame
        Dataset with ``level``, ``ssyk_code`` and ``occupation``.

    Returns
    -------
    dict[str, list[dict[str, str]]]
        Per level, options with ``value`` (the English name), ``label`` (with
        the Swedish name added at SSYK4) and ``sok`` (hidden search keywords).

    """
    swedish = _read_by_code("svenska_titlar.csv", "svensk_titel")
    keywords = _read_by_code("sok_nyckelord.csv", "keywords")

    options: dict[str, list[dict[str, str]]] = {}
    names = df.select("level", "occupation", "ssyk_code").unique()
    for level, name, code in names.sort("level", "occupation").iter_rows():
        translated = swedish.get(code, name) if level == "SSYK4" else name
        label = name if translated == name else f"{name} \u00b7 {translated}"
        options.setdefault(level, []).append(
            {"value": name, "label": label, "sok": keywords.get(code, "")},
        )
    return options


full_lf: pl.LazyFrame = label_shared_names(
    pl.read_parquet(DATA_DIR / "daioe_scb_years_processed.parquet"),
).lazy()
_app_df = keep_comparable_ages(full_lf.collect())
lf: pl.LazyFrame = _app_df.lazy()

LEVELS: list[str] = _app_df["level"].unique().sort().to_list()
LEVEL_CHOICES: dict[str, str] = {level: LEVEL_LABELS[level] for level in LEVELS}
DEFAULT_LEVEL: str = "SSYK4"
SEXES: list[str] = _app_df["sex"].unique().sort().to_list()
YEARS: list[int] = _app_df["year"].unique().sort().to_list()
YEAR_MIN, YEAR_MAX = YEARS[0], YEARS[-1]
# Later years repeat this year's AI scores.
LAST_AI_YEAR: int = _app_df.filter(~pl.col("daioe_carried_forward"))["year"].max()

AGES: list[str] = AGE_ORDER
DOWNLOAD_AGES: list[str] = [
    SENIOR_IN_DATASET if age == SENIOR_IN_APP else age for age in AGE_ORDER
]

OCCUPATION_OPTIONS = build_occupation_options(_app_df)
OCCUPATION_CHOICES: dict[str, dict[str, str]] = {
    level: {option["value"]: option["label"] for option in options}
    for level, options in OCCUPATION_OPTIONS.items()
}

INTRO_MD: str = (MD_DIR / "intro.md").read_text(encoding="utf-8")
ABOUT_MD: str = (
    (MD_DIR / "about.md")
    .read_text(encoding="utf-8")
    .format(YEAR_MIN=YEAR_MIN, YEAR_MAX=YEAR_MAX, LAST_AI_YEAR=LAST_AI_YEAR)
)
