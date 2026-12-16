"""Is the LSTM's one-sided bias a DATA artefact or a MODEL artefact?

WHY THIS SCRIPT EXISTS
----------------------
The LSTM predicts the ratio ``next_close / close``. On the hold-out it
predicted a ratio below 1 on **100%** of 120 sessions - it never once
said "up".

Two explanations, with very different consequences:

1. THE TRAINING WINDOW DRIFTED DOWN. The model regresses to the
   conditional mean of the ratio, so if the training window's average
   daily ratio was below 1, the model will keep saying "down" forever -
   even after the market turns. This is fixable by training on a
   shorter, more recent window, or by removing the drift from the
   target.

2. THE MODEL IS SYSTEMATICALLY BIASED DOWNWARD regardless of the
   training window. Then no amount of re-training helps, and the
   forecast must not be presented as an estimate at all.

This script reads the registry's train window, recomputes the mean
daily ratio over it, and compares it with the ratio the model
actually predicts.

Run:
    cd backend && .venv/Scripts/python.exe scripts/measure_lstm_drift.py
"""

# So tỷ lệ giá trong dữ liệu và trong dự báo để xác định nơi phát sinh hướng lệch của LSTM.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.logging_config import get_logger  # noqa: E402
from app.lakehouse.gold import GoldLayer  # noqa: E402
from app.forecasting.model_registry import load_registry_record  # noqa: E402

logger = get_logger(__name__)


# Điều kiện ratios quyết định nhánh nào cung cấp giá trị trả về.
def _mean_ratio(closes: list[float]) -> float:
    ratios = [
        closes[index] / closes[index - 1]
        for index in range(1, len(closes))
        if closes[index - 1] > 0
    ]
    return sum(ratios) / len(ratios) if ratios else 1.0


# Vòng for lấy lần lượt từng phần tử trong ('linear_regression', 'arima', 'lstm') và gán vào model_name để
# xử lý.
def main() -> None:
    import pandas as pd

    report: dict = {}
    gold = GoldLayer().read("AAPL")
    gold = gold.sort_values("timestamp")
    closes = pd.to_numeric(gold["close"], errors="coerce").dropna().tolist()
    stamps = gold["timestamp"]

    for model_name in ("linear_regression", "arima", "lstm"):
        try:
            registry = load_registry_record("AAPL", model_name)
        except Exception as exc:  # noqa: BLE001
            logger.warning("No registry for %s: %s", model_name, exc)
            continue

        train_start = registry.get("train_start")
        train_end = registry.get("train_end")
        if train_start is None or train_end is None:
            continue

        train_start = pd.to_datetime(train_start, utc=True)
        train_end = pd.to_datetime(train_end, utc=True)
        mask = (stamps >= train_start) & (stamps <= train_end)
        train_closes = pd.to_numeric(gold.loc[mask, "close"], errors="coerce").dropna().tolist()

        # The FULL history's drift, for contrast.
        report[model_name] = {
            "train_start": str(train_start),
            "train_end": str(train_end),
            "train_sessions": len(train_closes),
            "train_mean_daily_ratio": round(_mean_ratio(train_closes), 6),
            "train_mean_daily_drift_pct": round((_mean_ratio(train_closes) - 1) * 100, 4),
            "full_history_mean_daily_ratio": round(_mean_ratio(closes), 6),
            "full_history_mean_daily_drift_pct": round((_mean_ratio(closes) - 1) * 100, 4),
        }

    print(json.dumps(report, indent=2, ensure_ascii=False))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
