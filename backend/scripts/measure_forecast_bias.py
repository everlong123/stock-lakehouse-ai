"""Is the straight forecast a SIGNAL or a BIAS baked into the model?

WHY THIS SCRIPT EXISTS
----------------------
The measurement in ``measure_forecast_shape.py`` showed something that
needs a second look:

* linear_regression and arima produce a FUTURE path that is nearly
  FLAT (path R^2 against a straight line is ~0.06 and ~0.002 - i.e.
  the path is noisy around a flat line, not straight).
* lstm produces a future path that is PERFECTLY straight
  (path R^2 = 1.0) and slopes down 2.6% over 5 sessions.

So the straight line the reader sees is (mostly) the LSTM. The question
this script answers is: does that straight line come from INFORMATION
the model extracted, or from a persistent BIAS it learned?

THE TEST
--------
If the model's deviation from "tomorrow = today" is:
* consistently the SAME SIGN (almost always negative) -> a BIAS. The
  model has learned "prices go down", which on a market that drifts up
  is a losing bet, and it explains nothing about the future.
* flipping in sign, but always SMALL -> the model is saying "almost
  nothing", and the recursive multi-step compounds those tiny wobbles
  into a straight-looking drift.

Either way the direction is uninformative if the hit rate is ~50%.

Run:
    cd backend && .venv/Scripts/python.exe scripts/measure_forecast_bias.py
"""

# Đo xu hướng lệch có hệ thống của dự báo để phân biệt tín hiệu với thiên lệch.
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


# Vòng for lấy lần lượt từng phần tử trong MODELS và gán vào model để xử lý.
def main() -> None:
    report: dict[str, dict] = {}
    for model in MODELS:
        try:
            result = predict_symbol(SYMBOL, model, horizon=5)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not measure %s: %s", model, exc)
            continue

        points = result.get("predictions") or []
        # Trong biểu thức tạo holdout, p lần lượt nhận từng phần tử của points. Phần if giữ lại các phần
        # tử thỏa điều kiện.
        holdout = [p for p in points if p.get("actual") is not None]
        if not holdout:
            continue

        deviations: list[float] = []
        signs: list[int] = []
        for index, point in enumerate(holdout):
            reference = point.get("reference_close")
            if reference is None:
                # Python xét index rồi chỉ tính nhánh được chọn để gán cho reference.
                reference = holdout[index - 1]["actual"] if index else point["actual"]
            delta = float(point["predicted"]) - float(reference)
            deviations.append(delta)
            signs.append(1 if delta > 0 else (-1 if delta < 0 else 0))

        total = len(signs)
        same_sign = sum(1 for value in signs if value > 0)
        opposite_sign = sum(1 for value in signs if value < 0)

        mean_delta = sum(deviations) / len(deviations)
        report[model] = {
            "sessions": total,
            # How one-sided the model's deviation is. 100% = a pure bias.
            "pct_deviation_up": round(same_sign / total * 100, 2),
            "pct_deviation_down": round(opposite_sign / total * 100, 2),
            # A value near 100 means the model always says the same thing.
            "bias_concentration_pct": round(
                max(same_sign, opposite_sign) / total * 100, 2
            ),
            "mean_deviation_usd": round(mean_delta, 4),
            "mean_deviation_pct": round(
                mean_delta / (sum(float(p["actual"]) for p in holdout) / total) * 100, 4
            ),
        }

    print(json.dumps(report, indent=2, ensure_ascii=False))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
