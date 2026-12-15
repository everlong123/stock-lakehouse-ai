"""Immutable partition and manifest keys used by the daily price pipeline."""

from datetime import datetime, timezone
from uuid import uuid4


def new_run_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{stamp}-{uuid4().hex}"


def source_versions(frame, column: str) -> dict:
    """Keep legacy inputs explicitly identifiable when rebuilding old data."""
    if column not in frame:
        return {"versions": [], "legacy_rows": len(frame)}
    values = frame[column]
    return {"versions": sorted(set(values.dropna())), "legacy_rows": int(values.isna().sum())}
