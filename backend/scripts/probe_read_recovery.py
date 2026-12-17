"""Simulate a client-side reset, read real Silver on retry and check Airflow health."""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from urllib.request import urlopen

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.exceptions import StorageError
from app.lakehouse.contracts import digest
from app.lakehouse.minio_storage import MinioStorageBackend


def probe():
    store = MinioStorageBackend(ensure_buckets=False)
    key = sorted(k for k in store.list_objects("silver", "symbol=AAPL/") if k.endswith(".parquet"))[
        -2
    ]
    expected = digest(store.read_parquet("silver", key))
    original = store.client.get_object

    def reset_once(*args, **kwargs):
        if request.call_count == 1:
            raise ConnectionResetError("connection reset")
        return original(*args, **kwargs)

    with patch.object(store.client, "get_object", side_effect=reset_once) as request:
        actual = digest(store.read_parquet("silver", key))
        if actual != expected or request.call_count < 2:
            raise RuntimeError("Retry failed")
        calls = request.call_count
    with patch.object(
        store.client, "get_object", side_effect=ConnectionResetError("connection reset")
    ) as request:
        try:
            store.read_parquet("silver", key)
        except StorageError:
            failed_calls = request.call_count
        else:
            raise RuntimeError("Read accepted after exhausted retries")
    try:
        with urlopen("http://127.0.0.1:8088/health", timeout=20) as response:
            health = json.load(response)
    except OSError as exc:
        health = {name: {"status": type(exc).__name__} for name in ("scheduler", "metadatabase")}
    return dict(
        at=datetime.now(UTC).isoformat(),
        scope="Client-side reset injection, real MinIO GET, Airflow health only",
        object=key,
        retry_calls=calls,
        checksum_match=True,
        failed_closed_after=failed_calls,
        scheduler=health["scheduler"]["status"],
        metadatabase=health["metadatabase"]["status"],
    )


if __name__ == "__main__":
    result = probe()
    (Path(__file__).resolve().parents[2] / "docs/audits/read_recovery.json").write_text(
        json.dumps(result, indent=2), encoding="utf8"
    )
    print(result)
    if result["scheduler"] != "healthy" or result["metadatabase"] != "healthy":
        sys.exit(1)
