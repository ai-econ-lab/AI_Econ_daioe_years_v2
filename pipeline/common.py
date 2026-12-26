"""What both stages share: timestamped console logging and data paths."""

from datetime import UTC, datetime
from pathlib import Path

DATA_DIR: Path = Path(__file__).resolve().parent / "data"
# Written by the SCB stage and read by the DAIOE stage.
SCB_PARQUET: Path = DATA_DIR / "processed" / "ssyk12_aggregated_ssyk4_to_ssyk1.parquet"


def log(msg: str) -> None:
    """Print a message with a UTC timestamp."""
    print(f"[{datetime.now(tz=UTC).isoformat(timespec='seconds')}] {msg}")
