"""PyTorch sequence dataset for LSTM training."""

from __future__ import annotations

import numpy as np
from torch.utils.data import Dataset


# Dataset tạo các cửa sổ liên tiếp để DataLoader lấy từng mẫu huấn luyện.
class SequenceDataset(Dataset):
    """Sliding windows of scaled features with a next-close target."""

    # Chuẩn bị mảng đặc trưng và mục tiêu cho các cửa sổ đầu vào LSTM.
    def __init__(self, features: np.ndarray, targets: np.ndarray, sequence_length: int) -> None:
        # Cần ít nhất hai bước thời gian và đủ dữ liệu cho một cửa sổ.
        if sequence_length <= 1:
            raise ValueError("sequence_length must be greater than 1.")
        if len(features) < sequence_length:
            raise ValueError("Not enough rows to build LSTM sequences.")
        # Chuyển dữ liệu sang float32 phù hợp với tensor và mô hình PyTorch.
        self.features = features.astype(np.float32)
        self.targets = targets.astype(np.float32)
        self.sequence_length = sequence_length

    # Tính số cửa sổ hợp lệ có thể trích từ dữ liệu.
    def __len__(self) -> int:
        # Mỗi vị trí bắt đầu hợp lệ tương ứng một cửa sổ đầy đủ.
        return len(self.features) - self.sequence_length + 1

    # Lấy một chuỗi đặc trưng và mục tiêu tương ứng để PyTorch tạo lô huấn luyện.
    def __getitem__(self, index: int):
        import torch

        # Lấy cửa sổ đặc trưng và nhãn tại hàng cuối cùng của cửa sổ.
        x = self.features[index : index + self.sequence_length]
        y = self.targets[index + self.sequence_length - 1]
        # Trả tensor đầu vào và nhãn có một phần tử cho vòng huấn luyện.
        return torch.from_numpy(x), torch.tensor([y], dtype=torch.float32)
