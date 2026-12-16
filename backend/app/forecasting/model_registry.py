"""Filesystem model registry used even when MySQL is unavailable."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.exceptions import NotFoundError
from app.features.macro_features import uses_us_close
from app.forecasting.arima import ARIMAForecastModel
from app.forecasting.base import BaseForecastModel
from app.forecasting.linear_regression import LinearRegressionForecastModel

# Ánh xạ tên mô hình sang lớp Python để dùng đúng hàm nạp.
MODEL_CLASSES: dict[str, type[BaseForecastModel]] = {
    "linear_regression": LinearRegressionForecastModel,
    "arima": ARIMAForecastModel,
}

# Ở nhánh có return, biến LSTMForecastModel giữ kết quả được chuyển về nơi gọi.
def _lazy_load_lstm():
    """Lazy load LSTM model to avoid PyTorch DLL issues on Windows."""
    try:
        from app.forecasting.lstm import LSTMForecastModel
        return LSTMForecastModel
    except OSError:
        return None


# Tính giá trị trả về bằng biểu thức settings.model_dir_path / symbol / model_name.
def model_directory(symbol: str, model_name: str) -> Path:
    # Kiểm tra mã và tên mô hình trước khi ghép đường dẫn. Chỉ tạo thư mục lúc lưu.
    symbol = str(symbol).strip().upper()
    if not re.fullmatch(r"[A-Z0-9^][A-Z0-9.^=_-]{0,31}", symbol):
        raise NotFoundError(f"Invalid stock symbol: {symbol!r}")
    if model_name not in ("linear_regression", "arima", "lstm"):
        raise NotFoundError(f"Unknown model: {model_name}")
    return settings.model_dir_path / symbol / model_name


# Biến path giữ kết quả được chuyển về nơi gọi.
def save_registry_record(symbol: str, model_name: str, record: dict[str, Any]) -> Path:
    directory = model_directory(symbol, model_name)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "registry.json"
    # Ghi cấu hình, phạm vi huấn luyện và kết quả đánh giá thành JSON đọc được.
    path.write_text(json.dumps(record, indent=2, default=str), encoding="utf-8")
    return path


# Biến record giữ kết quả được chuyển về nơi gọi.
def load_registry_record(symbol: str, model_name: str) -> dict[str, Any]:
    path = model_directory(symbol, model_name) / "registry.json"
    if not path.exists():
        raise NotFoundError(f"No trained model found for {symbol} / {model_name}. Please train the model first.")
    record = json.loads(path.read_text(encoding="utf-8"))
    if (not uses_us_close(symbol) and not record.get("market_feature_version")
            and {"market_return", "excess_return", "index_close"}.intersection(record.get("features") or [])):
        record["status"] = "blocked"
        record["blocked_reason"] = "Rebuild Gold and retrain with the benchmark available at session close."
    # Ẩn chỉ số của mô hình đang bị chặn để giao diện không dùng điểm của bản có vấn đề dữ liệu.
    if record.get("status") == "blocked":
        for metric in ("mae", "rmse", "mape", "directional_accuracy"):
            record[metric] = None
        record["metrics_source"] = "unavailable_blocked_model"
    # Bản cũ học trên toàn bộ lịch sử cần có bản đánh giá riêng để công bố điểm ngoài mẫu.
    if record.get("fit_mode") == "full" and not record.get("evaluation_model_path"):
        for metric in ("mae", "rmse", "mape", "directional_accuracy"):
            record[metric] = None
        record["metrics_source"] = "unavailable_legacy_full_fit"
    return record


# Chuyển kết quả của load về nơi gọi hàm.
def load_model(symbol: str, model_name: str) -> BaseForecastModel:
    record = load_registry_record(symbol, model_name)
    if record.get("status") == "blocked":
        raise NotFoundError(record.get("blocked_reason") or "The model is blocked pending a data-quality review.")
    if model_name == "lstm":
        lstm_cls = _lazy_load_lstm()
        if lstm_cls is None:
            raise NotFoundError("LSTM model unavailable due to PyTorch initialization error on Windows.")
        MODEL_CLASSES["lstm"] = lstm_cls
    if model_name not in MODEL_CLASSES:
        raise NotFoundError(f"Unknown model: {model_name}")
    directory = model_directory(symbol, model_name)
    marker = directory / "registry.json"
    if not marker.exists():
        raise NotFoundError(f"No trained model found for {symbol} / {model_name}. Please train the model first.")
    return MODEL_CLASSES[model_name].load(directory)


# Chuyển kết quả của load_model về nơi gọi hàm.
def load_evaluation_model(symbol: str, model_name: str) -> BaseForecastModel:
    """Load the model scored out of sample, never a refit on those targets."""
    record = load_registry_record(symbol, model_name)
    if record.get("status") == "blocked":
        raise NotFoundError(record.get("blocked_reason") or "The model is blocked pending a data-quality review.")
    if model_name == "lstm":
        cls = _lazy_load_lstm()
        if cls is None:
            raise NotFoundError("LSTM evaluation model is unavailable.")
        MODEL_CLASSES[model_name] = cls
    if model_name not in MODEL_CLASSES:
        raise NotFoundError(f"Unknown model: {model_name}")
    directory = model_directory(symbol, model_name) / "evaluation"
    # Ưu tiên bản chỉ học đến thời điểm trước tập kiểm thử khi cần dự báo lại các phiên cũ.
    if record.get("evaluation_model_path") and directory.is_dir():
        return MODEL_CLASSES[model_name].load(directory)
    if record.get("fit_mode") == "full":
        raise NotFoundError("This legacy full-fit model has no independent evaluation model. Retrain before historical evaluation.")
    # Bản cũ huấn luyện theo phần chia thời gian có thể dùng trực tiếp cho đánh giá.
    return load_model(symbol, model_name)


# Biến records giữ kết quả được chuyển về nơi gọi.
def list_trained_models(symbol: str) -> list[dict[str, Any]]:
    root = model_directory(symbol, "linear_regression").parent
    if not root.exists():
        return []
    records = []
    # Đọc hồ sơ của từng mô hình theo mã. Hồ sơ không đọc được sẽ bị bỏ qua.
    for child in root.iterdir():
        registry = child / "registry.json"
        if registry.exists():
            try:
                records.append(load_registry_record(symbol, child.name))
            except Exception:
                pass
    return records
