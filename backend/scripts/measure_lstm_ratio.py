"""Why is the LSTM's forward path a PERFECTLY straight line?

WHY THIS SCRIPT EXISTS
----------------------
``measure_forecast_shape.py`` found:

* linear_regression -> future path R^2 vs a straight line = 0.060
* arima           -> future path R^2 vs a straight line = 0.002
* lstm            -> future path R^2 vs a straight line = 1.000  <-- PERFECT

A perfectly straight path is not a coincidence and not a market trend.
It is the signature of a CONSTANT MULTIPLIER: if each step multiplies
the price by the same factor ``r``, then the path is a geometric series
``P, P*r, P*r^2, ...`` which is exactly a straight line when plotted
against log(price) - and, to the eye, a straight line in price too over
a 5-session horizon.

The LSTM predicts the RATIO ``next_close / close`` (see
``app/forecasting/lstm.py`` -> ``_fit_targets``). The recursive
multi-step forecaster applies that predicted ratio again and again.

So the question this script answers is: what ratio does the LSTM
actually predict, and does the SAME ratio repeat?

Run:
    cd backend && .venv/Scripts/python.exe scripts/measure_lstm_ratio.py
"""

# Kiểm tra tỷ lệ dự báo giữa các bước để giải thích trường hợp đường tương lai phẳng.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.logging_config import get_logger  # noqa: E402
from app.forecasting.predictor import predict_symbol  # noqa: E402

logger = get_logger(__name__)


# Vòng for lấy lần lượt từng phần tử trong enumerate(holdout) và gán vào (index, point) để xử lý.
def main() -> None:
    result = predict_symbol("AAPL", "lstm", horizon=5)
    points = result.get("predictions") or []

    # Trong biểu thức tạo holdout, p lần lượt nhận từng phần tử của points. Phần if giữ lại các phần tử
    # thỏa điều kiện.
    holdout = [p for p in points if p.get("actual") is not None]
    future = [p for p in points if p.get("actual") is None]

    report: dict = {}

    # The ratio the model predicts, on the hold-out rows.
    ratios: list[float] = []
    for index, point in enumerate(holdout):
        reference = point.get("reference_close")
        if reference is None:
            # Python xét index rồi chỉ tính nhánh được chọn để gán cho reference.
            reference = holdout[index - 1]["actual"] if index else point["actual"]
        ratios.append(float(point["predicted"]) / float(reference))

    if ratios:
        report["holdout_predicted_ratio"] = {
            "mean": round(sum(ratios) / len(ratios), 6),
            "min": round(min(ratios), 6),
            "max": round(max(ratios), 6),
            # If the model always says the same thing, the standard
            # deviation collapses towards zero.
            "std": round(
                (sum((value - sum(ratios) / len(ratios)) ** 2 for value in ratios) / len(ratios)) ** 0.5,
                6,
            ),
            "pct_below_one": round(sum(1 for value in ratios if value < 1) / len(ratios) * 100, 2),
        }

    # The forward path: the ratio between consecutive forecast points.
    if len(future) >= 2:
        steps: list[float] = []
        for index in range(1, len(future)):
            previous = float(future[index - 1]["predicted"])
            steps.append(float(future[index]["predicted"]) / previous)
        report["forward_step_ratios"] = {
            "ratios": [round(value, 6) for value in steps],
            "mean": round(sum(steps) / len(steps), 6),
            "std": round(
                (sum((value - sum(steps) / len(steps)) ** 2 for value in steps) / len(steps)) ** 0.5,
                8,
            ),
            "prices": [round(float(p["predicted"]), 2) for p in future],
        }

    # The REAL daily ratio, for scale: how noisy is the thing the model
    # is trying to predict?
    actual_ratios: list[float] = []
    for index, point in enumerate(holdout):
        reference = point.get("reference_close")
        if reference is None:
            reference = holdout[index - 1]["actual"] if index else point["actual"]
        actual_ratios.append(float(point["actual"]) / float(reference))
    if actual_ratios:
        mean = sum(actual_ratios) / len(actual_ratios)
        report["real_daily_ratio"] = {
            "mean": round(mean, 6),
            "std": round(
                (sum((value - mean) ** 2 for value in actual_ratios) / len(actual_ratios)) ** 0.5,
                6,
            ),
            "min": round(min(actual_ratios), 6),
            "max": round(max(actual_ratios), 6),
        }

    print(json.dumps(report, indent=2, ensure_ascii=False))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
