"""Measure how STRAIGHT the forecast is, for all three models.

WHY THIS SCRIPT EXISTS
----------------------
The user asked: "it keeps going straight/linear - is that practical and
good?"

A straight-looking forecast has two possible causes, and they need
completely different answers:

1. The forecast is a genuinely straight LINE in level terms (a linear
   trend extrapolated), because the model predicts the PRICE LEVEL.
2. The forecast is nearly FLAT because the predicted moves are tiny
   relative to the price level (a random-walk forecast).

This script measures both, per model, on the same hold-out rows:

* ``slope_pct_per_session`` - how much the forecast drifts per session,
  as a percentage of the price. A "straight line" in the visual sense
  with a non-zero slope means the model extrapolates a TREND.
* ``forecast_spread_pct``  - the total range of the forecast path,
  as a percentage of the price. This is what the reader SEES.
* ``r2_vs_persistence``   - how much of the forecast's variation
  differs from "tomorrow = today". Zero means the model is saying
  nothing beyond the naive forecast.
* ``direction_hit_rate``   - how often the forecast's sign matched the
  real move.

Run:
    cd backend && .venv/Scripts/python.exe scripts/measure_forecast_shape.py
"""

# Đo hình dạng dự báo trên tập giữ lại và trên các phiên tương lai cho từng mô hình.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.logging_config import get_logger  # noqa: E402
from app.forecasting.predictor import predict_symbol  # noqa: E402

logger = get_logger(__name__)

SYMBOL = "AAPL"
MODELS = ("linear_regression", "arima", "lstm")


# Trả về 2 giá trị theo thứ tự holdout, future.
def _split(points: list[dict]) -> tuple[list[dict], list[dict]]:
    """The hold-out rows and the future rows."""
    holdout = [p for p in points if p.get("actual") is not None]
    future = [p for p in points if p.get("actual") is None]
    return holdout, future


# Kết quả là từ điển với các khóa như sessions, price_mean, model_deviation_pct_mean,
# model_deviation_pct_max.
def _measure_holdout(points: list[dict]) -> dict:
    """How straight is the model's ONE-STEP-LOOKING estimate?

    The hold-out curve is what the model said BEFORE each session. If
    the model has learned anything, its estimate must differ from the
    previous close by a non-trivial amount on some sessions.
    """
    import numpy as np

    actual = np.array([float(p["actual"]) for p in points], dtype=float)
    predicted = np.array([float(p["predicted"]) for p in points], dtype=float)
    reference = np.array(
        [float(p.get("reference_close") or actual[i - 1]) for i, p in enumerate(points)],
        dtype=float,
    )

    price = float(actual.mean())
    # How far the model's estimate sits from "tomorrow = today", as a
    # percentage of the price. This is the SIGNAL the model contributes.
    deviation = np.abs(predicted - reference) / price * 100.0
    # The real move, for scale.
    realised = np.abs(actual - reference) / price * 100.0

    direction = np.sign(predicted - reference)
    real_direction = np.sign(actual - reference)
    hits = float((direction == real_direction).mean()) * 100.0

    return {
        "sessions": int(actual.size),
        "price_mean": round(price, 2),
        # Signal: how far the model moves its estimate away from naive.
        "model_deviation_pct_mean": round(float(deviation.mean()), 4),
        "model_deviation_pct_max": round(float(deviation.max()), 4),
        # Noise: how far the price actually moved.
        "real_move_pct_mean": round(float(realised.mean()), 4),
        "real_move_pct_max": round(float(realised.max()), 4),
        # The ratio that answers "is the model adding anything?".
        "signal_to_noise": round(
            float(deviation.mean() / realised.mean()) if realised.mean() else 0.0, 4
        ),
        "direction_hit_rate_pct": round(hits, 2),
        # How straight the model's estimate is vs the previous close.
        "estimate_vs_reference_slope_pct_per_session": round(
            float(((predicted[-1] - predicted[0]) / (predicted[0] * price / 100.0)) / max(len(points) - 1, 1)),
            5,
        ),
    }


# Kết quả là từ điển với các khóa như horizon_sessions, start_price, end_price, total_move_pct.
def _measure_future(points: list[dict]) -> dict | None:
    """The FORWARD path: the straight line the reader actually sees."""
    import numpy as np

    if len(points) < 2:
        return None
    predicted = np.array([float(p["predicted"]) for p in points], dtype=float)
    price = float(predicted[0])
    total_pct = (predicted[-1] - predicted[0]) / price * 100.0
    # The straightness of the path: fit a line and measure how much of
    # the variance it explains. 1.0 = perfectly straight.
    x = np.arange(len(predicted), dtype=float)
    slope, intercept = np.polyfit(x, predicted, 1)
    fitted = slope * x + intercept
    residual = predicted - fitted
    total_var = float(((predicted - predicted.mean()) ** 2).sum())
    # Python xét total_var > 1e-12 rồi chỉ tính nhánh được chọn để gán cho r2.
    r2 = 1.0 - float((residual ** 2).sum()) / total_var if total_var > 1e-12 else 1.0
    return {
        "horizon_sessions": int(predicted.size),
        "start_price": round(price, 2),
        "end_price": round(float(predicted[-1]), 2),
        "total_move_pct": round(total_pct, 4),
        "path_r2_vs_straight_line": round(r2, 4),
        "per_session_drift_pct": round(total_pct / max(len(predicted) - 1, 1), 5),
    }


# Vòng for lấy lần lượt từng phần tử trong MODELS và gán vào model để xử lý.
def main() -> None:
    report: dict[str, dict] = {}
    for model in MODELS:
        try:
            result = predict_symbol(SYMBOL, model, horizon=5)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not measure %s: %s", model, exc)
            report[model] = {"error": str(exc)}
            continue

        points = result.get("predictions") or []
        holdout, future = _split(points)
        metrics = result.get("metrics") or {}
        baseline = result.get("baseline") or {}

        entry: dict = {
            "model_mae": metrics.get("mae"),
            "baseline_mae": baseline.get("mae"),
            "directional_accuracy_pct": (
                round(metrics["directional_accuracy"] * 100, 2)
                if metrics.get("directional_accuracy") is not None
                else None
            ),
        }
        if metrics.get("mae") and baseline.get("mae"):
            entry["skill_score"] = round(1 - metrics["mae"] / baseline["mae"], 4)
        if holdout:
            entry["holdout"] = _measure_holdout(holdout)
        if future:
            entry["future"] = _measure_future(future)
        report[model] = entry

    print(json.dumps(report, indent=2, ensure_ascii=False))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
