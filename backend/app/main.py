"""FastAPI application entrypoint."""

from __future__ import annotations

import re
from time import perf_counter
from uuid import uuid4
from pathlib import Path

from dotenv import load_dotenv
from contextlib import asynccontextmanager

import numpy as np
import pandas as pd
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder as _orig_encode


# Chuyển kết quả của _orig_encode về nơi gọi hàm.
def _np_safe_encode(obj, *args, **kwargs):
    """Numpy/pandas-aware encoder patch for FastAPI."""
    # Chuyển dữ liệu Pandas sang danh sách JSON và đổi ngày giờ thành chuỗi.
    if isinstance(obj, pd.DataFrame):
        df = obj.replace({pd.NA: None, np.nan: None})
        for col in df.columns:
            if pd.api.types.is_datetime64_any_dtype(df[col]):
                df[col] = df[col].astype(str)
        return df.to_dict(orient="records")
    if isinstance(obj, pd.Series):
        s = obj.replace({pd.NA: None, np.nan: None})
        if pd.api.types.is_datetime64_any_dtype(s):
            s = s.astype(str)
        return s.tolist()
    # Đưa một mốc thời gian đơn lẻ về chuỗi ISO để JSON đọc được.
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    # Đổi các kiểu số và Boolean của NumPy sang kiểu chuẩn mà JSON hỗ trợ.
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        # Trả null cho NaN và vô cực vì JSON chuẩn không có các giá trị này.
        if np.isnan(obj) or np.isinf(obj):
            return None
        return float(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, (np.datetime64, np.timedelta64)):
        return str(obj)
    # objects without __dict__ that aren't basic types
    if not hasattr(obj, "__dict__") and not isinstance(
        obj, (str, int, float, bool, list, dict, tuple, type(None), bytes, bytearray)
    ):
        return str(obj)
    # Dùng bộ mã hóa mặc định của FastAPI cho các kiểu phổ thông.
    return _orig_encode(obj, *args, **kwargs)


# Dùng cùng bộ mã hóa khi gọi trực tiếp và khi FastAPI tạo phản hồi từ route.
import fastapi.encoders as _fe
_fe.jsonable_encoder = _np_safe_encode
import fastapi.routing as _fr
_fr.jsonable_encoder = _np_safe_encode

# Launcher settings win over per-machine defaults. Resolve them before settings is constructed.
for filename in (".env.local", ".env"):
    load_dotenv(Path(__file__).resolve().parents[1] / filename, override=False)

from app.api.v1.router import api_router
from app.api.v1.endpoints.health import restore_layer_counts, warm_layer_counts
from app.core.config import settings
from app.core.exceptions import StockLakehouseError
from app.core.heavy_worker import shutdown_pool
from app.core.logging_config import get_logger, setup_logging
from app.core.request_gate import request_finished, request_started
from app.core.seeding import set_global_seed
from app.schemas.common import fail
from app.services.auto_refresh import start_auto_refresh, stop_auto_refresh
from app.services.crawler_service import start_crawler, stop_crawler

setup_logging()
set_global_seed(settings.random_seed)
logger = get_logger(__name__)


# Trong thân hàm có lời gọi logger.info('Background services stopped').
@asynccontextmanager
async def lifespan(_app: FastAPI):
    # ── startup ──
    # Apply database migrations (Alembic). The script auto-falls back to
    # Base.metadata.create_all + stamp head on first run if alembic.ini is
    # not yet set up.
    try:
        from scripts.init_database import create_database_if_needed, run_migrations

        create_database_if_needed()
        run_migrations()
    except Exception as exc:
        logger.warning("DB init skipped: %s", exc)
    # Khởi động bộ thu thập dữ liệu và thử bật công việc tự cập nhật.
    crawler = start_crawler()
    if crawler:
        logger.info("Stock crawler started successfully")
    try:
        start_auto_refresh()
    except Exception as exc:
        logger.exception("Failed to start auto-refresh service: %s", exc)
    # Pre-warm the System Status page counts so the first request returns
    # immediately instead of blocking the user for ~15-30s. Skippable via
    # WARM_LAYER_COUNTS_ON_START=false — the warmup walks ~300k objects in
    # MinIO, which costs 20-30s of CPU on every boot.
    if settings.warm_layer_counts_on_start:
        try:
            warm_layer_counts()
        except Exception as exc:
            logger.warning("layer-count warmup failed: %s", exc)
    else:
        logger.info("layer-count warmup skipped (WARM_LAYER_COUNTS_ON_START=false)")
    # Restore the counts a previous run persisted. Recomputing them walks
    # ~340k MinIO object keys, and while the auto-refresh pass holds the GIL
    # that job can take minutes - so after a restart the System Status page
    # would show zeros for a long time. The persisted numbers are a
    # slow-moving statistic, so serving them immediately is accurate enough,
    # and the background job refines them.
    try:
        restore_layer_counts()
    except Exception as exc:
        logger.warning("layer-count restore failed: %s", exc)
    # Trước yield là khởi động. Sau yield là dừng dịch vụ khi FastAPI tắt.
    yield
    # ── shutdown ──
    stop_auto_refresh()
    stop_crawler()
    # Tear down the CPU-bound job process pool. The children are daemonic
    # workers, so leaving them alive would keep the interpreter from exiting
    # cleanly on shutdown.
    shutdown_pool()
    logger.info("Background services stopped")


