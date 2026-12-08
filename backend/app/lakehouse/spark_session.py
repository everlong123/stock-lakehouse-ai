"""Spark session factory with a safe fallback when Spark is disabled."""

from __future__ import annotations

from typing import Any

from app.core.config import settings
from app.core.logging_config import get_logger

# Logger ghi lại trạng thái khởi tạo và lỗi của Spark.
logger = get_logger(__name__)

# Giữ phiên Spark đã tạo để tái sử dụng trong cùng tiến trình.
_SPARK = None


# Kiểm tra cấu hình để chọn chạy Spark khi môi trường hỗ trợ.
def spark_enabled() -> bool:
    """Return True when USE_SPARK=true."""
    # Đọc cờ cấu hình và chuyển kết quả về kiểu boolean.
    return bool(settings.use_spark)


# Tạo hoặc lấy lại phiên Spark cho thao tác xử lý dữ liệu.
def get_spark_session() -> Any | None:
    """Create a local SparkSession when enabled. Returns None otherwise."""
    global _SPARK
    # Không khởi tạo Spark khi tính năng bị tắt; tái sử dụng phiên có sẵn.
    if not spark_enabled():
        return None
    if _SPARK is not None:
        return _SPARK
    # Chỉ nạp PySpark khi cần để chế độ Pandas không phụ thuộc vào Spark.
    try:
        from pyspark.sql import SparkSession

        # Cấu hình ứng dụng, địa chỉ master, múi giờ UTC và trao đổi Arrow.
        _SPARK = (
            SparkSession.builder.appName(settings.spark_app_name)
            .master(settings.spark_master)
            .config("spark.sql.session.timeZone", "UTC")
            .config("spark.sql.execution.arrow.pyspark.enabled", "true")
            .getOrCreate()
        )
        logger.info("SparkSession started: %s", settings.spark_master)
        return _SPARK
    except Exception as exc:
        # Ghi cảnh báo và trả về None để luồng gọi dùng Pandas thay thế.
        logger.warning("Spark is enabled but could not start (%s). Using Pandas.", exc)
        return None
