"""Tests for the tables, the data export and the Compare tab's helpers."""

import io

import pandas as pd
import polars as pl
import pytest

from src.export import export_data, strip_icon
from src.tables import as_great_table_html, readable_column_name
from src.tabs.compare import (
    ALL_LEVELS,
    name_with_level,
    occupation_choices,
    parse_selection,
)


@pytest.mark.parametrize(
    ("column", "header"),
    [
        ("pct_chg_3y", "Emp Change 3yr (%)"),
        ("daioe_genai_wavg", "Generative AI (Weighted Avg)"),
        ("pctl_daioe_genai_wavg", "Generative AI Percentile (Weighted Avg)"),
        ("daioe_genai_Level_Exposure", "Generative AI Exposure Level"),
        ("weight_sum", "Weight Sum"),
    ],
)
def test_readable_column_name(column: str, header: str) -> None:
    """Dataset columns get plain table headers."""
    assert readable_column_name(column) == header


def test_strip_icon() -> None:
    """Leading emoji go, the text stays."""
    assert strip_icon("🧩🖼️ Image Comprehension") == "Image Comprehension"
    assert strip_icon("Cooks") == "Cooks"


def test_table_html() -> None:
    """The table has readable headers; no rows gives a message."""
    assert "Employees" in str(as_great_table_html(pd.DataFrame({"count": [1]})))
    assert "No data" in str(as_great_table_html(pd.DataFrame()))


@pytest.mark.parametrize(
    ("fmt", "read"),
    [
        ("csv", lambda content: pd.read_csv(io.StringIO(content))),
        ("parquet", lambda content: pd.read_parquet(io.BytesIO(content))),
        ("excel", lambda content: pd.read_excel(io.BytesIO(content))),
    ],
)
def test_export_can_be_read_back(fmt: str, read: callable) -> None:
    """Every download format holds the same rows."""
    df = pd.DataFrame({"occupation": ["Cooks", "Kings"], "count": [1, 2]})
    pd.testing.assert_frame_equal(read(export_data(df, fmt)), df, check_dtype=False)


def test_all_levels_selection_round_trip() -> None:
    """With all levels, a choice carries its level and shows it."""
    choices = occupation_choices(ALL_LEVELS)
    value = "SSYK4|Accountants"
    assert choices[value] == "Accountants [SSYK 4 - Unit groups]"
    assert parse_selection((value,), ALL_LEVELS) == [("SSYK4", "Accountants")]
    assert parse_selection(("Accountants",), "SSYK4") == [("SSYK4", "Accountants")]


def test_names_show_the_level_only_when_mixed() -> None:
    """Mixed levels are told apart by name."""
    df = pl.DataFrame({"level": ["SSYK3"], "occupation": ["Cooks"]})
    assert name_with_level(df, ALL_LEVELS).to_dict("list") == {
        "occupation": ["Cooks [SSYK3]"],
    }
    assert name_with_level(df, "SSYK3").to_dict("list") == {"occupation": ["Cooks"]}
