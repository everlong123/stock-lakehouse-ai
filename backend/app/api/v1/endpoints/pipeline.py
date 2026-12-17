"""API endpoints for Lakehouse pipeline management."""

from __future__ import annotations

from typing import Literal
import re

import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from starlette.concurrency import run_in_threadpool

from app.core.constants import SUPPORTED_INTERVALS, configured_universe
from app.core.config import settings
from app.lakehouse.storage_factory import get_storage_backend
from app.lakehouse.local_storage import LocalStorageBackend
from app.core.logging_config import get_logger
from app.lakehouse.pipeline import LakehousePipeline, PipelineConfig, PipelineRun, run_pipeline

logger = get_logger(__name__)

router = APIRouter(prefix="/pipeline", tags=["lakehouse"])


# ─── Request/Response Models ────────────────────────────────────────────────────


# Khai báo kiểu dữ liệu PipelineRunRequest. Các thuộc tính như symbols, use_minio, skip_silver có kiểu ghi
# sau dấu hai chấm.
class PipelineRunRequest(BaseModel):
    """Request to run the pipeline."""
    symbols: list[str] | None = Field(
        default=None,
        description="List of symbols. If None, uses all supported symbols."
    )
    use_minio: bool | None = Field(
        default=None,
        description="Use MinIO storage backend instead of local."
    )
    skip_silver: bool = Field(
        default=False,
        description="Skip Silver transformation."
    )
    skip_gold: bool = Field(
        default=False,
        description="Skip Gold feature engineering."
    )
    interval: str = Field(
        default="1d",
        description="Data interval (only 1d supported in single-interval lakehouse).",
    )
    lookback_days: int = Field(
        default=3650,
        ge=1,
        le=3650,
        description="Number of days of historical data to fetch (5-10 years).",
    )

    # Biến value giữ kết quả được chuyển về nơi gọi.
    @field_validator("interval")
    @classmethod
    def _validate_interval(cls, value: str) -> str:
        if value not in SUPPORTED_INTERVALS:
            raise ValueError(
                f"Unsupported interval '{value}'. Supported: {SUPPORTED_INTERVALS}."
            )
        return value


# Khai báo kiểu dữ liệu PipelineRunResponse. Các thuộc tính như run_id, status, started_at có kiểu ghi sau
# dấu hai chấm.
class PipelineRunResponse(BaseModel):
    """Response from pipeline run."""
    run_id: str
    status: str
    started_at: str
    completed_at: str | None
    bronze_records: int
    silver_records: int
    gold_records: int
    duplicates_removed: int
    invalid_records: int
    quality_score: float
    symbols_processed: list[str]
    storage_backend: str
    errors: list[str]
    warnings: list[str]


# Khai báo kiểu dữ liệu LayerInfoResponse. Các thuộc tính như symbol, bronze, silver có kiểu ghi sau dấu
# hai chấm.
class LayerInfoResponse(BaseModel):
    """Information about data in a layer."""
    symbol: str
    bronze: dict
    silver: dict
    gold: dict
    storage_backend: str


# Khai báo kiểu dữ liệu StorageStatusResponse. Các thuộc tính như backend, available, details có kiểu ghi
# sau dấu hai chấm.
class StorageStatusResponse(BaseModel):
    """Storage backend status."""
    backend: str
    available: bool
    details: dict | None = None


# ─── Endpoints ──────────────────────────────────────────────────────────────────


# Chạy pipeline lakehouse với cấu hình trong yêu cầu.
# Nhận cấu hình lần chạy và chuyển công việc xử lý dữ liệu cho dịch vụ pipeline.
@router.post("/run", response_model=PipelineRunResponse)
async def run_lakehouse_pipeline(request: PipelineRunRequest) -> PipelineRunResponse:
    """
    Run the complete Lakehouse pipeline (Bronze → Silver → Gold).

    This ingests raw data from sources, cleans it, and engineers features.

    WHY THIS IS OFF-LOADED TO A THREAD
    -----------------------------------
    The pipeline is a long, BLOCKING job: it downloads from the provider,
    then rebuilds Silver and Gold in pandas/pyarrow. Running it directly in
    an ``async def`` handler pins the event loop for the whole job, so every
    other request in the process - including ``/health`` - queues behind it
    and times out.

    ``run_in_threadpool`` hands the blocking call to Starlette's worker
    thread, which keeps the event loop free to serve other requests while
    the pipeline runs.
    """
    from app.lakehouse import catalog
    if catalog.enabled():
        raise HTTPException(409, "Managed publication is enabled. Trigger lakehouse_daily in Airflow.")
    # Build config
    symbols = request.symbols or configured_universe()
    config = PipelineConfig(
        use_minio=request.use_minio if request.use_minio is not None else settings.storage_backend == "minio",
        symbols=symbols,
        interval=request.interval,
        lookback_days=request.lookback_days,
        skip_silver=request.skip_silver,
        skip_gold=request.skip_gold,
    )

    # Chuyển kết quả của PipelineRunResponse về nơi gọi hàm.
    def _run() -> PipelineRunResponse:
        logger.info(f"Starting pipeline for {len(symbols)} symbols")
        pipeline = LakehousePipeline(config)
        result = pipeline.run(symbols)
        pipeline.storage.write_json("quality", f"_pipeline_runs/{result.run_id}.json", result.to_dict())
        return PipelineRunResponse(**result.to_dict())

    return await run_in_threadpool(_run)


