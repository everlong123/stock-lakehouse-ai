"""Lakehouse storage and medallion layers."""

# Gói lakehouse cung cấp ba tầng Bronze, Silver, Gold cùng các backend lưu trữ.
# Tập hợp các lớp và hàm thường dùng để nhập trực tiếp từ gói lakehouse.
from app.lakehouse.bronze import BronzeLayer
from app.lakehouse.fundamentals_silver import FundamentalsSilverLayer
from app.lakehouse.gold import GoldLayer
from app.lakehouse.local_storage import LocalStorageBackend
from app.lakehouse.minio_storage import MinioStorageBackend
from app.lakehouse.pipeline import LakehousePipeline, PipelineConfig, PipelineRun, run_pipeline
from app.lakehouse.silver import SilverLayer
from app.lakehouse.storage_base import StorageBackend
from app.lakehouse.storage_factory import get_storage_backend

# Quy định các tên được xuất khi dùng cú pháp import *.
__all__ = [
    # Storage
    "StorageBackend",
    "LocalStorageBackend",
    "MinioStorageBackend",
    "get_storage_backend",

    # Medallion Layers
    "BronzeLayer",
    "SilverLayer",
    "GoldLayer",
    "FundamentalsSilverLayer",

    # Multi-symbol pipeline (API / batch scripts)
    "LakehousePipeline",
    "PipelineConfig",
    "PipelineRun",
    "run_pipeline",
]
