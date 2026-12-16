"""Chronological train/validation/test split. Never shuffle time series."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from app.core.config import settings
from app.core.exceptions import ModelTrainingError


# Gom ba phần dữ liệu theo thời gian vào một cấu trúc có tên rõ ràng.
@dataclass
class TimeSeriesSplit:
    """Ordered partitions of a feature frame."""

    # Tập huấn luyện dùng để học tham số; validation để điều chỉnh mô hình.
    # Tập test giữ lại để đánh giá trên dữ liệu xuất hiện sau cùng.
    train: pd.DataFrame
    validation: pd.DataFrame
    test: pd.DataFrame


# Chia bảng đặc trưng thành ba tập liên tiếp, tránh trộn dữ liệu tương lai vào quá khứ.
# Các tỷ lệ tùy chọn xác định kích thước từng phần; kết quả là TimeSeriesSplit.
def chronological_split(
    frame: pd.DataFrame,
    train_ratio: float | None = None,
    validation_ratio: float | None = None,
    test_ratio: float | None = None,
) -> TimeSeriesSplit:
    """Split a time-sorted frame into train/validation/test without shuffling."""
    # Dùng tỷ lệ được truyền vào; nếu thiếu thì lấy tỷ lệ cấu hình.
    train_ratio = train_ratio if train_ratio is not None else settings.train_ratio
    # Python xét validation_ratio is not None rồi chỉ tính nhánh được chọn để gán cho validation_ratio.
    validation_ratio = validation_ratio if validation_ratio is not None else settings.validation_ratio
    test_ratio = test_ratio if test_ratio is not None else settings.test_ratio
    # Tổng ba tỷ lệ phải xấp xỉ 1; sai số nhỏ được chấp nhận do số thực.
    total = train_ratio + validation_ratio + test_ratio
    if abs(total - 1.0) > 1e-6:
        raise ModelTrainingError("Train/validation/test ratios must sum to 1.")
    # Sắp xếp theo thời gian khi có cột timestamp, không xáo trộn chuỗi.
    if "timestamp" in frame.columns:
        ordered = frame.sort_values("timestamp").reset_index(drop=True)
    else:
        # Không có timestamp thì giữ nguyên thứ tự đầu vào và đặt lại chỉ số.
        ordered = frame.reset_index(drop=True)
    # Kiểm tra số dòng tối thiểu sau giai đoạn tạo đặc trưng.
    n = len(ordered)
    if n < 30:
        raise ModelTrainingError("Need at least 30 rows after feature warmup to train models.")
    # Tính hai ranh giới theo số dòng; phần còn lại thuộc tập kiểm tra.
    train_end = int(n * train_ratio)
    valid_end = train_end + int(n * validation_ratio)
    # Cắt theo vị trí và sao chép từng phần để tách khỏi bảng đã sắp xếp.
    train = ordered.iloc[:train_end].copy()
    validation = ordered.iloc[train_end:valid_end].copy()
    test = ordered.iloc[valid_end:].copy()
    # Không cho phép bất kỳ tập nào rỗng trước khi trả kết quả.
    if train.empty or validation.empty or test.empty:
        raise ModelTrainingError("One of the time-series splits is empty. Provide more history.")
    return TimeSeriesSplit(train=train, validation=validation, test=test)
