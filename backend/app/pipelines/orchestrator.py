"""
Medallion pipeline orchestrator — single entry point for Bronze → Silver → Gold.

This module replaces the fragmented pipeline files:

    ingest_symbol        ← ingestion.py
    transform_to_silver  ← transformation.py
    validate_ohlc_frame  ← validation.py
    build_quality_report ← quality.py
    assert_quality_passed← quality.py
    build_gold_layer     ← feature_pipeline.py
    run_symbol_pipeline ← pipeline_runner.py

Usage::

    from app.pipelines import run_symbol_pipeline
    result = run_symbol_pipeline("AAPL")
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pandas as pd

from app.core.exceptions import DataValidationError
from app.core.logging_config import get_logger
from app.data_sources.factory import get_data_provider
from app.lakehouse.bronze import BronzeLayer, symbol_prefix
from app.lakehouse.gold import GoldLayer
from app.lakehouse.silver import SilverLayer
from app.services.market_service import invalidate_symbol_cache

logger = get_logger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# STAGE 1: Ingestion
# ─────────────────────────────────────────────────────────────────────────────


# Biến metadata giữ kết quả được chuyển về nơi gọi.
def ingest_symbol(
    symbol: str,
    interval: str = "1d",
    start: datetime | None = None,
    end: datetime | None = None,
    source_name: str | None = None,
) -> dict:
    """Fetch OHLCV from the configured provider and append to Bronze.

    Args:
        symbol:      Ticker, e.g. "AAPL" or "VCB"
        interval:   "1d" (the only interval the lakehouse ingests)
        start:      Start of date range (default: 730 days ago)
        end:        End of date range (default: now)
        source_name: Override DATA_SOURCE env var

    Returns:
        dict with keys: records_received, records_written, duplicate_count, paths, lineage
    """
    # Chọn nguồn giá theo yêu cầu. Nếu không chỉ định thì dùng nguồn mặc định của ứng dụng.
    provider = get_data_provider(source_name)
    frame = provider.get_historical_data(
        symbol=symbol, start=start, end=end, interval=interval
    )
    # Lưu dữ liệu thô vào Bronze kèm nguồn, mã và khoảng thời gian để truy vết.
    bronze = BronzeLayer()
    metadata = bronze.append(
        frame,
        lineage={
            "provider": provider.source_name,
            "symbol": symbol.upper(),
            "interval": interval,
            "start": start.isoformat() if start else None,
            "end": end.isoformat() if end else None,
        },
    )
    logger.info(
        "Ingestion complete for %s: %s rows", symbol, metadata["records_received"]
    )
    return metadata


# ─────────────────────────────────────────────────────────────────────────────
# STAGE 2: Validation (used by Silver / tests)
# ─────────────────────────────────────────────────────────────────────────────


# Kết quả là từ điển với các khóa như row_count, missing_count, duplicate_count, invalid_ohlc_count.
def validate_ohlc_frame(frame: pd.DataFrame) -> dict[str, int]:
    """Count validation issues without mutating the input.

    Returns a dict with keys: row_count, missing_count, duplicate_count,
    invalid_ohlc_count, invalid_volume_count.

    Raises DataValidationError if required columns are absent.
    """
    # Kiểm tra cấu trúc của bảng trước khi đếm các lỗi trong từng dòng.
    required = ["symbol", "timestamp", "open", "high", "low", "close", "volume"]
    # Trong biểu thức tạo missing_cols, col lần lượt nhận từng phần tử của required. Phần if giữ lại các
    # phần tử thỏa điều kiện.
    missing_cols = [col for col in required if col not in frame.columns]
    if missing_cols:
        raise DataValidationError(f"Validation missing columns: {missing_cols}")

    # Đếm dòng có ít nhất một ô bắt buộc bị thiếu. Xác định dòng trùng theo mã và thời điểm.
    missing_count = int(frame[required].isna().any(axis=1).sum())
    duplicate_count = int(frame.duplicated(subset=["symbol", "timestamp"]).sum())
    # Đỉnh phải bao phủ giá mở và đóng, đáy phải nằm dưới hai giá đó, và đỉnh không thấp hơn đáy.
    invalid_ohlc_count = int(
        (
            ~(
                (frame["high"] >= frame["open"])
                & (frame["high"] >= frame["close"])
                & (frame["low"] <= frame["open"])
                & (frame["low"] <= frame["close"])
                & (frame["high"] >= frame["low"])
            )
        ).sum()
    )
    # Đếm mọi khối lượng không hữu hạn hoặc âm. NaN đã được tính trong
    # missing_count, nhưng vẫn được tính là lỗi volume khi kiểm tra trực tiếp.
    import numpy as np

    invalid_volume_count = int(
        (
            (~np.isfinite(frame["volume"].to_numpy(dtype=float)))
            | (frame["volume"] < 0)
        ).sum()
    )
    return {
        "row_count": int(len(frame)),
        "missing_count": missing_count,
        "duplicate_count": duplicate_count,
        "invalid_ohlc_count": invalid_ohlc_count,
        "invalid_volume_count": invalid_volume_count,
    }


# ─────────────────────────────────────────────────────────────────────────────
# STAGE 3: Transform Bronze → Silver
# ─────────────────────────────────────────────────────────────────────────────


# Kết quả là từ điển với các khóa như quality, write.
def transform_to_silver(
    symbol: str,
    interval: str = "1d",
    start: datetime | None = None,
    end: datetime | None = None,
    source_name: str | None = None,
    changed_since: date | None = None,
) -> dict:
    """Read Bronze for *symbol*, clean it, write Silver.

    Args:
        changed_since: The earliest session whose content may have changed.
            The Silver transform is row-local, so the earlier partitions
            would be written with byte-identical content - writing them
            costs 2.9 s of MinIO round-trips per symbol for nothing.
            None writes every partition, which is what a full backfill
            must do.

    Returns:
        {"quality": quality_report, "write": write_info}
    """
    # Đọc lịch sử Bronze của mã. Nếu chưa nạp dữ liệu thì dừng và trả lý do.
    bronze_frame = BronzeLayer().read(symbol)
    if bronze_frame.empty:
        raise DataValidationError(
            f"No Bronze data for {symbol}. Run ingest_symbol first."
        )
    silver = SilverLayer()
    # Làm sạch dữ liệu và lấy báo cáo chất lượng trước khi ghi các phân vùng Silver.
    silver_frame, quality = silver.transform(bronze_frame)
    write_info = silver.write(silver_frame, quality, changed_since=changed_since)
    logger.info("Silver transform for %s: %s", symbol, quality)
    return {"quality": quality, "write": write_info}


# ─────────────────────────────────────────────────────────────────────────────
# STAGE 4: Quality gate
# ─────────────────────────────────────────────────────────────────────────────


# Biến report giữ kết quả được chuyển về nơi gọi.
def build_quality_report(symbol: str) -> dict:
    """Produce a quality report from Silver data for *symbol*."""
    symbol = symbol.upper()
    silver_layer = SilverLayer()
    marker_key = f"{symbol_prefix(symbol)}_quality.json"
    marker = {}
    if silver_layer.storage.exists("silver", marker_key):
        # Marker được ghi cùng lần transform và chứa cả các dòng đã quarantine.
        # Không dựa riêng vào dữ liệu Silver vì các dòng lỗi đã bị loại khỏi đó.
        marker = silver_layer.storage.read_json("silver", marker_key)
    # Kiểm định trên dữ liệu Silver đã lưu. Bảng rỗng nhận trạng thái failed và không có mốc thời gian.
    frame = silver_layer.read(symbol)
    if frame.empty:
        report = {
            "symbol": symbol,
            "record_count": 0,
            "duplicate_count": 0,
            "missing_count": 0,
            "invalid_ohlc_count": 0,
            "invalid_volume_count": 0,
            "error_count": int(marker.get("error_count", 0) or 0),
            "quarantine": marker.get("quarantine"),
            "min_timestamp": None,
            "max_timestamp": None,
            "quality_status": "failed",
        }
        logger.error("Quality check failed for %s: Silver is empty.", symbol)
        return report

    counts = validate_ohlc_frame(frame)
    # Các dòng bị quarantine đã bị loại khỏi Silver, nên phải cộng marker vào
    # quality report. Mọi lỗi dữ liệu đều chặn Gold để không xuất bản lịch sử
    # không đầy đủ hoặc không nhất quán.
    error_count = int(marker.get("error_count", 0) or 0)
    invalid_ohlc_count = max(
        counts["invalid_ohlc_count"], int(marker.get("invalid_ohlc_count", 0) or 0)
    )
    invalid_volume_count = max(
        counts["invalid_volume_count"], int(marker.get("invalid_volume_count", 0) or 0)
    )
    missing_count = max(counts["missing_count"], int(marker.get("missing_count", 0) or 0))
    critical = (
        counts["row_count"] == 0
        or error_count > 0
        or invalid_ohlc_count > 0
        or invalid_volume_count > 0
        or missing_count > 0
        or marker.get("quality_status") in {"warning", "failed"}
    )
    report = {
        "symbol": symbol,
        "record_count": counts["row_count"],
        "duplicate_count": counts["duplicate_count"],
        "missing_count": missing_count,
        "invalid_ohlc_count": invalid_ohlc_count,
        "invalid_volume_count": invalid_volume_count,
        "error_count": error_count,
        "quarantine": marker.get("quarantine"),
        "source_count": marker.get("source_count"),
        "checked_count": marker.get("checked_count"),
        "min_timestamp": frame["timestamp"].min().isoformat(),
        "max_timestamp": frame["timestamp"].max().isoformat(),
        "quality_status": "failed" if critical else "passed",
    }
    logger.info("Quality report for %s: %s", symbol, report)
    return report


# Dừng quá trình dựng dữ liệu Gold khi báo cáo chất lượng ghi nhận lỗi nghiêm trọng.
def assert_quality_passed(report: dict) -> None:
    """Raise if quality report shows critical failure.

    Call after build_quality_report before building Gold.
    """
    # Dừng pipeline trước khi tạo Gold nếu báo cáo đánh dấu lỗi nghiêm trọng.
    if report.get("quality_status") != "passed":
        raise DataValidationError(
            f"Critical data quality failure for {report.get('symbol')}: {report}"
        )


# ─────────────────────────────────────────────────────────────────────────────
# STAGE 5: Engineer Silver → Gold
# ─────────────────────────────────────────────────────────────────────────────


# Biến write_info giữ kết quả được chuyển về nơi gọi.
def build_gold_layer(symbol: str, changed_since: date | None = None, run_id: str | None = None) -> dict:
    """Read Silver for *symbol*, engineer features, write Gold.

    Args:
        changed_since: The earliest session whose content may have changed.
              The Gold writer also updates the preceding session's training
              target. None rebuilds every partition.

    Returns:
        {"paths": [...], "records": int}
    """
    # Gold cần dữ liệu Silver đã được chuẩn hóa. Kiểm tra quality marker trước
    # khi tính hoặc ghi bất kỳ phân vùng Gold nào.
    quality = build_quality_report(symbol)
    assert_quality_passed(quality)
    # Gold cần dữ liệu Silver đã được chuẩn hóa nên khâu dựng Gold dừng nếu thiếu đầu vào.
    from app.lakehouse import frame_cache

    frame_cache.invalidate_cached("silver", symbol)
    silver_frame = SilverLayer().read(symbol)
    if silver_frame.empty:
        raise DataValidationError(
            f"No Silver data for {symbol}. Run transform_to_silver first."
        )
    gold = GoldLayer()
    # Tạo đặc trưng phân tích rồi ghi xuống kho. Mốc changed_since giới hạn các phân vùng được ghi lại.
    gold_frame = gold.transform(silver_frame)
    write_info = gold.write(gold_frame, changed_since=changed_since, run_id=run_id)
    logger.info("Gold build for %s: %s rows", symbol, write_info["records"])
    return write_info


# ─────────────────────────────────────────────────────────────────────────────
# STAGE 6: Full end-to-end pipeline (idempotent)
# ─────────────────────────────────────────────────────────────────────────────


# Kết quả là từ điển với các khóa như pipeline_name, symbol, source, status.
def run_symbol_pipeline(
    symbol: str,
    interval: str = "1d",
    start: datetime | None = None,
    end: datetime | None = None,
    source_name: str | None = None,
    *,
    ingest: bool = True,
    skip_silver: bool = False,
    skip_gold: bool = False,
) -> dict:
    """Run the complete medallion pipeline for one symbol.

    All stages are idempotent — running twice produces the same result.

    Args:
        symbol:       Ticker, e.g. "AAPL"
        interval:     "1d" (the only interval the lakehouse ingests)
        start/end:    Date range override
        source_name:  Override DATA_SOURCE
        ingest:       Fetch from provider first (default True)
        skip_silver:  Skip Bronze→Silver (use existing Silver)
        skip_gold:    Skip Silver→Gold (stop after Silver)

    Returns:
        Dict with keys: pipeline_name, symbol, status, start_time, end_time,
        records_processed, error_count, message, silver, quality, gold.
    """
    # Ghi thời gian UTC để đo lần chạy và so sánh nhật ký giữa các môi trường.
    started = datetime.now(UTC)

    # Stage 1: ingest to Bronze
    # Có thể dùng Bronze sẵn có khi chỉ cần chạy lại các bước sau khi nạp.
    run_id = None
    if ingest:
        ingestion = ingest_symbol(
            symbol, interval=interval, start=start, end=end, source_name=source_name
        )

        run_id = ingestion["run_id"]

    # Stage 3: Bronze → Silver
    # Có thể tái sử dụng Silver đã lưu nếu lần chạy này không cần làm sạch lại.
    if not skip_silver:
        silver_meta = transform_to_silver(
            symbol, interval=interval, start=start, end=end, source_name=source_name
        )
    else:
        silver_meta = {}

    # Stage 4: quality gate
    # Luôn kiểm tra Silver trước khi quyết định ghi Gold, kể cả khi tái sử dụng dữ liệu cũ.
    quality = build_quality_report(symbol)
    assert_quality_passed(quality)

    # Stage 5: Silver → Gold
    # Chỉ tính và ghi đặc trưng khi lần chạy yêu cầu tạo Gold.
    if not skip_gold:
        gold_meta = build_gold_layer(symbol, run_id=run_id)
    else:
        gold_meta = {}

    finished = datetime.now(UTC)

    # The market read path memoises frames; drop this symbol's entry so the UI
    # immediately sees the freshly written Silver/Gold data instead of a stale
    # cached copy.
    #
    # Only THIS symbol is invalidated. `clear_symbol_cache()` would drop every
    # cached frame, and since this function runs once per symbol across ~950
    # symbols in the auto-refresh pass, that meant every page the user had
    # open had to re-download its symbol's ~120 parquet partitions from MinIO
    # on the next request.
    # Xóa dữ liệu đọc đã lưu trong bộ nhớ của đúng mã này để lần đọc tiếp theo thấy dữ liệu vừa ghi.
    invalidate_symbol_cache(symbol)

    return {
        # Gom thời gian chạy, số dòng xử lý và kết quả từng tầng để bên gọi theo dõi.
        "pipeline_name": "stock_lakehouse_pipeline",
        "symbol": symbol.upper(),
        "source": source_name or "auto",
        "status": "success",
        "start_time": started,
        "end_time": finished,
        "records_processed": gold_meta.get("records", 0),
        "error_count": silver_meta.get("quality", {}).get("error_count", 0),
        "message": "Pipeline completed with REAL market data.",
        "silver": silver_meta,
        "quality": quality,
        "gold": gold_meta,
    }