# Tra cứu trạng thái lần chạy theo mã định danh.
# Đọc trạng thái theo mã lần chạy để giao diện theo dõi tiến độ.
@router.get("/run/{run_id}", response_model=PipelineRunResponse)
def get_pipeline_run(run_id: str, use_minio: bool | None = None) -> PipelineRunResponse:
    """Read the persisted result of an actual pipeline execution."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", run_id):
        raise HTTPException(status_code=422, detail="Invalid pipeline run identifier.")
    # Python xét use_minio is False rồi chỉ tính nhánh được chọn để gán cho storage.
    storage = LocalStorageBackend() if use_minio is False else get_storage_backend()
    try:
        payload = storage.read_json("quality", f"_pipeline_runs/{run_id}.json")
    except Exception as exc:
        missing = "not found" in str(exc).lower() or "NoSuchKey" in str(exc)
        raise HTTPException(status_code=404 if missing else 503, detail="No stored pipeline run with this identifier." if missing else "Pipeline history storage is unavailable.") from exc
    if not payload:
        raise HTTPException(status_code=404, detail="No stored pipeline run with this identifier.")
    return PipelineRunResponse(**payload)


# Đọc thông tin các tầng dữ liệu theo mã.
# Đọc thông tin hiện có của một mã theo từng tầng lưu trữ.
@router.get("/layers/{symbol}", response_model=LayerInfoResponse)
def get_layer_info(
    symbol: str,
    use_minio: bool | None = Query(default=None, description="Override the configured storage backend.")
) -> LayerInfoResponse:
    """
    Get information about data in all layers for a symbol.
    
    Shows record counts and availability for Bronze, Silver, and Gold layers.
    """
    config = PipelineConfig(use_minio=use_minio if use_minio is not None else settings.storage_backend == "minio")
    pipeline = LakehousePipeline(config)
    info = pipeline.get_layer_info(symbol.upper())
    return LayerInfoResponse(**info)


# Đọc dữ liệu lakehouse theo mã và tùy chọn yêu cầu.
# Trả dữ liệu của mã từ tầng được yêu cầu.
@router.get("/data/{symbol}")
def get_lakehouse_data(
    symbol: str,
    layer: Literal["bronze", "silver", "gold"] = Query(default="gold"),
    limit: int = Query(default=100, ge=1, le=10000),
    use_minio: bool | None = Query(default=None),
) -> dict:
    """
    Get data from a specific layer.
    
    Returns up to `limit` rows sorted by timestamp.
    """
    config = PipelineConfig(use_minio=use_minio if use_minio is not None else settings.storage_backend == "minio")
    pipeline = LakehousePipeline(config)
    
    try:
        df = pipeline.get_data(symbol.upper(), layer)
        if df.empty:
            return {
                "symbol": symbol.upper(),
                "layer": layer,
                "count": 0,
                "data": [],
            }
        
        # Sort and limit
        df = df.sort_values("timestamp", ascending=False).head(limit)
        
        # Convert to dict, handling datetime serialization
        records = []
        for _, row in df.iterrows():
            record = {}
            # items() lấy từng cặp khóa và giá trị của row để gán vào (col, val).
            for col, val in row.items():
                if pd.isna(val):
                    record[col] = None
                elif hasattr(val, 'isoformat'):
                    record[col] = val.isoformat()
                else:
                    record[col] = val
            records.append(record)
        
        return {
            "symbol": symbol.upper(),
            "layer": layer,
            "count": len(records),
            "data": records,
        }
    except Exception as e:
        logger.error(f"Failed to get data for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Kiểm tra trạng thái backend lưu trữ.
# Trả tên backend lưu trữ cùng trạng thái khả dụng.
@router.get("/storage/status", response_model=StorageStatusResponse)
def get_storage_status() -> StorageStatusResponse:
    """Get status of the storage backend."""
    from app.lakehouse import get_storage_backend
    
    try:
        storage = get_storage_backend()
        health = storage.health()
        return StorageStatusResponse(
            backend=health.get("backend", "unknown"),
            available=health.get("available", False),
            details=health,
        )
    except Exception as e:
        return StorageStatusResponse(
            backend="unknown",
            available=False,
            details={"error": str(e)},
        )


# Liệt kê các mã được hỗ trợ.
@router.get("/symbols/supported")
def get_supported_symbols() -> dict:
    """Get list of supported symbols."""
    symbols = configured_universe()
    return {
        "symbols": symbols,
        "count": len(symbols),
        "intervals": SUPPORTED_INTERVALS,
    }


# Khởi tạo lưu trữ theo cấu hình yêu cầu.
@router.post("/storage/initialize")
def initialize_storage(
    use_minio: bool = Query(default=True),
) -> dict:
    """
    Initialize storage buckets/paths.
    
    For MinIO: creates buckets if they don't exist.
    For local: creates directories if they don't exist.
    """
    from app.lakehouse import MinioStorageBackend
    
    try:
        if use_minio:
            storage = MinioStorageBackend()
            health = storage.health()
            if health.get("available"):
                return {
                    "backend": "minio",
                    "status": "initialized",
                    "buckets": list(set(storage._bucket(l) for l in ["bronze", "silver", "gold"])),
                }
            return {
                "backend": "minio",
                "status": "failed",
                "error": "MinIO not available",
            }
        return {
            "backend": "local",
            "status": "initialized",
        }
    except Exception as e:
        logger.error(f"Storage initialization failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
