"""A single closed trade. Execution always occurs on a later bar than the signal."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


# Dataclass tự tạo hàm khởi tạo và các phương thức biểu diễn dữ liệu giao dịch.
# Giữ thông tin vào lệnh, thoát lệnh và kết quả tài chính của một giao dịch đã đóng.
@dataclass
class Trade:
    """One completed round-trip position."""

    # Thời điểm và giá mở/đóng vị thế, cùng khối lượng và chiều giao dịch.
    entry_time: datetime
    exit_time: datetime
    entry_price: float
    exit_price: float
    quantity: float
    side: str
    # Lãi lỗ, tỷ suất lợi nhuận và tổng phí của giao dịch đã đóng.
    pnl: float
    return_pct: float
    fees: float
