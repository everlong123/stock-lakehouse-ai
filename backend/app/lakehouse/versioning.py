"""Immutable partition and manifest keys used by the daily price pipeline."""

from datetime import datetime, timezone
from uuid import uuid4

import pandas as pd


# Ghép giờ UTC và mã ngẫu nhiên UUID để phân biệt cả những lần chạy bắt đầu trong cùng một giây.
def new_run_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{stamp}-{uuid4().hex}"


# Kết quả là từ điển với các khóa như versions, legacy_rows.
def source_versions(frame, column: str) -> dict:
    """Keep legacy inputs explicitly identifiable when rebuilding old data."""
    if column not in frame:
        return {"versions": [], "legacy_rows": len(frame)}
    values = frame[column]
    return {"versions": sorted(set(values.dropna())), "legacy_rows": int(values.isna().sum())}


def input_ranges(frame):
    """Consecutive bars share partition references. Keep them outside ML columns."""
    if "silver_manifest" not in frame or frame.empty:
        return {}
    ranges = {}
    for symbol, rows in frame.groupby("symbol"):
        refs = rows.sort_values("timestamp").reindex(
            columns=["timestamp", "silver_manifest", "bronze_version"]
        )
        prior = None
        for stamp, silver, bronze in refs.itertuples(index=False, name=None):
            pair = (None if pd.isna(silver) else silver, None if pd.isna(bronze) else bronze)
            when = pd.Timestamp(stamp).isoformat()
            if pair != prior:
                ranges.setdefault(symbol, []).append([when, when, *pair])
                prior = pair
            else:
                ranges[symbol][-1][1] = when
    return ranges
