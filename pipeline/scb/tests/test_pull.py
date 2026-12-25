"""Tests for src.pull, using a stand-in for the SCB API."""

from typing import Any

import polars as pl
import pytest

from src import pull
from src.config import TableSpec
from src.pull import fetch_table, find_key, pull_tables

SPEC: TableSpec = ("en", "AM", "AM0208", "AM0208E", "TABLE")


class FakeSCB:
    """Mimic pyscbwrapper's SCB class for one small table."""

    codes: tuple[str, ...] = ("0002", "2511")

    def __init__(self, *spec: str) -> None:
        """Accept a table specification, like the real class."""
        self.query: dict[str, Any] = {}

    def get_variables(self) -> dict[str, list[str]]:
        """Return the labels of each variable."""
        return {
            "occupation (SSYK 2012)": ["unidentifiable", "Analysts"],
            "level of education": ["primary", "secondary"],
            "age": ["16-24 years"],
            "sex": ["men", "women"],
            "observations": ["Number"],
            "year": ["2014"],
        }

    def set_query(self, **query: Any) -> None:
        """Store the query so tests can inspect it."""
        self.query = query

    def get_query(self) -> dict[str, list[dict[str, Any]]]:
        """Return the codes selected for each variable, in query order."""
        selections = (self.codes, ("2014",), ("1", "2"), ("16-24",))
        return {"query": [{"selection": {"values": v}} for v in selections]}

    def get_data(self) -> dict[str, list[dict[str, list[str]]]]:
        """Return counts for each occupation and sex."""
        return {
            "data": [
                {"key": ["2511", "16-24", "2", "2014"], "values": ["7"]},
                {"key": ["2511", "16-24", "1", "2014"], "values": ["5"]},
                {"key": ["0002", "16-24", "1", "2014"], "values": ["99"]},
            ],
        }


def test_find_key_ignores_case_and_reports_missing_variables() -> None:
    """Variables are found by part of their name; a missing one is an error."""
    variables = {"Occupation (SSYK 2012)": [], "age": []}

    assert find_key(variables, "occupation") == "Occupation (SSYK 2012)"
    with pytest.raises(KeyError, match="year"):
        find_key(variables, "year")


def test_fetch_table_labels_codes_and_drops_unidentified(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Codes get their own labels, numbers are integers, and rows are sorted."""
    monkeypatch.setattr(pull, "SCB", FakeSCB)

    out = fetch_table(SPEC)

    assert out.columns == ["code", "occupation", "age", "sex", "year", "count"]
    assert out.rows() == [
        ("2511", "Analysts", "16-24", "men", 2014, 5),
        ("2511", "Analysts", "16-24", "women", 2014, 7),
    ]


def test_fetch_table_leaves_education_out_of_the_query(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without education in the query, SCB returns totals over it."""
    created: list[FakeSCB] = []

    def create(*spec: str) -> FakeSCB:
        """Keep each fake API object for inspection."""
        created.append(FakeSCB(*spec))
        return created[-1]

    monkeypatch.setattr(pull, "SCB", create)
    fetch_table(SPEC)

    assert list(created[0].query) == [
        "occupation(SSYK2012)",
        "year",
        "sex",
        "age",
        "observations",
    ]


def test_pull_tables_stops_when_one_table_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed download raises instead of leaving years out."""

    def fetch(spec: TableSpec) -> pl.DataFrame:
        """Fail for the table called BROKEN."""
        if spec[-1] == "BROKEN":
            msg = "SCB is unavailable"
            raise ConnectionError(msg)
        return pl.DataFrame({"count": [1]})

    monkeypatch.setattr(pull, "fetch_table", fetch)

    assert list(pull_tables({"b": SPEC, "a": SPEC})) == ["b", "a"]
    with pytest.raises(ConnectionError):
        pull_tables({"good": SPEC, "bad": (*SPEC[:4], "BROKEN")})
