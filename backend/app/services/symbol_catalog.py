"""Cached inventory of instruments actually present in the lakehouse."""

from pathlib import Path
import threading
import time

from app.lakehouse.storage_factory import get_storage_backend

# Khóa bảo vệ bộ nhớ đệm khi nhiều luồng cùng truy cập.
_lock = threading.Lock()
_symbols: frozenset[str] = frozenset()
_expires_at = 0.0


# Lập danh mục các mã có dữ liệu trong lakehouse và tái sử dụng danh mục trong thời gian lưu tạm.
def stored_symbols() -> frozenset[str]:
    """Include archived tickers without treating arbitrary prose as a ticker.

    Cache the top-level Bronze listing for five minutes. A storage failure
    leaves the curated universe usable and retries after thirty seconds.
    """
    # Cho phép cập nhật bộ nhớ đệm và thời điểm hết hạn ở cấp module.
    global _symbols, _expires_at
    with _lock:
        # Đồng hồ monotonic phù hợp để đo thời hạn vì không bị chỉnh giờ hệ thống.
        if time.monotonic() < _expires_at:
            return _symbols
        try:
            storage = get_storage_backend()
            if storage.backend_name == "local":
                # Chỉ lấy thư mục symbol có ít nhất một tệp Parquet trong Bronze.
                root = Path(storage.root) / "bronze"
                # Python xét root.exists() rồi chỉ tính nhánh được chọn để gán cho found.
                found = {
                    p.name.split("=", 1)[1].upper()
                    for p in root.iterdir()
                    if p.is_dir() and p.name.startswith("symbol=") and any(p.rglob("*.parquet"))
                } if root.exists() else set()
            else:
                # Với lưu trữ đối tượng, lấy các tiền tố symbol ở cấp cao nhất.
                objects = storage.client.list_objects(
                    storage._bucket("bronze"), prefix="symbol=", recursive=False
                )
                # Trong biểu thức tạo found, obj lần lượt nhận từng phần tử của objects. Phần if giữ lại
                # các phần tử thỏa điều kiện.
                found = {
                    obj.object_name.split("/", 1)[0].split("=", 1)[1].upper()
                    for obj in objects
                    if obj.object_name and obj.object_name.startswith("symbol=")
                }
            # Loại mã rỗng, cố định tập kết quả và lưu trong 5 phút.
            _symbols = frozenset(found - {""})
            _expires_at = time.monotonic() + 300
        except Exception:
            # Giữ kết quả cũ khi lỗi lưu trữ và thử lại sau 30 giây.
            _expires_at = time.monotonic() + 30
        return _symbols
