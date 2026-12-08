"""LSTM network: Input → LSTM → Dropout → Fully Connected → Forecast."""

from __future__ import annotations

import torch
from torch import nn


# Mạng nhận chuỗi nhiều đặc trưng và xuất một giá trị dự báo.
class LSTMNetwork(nn.Module):
    """Univariate next-close forecaster over multivariate sequences."""

    # Khai báo các lớp nhận chuỗi đặc trưng và đưa kết quả về số đầu ra cần dự báo.
    def __init__(
        self,
        input_size: int,
        hidden_size: int = 64,
        num_layers: int = 2,
        dropout: float = 0.2,
    ) -> None:
        # Khởi tạo lớp nền để PyTorch theo dõi các tầng và tham số.
        super().__init__()
        # batch_first đặt chiều dữ liệu theo thứ tự batch, thời gian, đặc trưng.
        # Dropout nội bộ chỉ được bật khi có nhiều hơn một tầng LSTM.
        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        # Dropout giảm phụ thuộc vào từng đặc trưng; tầng tuyến tính xuất một số.
        self.dropout = nn.Dropout(dropout)
        self.fc = nn.Linear(hidden_size, 1)

    # Chạy dữ liệu qua LSTM, dropout và lớp tuyến tính để tạo giá trị dự báo.
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # Giữ đầu ra tại bước thời gian cuối, bỏ trạng thái ẩn trả riêng.
        output, _ = self.lstm(x)
        last_step = output[:, -1, :]
        # Áp dụng dropout rồi ánh xạ vector ẩn thành giá trị dự báo.
        last_step = self.dropout(last_step)
        return self.fc(last_step)
