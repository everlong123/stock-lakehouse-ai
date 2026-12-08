"""Forecast evaluation metrics."""

from __future__ import annotations

import numpy as np


# MAE là trung bình độ lệch tuyệt đối, cùng đơn vị với giá trị gốc.
# Lấy trung bình độ lệch tuyệt đối giữa dự báo và quan sát.
def mean_absolute_error(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    return float(np.mean(np.abs(y_true - y_pred)))


# RMSE lấy căn của sai số bình phương trung bình và nhạy với sai số lớn.
# Lấy căn trung bình bình phương sai số để lỗi lớn có ảnh hưởng mạnh hơn.
def root_mean_squared_error(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


# MAPE biểu diễn sai số tuyệt đối trung bình theo phần trăm giá trị thực.
# Đo sai số theo tỷ lệ so với giá thực tế.
def mean_absolute_percentage_error(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    # Giới hạn mẫu số ở 1e-8 để tránh chia cho 0 hoặc số quá nhỏ.
    denom = np.where(np.abs(y_true) < 1e-8, 1e-8, np.abs(y_true))
    return float(np.mean(np.abs((y_true - y_pred) / denom)) * 100.0)


# Đo tỷ lệ dự báo đúng chiều biến động.
def directional_accuracy(y_true: np.ndarray, y_pred: np.ndarray, previous: np.ndarray) -> float:
    """Share of periods where predicted direction from previous close matches actual."""
    y_true = np.asarray(y_true, dtype=float).reshape(-1)
    y_pred = np.asarray(y_pred, dtype=float).reshape(-1)
    previous = np.asarray(previous, dtype=float).reshape(-1)
    # So sánh dấu thay đổi giá thực tế và dự báo so với giá đóng cửa trước.
    actual_dir = np.sign(y_true - previous)
    pred_dir = np.sign(y_pred - previous)
    # Chỉ tính dòng hữu hạn có giá thực tế thay đổi; loại hướng thực tế bằng 0.
    mask = np.isfinite(y_true) & np.isfinite(y_pred) & np.isfinite(previous) & (actual_dir != 0)
    # Không có dòng hợp lệ thì quy ước độ chính xác hướng bằng 0.
    if mask.sum() == 0:
        return 0.0
    return float(np.mean(actual_dir[mask] == pred_dir[mask]))


# Gom các thước đo để so sánh kết quả trên cùng tập dữ liệu.
def evaluate_forecast(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    previous_close: np.ndarray | None = None,
) -> dict[str, float]:
    """Return the standard academic metric set. No claim that any model is best."""
    # Tính ba chỉ số sai số; mặc định độ chính xác hướng bằng 0.
    metrics = {
        "mae": mean_absolute_error(y_true, y_pred),
        "rmse": root_mean_squared_error(y_true, y_pred),
        "mape": mean_absolute_percentage_error(y_true, y_pred),
        "directional_accuracy": 0.0,
    }
    # Chỉ tính hướng khi có chuỗi giá trước với số phần tử tương ứng.
    if previous_close is not None and len(previous_close) == len(y_true):
        metrics["directional_accuracy"] = directional_accuracy(y_true, y_pred, previous_close)
    return metrics
