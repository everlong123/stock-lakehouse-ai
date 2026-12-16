"""Five-session direct and recursive regressions evaluated on disjoint Gold windows."""

import numpy as np
import pandas as pd

from app.core.constants import LINEAR_REGRESSION_FEATURES, require_supported_symbol
from app.core.data_integrity import is_impossible_price
from app.core.exceptions import PredictionError, StockLakehouseError
from app.forecasting.linear_regression import LinearRegressionForecastModel
from app.forecasting.model_registry import load_evaluation_model, load_registry_record
from app.forecasting.multistep import forecast_ahead
from app.forecasting.sessions import future_session_timestamps
from app.forecasting.trainer import _reject_contaminated_history
from app.lakehouse.gold import GoldLayer

HORIZON = 5
MAX_WINDOWS = 12
MIN_TRAIN = 100


# Biến paths giữ kết quả được chuyển về nơi gọi.
def _paths(history, columns):
    """Both fits use the same origins and labels that have matured by the cutoff."""
    close = history["close"]
    targets = pd.concat([close.shift(-h) for h in range(1, HORIZON + 1)], axis=1)
    features = history[columns]
    valid = np.isfinite(features).all(axis=1) & np.isfinite(targets).all(axis=1)
    if valid.sum() < MIN_TRAIN or not np.isfinite(features.iloc[-1]).all():
        raise PredictionError("Thiếu dòng đặc trưng Gold hoàn chỉnh để huấn luyện hoặc dự báo.")
    direct = LinearRegressionForecastModel()
    direct.fit(features[valid], targets[valid].div(close[valid], axis=0) - 1)
    anchor = float(close.iloc[-1])
    direct_path = anchor * (1 + direct.predict(features.tail(1))[0])
    recursive = LinearRegressionForecastModel()
    recursive.fit(features[valid], targets.loc[valid].iloc[:, 0])
    points = forecast_ahead(recursive, history, "linear_regression", HORIZON,
                            calendar_floor=pd.Timestamp(history["timestamp"].iloc[-1]).date())
    paths = {"direct": direct_path.tolist(), "recursive": [p["predicted"] for p in points],
             "persistence": [anchor] * HORIZON}
    if any(is_impossible_price(price, anchor) for path in paths.values() for price in path):
        raise PredictionError("Có giá dự báo ngoài phạm vi hợp lệ của mô hình.")
    return paths


# Trả về 2 giá trị theo thứ tự versions, unavailable.
def _add_saved_paths(symbol, gold, windows):
    """Replay frozen evaluation models only after their validation and training cutoffs."""
    versions = {}
    unavailable = {}
    for name in ("arima", "lstm"):
        try:
            record = load_registry_record(symbol, name)
            fitted = record.get("evaluation_fitted_through")
            test_start = record.get("test_target_start") or record.get("test_start")
            if not fitted or not test_start:
                raise PredictionError("Thiếu mốc huấn luyện hoặc mốc kiểm thử độc lập.")
            seen = pd.to_datetime(fitted, utc=True)
            start = pd.to_datetime(test_start, utc=True)
            model = load_evaluation_model(symbol, name)
            series = []
            for window in windows:
                origin = pd.Timestamp(window["origin"])
                if origin < seen or pd.Timestamp(window["dates"][0]) < start:
                    raise PredictionError("Tập kiểm thử của mô hình bắt đầu sau cửa sổ so sánh.")
                history = gold.loc[gold["timestamp"] <= origin]
                if name == "arima":
                    observed = history.loc[history["timestamp"] > seen, "close"]
                    if len(observed):
                        model.extend(observed.to_numpy(dtype=float))
                    values = model.predict(HORIZON).tolist()
                    seen = origin
                else:
                    points = forecast_ahead(model, history, name, HORIZON, calendar_floor=origin.date())
                    # Trong biểu thức tạo values, p lần lượt nhận từng phần tử của points.
                    values = [p["predicted"] for p in points]
                if len(values) != HORIZON or any(is_impossible_price(v, window["anchor"]) for v in values):
                    raise PredictionError("Đường dự báo chứa giá không hợp lệ.")
                series.append(values)
            for window, values in zip(windows, series):
                window["paths"][name] = values
            versions[name] = record.get("model_version")
        except (StockLakehouseError, ValueError, OSError) as exc:
            unavailable[name] = str(exc)
    return versions, unavailable


