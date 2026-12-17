"""Runs the data quality gate and keeps its result where the API can read it.

WHY A SERVICE AND NOT A SCRIPT
------------------------------
The gate produces a snapshot that has to be READ by the API long after the
pass that produced it finished. A script that prints to stdout cannot do
that: the output is gone by the time somebody opens the page, and there is
no record of what the gate said yesterday.

The scheduled job runs the gate, and this service:

* writes the snapshot to the lakehouse's quality layer, so the API can
  serve it without re-running the gate (which costs a network call per
  symbol);
* keeps the provider-rotation CURSOR between passes, so the full sweep
  completes over several passes instead of always checking the same
  symbols;
* keeps a short HISTORY of the snapshots, so the page can show whether the
  verdict is IMPROVING or DEGRADING - a single snapshot says "the data is
  broken now", but a history says "it has been broken since Tuesday".

WHERE THE SNAPSHOT LIVES
------------------------
In the lakehouse's ``quality`` layer, next to the data it describes. That
means the snapshot travels with the data: a backup of the lakehouse carries
the evidence of the lakehouse's own cleanliness, and the snapshot is
written by the same storage backend that wrote the data - MinIO in
production, the local filesystem in a demo - so there is no second source
of truth to keep in sync.
"""

# Dịch vụ lưu kết quả kiểm tra để API đọc lại mà không chạy kiểm tra lần nữa.
from __future__ import annotations

import os
from typing import Any

from app.core.logging_config import get_logger
from app.core.quality_gate import CheckResult, QualityGateReport, run_gate

logger = get_logger(__name__)

#: Where the latest snapshot is written inside the quality layer.
# Khóa ảnh chụp mới nhất trong tầng quality.
LATEST_KEY = "_gate/latest.json"

#: Where the rotation cursor lives between passes.
#:
#: It is stored NEXT to the snapshot rather than in the database, because it
#: is state about the LAKEHOUSE, not about the application. If the database
#: is down, the gate must still be able to run and to remember where it
#: was - otherwise every outage would reset the sweep to the first symbols
#: and the tail of the universe would never be checked.
# Khóa trạng thái luân phiên các mã cần kiểm tra.
ROTATION_KEY = "_gate/rotation.json"

#: How many snapshots the history keeps.
#:
#: 30 is enough to show a month of trend on the page, and small enough that
#: the history directory stays trivial to read.
# Giới hạn đọc mặc định, không phải giới hạn xóa lịch sử.
HISTORY_LIMIT = 30


# Chuyển kết quả của get_storage_backend về nơi gọi hàm.
def _quality_storage():
    """The storage backend used for the gate's own artefacts.

    The lakehouse storage is used, and the ``quality`` layer maps to the
    Silver bucket in MinIO (see ``LAYER_BUCKETS``). That is deliberate: the
    gate's snapshot describes the Silver layer's quality, so it belongs
    beside it rather than in a bucket of its own that nobody would think
    to back up.
    """
    # Backend lưu trữ được chọn theo cấu hình lakehouse.
    from app.lakehouse.storage_factory import get_storage_backend

    return get_storage_backend()


# Chuyển kết quả của storage.read_json về nơi gọi hàm.
def load_rotation() -> dict:
    """Use the same cursor in API and short-lived worker containers."""
    storage = _quality_storage()
    if not storage.exists("quality", ROTATION_KEY):
        return {"cursor": 0}
    return storage.read_json("quality", ROTATION_KEY)


# Trong thân hàm có lời gọi write_json('quality', ROTATION_KEY, rotation).
def save_rotation(rotation: dict) -> None:
    _quality_storage().write_json("quality", ROTATION_KEY, rotation)


# Đọc bản đánh giá chất lượng gần nhất dùng cho trang hệ thống.
def read_latest() -> dict | None:
    """The most recent gate snapshot, or None when the gate has never run.

    A snapshot that cannot be read is reported as ``None`` - "the gate has
    not run", not "the gate passed". The API renders the two differently.
    """
    try:
        # Lỗi đọc hoặc dữ liệu sai kiểu được biểu diễn bằng None, không phải đạt.
        payload = _quality_storage().read_json("quality", LATEST_KEY)
    except Exception:  # noqa: BLE001
        return None
    return payload if isinstance(payload, dict) else None


