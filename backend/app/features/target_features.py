"""Supervised targets. All targets are shifted forward so they never leak into features."""

from __future__ import annotations

import numpy as np
import pandas as pd


# Biến result giữ kết quả được chuyển về nơi gọi.
def add_target_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Add next-bar close, return, and direction. The last row is NaN by design."""
    # Gắn nhãn dự báo vào bản sao để giữ bảng đầu vào của bên gọi.
    result = frame.copy()
    close = result["close"].astype(float)
    # Đặt giá và tỷ suất của phiên sau vào dòng phiên này làm đáp án huấn luyện.
    result["target_close_next"] = close.shift(-1)
    result["target_return_next"] = close.pct_change().shift(-1)
    # Mã hóa tăng là 1, đi ngang hoặc giảm là 0. Giữ NaN nếu chưa biết tỷ suất phiên sau.
    result["target_direction_next"] = np.where(
        result["target_return_next"] > 0,
        1,
        np.where(result["target_return_next"].isna(), np.nan, 0),
    )
    return result
