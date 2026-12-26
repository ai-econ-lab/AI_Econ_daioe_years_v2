"""
SCB Employment Pipeline.

Downloads yearly employment by occupation, age and sex from Statistics Sweden
(SCB), merges the overlapping SSYK 2012 tables into one series, adds it up to
all four SSYK levels, and writes the parquet used by pipeline/daioe.
"""

from datetime import UTC, datetime

from common import log
from scb.aggregate import add_names, aggregate_levels, load_names
from scb.config import (
    NAMES_PATH,
    OUTPUT_PATH,
    PROCESSED_DIR,
    RAW_DIR,
    SSYK12_TABLES,
    SSYK96_TABLES,
)
from scb.merge import merge_tables
from scb.pull import pull_optional_tables, pull_tables


def run_scb() -> None:
    """Run the SCB employment pipeline end to end."""
    start = datetime.now(tz=UTC)
    log("=== SCB Employment Pipeline ===")

    raw = pull_tables(SSYK12_TABLES) | pull_optional_tables(SSYK96_TABLES)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for name, table in raw.items():
        table.write_parquet(RAW_DIR / f"{name}.parquet")

    merged = merge_tables([raw[name] for name in SSYK12_TABLES])

    final = add_names(aggregate_levels(merged), load_names(NAMES_PATH))
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    final.write_parquet(OUTPUT_PATH)
    log(f"Saved: {OUTPUT_PATH} ({final.height:,} rows)")

    log(f"Pipeline complete in {datetime.now(tz=UTC) - start}")
