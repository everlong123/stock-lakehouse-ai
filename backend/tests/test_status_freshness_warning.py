"""The System Status page must say when the lakehouse is a stale snapshot.

WHY THIS FILE EXISTS
--------------------
When MinIO is unreachable the backend falls back to the local filesystem
copy of the lakehouse. That copy is a real dataset, so every price still
looks plausible - but it is a SNAPSHOT, frozen at whatever day the last
successful ingest happened.

Measured on 2026-11-22: ``backend/data/`` still held 42,665 bronze /
33,472 silver / 32,984 gold files, all last written on 2026-11-20 - two
days behind MinIO. Had MinIO been down, the web would have served those
two-day-old prices while every service reported "online".

A green "online" row next to silently stale prices is exactly what this
project forbids: a number that looks real and is not current, with
nothing saying so. So ``/system/status`` states it explicitly.

Run from the backend directory:

    .venv/Scripts/python.exe tests/test_status_freshness_warning.py
"""

# Kiểm tra thông báo giao diện hệ thống nhận được khi lịch sử thị trường đã cũ.
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api.v1.endpoints import health  # noqa: E402

FAILURES: list[str] = []


# In kết quả của điều kiện đang kiểm tra và ghi tên bước lỗi vào danh sách để tổng kết.
def check(name: str, condition: bool) -> None:
    if condition:
        print(f"  [ OK ] {name}")
    else:
        print(f"  [FAIL] {name}")
        FAILURES.append(name)


# Lớp _FakeStorage gom các thao tác như health vào cùng một kiểu đối tượng.
class _FakeStorage:
    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.backend_name.
    def __init__(self, name: str) -> None:
        self.backend_name = name

    # Kết quả là từ điển với khóa available.
    def health(self):
        return {"available": True}


# Biến envelope giữ kết quả được chuyển về nơi gọi.
def _status_with(storage_name: str) -> dict:
    """Call ``system_status`` with the storage backend faked."""
    original_storage = health.get_storage_backend
    original_counts = health._layer_counts_snapshot
    original_backend = health.settings.storage_backend
    health.settings.storage_backend = "minio"
    original_mysql = health.check_database_connection
    original_gate = health._quality_gate_status

    health.get_storage_backend = lambda: _FakeStorage(storage_name)
    health._layer_counts_snapshot = lambda: ({}, "ready")
    health.check_database_connection = lambda: True
    health._quality_gate_status = lambda: {"verdict": "unknown"}
    try:
        envelope = health.system_status()
    finally:
        health.get_storage_backend = original_storage
        health._layer_counts_snapshot = original_counts
        health.settings.storage_backend = original_backend
        health.check_database_connection = original_mysql
        health._quality_gate_status = original_gate
    # ``system_status`` returns the standard response envelope
    # ``{success, data, message}``; the payload under test is ``data``.
    if isinstance(envelope, dict) and "data" in envelope:
        return envelope["data"]
    return envelope


# Trong thân hàm có lời gọi print('all checks passed').
def main() -> int:
    print("status freshness warning")

    # ── 1. MinIO healthy: no warning ─────────────────────────────────────
    healthy = _status_with("minio")
    check(
        "a healthy MinIO backend raises no freshness warning",
        "data_freshness_warning" not in healthy,
    )
    check(
        "a healthy MinIO backend still reports the storage backend",
        healthy.get("storage_backend") == "minio",
    )

    # ── 2. Local fallback: the warning MUST be there ─────────────────────
    degraded = _status_with("local")
    warning = degraded.get("data_freshness_warning")
    check(
        "a local-fallback backend raises a freshness warning",
        bool(warning),
    )
    check(
        "the warning says the data may be old",
        bool(warning) and "old" in warning.lower(),
    )
    check(
        "the warning tells the user what to do",
        bool(warning) and "minio" in warning.lower(),
    )
    check(
        "the warning explains it is a snapshot, not the live lakehouse",
        bool(warning) and "snapshot" in warning.lower(),
    )
    check(
        "the degraded status still reports the storage backend honestly",
        degraded.get("storage_backend") == "local",
    )

    # ── 3. The MinIO row must not claim "connected" while degraded ───────
    check(
        "the MinIO row does not claim connected in local mode",
        degraded.get("minio", {}).get("status") != "connected",
    )

    print()
    if FAILURES:
        print(f"{len(FAILURES)} check(s) FAILED: {', '.join(FAILURES)}")
        return 1
    print("all checks passed")
    return 0


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    raise SystemExit(main())