app = FastAPI(
    title=settings.app_name,
    description=(
        "Anchor — nền tảng phân tích thị trường và dự báo chứng khoán. "
        "Kết quả không phải khuyến nghị đầu tư và không cam kết lợi nhuận."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Cho phép frontend từ những địa chỉ đã cấu hình gọi API qua trình duyệt.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "Server-Timing"],
)

# Nén phản hồi từ 1 KiB trở lên để giảm dung lượng tải về, nhất là lịch sử giá nhiều phiên.
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=6)


@app.middleware("http")
async def track_inflight_requests(request: Request, call_next):
    """Defer heavy background work while serving interactive requests."""
    request_started()
    started = perf_counter()
    request.state.request_id = uuid4().hex
    try:
        response = await call_next(request)
        elapsed = (perf_counter() - started) * 1000
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["Server-Timing"] = f"app;dur={elapsed:.2f}"
        logger.info("request_id=%s method=%s route=%s status=%d duration_ms=%.2f",
                    request.state.request_id, request.method, getattr(request.scope.get("route"), "path", "-"),
                    response.status_code, elapsed)
        return response
    finally:
        request_finished()


def api_error(request, status, code, message, detail=None, headers=None):
    rid = getattr(request.state, "request_id", None) or uuid4().hex
    content = {**fail(message), "code": code, "request_id": rid,
               "detail": message if detail is None else detail}
    return JSONResponse(status_code=status, content=content, headers={**(headers or {}), "X-Request-ID": rid})


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    message = exc.detail if isinstance(exc.detail, str) else "Request failed"
    return api_error(request, exc.status_code, f"HTTP_{exc.status_code}", message, exc.detail, exc.headers)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    errors = [{k: error[k] for k in ("loc", "msg", "type")} for error in exc.errors()]
    return api_error(request, 422, "INVALID_REQUEST", "Invalid request parameters", errors)


# Gắn các API nghiệp vụ vào chung một tiền tố đường dẫn.
app.include_router(api_router, prefix=settings.api_prefix)


# Chuyển kết quả của JSONResponse về nơi gọi hàm.
@app.exception_handler(StockLakehouseError)
async def domain_exception_handler(_request: Request, exc: StockLakehouseError) -> JSONResponse:
    logger.warning("Domain error: %s", exc.message)
    code = re.sub(r"(?<=[a-z])(?=[A-Z])", "_", type(exc).__name__).upper()
    return api_error(_request, exc.status_code, code, exc.message)


# Chuyển kết quả của JSONResponse về nơi gọi hàm.
@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error request_id=%s", getattr(_request.state, "request_id", None))
    # Ghi chi tiết lỗi vào nhật ký và chỉ trả thông báo chung cho bên gọi API.
    return api_error(_request, 500, "INTERNAL_ERROR", "Internal server error.")


# FastAPI gọi hàm này khi nhận yêu cầu GET tại đường dẫn con '/'.
@app.get("/")
def root() -> dict:
    return {
        "success": True,
        "data": {
            "name": settings.app_name,
            "docs": "/docs",
            "api": settings.api_prefix,
        },
        "message": "Stock analytics and forecasting. Not investment advice.",
    }
