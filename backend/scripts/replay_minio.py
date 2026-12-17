"""Read-only acceptance over the configured universe. No live publication."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
from time import perf_counter

import pandas as pd

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.exceptions import DataValidationError
from app.lakehouse import contracts
from app.lakehouse.bronze import symbol_prefix
from app.lakehouse.minio_storage import MinioStorageBackend
from app.lakehouse.storage_base import dataframe_to_parquet_bytes, parquet_bytes_to_dataframe
from app.services.auto_refresh import refresh_symbols


@lru_cache(maxsize=1)
def storage():
    return MinioStorageBackend(ensure_buckets=False)


def load(symbol, cutoff):
    store = storage()
    paths = sorted(
        p for p in store.list_objects("silver", symbol_prefix(symbol)) if p.endswith(".parquet")
    )[-6:]
    if not paths:
        raise ValueError("No partitions")
    frame = pd.concat([store.read_parquet("silver", p) for p in paths], ignore_index=True)
    return contracts.confirmed(frame, symbol, cutoff)


def check(symbol, cutoff, benchmark):
    try:
        source = load(symbol, cutoff)
        gold = contracts.compute(source, benchmark)[0]
        contracts.validate_features(gold, symbol)
        back = parquet_bytes_to_dataframe(dataframe_to_parquet_bytes(gold))
        if contracts.digest(gold) != contracts.digest(back):
            raise ValueError("Roundtrip mismatch")
        return len(gold), None
    except Exception as exc:
        return 0, type(exc).__name__ + ": " + str(exc)[:110] if isinstance(
            exc, ValueError | DataValidationError
        ) else type(exc).__name__


def run():
    start = perf_counter()
    cutoff = pd.Timestamp.now(tz="UTC")
    symbols = sorted(set(refresh_symbols()))
    bench = load("^GSPC", cutoff)
    report = dict(
        scope="MinIO last six Silver partitions per symbol, confirmed to Gold, in-memory Parquet checksum",
        cutoff=cutoff.isoformat(),
        symbols=len(symbols),
        benchmark=contracts.digest(bench),
        rows=0,
        errors={},
    )
    with ProcessPoolExecutor(max_workers=3) as pool:
        futures = {s: pool.submit(check, s, cutoff, bench) for s in symbols}
        for i, (symbol, job) in enumerate(futures.items()):
            rows, error = job.result()
            if error:
                report["errors"][symbol] = error
            report["rows"] += rows
            if i % 100 == 0:
                print(i, len(report["errors"]), flush=True)
    report.update(
        passed=len(symbols) - len(report["errors"]), seconds=round(perf_counter() - start, 3)
    )
    return report


if __name__ == "__main__":
    result = run()
    (Path(__file__).resolve().parents[2] / "docs/audits/minio_replay.json").write_text(
        json.dumps(result, indent=2), encoding="utf8"
    )
    print(result["passed"])
    if result["errors"]:
        sys.exit(1)
