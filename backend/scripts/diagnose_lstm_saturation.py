"""Is the LSTM's one-sided bias a BUG in the feature scaling?

WHY THIS SCRIPT EXISTS
----------------------
The LSTM predicts the ratio ``next_close / close`` and on the hold-out
it said "down" on 100% of 120 sessions. The training window's own
drift was POSITIVE (+0.128%/session), so the bias is NOT explained by
the data.

The suspect is the FEATURE scaler, not the target scaler.

``app/forecasting/lstm.py`` already fixed the TARGET: it predicts the
ratio instead of the absolute price, because the absolute target made
the model saturate at the training maximum. But the FEATURES were left
alone:

* ``feature_scaler`` is a ``MinMaxScaler`` fitted on the TRAINING rows,
  whose ``close`` ranged roughly 26 - 196.
* The hold-out and the live rows are priced 165 - 356.
* So the scaled ``close`` feature lands at **0.82 - 1.94** - a region
  of the input space the network NEVER SAW during training.

A network fed an out-of-distribution input collapses towards a
constant output. A constant output in the scaled-ratio space becomes a
constant ratio slightly below 1 - which is exactly a straight downward
line, on every session, forever.

THIS SCRIPT PROVES IT by measuring, on the real hold-out rows:
* the scaled ``close`` feature's range vs the training range,
* the fraction of rows with ANY feature outside the training range,
* the standard deviation of the network's RAW output on training-like
  rows vs on out-of-range rows.

If the raw output's std collapses on the out-of-range rows, the model
is not "predicting" there - it is emitting a constant.

Run:
    cd backend && .venv/Scripts/python.exe scripts/diagnose_lstm_saturation.py
"""

# Xem giá trị đặc trưng sau chuẩn hóa để đánh giá nguyên nhân LSTM dự báo lệch một phía.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from app.core.logging_config import get_logger  # noqa: E402
from app.features.target_features import add_target_features  # noqa: E402
from app.forecasting.lstm import LSTMForecastModel  # noqa: E402
from app.forecasting.model_registry import load_registry_record, model_directory  # noqa: E402
from app.lakehouse.gold import GoldLayer  # noqa: E402

logger = get_logger(__name__)

SYMBOL = "AAPL"


# Trong thân hàm có lời gọi print trong khối xử lý.
def main() -> None:
    import torch

    registry = load_registry_record(SYMBOL, "lstm")
    model = LSTMForecastModel.load(model_directory(SYMBOL, "lstm"))

    gold = GoldLayer().read(SYMBOL).sort_values("timestamp").reset_index(drop=True)
    gold["timestamp"] = pd.to_datetime(gold["timestamp"], utc=True)
    gold = add_target_features(gold)

    scaler = model.feature_scaler
    names = list(scaler.feature_names_in_)

    # Trong biểu thức tạo keep, c lần lượt nhận từng phần tử của names. Phần if giữ lại các phần tử thỏa
    # điều kiện.
    keep = [c for c in names if c in gold.columns]
    keep += [c for c in ("target_close_next", "timestamp") if c in gold.columns]
    clean = gold[keep].dropna(subset=names).copy()

    train_end = pd.to_datetime(registry["train_end"], utc=True)
    is_train = clean["timestamp"] <= train_end
    train_rows = clean[is_train]
    holdout_rows = clean[~is_train].tail(200)

    # Kết quả là từ điển với các khóa như label, rows, raw_close_min, raw_close_max.
    def _describe(frame: pd.DataFrame, label: str) -> dict:
        scaled = scaler.transform(frame[names])
        outside = (scaled < 0.0) | (scaled > 1.0)
        close_index = names.index("close")
        return {
            "label": label,
            "rows": int(len(frame)),
            "raw_close_min": round(float(frame["close"].min()), 2),
            "raw_close_max": round(float(frame["close"].max()), 2),
            "scaled_close_min": round(float(scaled[:, close_index].min()), 4),
            "scaled_close_max": round(float(scaled[:, close_index].max()), 4),
            "pct_rows_with_any_feature_out_of_training_range": round(
                float(outside.any(axis=1).mean() * 100), 2
            ),
            "pct_feature_values_out_of_range": round(float(outside.mean() * 100), 2),
        }

    report = {
        "symbol": SYMBOL,
        "training_range_note": "MinMaxScaler maps the fitted range onto [0, 1].",
        "splits": [
            _describe(train_rows, "TRAIN (the rows the scaler was fitted on)"),
            _describe(holdout_rows, "HOLDOUT (the rows the model is scored on)"),
        ],
    }

    # Does the network's RAW output collapse on the out-of-range rows?
    model.network.eval()

    # Đổi out.std() sang số thực rồi trả về.
    def _raw_std(frame: pd.DataFrame) -> float:
        scaled = scaler.transform(frame[names])
        count = len(scaled) - model.sequence_length + 1
        if count <= 0:
            return 0.0
        windows = np.stack(
            [scaled[i : i + model.sequence_length] for i in range(count)]
        ).astype(np.float32)
        with torch.no_grad():
            out = model.network(torch.from_numpy(windows)).cpu().numpy().reshape(-1)
        return float(out.std())

    train_std = _raw_std(train_rows.tail(300))
    holdout_std = _raw_std(holdout_rows.tail(300))
    report["network_raw_output_std"] = {
        "on_training_rows": round(train_std, 6),
        "on_holdout_rows": round(holdout_std, 6),
    }
    if train_std > 0:
        report["network_raw_output_std"]["collapse_ratio"] = round(holdout_std / train_std, 4)

    print(json.dumps(report, indent=2, ensure_ascii=False))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
