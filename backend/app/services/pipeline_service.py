"""Pipeline service used by the API."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.core.logging_config import get_logger
from app.database.repositories.pipeline_repository import PipelineRepository
from app.database.session import check_database_connection
from app.pipelines import run_symbol_pipeline

# Bộ ghi log dùng cho lỗi lưu thông tin lượt chạy.
logger = get_logger(__name__)


# Lớp PipelineService gom các thao tác như run vào cùng một kiểu đối tượng.
class PipelineService:
    # Khởi chạy pipeline theo cấu hình API và chuyển thông tin lần chạy cho lớp lưu trữ.
    def run(self, symbol: str, interval: str = "1d", source: str | None = None, db: Session | None = None) -> dict:
        # Chạy pipeline cho mã, chu kỳ và nguồn được chỉ định; giữ kết quả để trả về.
        result = run_symbol_pipeline(symbol=symbol, interval=interval, source_name=source)
        # Chỉ lưu lịch sử khi có phiên cơ sở dữ liệu và kết nối khả dụng.
        if db is not None and check_database_connection():
            try:
                # Lưu thông tin nhận diện, trạng thái và thống kê của lượt chạy.
                PipelineRepository(db).create(
                    {
                        "pipeline_name": result["pipeline_name"],
                        "symbol": result["symbol"],
                        "status": result["status"],
                        # Chỉ lưu giá trị datetime; bỏ múi giờ trước khi ghi.
                        "start_time": result["start_time"].replace(tzinfo=None)
                        if isinstance(result["start_time"], datetime)
                        else None,
                        "end_time": result["end_time"].replace(tzinfo=None)
                        if isinstance(result["end_time"], datetime)
                        else None,
                        "records_processed": result["records_processed"],
                        "error_count": result["error_count"],
                        "message": result["message"],
                    }
                )
            # Lỗi lưu lịch sử chỉ tạo cảnh báo, không thay đổi kết quả pipeline.
            except Exception as exc:
                logger.warning("Unable to persist pipeline run: %s", exc)
        # Trả kết quả gốc kể cả khi không lưu được lịch sử.
        return result