# Biến history giữ kết quả được chuyển về nơi gọi.
def read_history(limit: int = HISTORY_LIMIT) -> list[dict]:
    """The recent gate snapshots, newest first.

    The history is read from the lakehouse's ``quality`` layer. Each
    snapshot is a separate object, so reading the newest few does not cost
    a download of the whole history.
    """
    storage = _quality_storage()
    try:
        # Liệt kê các đối tượng JSON trong thư mục lịch sử.
        keys = [
            key
            for key in storage.list_objects("quality", "_gate/history/")
            if key.endswith(".json")
        ]
    except Exception:  # noqa: BLE001
        return []

    history: list[dict] = []
    # Tên chứa thời gian: sắp xếp giảm dần để đọc bản mới trước, tối đa limit khóa.
    for key in sorted(keys, reverse=True)[:limit]:
        try:
            payload = storage.read_json("quality", key)
        except Exception:  # noqa: BLE001
            continue
        # Bỏ qua bản lỗi hoặc JSON không phải đối tượng.
        if isinstance(payload, dict):
            history.append(payload)
    return history


# Tạo đường dẫn lưu lần kiểm tra chất lượng từ dấu thời gian, có cả mili giây để phân biệt các lần sát
# nhau.
def _history_key(report: QualityGateReport) -> str:
    """The history object's key for a snapshot.

    The timestamp is used as the key so the history sorts chronologically by
    key name, and the milliseconds are included so two passes in the same
    second do not overwrite each other.
    """
    # Tên theo thứ tự năm đến micro giây cho phép sắp xếp theo thời gian.
    stamp = report.checked_at.strftime("%Y%m%dT%H%M%S%f")
    return f"_gate/history/{stamp}.json"


# Lưu kết quả của một lần chạy để hỗ trợ cả lần đọc mới nhất và tra cứu lịch sử.
def persist(report: QualityGateReport) -> None:
    """Write the snapshot to the lakehouse's quality layer."""
    storage = _quality_storage()
    # Chuyển báo cáo thành đối tượng có thể ghi JSON.
    payload = report.to_dict()
    storage.write_json("quality", _history_key(report), payload)
    storage.write_json("quality", LATEST_KEY, payload)


