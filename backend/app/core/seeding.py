"""Reproducibility helpers for NumPy, random, and PyTorch."""

from __future__ import annotations

import os
import random

import numpy as np


# Thiết lập mốc ngẫu nhiên cho các thư viện dùng trong huấn luyện để dễ tái lập kết quả.
def set_global_seed(seed: int) -> None:
    """Seed Python, NumPy, and PyTorch for reproducible experiments."""
    # Đặt seed cho random và NumPy; biến môi trường ảnh hưởng các tiến trình Python khởi động sau.
    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    np.random.seed(seed)
    # PyTorch là phụ thuộc tùy chọn; vẫn đặt seed cho các thư viện khác nếu bước này lỗi.
    try:
        import torch

        # Đặt seed cho PyTorch và các GPU CUDA đang khả dụng.
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
        # Ưu tiên thuật toán cuDNN xác định và tắt dò thuật toán nhanh nhất.
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    except Exception:
        # CUDA/cuDNN knobs are optional on CPU-only machines.
        pass
