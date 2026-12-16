"""Shared forecasting contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


# Lớp trừu tượng thống nhất giao diện của các mô hình dự báo.
class BaseForecastModel(ABC):
    """All forecast models implement fit/predict/evaluate/save/load."""

    # Tên mặc định giúp nhận diện loại mô hình; lớp con có thể ghi đè.
    model_name: str = "base"

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.is_fitted, self.feature_names,
    # self.metadata.
    def __init__(self) -> None:
        # Theo dõi trạng thái huấn luyện, tên đặc trưng và thông tin mô hình.
        self.is_fitted: bool = False
        self.feature_names: list[str] = []
        self.metadata: dict[str, Any] = {}

    # Các lớp con phải cài đặt huấn luyện, dự báo, đánh giá và lưu mô hình.
    # Nhận đặc trưng X và giá trị mục tiêu y theo thời gian để huấn luyện.
    # Kết quả là chính mô hình sau huấn luyện.
    @abstractmethod
    def fit(self, X: pd.DataFrame | np.ndarray, y: pd.Series | np.ndarray) -> "BaseForecastModel":
        """Train the model on chronological training data."""

    # Dự báo giá đóng cửa tiếp theo cho từng dòng đặc trưng X.
    @abstractmethod
    def predict(self, X: pd.DataFrame | np.ndarray) -> np.ndarray:
        """Return next-close predictions aligned with X."""

    # So sánh dự báo với y và trả về các chỉ số sai số cùng độ chính xác hướng.
    # MAE, RMSE và MAPE đo sai số theo các cách khác nhau.
    @abstractmethod
    def evaluate(self, X: pd.DataFrame | np.ndarray, y: pd.Series | np.ndarray) -> dict[str, float]:
        """Return MAE, RMSE, MAPE, and directional accuracy."""

    # Lưu các tệp cần thiết vào thư mục và trả về đường dẫn kết quả.
    @abstractmethod
    def save(self, directory: Path) -> Path:
        """Persist model artifacts into directory."""

    # Phương thức lớp khôi phục mô hình từ các tệp đã lưu.
    @classmethod
    @abstractmethod
    def load(cls, directory: Path) -> "BaseForecastModel":
        """Load a previously saved model."""
