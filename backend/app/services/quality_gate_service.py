"""Runs the data quality gate and keeps its result where the API can read it.

WHY A SERVICE AND NOT A SCRIPT
------------------------------
The gate produces a snapshot that has to be READ by the API long after the
pass that produced it finished. A script that prints to stdout cannot do
that: the output is gone by the time somebody opens the page, and there is
no record of what the gate said yesterday.

So the gate runs from the cron entrypoint, and this service:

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

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.logging_config import get_logger
from app.core.quality_gate import QualityGateReport, run_gate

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


def _rotation_path() -> Path:
    """Where the rotation cursor lives on the local filesystem.

    The cursor is ALSO written to the storage layer, so it survives a
    container rebuild. The local copy is the fast path: reading a cursor
    must not cost a network round-trip, because it is read at the start of
    every pass.
    """
    from app.core.config import settings

    # Bản cục bộ của con trỏ nằm trong thư mục gốc dữ liệu.
    path = Path(settings.data_root_path) / "quality_gate_rotation.json"
    return path


def load_rotation() -> dict:
    """Read the provider-rotation cursor.

    The local file is the fast path. The storage copy is the fallback, for
    the case where the local filesystem was reset - a fresh container, a
    wiped volume - but the storage layer survived.
    """
    path = _rotation_path()
    # Ưu tiên tệp cục bộ; utf-8-sig chấp nhận cả tệp có dấu BOM.
    if path.is_file():
        try:
            payload = json.loads(path.read_text(encoding="utf-8-sig"))
            # Chỉ chấp nhận JSON dạng đối tượng làm trạng thái con trỏ.
            if isinstance(payload, dict):
                return payload
        except Exception:  # noqa: BLE001 - a corrupt cursor restarts the sweep
            logger.warning("Quality gate rotation file is unreadable; restarting the sweep")

    try:
        # Thử bản trên lakehouse khi bản cục bộ không dùng được.
        payload = _quality_storage().read_json("quality", ROTATION_KEY)
        if isinstance(payload, dict):
            return payload
    except Exception:  # noqa: BLE001 - no cursor yet
        pass
    # Không có trạng thái hợp lệ thì bắt đầu lại từ vị trí đầu tiên.
    return {"cursor": 0}


def save_rotation(rotation: dict) -> None:
    """Persist the provider-rotation cursor."""
    path = _rotation_path()
    try:
        # Tạo thư mục cha khi cần trước khi ghi bản cục bộ.
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rotation), encoding="utf-8")
    except Exception as exc:  # noqa: BLE001 - the cursor is an optimisation
        logger.warning("Quality gate rotation file could not be written: %s", exc)
    try:
        # Ghi bản lưu thứ hai độc lập với kết quả ghi cục bộ.
        _quality_storage().write_json("quality", ROTATION_KEY, rotation)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Quality gate rotation could not be written to storage: %s", exc)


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
    try:
        storage.write_json("quality", LATEST_KEY, payload)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Quality gate snapshot could not be written: %s", exc)
        return
    try:
        # Lưu thêm một bản lịch sử với khóa dựa trên thời điểm kiểm tra.
        storage.write_json("quality", _history_key(report), payload)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Quality gate history entry could not be written: %s", exc)


# Thực hiện kiểm tra rồi ghi kết quả vào kho chất lượng.
def run_and_persist(
    symbols: list[str] | None = None,
    provider_batch: int | None = None,
    provider_window: int | None = None,
    provider_name: str = "yahoo_http",
) -> dict:
    """Run the gate, persist the snapshot, and return it.

    This is the function the cron job calls. It never raises: a gate that
    dies must not take the cron timetable down with it, and the failure has
    to be recorded somewhere visible.
    """
    from app.core.quality_gate import PROVIDER_CHECK_BATCH, PROVIDER_CHECK_WINDOW

    # Nạp con trỏ và truyền cùng đối tượng trạng thái vào bước kiểm tra.
    rotation = load_rotation()
    try:
        report = run_gate(
            symbols=symbols,
            # Giá trị không có hoặc có giá trị Boolean là false dùng mặc định.
            provider_batch=provider_batch or PROVIDER_CHECK_BATCH,
            provider_window=provider_window or PROVIDER_CHECK_WINDOW,
            provider_name=provider_name,
            rotation=rotation,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Data quality gate failed")
        # Tạo kết quả lỗi theo cấu trúc API, với thời điểm UTC dạng ISO 8601.
        payload = {
            "verdict": "failed",
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "elapsed_seconds": 0.0,
            "checks": {
                "gate": {
                    "status": "unavailable",
                    "checked": 0,
                    "failed": 0,
                    "warned": 0,
                    "reason": f"the gate could not run: {exc}",
                    "offenders": [],
                    "details": {},
                }
            },
            "provider_batch_size": 0,
            "provider_batch": [],
        }
        try:
            # Cố gắng lưu lỗi làm kết quả mới nhất; lỗi lưu không ngăn trả kết quả.
            storage = _quality_storage()
            storage.write_json("quality", LATEST_KEY, payload)
        except Exception:  # noqa: BLE001
            pass
        return payload

    # Sau lần chạy thành công, lưu con trỏ đã cập nhật rồi lưu báo cáo.
    save_rotation(rotation)
    persist(report)
    return report.to_dict()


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
            "note": "The quality gate has not run yet.",
        }

    # Lấy tối đa 14 bản gần nhất để trình bày và tính xu hướng.
    history = read_history(limit=14)
    verdicts = [item.get("verdict") for item in history if isinstance(item, dict)]
    checks = _filter_checks_to_universe(latest.get("checks", {}))
    return {
        "verdict": _verdict_from_checks(checks, fallback=latest.get("verdict")),
        "checked_at": latest.get("checked_at"),
        "elapsed_seconds": latest.get("elapsed_seconds"),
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


def _universe_size() -> int:
    from app.core.constants import configured_universe

    return len(configured_universe())


def _filter_checks_to_universe(checks: Any) -> dict[str, Any]:
    """Drop offenders that were removed from the supported universe."""
    if not isinstance(checks, dict):
        return {}
    from app.core.constants import configured_universe

    allowed = set(configured_universe())
    size = len(allowed)
    filtered: dict[str, Any] = {}
    for name, check in checks.items():
        if not isinstance(check, dict):
            filtered[name] = check
            continue
        item = dict(check)
        kept = []
        for o in item.get("offenders") or []:
            token = str(o).split("(")[0].split(":")[0].strip().upper()
            if token in allowed:
                kept.append(o)
        item["offenders"] = kept
        if isinstance(item.get("checked"), int) and item["checked"] > size:
            item["checked"] = size
        if item.get("status") == "failed":
            item["failed"] = len(kept)
            if not kept:
                item["status"] = "warning" if item.get("warned") else "passed"
        filtered[name] = item
    return filtered


def _verdict_from_checks(checks: dict[str, Any], fallback: Any = None) -> str:
    statuses = [c.get("status") for c in checks.values() if isinstance(c, dict)]
    if any(s == "failed" for s in statuses):
        return "failed"
    if any(s in ("warning", "unavailable") for s in statuses):
        return "warning"
    if statuses:
        return "passed"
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
    order = {"passed": 0, "warning": 1, "failed": 2, "unknown": 3}
    if len(verdicts) < 2:
        return "flat"
    # Đảo thứ tự thành cũ đến mới, sau đó so sánh kết quả ở hai đầu.
    ranked = [order.get(v, 2) for v in reversed(verdicts)]
    if ranked[-1] < ranked[0]:
        return "improving"
    if ranked[-1] > ranked[0]:
        return "degrading"
    return "flat"
