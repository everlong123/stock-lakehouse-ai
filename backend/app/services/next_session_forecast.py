"""Next-session forecasting: run a trained model and persist its forecast.

WHY A SEPARATE SERVICE
----------------------
The EOD batch has to do three things after a session closes:

  1. ingest the day's bars into Bronze,
  2. rebuild Silver and Gold for the symbols that changed,
  3. produce a forecast for the session that is about to open.

Step 3 lives here so the batch stays readable, and so the Dashboard and
the batch use the SAME code path to produce a forecast. A number that the
Dashboard shows and a number the batch stored must come from the same
function, otherwise the two can disagree and the disagreement is
undetectable.

WHAT THIS NEVER DOES
--------------------
It never TRAINS a model. Training a model on the VPS is not viable: the
LSTM needs roughly 32 GB of RAM to train and the target VPS has 8 GB. The
models are trained manually on a workstation and copied to the server (see
``backend/scripts/sync_models_to_vps.py``). This service only USES models
that already exist on disk.

When a symbol has no trained model, the service says so and returns
nothing. It never substitutes a default, a moving average, or a random
number: a forecast that did not come from a model would be a fabricated
number on the Dashboard.
"""

# Cho phép ghi chú kiểu dữ liệu được xử lý muộn, tránh cần giải quyết kiểu ngay khi định nghĩa.
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.core.constants import require_supported_symbol
from app.core.exceptions import NotFoundError, DataValidationError, PredictionError
from app.services.publication_quality import validate_publication_input
from app.core.logging_config import get_logger
from app.database.repositories.prediction_repository import PredictionRepository
from app.database.session import check_database_connection, get_session_factory
from app.forecasting.model_registry import list_trained_models, model_directory

# Logger gắn với tên mô-đun để nhận diện nguồn thông báo trong nhật ký.
logger = get_logger(__name__)


# Kiểm tra sự hiện diện của tệp đăng ký mô hình; thao tác này không kiểm tra nội dung tệp.
# Kiểm tra kho mô hình trước khi lập dự báo cho phiên mới.
def has_trained_model(symbol: str, model_name: str) -> bool:
    """True when a trained model for the symbol exists on disk."""
    # Lỗi xác định thư mục được xem là không tìm thấy mô hình.
    try:
        directory = model_directory(symbol, model_name)
    except Exception:  # noqa: BLE001
        return False
    return (directory / "registry.json").exists()


