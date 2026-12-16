"""
Lakehouse Data Pipeline - Medallion Architecture Implementation

Orchestrates the complete data flow:
    ┌─────────────┐
    │ Data Source │ (Yahoo Finance, VnExpress RSS)
    └──────┬──────┘
           ▼
    ┌─────────────┐
    │   BRONZE    │ ← Raw ingestion, schema validation, lineage tracking
    │  (Parquet)  │   Partitioned by: symbol, year, month
    └──────┬──────┘
           ▼
    ┌─────────────┐
    │   SILVER    │ ← Cleaning, deduplication, OHLC validation
    │  (Parquet)  │   Quality checks, error logging
    └──────┬──────┘
           ▼
    ┌─────────────┐
    │    GOLD     │ ← Feature engineering, targets, ML-ready
    │  (Parquet)  │   Technical indicators, lags, labels
    └─────────────┘
           ▼
    ┌─────────────┐
    │   Analytics │ (Dashboard, ML Training, AI Agent)
    └─────────────┘

Storage Backend:
- MinIO (S3-compatible) when use_minio=true
- Local filesystem as fallback
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional
import logging

import pandas as pd

from app.core.config import settings
from app.core.logging_config import get_logger
from app.lakehouse.bronze import BronzeLayer
from app.lakehouse.silver import SilverLayer
from app.lakehouse.gold import GoldLayer
from app.lakehouse.storage_factory import get_storage_backend

logger = get_logger(__name__)


# Khai báo kiểu dữ liệu PipelineConfig. Các thuộc tính như use_minio, use_spark, symbols có kiểu ghi sau
# dấu hai chấm.
@dataclass
class PipelineConfig:
    """Configuration for lakehouse pipeline."""
    
    # Chọn công nghệ lưu trữ và xử lý dữ liệu.
    use_minio: bool = False
    use_spark: bool = False
    
    # Xác định danh sách mã, chu kỳ nến và số ngày cần tải.
    symbols: list[str] | None = None
    interval: str = "1d"
    lookback_days: int = 3650  # ~10 years of daily history
    
    # Quality
    skip_silver: bool = False
    skip_gold: bool = False
    
    # Chọn multi_source để có thể chuyển nhà cung cấp khi nguồn ưu tiên không trả dữ liệu.
    data_source: str = "multi_source"


# Khai báo kiểu dữ liệu PipelineRun. Các thuộc tính như run_id, started_at, completed_at có kiểu ghi sau
# dấu hai chấm.
@dataclass
class PipelineRun:
    """Record of a pipeline execution."""
    
    run_id: str
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    status: str = "running"  # running, success, failed
    
    # Counts
    bronze_records: int = 0
    silver_records: int = 0
    gold_records: int = 0
    
    # Quality
    duplicates_removed: int = 0
    invalid_records: int = 0
    quality_score: float = 0.0
    
    # Errors
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    
    # Metadata
    symbols_processed: list[str] = field(default_factory=list)
    storage_backend: str = "unknown"
    
    # Kết quả là từ điển với các khóa như run_id, started_at, completed_at, status.
    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "status": self.status,
            "bronze_records": self.bronze_records,
            "silver_records": self.silver_records,
            "gold_records": self.gold_records,
            "duplicates_removed": self.duplicates_removed,
            "invalid_records": self.invalid_records,
            "quality_score": self.quality_score,
            "errors": self.errors,
            "warnings": self.warnings,
            "symbols_processed": self.symbols_processed,
            "storage_backend": self.storage_backend,
        }


# Lớp LakehousePipeline gom các thao tác như run, get_layer_info, get_data vào cùng một kiểu đối tượng.
class LakehousePipeline:
    """
    Orchestrates the complete Medallion Lakehouse pipeline.
    
    Bronze → Silver → Gold with proper error handling and quality tracking.
    """
    
    # Khi tạo đối tượng, __init__ khởi tạo các thuộc tính của riêng đối tượng đó, gồm self.config,
    # self.bronze, self.silver.
    def __init__(self, config: PipelineConfig | None = None):
        self.config = config or PipelineConfig()
        
        # Initialize storage backend
        if self.config.use_minio:
            try:
                from app.lakehouse.minio_storage import MinioStorageBackend
                self.storage = MinioStorageBackend()
                self.storage.health()  # Verify connection
                logger.info("Using MinIO storage backend")
            except Exception as e:
                logger.warning(f"MinIO unavailable: {e}, falling back to local")
                self.storage = get_storage_backend()
        else:
            self.storage = get_storage_backend()
        
        # Dùng chung một nơi lưu trữ cho ba tầng để bước sau đọc được kết quả bước trước.
        self.bronze = BronzeLayer(storage=self.storage)
        self.silver = SilverLayer(storage=self.storage)
        self.gold = GoldLayer(storage=self.storage)
        
        self.current_run: PipelineRun | None = None
    
    # Lấy giá trị self.current_run làm kết quả.
    def run(self, symbols: list[str] | None = None) -> PipelineRun:
        """
        Execute the complete pipeline for given symbols.
        
        Args:
            symbols: List of stock symbols. If None, uses config.symbols or default.
            
        Returns:
            PipelineRun with execution statistics
        """
        import uuid
        
        # Tạo mã lần chạy để gắn số liệu, cảnh báo và lỗi vào cùng một báo cáo.
        self.current_run = PipelineRun(
            run_id=uuid.uuid4().hex,
            storage_backend=self.storage.backend_name,
        )
        
        symbols = symbols or self.config.symbols or []
        self.current_run.symbols_processed = symbols
        
        logger.info(f"Starting pipeline run {self.current_run.run_id}")
        logger.info(f"Storage backend: {self.storage.backend_name}")
        logger.info(f"Symbols: {symbols}")
        
        try:
            # Tải dữ liệu gốc và lưu vào Bronze.
            self._ingest_bronze(symbols)
            
            # Đọc Bronze để kiểm tra và làm sạch dữ liệu trước khi ghi Silver.
            if not self.config.skip_silver:
                self._transform_silver(symbols)
            
            # Tính chỉ báo và đặc trưng từ Silver để ghi sang Gold.
            if not self.config.skip_gold:
                self._transform_gold(symbols)
            
            # Calculate quality score
            self._calculate_quality_score()
            
            # Đánh dấu thất bại nếu có lỗi hoặc một tầng bắt buộc không tạo được bản ghi.
            required_counts = [self.current_run.bronze_records]
            if not self.config.skip_silver:
                required_counts.append(self.current_run.silver_records)
            if not self.config.skip_gold:
                required_counts.append(self.current_run.gold_records)
            self.current_run.status = (
                "failed" if self.current_run.errors or any(count == 0 for count in required_counts)
                else "success"
            )
            if self.current_run.status == "failed" and not self.current_run.errors:
                self.current_run.errors.append("Pipeline produced no records in a required layer")
            self.current_run.completed_at = datetime.now(timezone.utc)
            
            logger.info(f"Pipeline {self.current_run.run_id} completed with status {self.current_run.status}")
            logger.info(f"  Bronze: {self.current_run.bronze_records} records")
            logger.info(f"  Silver: {self.current_run.silver_records} records")
            logger.info(f"  Gold: {self.current_run.gold_records} records")
            logger.info(f"  Quality: {self.current_run.quality_score:.1f}%")
            
        except Exception as e:
            self.current_run.status = "failed"
            self.current_run.completed_at = datetime.now(timezone.utc)
            self.current_run.errors.append(str(e))
            logger.error(f"Pipeline {self.current_run.run_id} failed: {e}")
        
        return self.current_run
    
    # Vòng for lấy lần lượt từng phần tử trong symbols và gán vào symbol để xử lý.
    def _ingest_bronze(self, symbols: list[str]) -> None:
        """Ingest raw data from sources to Bronze layer."""
        from app.data_sources import get_data_provider
        
        provider = get_data_provider(self.config.data_source)
        
        total_records = 0
        total_duplicates = 0
        
        # Lùi từ thời điểm hiện tại để xác định khoảng lịch sử tải cho mỗi mã.
        end = datetime.now(timezone.utc)
        start = end - timedelta(days=self.config.lookback_days)
        
        for symbol in symbols:
            try:
                # Fetch from source
                frame = provider.get_historical_data(
                    symbol,
                    start=start,
                    end=end,
                    interval=self.config.interval,
                )
                
                if frame.empty:
                    self.current_run.errors.append(f"No source data for {symbol}")
                    continue
                
                # Ghi dữ liệu cùng nguồn, mã và khoảng tải để có thể truy vết.
                metadata = self.bronze.append(frame, lineage={
                    "run_id": self.current_run.run_id,
                    "source": self.config.data_source,
                    "symbol": symbol,
                    "type": "ohlcv",
                    "interval": self.config.interval,
                    "start_date": start.isoformat(),
                    "end_date": end.isoformat(),
                })
                
                total_records += metadata["records_written"]
                total_duplicates += metadata["duplicate_count"]
                
                logger.info(f"Bronze: {symbol} - {metadata['records_written']} records")
                
            except Exception as e:
                self.current_run.errors.append(f"Bronze ingest failed for {symbol}: {e}")
                logger.error(f"Bronze ingest failed for {symbol}: {e}")
        
        self.current_run.bronze_records = total_records
        self.current_run.duplicates_removed = total_duplicates
    
    # Vòng for lấy lần lượt từng phần tử trong symbols và gán vào symbol để xử lý.
    def _transform_silver(self, symbols: list[str]) -> None:
        """Transform Bronze data to Silver layer."""
        total_records = 0
        total_invalid = 0
        
        for symbol in symbols:
            try:
                # Read from Bronze
                bronze_frame = self.bronze.read(symbol)
                
                if bronze_frame.empty:
                    continue
                
                # Làm sạch OHLCV và nhận báo cáo lý do dữ liệu bị loại.
                silver_frame, quality_report = self.silver.transform(bronze_frame)
                
                if silver_frame.empty:
                    self.current_run.errors.append(f"Silver produced no data for {symbol}")
                    continue
                
                # Write to Silver
                self.silver.write(silver_frame, quality_report)
                
                total_records += quality_report["record_count"]
                total_invalid += quality_report.get("error_count", 0)
                
                logger.info(f"Silver: {symbol} - {quality_report['record_count']} records, "
                           f"errors: {quality_report.get('error_count', 0)}")
                
            except Exception as e:
                self.current_run.errors.append(f"Silver transform failed for {symbol}: {e}")
                logger.error(f"Silver transform failed for {symbol}: {e}")
        
        self.current_run.silver_records = total_records
        self.current_run.invalid_records = total_invalid
    
    # Vòng for lấy lần lượt từng phần tử trong symbols và gán vào symbol để xử lý.
    def _transform_gold(self, symbols: list[str]) -> None:
        """Transform Silver data to Gold layer with features."""
        total_records = 0
        
        for symbol in symbols:
            try:
                # Read from Silver
                silver_frame = self.silver.read(symbol)
                
                if silver_frame.empty:
                    continue
                
                # Tạo đặc trưng từ chuỗi đã làm sạch, ví dụ các giá trị trễ dùng để huấn luyện.
                gold_frame = self.gold.transform(silver_frame)
                
                if gold_frame.empty:
                    self.current_run.errors.append(f"Gold produced no data for {symbol}")
                    continue
                
                # Write to Gold
                result = self.gold.write(gold_frame, run_id=self.current_run.run_id)
                
                total_records += result["records"]
                
                logger.info(f"Gold: {symbol} - {result['records']} records")
                
            except Exception as e:
                self.current_run.errors.append(f"Gold transform failed for {symbol}: {e}")
                logger.error(f"Gold transform failed for {symbol}: {e}")
        
        self.current_run.gold_records = total_records
    
    # Tổng hợp điểm chất lượng của lần chạy. Khi Bronze chưa ghi bản ghi nào, điểm bằng 0.
    def _calculate_quality_score(self) -> None:
        """Calculate overall quality score for the pipeline run."""
        # A run without newly ingested records has not verified the provider.
        if self.current_run.bronze_records == 0:
            self.current_run.quality_score = 0.0
            return
        
        # Mỗi lỗi trong lần chạy làm giảm 10 điểm. Tỷ lệ dòng không hợp lệ làm giảm thêm điểm.
        error_penalty = len(self.current_run.errors) * 10
        # Re-ingesting an existing date range is expected and idempotent.
        # Storage duplicates are not invalid market data.
        invalid_rate = (
            self.current_run.invalid_records / 
            max(1, self.current_run.silver_records + self.current_run.invalid_records)
        )
        
        base_score = 100.0
        base_score -= error_penalty
        base_score -= invalid_rate * 30
        
        # Giữ điểm chất lượng trong khoảng từ 0 đến 100.
        self.current_run.quality_score = max(0.0, min(100.0, base_score))
    
    # Kết quả là từ điển với các khóa như symbol, bronze, silver, gold.
    def get_layer_info(self, symbol: str) -> dict:
        """Get info about data in each layer for a symbol."""
        bronze_count = self.bronze.record_count(symbol)
        silver_count = self.silver.record_count(symbol)
        gold_count = self.gold.record_count(symbol)
        
        return {
            "symbol": symbol,
            "bronze": {
                "records": len(self.bronze.read(symbol)) if bronze_count else 0,
                "objects": bronze_count,
                "exists": bronze_count > 0,
            },
            "silver": {
                "records": len(self.silver.read(symbol)) if silver_count else 0,
                "objects": silver_count,
                "exists": silver_count > 0,
            },
            "gold": {
                "records": len(self.gold.read(symbol)) if gold_count else 0,
                "objects": gold_count,
                "exists": gold_count > 0,
            },
            "storage_backend": self.storage.backend_name,
        }
    
    # Ở nhánh có return, chuyển kết quả của self.bronze.read về nơi gọi hàm.
    def get_data(self, symbol: str, layer: str = "gold") -> pd.DataFrame:
        """Get data from specified layer."""
        if layer == "bronze":
            return self.bronze.read(symbol)
        elif layer == "silver":
            return self.silver.read(symbol)
        elif layer == "gold":
            return self.gold.read(symbol)
        else:
            raise ValueError(f"Unknown layer: {layer}")


# Convenience functions
# Chuyển kết quả của pipeline.run về nơi gọi hàm.
def run_pipeline(
    symbols: list[str] | None = None,
    use_minio: bool = False,
    skip_silver: bool = False,
    skip_gold: bool = False,
) -> PipelineRun:
    """Run the lakehouse pipeline with given configuration."""
    config = PipelineConfig(
        use_minio=use_minio,
        symbols=symbols,
        skip_silver=skip_silver,
        skip_gold=skip_gold,
    )
    pipeline = LakehousePipeline(config)
    return pipeline.run(symbols)
