"""Forecasting application service."""

# Bật cách xử lý chú thích kiểu dưới dạng trì hoãn để hỗ trợ tham chiếu kiểu thuận tiện.
from __future__ import annotations

# Nhập kiểu thời gian và kiểu dữ liệu tổng quát cho thông tin đầu vào, đầu ra.
from datetime import datetime
from typing import Any

# Session đại diện cho phiên làm việc với cơ sở dữ liệu SQLAlchemy.
from sqlalchemy.orm import Session

# Nhập bộ ghi nhật ký, kho lưu mô hình và các hàm huấn luyện, dự báo.
from app.core.constants import require_supported_symbol
from app.core.logging_config import get_logger
from app.database.repositories.model_repository import ModelRepository
from app.database.session import check_database_connection
from app.forecasting.model_registry import list_trained_models, model_directory
from app.forecasting.predictor import predict_symbol
from app.forecasting.trainer import train_model

# Tạo bộ ghi nhật ký theo tên mô-đun để truy vết lỗi.
logger = get_logger(__name__)


# Tập hợp các thao tác huấn luyện, dự báo, so sánh và lưu thông tin mô hình.
class ForecastingService:
    # Điều phối huấn luyện và lưu thông tin mô hình để có thể tải lại.
    def train(self, payload: dict[str, Any], db: Session | None = None) -> dict[str, Any]:
        # Chỉ truyền các tham số bổ sung phù hợp với từng loại mô hình.
        extra: dict[str, Any] = {}
        # LSTM nhận các thông số cấu trúc chuỗi và quá trình huấn luyện.
        if payload.get("model_name") == "lstm":
            extra = {
                "sequence_length": payload.get("sequence_length"),
                "hidden_size": payload.get("hidden_size"),
                "num_layers": payload.get("num_layers"),
                "epochs": payload.get("epochs"),
            }
            # Loại bỏ tham số chưa được cung cấp để bộ huấn luyện dùng giá trị mặc định.
            extra = {k: v for k, v in extra.items() if v is not None}
        # ARIMA sử dụng bộ ba bậc tự hồi quy, sai phân và trung bình trượt.
        if payload.get("model_name") == "arima":
            # Toán tử or chọn giá trị dự phòng khi tham số thiếu hoặc có giá trị sai theo ngữ cảnh Boolean.
            extra["order"] = (
                payload.get("arima_p") or 5,
                payload.get("arima_d") or 1,
                payload.get("arima_q") or 0,
            )
        # Huấn luyện theo mã chứng khoán, tên mô hình và số phiên dự báo; mặc định một phiên.
        result = train_model(
            require_supported_symbol(payload["symbol"]),
            payload["model_name"],
            payload.get("horizon", 1),
            extra,
        )
        # Thử lưu kết quả vào cơ sở dữ liệu rồi trả lại kết quả huấn luyện.
        self._persist(result, db)
        return result

    # Chuyển yêu cầu dự báo cho bộ dự đoán; mặc định dự báo năm phiên.
    # Chuyển yêu cầu sang luồng tải mô hình và dự báo.
    def predict(self, symbol: str, model_name: str, horizon: int = 5) -> dict[str, Any]:
        return predict_symbol(require_supported_symbol(symbol), model_name, horizon)

    # Ưu tiên đọc thông tin mô hình đã huấn luyện từ bộ lưu trữ artifact.
    # Đọc và tổng hợp số liệu để đối chiếu giữa các mô hình.
    def compare(self, symbol: str, db: Session | None = None) -> dict[str, Any]:
        symbol = require_supported_symbol(symbol)
        records = list_trained_models(symbol)
        # Khi chưa có bản ghi artifact, thử lấy dữ liệu so sánh từ cơ sở dữ liệu đang kết nối.
        if not records and db is not None and check_database_connection():
            try:
                db_rows = ModelRepository(db).comparison_rows(symbol)
                # Chuyển từng dòng cơ sở dữ liệu thành từ điển cùng cấu trúc dữ liệu so sánh.
                if db_rows:
                    # Trong biểu thức tạo records, row lần lượt nhận từng phần tử của db_rows.
                    records = [
                        {
                            "symbol": row.symbol,
                            "model_name": row.model_name,
                            "mae": row.mae,
                            "rmse": row.rmse,
                            "mape": row.mape,
                            "directional_accuracy": row.directional_accuracy,
                            "created_at": row.created_at.isoformat() if row.created_at else None,
                            "parameters": row.parameters,
                        }
                        for row in db_rows
                    ]
            # Lỗi đọc cơ sở dữ liệu được ghi nhận mà không làm dừng yêu cầu so sánh.
            except Exception as exc:
                logger.warning("Could not read model_runs from MySQL: %s", exc)
        # Tính lại chỉ số trên các phiên đích chung khi đủ dữ liệu độc lập.
        common, baseline, points = _common_session_metrics(symbol, records)
        # Trả phạm vi so sánh và thông báo phù hợp với dữ liệu thực tế.
        return {
            "symbol": symbol.upper(),
            "models": common or records,
            "baseline": baseline,
            "comparison_points": points,
            "comparison_scope": "common_target_sessions" if common else "individual_splits",
            "note": (
                f"Các mô hình và baseline giữ nguyên giá được chấm trên cùng {points} phiên đích."
                if common else "Chưa có đủ artifact độc lập để so trên cùng phiên. Không xếp hạng từ các tập kiểm tra khác nhau; hãy huấn luyện lại mô hình."
            ),
        }

    # Lưu thông tin lần huấn luyện khi có phiên và kết nối cơ sở dữ liệu.
    def _persist(self, result: dict[str, Any], db: Session | None) -> None:
        # Không thực hiện ghi nếu thiếu phiên làm việc hoặc kết nối không khả dụng.
        if db is None or not check_database_connection():
            return
        try:
            # Chuyển đổi ngày và đặc trưng sang dạng phù hợp trước khi tạo bản ghi.
            ModelRepository(db).create(
                {
                    "symbol": result["symbol"],
                    "model_name": result["model_name"],
                    "train_start": _as_dt(result.get("train_start")),
                    "train_end": _as_dt(result.get("train_end")),
                    "validation_start": _as_dt(result.get("validation_start")),
                    "validation_end": _as_dt(result.get("validation_end")),
                    "test_start": _as_dt(result.get("test_start")),
                    "test_end": _as_dt(result.get("test_end")),
                    "features": ",".join(result.get("features") or []),
                    "parameters": str(result.get("parameters")),
                    "mae": result.get("mae"),
                    "rmse": result.get("rmse"),
                    "mape": result.get("mape"),
                    "directional_accuracy": result.get("directional_accuracy"),
                    "model_path": result.get("model_path"),
                }
            )
        # Ghi cảnh báo khi lưu thất bại; kết quả huấn luyện vẫn được giữ nguyên.
        except Exception as exc:
            logger.warning("Unable to persist model run to MySQL: %s", exc)


