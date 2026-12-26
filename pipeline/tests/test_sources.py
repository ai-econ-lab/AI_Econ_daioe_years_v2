"""Tests for daioe.sources."""

from pathlib import Path

import polars as pl

from daioe.sources import load_sources, remove_military


def test_load_sources_reads_both_parquets(tmp_path: Path) -> None:
    """Both sources load, and SSYK codes with a leading zero stay strings."""
    daioe_path = tmp_path / "daioe.parquet"
    scb_path = tmp_path / "scb.parquet"
    pl.DataFrame({"ssyk2012_4": ["0110 Officers"], "year": [2014]}).write_parquet(
        daioe_path
    )
    pl.DataFrame({"ssyk_code": ["0110"], "count": [5]}).write_parquet(scb_path)

    daioe_lf, scb_lf = load_sources(str(daioe_path), scb_path)

    assert daioe_lf.collect()["ssyk2012_4"].to_list() == ["0110 Officers"]
    assert scb_lf.collect()["ssyk_code"].to_list() == ["0110"]


def test_remove_military_drops_only_codes_starting_with_zero() -> None:
    """Military codes go from both sources; a zero elsewhere in a code is kept."""
    daioe_lf = pl.LazyFrame({"ssyk2012_4": ["0110 Officers", "2011 Other"]})
    scb_lf = pl.LazyFrame({"ssyk_code": ["0", "01", "0110", "2", "2011"]})

    daioe_out, scb_out = remove_military(daioe_lf, scb_lf)

    assert daioe_out.collect()["ssyk2012_4"].to_list() == ["2011 Other"]
    assert scb_out.collect()["ssyk_code"].to_list() == ["2", "2011"]
