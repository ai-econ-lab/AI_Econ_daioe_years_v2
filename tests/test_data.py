"""Tests for the dataset rules and the input choices."""

import polars as pl

from src import data
from src.constants import SENIOR_IN_APP


def test_shared_names_get_their_code() -> None:
    """Only a name that two codes share at one level gets the code added."""
    df = pl.DataFrame(
        {
            "level": ["SSYK4", "SSYK4", "SSYK4", "SSYK3"],
            "ssyk_code": ["2515", "3513", "2411", "351"],
            "occupation": ["Admins", "Admins", "Accountants", "Admins"],
        },
    )
    assert data.label_shared_names(df)["occupation"].to_list() == [
        "Admins (2515)",
        "Admins (3513)",
        "Accountants",
        "Admins",
    ]


def test_each_name_is_one_code() -> None:
    """In the app's data, a name at a level never covers two codes."""
    codes = data.lf.group_by("level", "occupation").agg(pl.col("ssyk_code").n_unique())
    assert codes.collect()["ssyk_code"].max() == 1


def test_app_leaves_out_ages_65_to_69() -> None:
    """The app covers ages 16 to 64; the download keeps the full dataset."""
    app, full = data.lf.collect(), data.full_lf.collect()
    assert not app["age"].str.contains("65").any()
    assert full["age"].str.contains("65").any()
    assert app.height == full.filter(~pl.col("age").str.contains("65")).height


def test_every_kept_age_is_reported_in_all_years() -> None:
    """No age band is all zeros in a year, which would distort changes."""
    totals = data.lf.group_by("year", "age").agg(pl.col("count").sum()).collect()
    assert totals["count"].min() > 0


def test_age_choices_match_the_data() -> None:
    """Every age group on offer exists in the data behind that tab."""
    assert set(data.AGES) == set(data.lf.collect()["age_group"])
    assert set(data.DOWNLOAD_AGES) == set(data.full_lf.collect()["age_group"])
    assert SENIOR_IN_APP in data.AGES


def test_occupation_options() -> None:
    """Options are sorted and carry the Swedish name and search words."""
    options = data.OCCUPATION_OPTIONS["SSYK4"]
    names = [option["value"] for option in options]
    assert names == sorted(names)
    accountants = options[names.index("Accountants")]
    assert accountants["label"] == "Accountants · Revisorer m.fl."
    assert accountants["sok"]


def test_about_text_is_filled_in() -> None:
    """The About page shows the years, not the placeholders."""
    assert "{" not in data.ABOUT_MD
    assert f"{data.YEAR_MIN} to {data.YEAR_MAX}" in data.ABOUT_MD