# Chuẩn hóa giá trị ngày giờ; bỏ thông tin múi giờ trước khi lưu.
def _as_dt(value) -> datetime | None:
    if value is None:
        return None
    # Giá trị datetime có sẵn được bỏ thông tin múi giờ mà không đổi giờ hiển thị.
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    # Các kiểu giá trị khác được chuyển đổi bằng pandas.
    return pd_to_datetime(value)


# Chỉ đánh giá công bằng khi các mô hình có dự báo độc lập trên cùng phiên đích.
# Tính chỉ số trên các phiên chung để so sánh mô hình công bằng.
def _common_session_metrics(symbol: str, records: list[dict]) -> tuple[list[dict], dict | None, int]:
    """Compare independent predictions on the intersection of target sessions."""
    # Nhập thư viện và thành phần đánh giá ngay khi cần tính chỉ số chung.
    import numpy as np
    import pandas as pd

    from app.forecasting.evaluator import evaluate_forecast
    from app.lakehouse.gold import GoldLayer

    # Từ chối so sánh chung nếu thiếu bản ghi hoặc nguồn chỉ số không phải tập kiểm tra độc lập.
    if not records or any(r.get("metrics_source") != "independent_chronological_holdout" for r in records):
        return [], None, 0
    try:
        # Đọc dự báo từng mô hình, chuẩn hóa thời gian UTC và dùng thời gian làm chỉ mục.
        frames = {}
        for record in records:
            name = record["model_name"]
            frame = pd.read_parquet(model_directory(symbol, name) / "predictions.parquet")
            frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
            frames[name] = frame.drop_duplicates("timestamp").set_index("timestamp")
        # Lấy giao các chỉ mục thời gian để chỉ giữ phiên xuất hiện ở mọi mô hình.
        shared = next(iter(frames.values())).index
        for frame in frames.values():
            shared = shared.intersection(frame.index)
        # Đọc giá đóng cửa lớp Gold; dịch một dòng để tạo giá tham chiếu của phiên trước.
        gold = GoldLayer().read(symbol).sort_values("timestamp").copy()
        gold["timestamp"] = pd.to_datetime(gold["timestamp"], utc=True)
        reference = gold.set_index("timestamp")["close"].shift(1)
        # Chỉ giữ các phiên có giá phiên trước và sắp xếp theo thời gian.
        shared = shared.intersection(reference.dropna().index).sort_values()
        # Cần ít nhất hai phiên chung để tính kết quả so sánh.
        if len(shared) < 2:
            return [], None, 0
        # Dùng giá thực tế của mô hình đầu tiên và kiểm tra nhất quán giữa các mô hình.
        actual = next(iter(frames.values())).loc[shared, "actual"].to_numpy(dtype=float)
        for frame in frames.values():
            if not np.allclose(frame.loc[shared, "actual"].to_numpy(dtype=float), actual):
                return [], None, 0
        # Đánh giá từng mô hình trên cùng giá thực tế và giá đóng cửa phiên trước.
        previous = reference.loc[shared].to_numpy(dtype=float)
        # Trong biểu thức tạo compared, record lần lượt nhận từng phần tử của records.
        compared = [
            {**record, **evaluate_forecast(actual, frames[record["model_name"]].loc[shared, "predicted"].to_numpy(dtype=float), previous), "test_points": len(shared)}
            for record in records
        ]
        # Baseline naive dự báo giá phiên trước sẽ giữ nguyên ở phiên đích.
        baseline = {"model_name": "naive", **evaluate_forecast(actual, previous, previous)}
        return compared, baseline, len(shared)
    # Không trả chỉ số chung nếu đọc hoặc căn chỉnh dữ liệu gặp lỗi.
    except Exception as exc:
        logger.warning("Cannot align comparison for %s: %s", symbol, exc)
        return [], None, 0


# Chuyển giá trị ngày giờ sang UTC rồi trả datetime không kèm múi giờ.
def pd_to_datetime(value) -> datetime | None:
    import pandas as pd

    # Pandas phân tích giá trị đầu vào; to_pydatetime chuyển sang kiểu datetime chuẩn.
    ts = pd.to_datetime(value, utc=True)
    return ts.to_pydatetime().replace(tzinfo=None)
