"""Tests for scb.stage, using a stand-in for the SCB downloads."""

from pathlib import Path

import polars as pl
import pytest

from scb import pull, stage
from scb.config import SSYK12_TABLES, SSYK96_TABLES, TableSpec


@pytest.fixture
def output_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Send everything the stage writes to a temporary folder."""
    path = tmp_path / "processed" / "out.parquet"
    monkeypatch.setattr(stage, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(stage, "PROCESSED_DIR", path.parent)
    monkeypatch.setattr(stage, "OUTPUT_PATH", path)
    return path


def break_table(monkeypatch: pytest.MonkeyPatch, broken: TableSpec) -> None:
    """Let every download return one row, except the broken table."""

    def fetch(spec: TableSpec) -> pl.DataFrame:
        """Return one occupation, or fail for the broken table."""
        if spec == broken:
            msg = "SCB is unavailable"
            raise ConnectionError(msg)
        return pl.DataFrame(
            {
                "code": ["2511"],
                "occupation": ["Analysts"],
                "age": ["25-29"],
                "sex": ["men"],
                "year": [2020],
                "count": [10],
            },
        )

    monkeypatch.setattr(pull, "fetch_table", fetch)


def test_stage_continues_without_the_ssyk96_table(
    output_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The unused SSYK 96 table may fail; the reason is logged."""
    break_table(monkeypatch, SSYK96_TABLES["ssyk96_05_to_13"])

    stage.run_scb()

    assert pl.read_parquet(output_path)["count"].to_list() == [10] * 4
    saved = {path.stem for path in stage.RAW_DIR.iterdir()}
    assert saved == set(SSYK12_TABLES)
    assert "ConnectionError: SCB is unavailable" in capsys.readouterr().out


@pytest.mark.parametrize("name", SSYK12_TABLES)
def test_stage_stops_without_an_ssyk12_table(
    name: str,
    output_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every SSYK 2012 table is needed, so nothing is written without it."""
    break_table(monkeypatch, SSYK12_TABLES[name])

    with pytest.raises(ConnectionError):
        stage.run_scb()

    assert not output_path.exists()