# Thực hiện kiểm tra rồi ghi kết quả vào kho chất lượng.
def run_and_persist(
    symbols: list[str] | None = None,
    provider_batch: int | None = None,
    provider_window: int | None = None,
    provider_name: str = "yahoo_http",
    storage=None,
) -> dict:
    """Only a universe run may publish the shared snapshot and advance the cursor."""
    from app.core.constants import configured_universe
    from app.core.quality_gate import PROVIDER_CHECK_BATCH, PROVIDER_CHECK_WINDOW

    if storage is None:
        from app.lakehouse import catalog
        if catalog.enabled():
            from app.services.batch_flow import CandidateStore
            key, versions = catalog.pin()
            if key:
                storage = CandidateStore(_quality_storage(), versions)
    publish = symbols is None
    # Python xét publish rồi chỉ tính nhánh được chọn để gán cho rotation.
    rotation = load_rotation() if publish else {"cursor": 0}
    recheck = []
    if publish:
        symbols = sorted(storage.versions if hasattr(storage, "versions") else configured_universe())
        previous = (read_latest() or {}).get("checks", {}).get("provider_agreement", {})
        details = previous.get("details") or {}
        if previous.get("status") == "failed":
            recheck.extend(details.get("mismatched_symbols") or previous.get("offenders") or [])
        recheck.extend(details.get("unverified_symbols") or [])
    else:
        symbols = sorted(set(symbols))
    try:
        report = run_gate(
            recheck_symbols=recheck,
            **({"storage": storage} if storage is not None else {}),
            symbols=symbols,
            # Giá trị không có hoặc có giá trị Boolean là false dùng mặc định.
            provider_batch=(provider_batch or PROVIDER_CHECK_BATCH) if publish else len(symbols),
            provider_window=provider_window or PROVIDER_CHECK_WINDOW,
            provider_name=provider_name,
            rotation=rotation,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Data quality gate failed")
        report = QualityGateReport(verdict="unavailable", checks={
            "gate": CheckResult(status="unavailable", reason=f"the gate could not run: {exc}")
        })

    if publish:
        report.airflow_run_id = os.getenv("BATCH_RUN_ID") or None
        # Surface write failures to the scheduler. Never advance after a lost snapshot.
        persist(report)
        if report.provider_batch and report.verdict != "unavailable":
            save_rotation(rotation)
    return {**report.to_dict(), "scope": "universe" if publish else "selected",
            "symbols_count": len(symbols)}


# Kết quả là từ điển với các khóa như verdict, checked_at, airflow_run_id, elapsed_seconds.
def summary() -> dict[str, Any]:
    """A compact view of the gate's state, for the API.

    The API does not want the whole snapshot - it wants the verdict, the
    per-check status, and enough history to say whether the verdict is
    improving or degrading.
    """
    latest = read_latest()
    # Không có ảnh chụp không đồng nghĩa đạt: trạng thái là unknown.
    if latest is None:
        return {
            "verdict": "unknown",
            "checked_at": None,
            "checks": {},
            "history": [],
            "note": "No saved quality report is available.",
        }

    # Lấy tối đa 14 bản gần nhất để trình bày và tính xu hướng.
    history = read_history(limit=14)
    # Trong biểu thức tạo verdicts, item lần lượt nhận từng phần tử của history. Phần if giữ lại các phần
    # tử thỏa điều kiện.
    verdicts = [item.get("verdict") for item in history if isinstance(item, dict)]
    checks = _filter_checks_to_universe(latest.get("checks", {}))
    return {
        "verdict": _verdict_from_checks(checks, fallback=latest.get("verdict")),
        "checked_at": latest.get("checked_at"),
        "airflow_run_id": latest.get("airflow_run_id"),
        "elapsed_seconds": latest.get("elapsed_seconds"),
        "provider_batch_size": latest.get("provider_batch_size"),
        "checks": checks,
        "history": [
            {
                "checked_at": item.get("checked_at"),
                "verdict": item.get("verdict"),
            }
            for item in history
            if isinstance(item, dict)
        ],
        "verdict_trend": _trend(verdicts),
        "universe_size": _universe_size(),
    }


# Chuyển kết quả của len về nơi gọi hàm.
def _universe_size() -> int:
    from app.core.constants import configured_universe

    return len(configured_universe())


# Biến filtered giữ kết quả được chuyển về nơi gọi.
def _filter_checks_to_universe(checks: Any) -> dict[str, Any]:
    """Separate archived freshness warnings in old reports."""
    if not isinstance(checks, dict):
        return {}
    from app.core.constants import configured_universe

    allowed = set(configured_universe())
    filtered = {}
    # items() lấy từng cặp khóa và giá trị của checks để gán vào (name, check).
    for name, check in checks.items():
        if not isinstance(check, dict):
            continue
        item = dict(check)
        # Older snapshots included archived symbols. Only freshness has an
        # exhaustive warning list when warned == len(offenders). Never hide
        # a failure or infer totals from the truncated 50 examples.
        if name == "freshness" and item.get("status") == "warning":
            offenders = item.get("offenders") or []
            if offenders and len(offenders) == item.get("warned") and not item.get("details", {}).get("missing_symbols"):
                # Trong biểu thức tạo kept, o lần lượt nhận từng phần tử của offenders. Phần if giữ lại
                # các phần tử thỏa điều kiện.
                kept = [o for o in offenders if o.upper() in allowed]
                archived = len(offenders) - len(kept)
                item.update(offenders=kept, warned=len(kept), status="warning" if kept else "passed")
                item["details"] = {**item.get("details", {}), "archived_stale": archived,
                                   "stale_symbols": len(kept)}
        filtered[name] = item
    return filtered


# Đổi fallback or 'unknown' sang chuỗi rồi trả về.
def _verdict_from_checks(checks: dict[str, Any], fallback: Any = None) -> str:
    # Trong biểu thức tạo statuses, c lần lượt nhận từng phần tử của checks.values(). Phần if giữ lại các
    # phần tử thỏa điều kiện.
    statuses = [c.get("status") for c in checks.values() if isinstance(c, dict)]
    if fallback in ("failed", "unavailable"):
        return fallback
    if "unavailable" in statuses:
        return "unavailable"
    if "failed" in statuses:
        return "failed"
    if "warning" in statuses:
        return "warning"
    if statuses:
        return "passed" if all(s == "passed" for s in statuses) else "unknown"
    return str(fallback or "unknown")


# Tóm tắt xu hướng trạng thái qua các lần kiểm tra gần đây.
def _trend(verdicts: list[str]) -> str:
    """Whether the verdict is improving, degrading, or flat.

    The trend is computed from the history's oldest-to-newest order. The
    ranking is the same one the gate uses internally: a check that could
    not run is worse than a check that found a problem, because a problem
    is visible.
    """
    # Điểm càng cao càng xấu; kết quả không nhận diện được xếp như failed.
    order = {"passed": 0, "warning": 1, "failed": 2, "unavailable": 3, "unknown": 3}
    if len(verdicts) < 2:
        return "flat"
    # Đảo thứ tự thành cũ đến mới, sau đó so sánh kết quả ở hai đầu.
    ranked = [order.get(v, 2) for v in reversed(verdicts)]
    if ranked[-1] < ranked[0]:
        return "improving"
    if ranked[-1] > ranked[0]:
        return "degrading"
    return "flat"
