"""Pipeline constants: data sources, SSYK settings and age groups."""

from pathlib import Path

STAGE_DIR: Path = Path(__file__).resolve().parent.parent

# joseph-data/07_translate_ssyk was renamed and transferred; it is now
# ai-econ-lab/daioe_translations.
DAIOE_SOURCE: str = (
    "https://raw.githubusercontent.com/ai-econ-lab/daioe_translations/main/"
    "03_translated_files/daioe_ssyk2012_translated.parquet"
)
# Written by pipeline/scb, which has to run first.
SCB_SOURCE: Path = (
    STAGE_DIR.parent / "scb/data/processed/ssyk12_aggregated_ssyk4_to_ssyk1.parquet"
)
# Not the app's copy in data/: the workflow checks the file before copying it.
OUTPUT_PATH: Path = STAGE_DIR / "data" / "daioe_scb_years_processed.parquet"

SSYK12_MIN_YEAR: int = 2014
SSYK4_CODE_LEN: int = 4
QUINTILE_BOUNDS: tuple[int, int, int, int] = (20, 40, 60, 80)

# SCB reports ages 16-64 before 2023 and 16-69 from 2023. The SCB table still
# has the oldest band in earlier years, filled with zeros.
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
