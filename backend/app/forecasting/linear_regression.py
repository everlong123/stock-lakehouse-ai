"""Linear regression next-close model using scikit-learn."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler

from app.core.exceptions import ModelTrainingError, PredictionError
from app.core.logging_config import get_logger
from app.forecasting.base import BaseForecastModel
from app.forecasting.evaluator import evaluate_forecast

logger = get_logger(__name__)


# Lớp LinearRegressionForecastModel gom các thao tác như fit, predict, evaluate vào cùng một kiểu đối
# tượng.
class LinearRegressionForecastModel(BaseForecastModel):
    """Ordinary least squares on Gold features. Scaler is fit on train only."""

    model_name = "linear_regression"

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self.model, self.scaler.
    def __init__(self) -> None:
        super().__init__()
        # Tạo mô hình hồi quy tuyến tính và bộ chuẩn hóa đặc trưng.
        self.model = LinearRegression()
        self.scaler = StandardScaler()

    # Biến self giữ kết quả được chuyển về nơi gọi.
    def fit(self, X: pd.DataFrame | np.ndarray, y: pd.Series | np.ndarray) -> "LinearRegressionForecastModel":
        frame = pd.DataFrame(X)
        # Đưa nhãn huấn luyện về mảng số thực.
        target = np.asarray(y, dtype=float)
        if frame.empty:
            raise ModelTrainingError("Linear regression received an empty training set.")
        # Lưu tên và thứ tự cột để sắp đúng thứ tự khi dự báo.
        self.feature_names = list(frame.columns)
        # Học trung bình và độ lệch chuẩn từ tập huấn luyện rồi chuẩn hóa đầu vào trước khi khớp mô hình.
        scaled = self.scaler.fit_transform(frame)
        self.model.fit(scaled, target)
        # Đánh dấu mô hình sẵn sàng sau khi huấn luyện thành công.
        self.is_fitted = True
        self.metadata = {"n_features": len(self.feature_names), "n_samples": int(len(frame))}
        logger.info("Linear regression fitted on %s rows and %s features", len(frame), len(self.feature_names))
        return self

    # Chuyển kết quả của np.asarray về nơi gọi hàm.
    def predict(self, X: pd.DataFrame | np.ndarray) -> np.ndarray:
        # Mô hình phải được huấn luyện hoặc nạp từ tệp trước khi dự báo.
        if not self.is_fitted:
            raise PredictionError("Linear regression model is not trained.")
        frame = pd.DataFrame(X, columns=self.feature_names if self.feature_names else None)
        # Dùng lại thông số chuẩn hóa đã học để xử lý dữ liệu mới theo cùng thang đo.
        scaled = self.scaler.transform(frame)
        return np.asarray(self.model.predict(scaled), dtype=float)

    # Chuyển kết quả của evaluate_forecast về nơi gọi hàm.
    def evaluate(self, X: pd.DataFrame | np.ndarray, y: pd.Series | np.ndarray) -> dict[str, float]:
        frame = pd.DataFrame(X)
        # Giữ cột đầu tiên khi trùng tên trước khi dự báo và đối chiếu nhãn thật.
        frame = frame.loc[:, ~frame.columns.duplicated()]
        y_true = np.asarray(y, dtype=float).reshape(-1)
        y_pred = self.predict(frame)
        previous = None
        # Nếu có giá đóng cửa hiện tại thì dùng làm mốc để tính độ chính xác dự báo tăng hoặc giảm.
        if "close" in frame.columns:
            previous = np.asarray(frame["close"], dtype=float).reshape(len(frame), -1)[:, 0]
        return evaluate_forecast(y_true, y_pred, previous)

    # Biến directory giữ kết quả được chuyển về nơi gọi.
    def save(self, directory: Path) -> Path:
        # Lưu mô hình, bộ chuẩn hóa và danh sách đặc trưng vào cùng thư mục để có thể nạp lại.
        directory.mkdir(parents=True, exist_ok=True)
        joblib.dump(self.model, directory / "model.joblib")
        joblib.dump(self.scaler, directory / "scaler.joblib")
        (directory / "metadata.json").write_text(
            json.dumps({"feature_names": self.feature_names, "metadata": self.metadata}, indent=2),
            encoding="utf-8",
        )
        return directory

    # Biến instance giữ kết quả được chuyển về nơi gọi.
    @classmethod
    def load(cls, directory: Path) -> "LinearRegressionForecastModel":
        # Tạo đối tượng mô hình rồi khôi phục các thành phần đã lưu.
        instance = cls()
        instance.model = joblib.load(directory / "model.joblib")
        instance.scaler = joblib.load(directory / "scaler.joblib")
        payload = json.loads((directory / "metadata.json").read_text(encoding="utf-8"))
        # Tra 'feature_names' trong payload. Nếu thiếu khóa, instance.feature_names nhận [].
        instance.feature_names = payload.get("feature_names", [])
        instance.metadata = payload.get("metadata", {})
        instance.is_fitted = True
        return instance
