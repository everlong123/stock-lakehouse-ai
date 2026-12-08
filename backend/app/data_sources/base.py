"""Abstract market data provider."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

import pandas as pd


# Định nghĩa hợp đồng chung để pipeline gọi được các nguồn dữ liệu theo cùng cách.
class StockDataProvider(ABC):
    """Contract for historical and latest OHLCV retrieval."""

    source_name: str = "abstract"

    # Yêu cầu các nến lịch sử theo mã, khung nến và giới hạn thời gian.
    @abstractmethod
    def get_historical_data(
        self,
        symbol: str,
        start: datetime | None = None,
        end: datetime | None = None,
        interval: str = "1d",
    ) -> pd.DataFrame:
        """Return historical OHLCV for a symbol."""

    # Lấy các mốc gần nhất theo khung nến mà nguồn hỗ trợ.
    @abstractmethod
    def get_latest_data(self, symbol: str, interval: str = "1d") -> pd.DataFrame:
        """Return the most recent bar(s) for a symbol."""

    # Xác định nguồn đang dùng có thể phục vụ mã yêu cầu hay không.
    @abstractmethod
    def validate_symbol(self, symbol: str) -> bool:
        """Return True if the symbol is supported by this provider."""
