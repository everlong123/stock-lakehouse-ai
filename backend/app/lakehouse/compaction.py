"""Optional immutable annual archives. Readers keep their monthly manifest until verified."""

import pandas as pd

from app.lakehouse.contracts import digest
from app.lakehouse.versioning import new_run_id


def compact_years(storage, symbol, version, frame):
    """Verify every archive against the original frame before exposing its index."""
    if (
        frame.empty
        or not frame.symbol.eq(symbol).all()
        or not frame.timestamp.is_monotonic_increasing
    ):
        raise ValueError("Expected ordered single-instrument history")
    prefix = f"_archives/{version}/{symbol}/{new_run_id()}"
    parts = []
    for year, block in frame.groupby(pd.to_datetime(frame.timestamp, utc=True).dt.year):
        key = f"{prefix}/{year}.parquet"
        storage.write_parquet("gold", key, block.reset_index(drop=True))
        checksum = digest(block)
        if digest(storage.read_parquet("gold", key)) != checksum:
            raise ValueError("Compaction verification failed")
        parts.append({"year": int(year), "key": key, "digest": checksum, "rows": len(block)})
    manifest = {"symbol": symbol, "version": version, "parts": parts, "checksum": digest(frame)}
    path = prefix + "/index.json"
    storage.write_json("gold", path, manifest)
    return path, manifest
