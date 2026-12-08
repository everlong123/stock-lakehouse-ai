"""Strategy interface. Signals are generated from bar t and executed at t+1."""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd


# Lớp trừu tượng quy định giao diện chung cho các chiến lược.
class BaseStrategy(ABC):
    """Research strategy that emits 1 (buy), -1 (sell), or 0 (hold)."""

    name: str = "base"

    # Lưu tham số cấu hình; dùng từ điển rỗng khi không có tham số.
    def __init__(self, parameters: dict | None = None) -> None:
        self.parameters = parameters or {}

    # Lớp con phải tạo chuỗi tín hiệu cùng chỉ số với dữ liệu đầu vào.
    # Tín hiệu tại thanh t chỉ được thực hiện từ thanh tiếp theo.
    # Định nghĩa bước tạo tín hiệu ở thanh hiện tại để bộ mô phỏng có thể thực hiện giao dịch vào thanh sau.
    @abstractmethod
    def generate_signals(self, frame: pd.DataFrame) -> pd.Series:
        """Return a signal series aligned with `frame`. Must not use future bars."""
