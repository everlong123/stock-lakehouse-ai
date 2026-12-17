"""The data quality gate's endpoints: what the lakehouse knows about itself.

WHY THESE ENDPOINTS EXIST
--------------------------
Every other endpoint answers a question about the DATA: what is the price,
what is the forecast, what did the backtest earn. This one answers the
question about the DATA ITSELF: is it clean, and since when.

The answer has to be reachable from the browser, because a quality report
that lives in a terminal is a quality report nobody reads. And it has to be
an endpoint rather than a computed-on-demand value, because the gate costs
a network call per symbol - recomputing it on every page load would be
both slow and pointless.

WHY THE ENDPOINT SERVES A STORED SNAPSHOT
------------------------------------------
Scheduled jobs and explicit full checks publish snapshots. Read requests reuse them.

  * the gate is slow enough (a provider round-trip per symbol) that
    running it on demand would make the page unusable;
  * a gate that recomputes on every request would show a DIFFERENT answer
    every time, and a quality signal that flickers is not a signal.

Use POST /gate/run for an explicit check.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query

from app.core.logging_config import get_logger
from app.schemas.common import ok

logger = get_logger(__name__)

router = APIRouter(prefix="/quality", tags=["quality"])


# FastAPI gọi hàm này khi nhận yêu cầu GET tại đường dẫn con '/gate'.
@router.get("/gate")
def quality_gate(run: bool = False) -> dict:
    """Read the latest published snapshot without starting a batch."""
    from app.services.quality_gate_service import summary

    if run:
        raise HTTPException(400, "Use POST /quality/gate/run to start a check")
    return ok(summary())


# Trả lịch sử snapshot với giới hạn số bản ghi được kiểm tra bởi Query.
# Trả các kết quả trước đó để quan sát diễn biến qua nhiều lần kiểm tra.
@router.get("/gate/history")
def quality_gate_history(limit: int = Query(default=30, ge=1, le=100)) -> dict:
    """The recent gate snapshots, newest first."""
    from app.services.quality_gate_service import read_history

    return ok({"history": read_history(limit=limit)})


# Chạy kiểm tra chất lượng thủ công cho danh sách mã hoặc toàn bộ tập mã.
# Chạy kiểm tra chất lượng và cập nhật kết quả dùng cho các lần đọc sau.
@router.post("/gate/run")
def run_quality_gate(
    symbols: str | None = Query(
        default=None,
        description="Comma-separated symbols to check. Omit for the whole universe.",
    ),
) -> dict:
    """Run the gate now, and return the fresh snapshot.

    This is the manual counterpart of the scheduled job. It is a POST because
    it does work that costs minutes on a full universe, and a GET endpoint
    that a browser could trigger by prefetching would be a liability.
    """
    from app.services.quality_gate_service import run_and_persist

    # Tách và chuẩn hóa mã; None giữ cách chọn tập mã mặc định của dịch vụ.
    targets = [s.strip().upper() for s in symbols.split(",") if s.strip()] if symbols else None
    if symbols is not None and not targets:
        raise HTTPException(422, "Provide at least one symbol or omit symbols")
    payload = run_and_persist(symbols=targets)
    return ok(payload, message="The quality gate ran.")


@router.get("/batches")
def batch_status(batch: str | None = Query(default=None, pattern="^[a-f0-9]{64}$")) -> dict:
    from app.services.snapshot_status import batches

    try:
        return ok(batches(batch))
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/lineage")
def snapshot_lineage(batch: str = Query(pattern="^[a-f0-9]{64}$"),
                     symbol: str = Query(min_length=1, max_length=32)) -> dict:
    from app.services.snapshot_status import lineage

    try:
        return ok(lineage(batch, symbol.upper()))
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/session")
def session_trace(
    symbol: str = Query(pattern=r"^[a-zA-Z0-9^][a-zA-Z0-9.^=_-]{0,31}$"),
    version: str | None = Query(default=None, pattern="^[a-zA-Z0-9_-]{1,64}$"),
    session: date | None = Query(default=None, ge=date(1900, 1, 1)),
) -> dict:
    """Audit one exchange session from a published Gold version. Omit session for the latest bar."""
    from app.services.session_trace import trace

    try:
        return ok(trace(symbol.upper(), version, session))
    except LookupError as exc:
        raise HTTPException(404, "Unknown published session or version") from exc
