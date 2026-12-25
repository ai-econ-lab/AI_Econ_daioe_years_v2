"""Pipeline constants: data sources, SSYK settings and age groups."""

from pathlib import Path

DATA_DIR: Path = Path(__file__).resolve().parent.parent / "data"

# joseph-data/07_translate_ssyk was renamed and transferred; it is now
# ai-econ-lab/daioe_translations.
DAIOE_SOURCE: str = (
    "https://raw.githubusercontent.com/ai-econ-lab/daioe_translations/main/"
    "03_translated_files/daioe_ssyk2012_translated.csv"
)
# This branch's own workflow already checks out data/processed/
# ssyk12_aggregated_ssyk4_to_ssyk1.parquet (built by scb_pull, committed
# here by workflow 01); this was fetching the same-named file from
# joseph-data/AI_Econ_daioe_years (a different, now-retired repo) instead
# of reading the local copy already sitting in this checkout.
SCB_SOURCE: Path = DATA_DIR / "processed" / "ssyk12_aggregated_ssyk4_to_ssyk1.parquet"
OUTPUT_PATH: Path = DATA_DIR / "daioe_scb_years_processed.parquet"

SSYK12_MIN_YEAR: int = 2014
SSYK4_CODE_LEN: int = 4
QUINTILE_BOUNDS: tuple[int, int, int, int] = (20, 40, 60, 80)

# SCB reports ages 16-64 before 2023 and 16-69 from 2023. Earlier zeros in
# the oldest band mean "not reported", not "nobody employed".
OLDEST_AGE_BAND: str = "065-69"
OLDEST_AGE_BAND_FIRST_YEAR: int = 2023

AGE_MAP: dict[str, str] = {
    "16-24": "Early Career 1 (16-24)",
    "25-29": "Early Career 2 (25-29)",
    "30-34": "Developing (30-34)",
    "35-39": "Mid-Career 1 (35-39)",
    "40-44": "Mid-Career 1 (40-44)",
    "45-49": "Mid-Career 2 (45-49)",
    "50-54": "Senior (50+)",
    "55-59": "Senior (50+)",
    "60-64": "Senior (50+)",
    "065-69": "Senior (50+)",
}
