"""Pipeline constants: file locations, SCB tables and SSYK settings."""

from pathlib import Path

from common import DATA_DIR, SCB_PARQUET

RAW_DIR: Path = DATA_DIR / "raw"
OUTPUT_PATH: Path = SCB_PARQUET
PROCESSED_DIR: Path = OUTPUT_PATH.parent

NAMES_PATH: Path = Path(__file__).resolve().parent / "structure_ssyk12.csv"

# Language and folder path of a table in SCB's database.
TableSpec = tuple[str, str, str, str, str]

# SSYK 2012 tables, newest first. The order decides which table wins for
# years that appear in more than one (2020 and 2021).
SSYK12_TABLES: dict[str, TableSpec] = {
    "ssyk12_20_to_24": ("en", "AM", "AM0208", "AM0208E", "YREG51BAS"),
    "ssyk12_19_to_21": ("en", "AM", "AM0208", "AM0208E", "YREG51N"),
    "ssyk12_14_to_18": ("en", "AM", "AM0208", "AM0208E", "YREG51"),
}
# Older classification: saved to data/raw but not merged with SSYK 2012.
SSYK96_TABLES: dict[str, TableSpec] = {
    "ssyk96_05_to_13": ("en", "AM", "AM0208", "AM0208E", "Yreg34"),
}

# SCB's code for "occupations unidentifiable".
UNIDENTIFIED_CODE: str = "0002"
SSYK_DIGITS: tuple[int, ...] = (4, 3, 2, 1)

# Fixed row orders, so identical data always gives identical files.
RAW_SORT: list[str] = ["code", "year", "sex", "age"]
OUTPUT_SORT: list[str] = ["level", "ssyk_code", "age", "sex", "year"]
