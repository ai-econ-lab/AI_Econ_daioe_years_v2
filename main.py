"""
DAIOE Processing Pipeline.

Reads the SCB aggregated parquet already available in data/processed/,
loads the DAIOE exposure index, derives SSYK hierarchy levels, computes
employment-weighted aggregates and percentile ranks, builds 1/3/5-year
employment changes, and writes the final processed parquet.

Run
---
    uv run python main.py
"""

from datetime import UTC, datetime
from pathlib import Path

from src.config import DAIOE_SOURCE, SCB_SOURCE
from src.daioe import (
    derive_ssyk_levels,
    extend_daioe_years,
    flag_carried_forward,
)
from src.employment import add_age_groups, build_scb_ssyk4, compute_changes
from src.exposure import add_exposure_levels, build_all_levels, merge_daioe_scb
from src.log import log
from src.output import build_final_merge, build_processed
from src.sources import load_sources, remove_military


def main() -> None:
    """Run the DAIOE processing pipeline end to end."""
    start = datetime.now(tz=UTC)
    out_path = Path.cwd().resolve() / "data" / "daioe_scb_years_processed.parquet"

    log("=== DAIOE Processing Pipeline ===")

    daioe_lf, scb_lf = load_sources(DAIOE_SOURCE, SCB_SOURCE)
    log("Sources loaded.")

    daioe_lf, scb_lf = remove_military(daioe_lf, scb_lf)

    daioe_lf = derive_ssyk_levels(daioe_lf)
    daioe_extended = extend_daioe_years(daioe_lf, scb_lf)
    log("DAIOE prepared.")

    scb_lf_level4 = build_scb_ssyk4(scb_lf)
    daioe_scb_years = merge_daioe_scb(daioe_extended, scb_lf_level4)

    daioe_all_levels = build_all_levels(daioe_scb_years)
    daioe_all_levels = add_exposure_levels(daioe_all_levels)
    daioe_all_levels = flag_carried_forward(daioe_all_levels, daioe_lf)
    log("DAIOE aggregated across all SSYK levels.")

    scb_lf = add_age_groups(scb_lf)
    final_lf = build_final_merge(scb_lf, daioe_all_levels)

    changes_lf = compute_changes(final_lf)
    processed_lf = build_processed(final_lf, changes_lf)
    log("Changes computed and columns ordered.")

    processed_lf.sink_parquet(out_path)
    log(f"Saved: {out_path}")

    duration = datetime.now(tz=UTC) - start
    log(f"Pipeline complete in {duration}")


if __name__ == "__main__":
    main()