# Dùng mô hình đã lưu để tạo dự báo theo đúng phiên giao dịch kế tiếp.
def build_next_session_forecast(
    symbol: str,
    model_name: str | None = None,
    horizon: int = 1,
) -> dict[str, Any]:
    """Produce the next-session forecast for a symbol.

    Returns a payload that always says where the numbers came from:

        {
            "symbol": "AAPL",
            "model_name": "arima",
            "target_session": "2026-11-11",
            "reference_close": 331.2,
            "predicted_close": 334.0,
            "predicted_return": 0.0084,
            "horizon": 1,
            "source_layer": "gold",
            "data_staleness_days": 0,
            "generated_at": "...",
        }

    ``data_staleness_days`` says how many trading sessions the input
    data lagged behind the target session when the forecast was made. 0
    means the data was current; a higher number means the ingestion has
    fallen behind. Stale inputs make the next-session forecast unavailable
    until the missing sessions have been ingested.

    When the symbol has no trained model, the payload carries
    ``available: False`` and a reason. It does NOT contain a price.
    """
    # Chuẩn hóa mã; từ chối ticker ngoài universe trước khi nói "chưa train".
    symbol = require_supported_symbol(symbol)

    # Khi không chỉ định tên, chọn mục đầu tiên trong danh sách mô hình đã huấn luyện.
    if model_name is None:
        trained = list_trained_models(symbol)
        if not trained:
            return {
                "available": False,
                "symbol": symbol,
                "reason_code": "no_model",
                "reason": (
                    f"No trained model exists for {symbol}. Train one before a "
                    "next-session forecast can be produced."
                ),
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
        # Dùng tên dự phòng khi mục đầu tiên không có khóa model_name.
        model_name = trained[0].get("model_name", "arima")

    # Không tạo giá dự báo thay thế khi thiếu tệp đăng ký của mô hình được chọn.
    if not has_trained_model(symbol, model_name):
        return {
            "available": False,
            "symbol": symbol,
            "model_name": model_name,
            "reason_code": "no_model",
            "reason": f"No trained {model_name} model found for {symbol}.",
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    try:
        # The forecast is computed through the SHARED light path, so the
        # nightly batch and the forecasting page cannot disagree about the
        # number. See `app/forecasting/light_forecast.py`.
        # Nạp tại thời điểm chạy; đường dự báo chung dùng dữ liệu Gold và mô hình đã lưu.
        from app.forecasting import light_forecast
        from app.lakehouse.gold import GoldLayer

        # Bảng Gold rỗng không đủ dữ liệu đầu vào để tính dự báo.
        layer = GoldLayer()
        gold = layer.read(symbol)
        if gold.empty:
            return {
                "available": False,
                "symbol": symbol,
                "model_name": model_name,
                "reason_code": "missing_gold",
                "reason": f"No Gold data available for {symbol}.",
                "failed": True,
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
        # horizon là số bước dự báo; kết quả không khả dụng được trả kèm lý do và độ trễ.
        if gold.attrs.get("snapshot_id"):
            from app.lakehouse.contracts import inference_features
            gold = inference_features(gold)
        else:
            validate_publication_input(symbol, gold, layer.storage)
        point = light_forecast.next_point(symbol, model_name, gold, horizon=horizon)
        if not point.get("available"):
            return {
                "available": False,
                "symbol": symbol,
                "model_name": model_name,
                "reason_code": point.get("reason_code", "invalid_model"),
                "reason": point.get("reason", "The model could not produce a forecast."),
                "data_staleness_days": point.get("data_staleness_days"),
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
        # Giá dự báo bắt buộc có mặt; các thông tin phụ có thể không được cung cấp.
        predicted_close = float(point["predicted_close"])
        reference_close = point.get("reference_close")
        predicted_return = point.get("predicted_return")
        target_session = point.get("target_session")
        staleness = point.get("data_staleness_days")
        # Đường dự báo này không cung cấp chỉ số đánh giá hoặc nguồn chỉ số.
        metrics = None
        metrics_source = None
    # Chuyển lỗi không tìm thấy thành kết quả không khả dụng thay vì phát sinh tiếp.
    except NotFoundError as exc:
        return {
            "available": False,
            "symbol": symbol,
            "model_name": model_name,
            "reason_code": "invalid_model",
            "reason": str(exc),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    # Các lỗi dự báo khác được ghi nhật ký và trả về cùng lý do.
    except Exception as exc:  # noqa: BLE001
        logger.warning("Next-session forecast failed for %s/%s: %s", symbol, model_name, exc)
        return {
            "available": False,
            "symbol": symbol,
            "model_name": model_name,
            "reason_code": ("quality_failed" if isinstance(exc, DataValidationError)
                            else "invalid_model" if isinstance(exc, PredictionError) else "service_unavailable"),
            "reason": str(exc) if isinstance(exc, (DataValidationError, PredictionError)) else "Forecast service unavailable.",
            "failed": True,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    # Đóng gói giá, phiên mục tiêu, nguồn dữ liệu và thời điểm tạo theo UTC.
    # isoformat chuyển ngày mục tiêu thành chuỗi; dữ liệu thiếu được giữ là None.
    return {
        "available": True,
        "symbol": symbol,
        "model_name": model_name,
        "target_session": target_session.isoformat() if target_session else None,
        "target_timestamp": point.get("timestamp"),
        "target_open_at": point.get("target_open_at"),
        "input_data_end": point.get("input_data_end"),
        "model_version": point.get("model_version"),
        "data_version": gold.attrs["data_version"],
        "snapshot_id": gold.attrs.get("snapshot_id"),
        "reference_close": reference_close,
        "predicted_close": predicted_close,
        "predicted_return": predicted_return,
        "horizon": horizon,
        "metrics": metrics,
        "metrics_source": metrics_source,
        "source_layer": "gold",
        # How many trading sessions the input data lagged behind the
        # target when this forecast was made. 0 means the data was
        # current; a higher number means the ingestion had fallen behind
        # and the forecast was made on older history.
        "data_staleness_days": staleness,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


# Tìm giá đóng cửa thực tế cuối cùng bằng cách duyệt danh sách từ cuối lên đầu.
# Lấy giá đóng cửa tham chiếu để tính mức thay đổi dự kiến.
def _reference_close(predictions: list[dict[str, Any]]) -> float | None:
    """The last ACTUAL close in the series - the anchor of the forecast."""
    for point in reversed(predictions):
        actual = point.get("actual")
        if actual is not None:
            try:
                return float(actual)
            except (TypeError, ValueError):
                # Giá thực tế cuối cùng không chuyển được thành số: trả None, không tìm tiếp.
                return None
    return None


# Ghi dự báo và mốc công bố để theo dõi kết quả khi phiên kết thúc.
def store_next_session_forecast(
    forecast: dict[str, Any],
    db: Session | None = None,
    source: str = "auto_eod_batch",
) -> bool:
    """Persist a forecast in the ``predictions`` table.

    Returns True when the row was written. Returns False (and logs why) when
    the database is unavailable or the table has not been migrated yet. It
    NEVER raises: a missing forecast must not take down the EOD batch.
    """
    # Chỉ lưu dự báo khả dụng và có phiên mục tiêu.
    if not forecast.get("available"):
        return False
    if forecast.get("target_session") is None:
        return False

    # Chỉ tự tạo, commit, rollback và đóng phiên khi không nhận phiên từ bên gọi.
    owns_session = db is None
    session = db
    if session is None:
        # Kiểm tra kết nối trước khi tạo phiên cơ sở dữ liệu mới.
        if not check_database_connection():
            logger.warning("Next-session forecast not stored: the database is unavailable.")
            return False
        try:
            session = get_session_factory()()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Next-session forecast not stored: %s", exc)
            return False

    # Upsert ghi mới hoặc cập nhật bản ghi theo quy tắc của repository.
    # Các trường tùy chọn dùng get; horizon và source_layer có giá trị dự phòng.
    try:
        row = PredictionRepository(session).upsert(
            {
                "symbol": forecast["symbol"],
                "model_name": forecast["model_name"],
                "target_session": forecast["target_session"],
                "reference_close": forecast.get("reference_close"),
                "predicted_close": forecast["predicted_close"],
                "predicted_return": forecast.get("predicted_return"),
                "horizon": forecast.get("horizon", 1),
                "source": source,
                "source_layer": forecast.get("source_layer", "gold"),
                "data_staleness_days": forecast.get("data_staleness_days"),
                "target_open_at": forecast.get("target_open_at"),
                "input_data_end": forecast.get("input_data_end"),
                "model_version": forecast.get("model_version"),
                "data_version": forecast.get("data_version"),
            }
        )
        # Phiên bên ngoài tự quản lý giao dịch; phiên được tạo tại đây cần commit.
        if forecast.get("snapshot_id") and row.data_version == forecast["data_version"]:
            from app.lakehouse.catalog import record_evidence
            record_evidence(session, row, "forecast", forecast["snapshot_id"],
                            row.data_version, model=row.model_version, published=row.created_at.isoformat(),
                            reference=row.reference_close, price=row.predicted_close)
        if owns_session:
            session.commit()
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Next-session forecast for %s could not be stored: %s. "
            "The `predictions` table may be missing its Alembic migration "
            "(backend/alembic/versions/0002_predictions.py).",
            forecast.get("symbol"),
            exc,
        )
        # Hoàn tác giao dịch của phiên tự tạo; lỗi hoàn tác không làm gián đoạn batch.
        if owns_session:
            try:
                session.rollback()
            except Exception:  # noqa: BLE001
                pass
        return False
    finally:
        # Luôn thử đóng phiên tự tạo, kể cả khi thao tác ghi thất bại.
        if owns_session and session is not None:
            try:
                session.close()
            except Exception:  # noqa: BLE001
                pass


# Biến forecast giữ kết quả được chuyển về nơi gọi.
def predict_and_store(
    symbol: str,
    model_name: str | None = None,
    horizon: int = 1,
    source: str = "auto_eod_batch",
) -> dict[str, Any]:
    """Build the next-session forecast and store it. Used by the EOD batch."""
    # Tạo dự báo trước; chỉ thử lưu khi kết quả khả dụng.
    forecast = build_next_session_forecast(symbol, model_name=model_name, horizon=horizon)
    # stored phản ánh kết quả lưu, độc lập với việc dự báo có khả dụng hay không.
    if forecast.get("available"):
        stored = store_next_session_forecast(forecast, source=source)
        forecast["stored"] = stored
    else:
        forecast["stored"] = False
    return forecast
