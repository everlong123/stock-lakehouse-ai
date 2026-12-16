"""Admin endpoints: auto-refresh service status + manual trigger."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query

from app.core.logging_config import get_logger
from app.schemas.common import ok
from app.services.auto_refresh import get_service

logger = get_logger(__name__)

router = APIRouter(prefix="/admin/auto-refresh", tags=["admin"])


# Trả trạng thái hiện tại và kết quả lần làm mới gần nhất.
# Đọc trạng thái của dịch vụ tự làm mới để theo dõi tiến độ cập nhật nền.
@router.get("/status")
def get_status() -> dict:
    """Return current status + last summary of the auto-refresh service."""
    svc = get_service()
    return ok(
        {
            "running": svc.running,
            "progress": svc.progress,
            "last_started_at": svc.last_started_at.isoformat() if svc.last_started_at else None,
            "last_run_at": svc.last_run_at.isoformat() if svc.last_run_at else None,
            "last_summary": svc.last_summary,
        }
    )


# Đưa lượt làm mới thủ công vào hàng đợi chạy nền.
# Chuyển yêu cầu chạy thủ công vào dịch vụ tự làm mới.
@router.post("/run")
def trigger_run(background_tasks: BackgroundTasks, symbols: Optional[str] = Query(default=None)) -> dict:
    """Trigger a refresh pass.

    - symbols: optional comma-separated list (e.g. "AAPL,MSFT"). If None, refreshes
      the configured default symbol set.
    - The run is queued as a background task so the HTTP response returns immediately.
    """
    svc = get_service()
    # Tách danh sách mã, bỏ khoảng trắng và chuẩn hóa thành chữ hoa.
    target = [s.strip().upper() for s in symbols.split(",") if s.strip()] if symbols else None

    # Ghi lỗi tác vụ nền vì phản hồi HTTP có thể đã được trả về.
    def _job():
        try:
            svc.run_once(target)
        except Exception as exc:
            logger.exception("Manual auto-refresh run failed: %s", exc)

    background_tasks.add_task(_job)
    return ok({"queued": True, "symbols": target or "default"})


# Xóa bộ nhớ đệm theo danh sách mã hoặc xóa toàn bộ khi không truyền mã.
# Xóa bản đọc tạm theo yêu cầu quản trị để lần đọc sau lấy lại dữ liệu.
@router.post("/cache/invalidate")
def invalidate_cache(symbols: Optional[str] = Query(default=None)) -> dict:
    """Drop the API's memoised symbol frames.

    WHY THIS EXISTS
    ---------------
    ``MarketService`` caches each symbol's frame in memory for 15 minutes so
    that browsing many symbols does not re-download the whole lakehouse from
    MinIO every time. That cache is a correctness hazard for anything that
    WRITES to the lakehouse from outside the API process: a backfill or a
    re-ingest run as a standalone script updates Bronze/Silver/Gold, but the
    API keeps serving the pre-write frame until the TTL expires.

    Concretely, on 2026-11-03 a provider-restatement re-ingest corrected
    ``AIR.PA`` in storage, and the API still returned the old close for
    2026-10-19 - a verification run then reported a mismatch that did not
    exist in storage. This endpoint makes the write visible immediately.

    - symbols: optional comma-separated list. If omitted, the ENTIRE cache is
      cleared.
    """
    from app.services.market_service import clear_symbol_cache, invalidate_symbol_cache

    if symbols:
        # Trong biểu thức tạo targets, s lần lượt nhận từng phần tử của symbols.split(','). Phần if giữ
        # lại các phần tử thỏa điều kiện.
        targets = [s.strip().upper() for s in symbols.split(",") if s.strip()]
        for symbol in targets:
            invalidate_symbol_cache(symbol)
        logger.info("Admin: invalidated cache for %s", ", ".join(targets))
        return ok({"invalidated": targets})

    clear_symbol_cache()
    logger.info("Admin: cleared the whole symbol cache")
    return ok({"invalidated": "all"})


# Xác định lại backend lưu trữ sau khi xóa lựa chọn đã lưu trong bộ nhớ đệm.
# Yêu cầu khởi tạo lại kết nối lưu trữ để thử phục hồi khi cấu hình hoặc dịch vụ thay đổi.
@router.post("/storage/reconnect")
def reconnect_storage() -> dict:
    """Re-probe the storage backend and switch back to MinIO if it is up.

    WHY THIS EXISTS
    ---------------
    ``get_storage_backend()`` caches its choice as a process-wide singleton.
    If MinIO is unreachable when the API boots, the backend falls back to the
    local filesystem - and stays there for the whole process lifetime, even
    after MinIO comes back. The System Status page then reports
    ``local_storage_mode`` while the data in MinIO has moved on, so the two
    sources silently disagree.

    This endpoint drops the cached decision and re-resolves it. It is the
    manual counterpart of the automatic fallback: nothing in the read path
    changes, only the storage target.

    Note that ``reset_storage_backend_cache()`` existed but was never called
    from anywhere - the recovery path was unreachable.
    """
    from app.lakehouse.storage_factory import get_storage_backend, reset_storage_backend_cache

    before = get_storage_backend().backend_name
    reset_storage_backend_cache()
    after = get_storage_backend().backend_name
    logger.info("Admin: storage backend re-probed: %s -> %s", before, after)
    return ok({"previous": before, "current": after, "switched": before != after})