# Biến scores giữ kết quả được chuyển về nơi gọi.
def _summary(windows):
    scores = []
    if not windows:
        return scores
    actual = np.array([w["actual"] for w in windows])
    anchors = np.array([[w["anchor"]] for w in windows])
    movements = np.sign(np.diff(np.column_stack((anchors, actual)), axis=1))
    for name in windows[0]["paths"]:
        prices = np.array([w["paths"][name] for w in windows])
        errors = np.abs(prices - actual)
        predicted_moves = np.sign(np.diff(np.column_stack((anchors, prices)), axis=1))
        worst = int(np.argmax(errors[:, -1]))
        scores.append({
            "method": name, "mae_by_step": errors.mean(axis=0).tolist(),
            "daily_direction_accuracy": float(np.mean(predicted_moves == movements)),
            "worst_origin": windows[worst]["origin"], "worst_final_error": float(errors[worst, -1]),
        })
    return scores


# Kết quả là từ điển với các khóa như model_versions, unavailable_models, symbol, horizon.
def path_replay(symbol: str, version: str | None = None) -> dict:
    symbol = require_supported_symbol(symbol.upper())
    layer = GoldLayer()
    # Python xét version rồi chỉ tính nhánh được chọn để gán cho gold.
    gold = layer.read_version(symbol, version) if version else layer.read(symbol)
    if gold.empty:
        raise PredictionError(f"Chưa có dữ liệu Gold cho {symbol}.")
    data_version = gold.attrs.get("data_version")
    gold = gold.sort_values("timestamp").reset_index(drop=True)
    close = gold["close"].to_numpy(dtype=float)
    if gold["timestamp"].duplicated().any() or not np.isfinite(close).all() or np.any(close <= 0):
        raise PredictionError("Gold có phiên trùng hoặc giá đóng cửa không hợp lệ.")
    _reject_contaminated_history(symbol, gold)
    # Trong biểu thức tạo columns, col lần lượt nhận từng phần tử của LINEAR_REGRESSION_FEATURES. Phần if
    # giữ lại các phần tử thỏa điều kiện.
    columns = [col for col in LINEAR_REGRESSION_FEATURES if col in gold]
    windows = []
    skipped = []
    last = len(gold) - HORIZON - 1
    for origin in reversed(range(last, max(MIN_TRAIN - 1, last - MAX_WINDOWS * HORIZON), -HORIZON)):
        history = gold.iloc[:origin + 1]
        date = str(history["timestamp"].iloc[-1])
        try:
            paths = _paths(history, columns)
        except PredictionError as exc:
            skipped.append({"origin": date, "reason": str(exc)})
            continue
        outcomes = gold.iloc[origin + 1:origin + 1 + HORIZON]
        windows.append({"origin": date, "anchor": float(close[origin]), "paths": paths,
                        "dates": outcomes["timestamp"].astype(str).tolist(), "actual": outcomes["close"].tolist()})

    latest = None
    latest_reason = None
    try:
        paths = _paths(gold, columns)
        origin = gold["timestamp"].iloc[-1]
        dates = future_session_timestamps(gold, origin, HORIZON, floor=pd.Timestamp(origin).date())
        latest = {"origin": str(origin), "anchor": float(close[-1]), "paths": paths,
                  "dates": [str(d) for d in dates], "actual": None}
    except PredictionError as exc:
        latest_reason = str(exc)

    comparison = windows + ([latest] if latest else [])
    # Python xét comparison rồi chỉ tính nhánh được chọn để gán cho (versions, unavailable).
    versions, unavailable = _add_saved_paths(symbol, gold, comparison) if comparison else ({}, {})
    return {"model_versions": versions, "unavailable_models": unavailable, "symbol": symbol, "horizon": HORIZON, "data_version": data_version, "windows": windows,
            "latest": latest, "latest_reason": latest_reason, "skipped": skipped, "scores": _summary(windows)}
