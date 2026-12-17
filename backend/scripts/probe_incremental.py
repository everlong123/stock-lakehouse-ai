"""Compare two Gold builds on live read-only inputs, with private local outputs."""

import json
import os
import tempfile
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import sqlalchemy as sa

from app.lakehouse import catalog
from app.lakehouse.local_storage import LocalStorageBackend
from app.lakehouse.minio_storage import MinioStorageBackend
from app.services.batch_flow import Batch


class Store(LocalStorageBackend):
    def __init__(self, root):
        super().__init__(root)
        self.source = MinioStorageBackend(ensure_buckets=False)
        self.parquet_fingerprint = self.source.parquet_fingerprint
        self.full_reads = []

    def read_prefix(self, layer, prefix):
        if layer != "silver":
            raise ValueError(layer)
        self.full_reads.append(prefix)
        return self.source.read_prefix(layer, prefix)

    def read_prefix_window(self, layer, prefix, **kwargs):
        if layer not in {"silver", "bronze"}:
            raise ValueError(layer)
        return self.source.read_prefix_window(layer, prefix, **kwargs)

    def exists(self, layer, path):
        if layer == "silver":
            return self.source.exists(layer, path)
        return super().exists(layer, path)

    def read_json(self, layer, path):
        if layer == "silver":
            return self.source.read_json(layer, path)
        return super().read_json(layer, path)


def measure(store, engine):
    symbols = ["AAPL", "^GSPC", "FPT", "1101.TW"]
    report = {
        "scope": "Gold only, same frozen benchmark. MinIO inputs and local Gold/SQLite. No global gate."
    }
    for run in ("first", "second"):
        batch = Batch(engine, store, run)
        batch.put("initialize", {"symbols": symbols, "active": symbols})
        if run == "first":
            reference = batch.freeze()
        batch.put("freeze", reference)
        store.full_reads.clear()
        start = perf_counter()
        data = batch.gold()
        report[run] = dict(
            seconds=round(perf_counter() - start, 3),
            full_reads=sorted(store.full_reads),
            skipped=[s for s in symbols if data[s].get("skipped_silver_history")],
        )
        if any("error" in d for d in data.values()):
            raise RuntimeError({s: d["error"] for s, d in data.items() if "error" in d})
        if run == "first":
            baseline = data
            rows = [
                dict(symbol=s, instrument=s, decision="PASS", details=d, version=d["version"])
                for s, d in data.items()
            ]
            catalog.publish(engine, batch.key, rows, {"symbols": symbols})
        elif any(data[s][k] != baseline[s][k] for s in symbols for k in ("checksum", "version")):
            raise RuntimeError("Gold changed")
    report["same_version_and_checksum"] = True
    return report


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        engine = sa.create_engine(sa.URL.create("sqlite", database=str(Path(tmp) / "catalog.db")))
        try:
            catalog.metadata.create_all(engine)
            with engine.begin() as conn:
                conn.execute(catalog.head.insert().values(id=1))
            with (
                patch.dict(os.environ, ANCHOR_CATALOG="1", ANCHOR_PIN_RUN=""),
                patch.object(catalog, "database", return_value=engine),
            ):
                result = measure(Store(Path(tmp)), engine)
        finally:
            engine.dispose()
    print(result)
    (Path(__file__).resolve().parents[2] / "docs/audits/incremental.json").write_text(
        json.dumps(result, indent=2), encoding="utf8"
    )
