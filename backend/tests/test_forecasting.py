"""Forecasting tests using a chronological split and offline data."""

# Kiểm tra chia tập theo thời gian và một lần huấn luyện, dự báo hồi quy tuyến tính trên dữ liệu thử.
import pandas as pd

from app.features.feature_engineering import build_gold_features
from app.forecasting.linear_regression import LinearRegressionForecastModel
from app.forecasting.preprocessing import chronological_split
from tests.conftest import make_ohlcv


# Bài kiểm thử yêu cầu split.validation['timestamp'].max() nhỏ hơn split.test['timestamp'].min().
def test_chronological_split_order() -> None:
    frame = make_ohlcv(100)
    split = chronological_split(frame)
    assert split.train["timestamp"].max() < split.validation["timestamp"].min()
    assert split.validation["timestamp"].max() < split.test["timestamp"].min()


# Bài kiểm thử yêu cầu metrics['rmse'] lớn hơn hoặc bằng metrics['mae'].
def test_linear_regression_fit_predict() -> None:
    gold = build_gold_features(make_ohlcv(220))
    features = ["close", "volume", "return", "sma_20", "rsi_14", "close_lag_1"]
    clean = gold.dropna(subset=features + ["target_close_next"])
    split = chronological_split(clean)
    model = LinearRegressionForecastModel()
    model.fit(split.train[features], split.train["target_close_next"])
    preds = model.predict(split.test[features])
    assert len(preds) == len(split.test)
    metrics = model.evaluate(split.test[features], split.test["target_close_next"])
    assert metrics["mae"] > 0
    assert metrics["rmse"] >= metrics["mae"]


# assert yêu cầu điều kiện 0.0 <= baseline['directional_accuracy'] <= 1.0 đúng để phép kiểm tra này đạt.
def test_persistence_baseline_has_direction() -> None:
    from app.forecasting.predictor import _score_baseline

    history = [
        {"actual": 101.0, "reference_close": 100.0},
        {"actual": 99.0, "reference_close": 101.0},
        {"actual": 102.0, "reference_close": 99.0},
        {"actual": 102.0, "reference_close": 102.0},
    ]
    baseline = _score_baseline(history)
    assert baseline["available"] is True
    assert baseline["mae"] > 0
    assert "directional_accuracy" in baseline
    assert 0.0 <= baseline["directional_accuracy"] <= 1.0
