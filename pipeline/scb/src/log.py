"""Timestamped console logging."""

from datetime import UTC, datetime


def log(msg: str) -> None:
    """Print a message with a UTC timestamp."""
    print(f"[{datetime.now(tz=UTC).isoformat(timespec='seconds')}] {msg}")
