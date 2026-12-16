"""WHY is the LSTM's predicted ratio below 1 when the training data rises?

WHY THIS SCRIPT EXISTS
----------------------
The measurements so far:

* The LSTM's predicted ratio on the hold-out is below 1 on **100%** of
  120 sessions, mean 0.9955.
* The training window's mean daily ratio is **1.001279** - i.e. the
  training data RISES.
* So the model is not simply regressing to the training drift. It is
  biased DOWNWARD relative to its own training data.

There is one more suspect that has not been checked: the TARGET
SCALER.

``app/forecasting/lstm.py`` fits a ``MinMaxScaler`` on the training
ratios. The training ratios live in roughly [0.926, 1.053]. A
MinMaxScaler maps that range to [0, 1] as

    scaled = (ratio - min) / (max - min)

so the model is asked to predict a number near the MIDDLE of [0, 1]
for a "typical" ratio. A typical daily ratio of 1.0013 maps to

    (1.0013 - 0.926) / (1.053 - 0.926) = 0.593

The network's OUTPUT LAYER is unbounded, so it is free to emit any
real number - but it is trained to match the scaled targets, and the
early-stopping signal is the validation loss in the SAME scaled space.

If the network converges to near-constant outputs (which a
straight-line forecast would suggest), the constant it converges to is
dragged toward the MEAN of the scaled training targets, and the mean
is NOT the scaled version of the mean ratio. Any non-linearity in
the scale distorts it.

This script computes the exact numbers:

* the min/max/mean of the training ratios,
* the mean of the SCALED ratios (what the network is asked to hit),
* the ratio that the scaled mean INVERTS back to,
* and the ratio the network ACTUALLY emits.

If the emitted ratio is BELOW 1 while the inverted-scaled-mean is
above 1, the target scaling is the cause. If both are below 1, the
cause is the network's own bias.

Run:
    cd backend && .venv/Scripts/python.exe scripts/measure_lstm_scaler.py
"""

# Đối chiếu tỷ lệ giá sau chuẩn hóa với dữ liệu huấn luyện khi dự báo nằm dưới một.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.logging_config import get_logger  # noqa: E402

logger = get_logger(__name__)


# Vòng for lấy lần lượt từng phần tử trong enumerate(holdout) và gán vào (index, point) để xử lý.
def main() -> None:
    import joblib
    import numpy as np
    import pandas as pd

    from app.lakehouse.gold import GoldLayer
    from app.forecasting.model_registry import load_registry_record, model_directory

    symbol = "AAPL"
    gold = GoldLayer().read(symbol).sort_values("timestamp").reset_index(drop=True)
    gold["close"] = pd.to_numeric(gold["close"], errors="coerce")

    registry = load_registry_record(symbol, "lstm")
    train_start = pd.to_datetime(registry["train_start"], utc=True)
    train_end = pd.to_datetime(registry["train_end"], utc=True)

    train = gold[(gold["timestamp"] >= train_start) & (gold["timestamp"] <= train_end)]
    closes = train["close"].dropna().to_numpy(dtype=float)
    ratios = closes[1:] / closes[:-1]

    # The ratios the trainer actually used: `target_close_next / close`.
    # `target_close_next` is the NEXT row's close, so the ratio is
    # close[t+1]/close[t] over the training frame.
    full_closes = gold["close"].dropna()
    ratio_by_index = (full_closes.shift(-1) / full_closes).dropna()

    train_mask = (gold["timestamp"] >= train_start) & (gold["timestamp"] <= train_end)
    train_ratios = ratio_by_index[train_mask.reindex(ratio_by_index.index).fillna(False)].dropna()
    if train_ratios.empty:
        train_ratios = pd.Series(ratios)

    directory = model_directory(symbol, "lstm")
    payload = joblib.load(directory / "scalers.joblib")
    target_scaler = payload["target_scaler"]

    scaled = target_scaler.transform(train_ratios.to_numpy(dtype=float).reshape(-1, 1)).ravel()

    report = {
        "train_window": [str(train_start), str(train_end)],
        "train_sessions": int(len(train_ratios)),
        "target_mode_recorded": None,
        "ratio_min": round(float(train_ratios.min()), 6),
        "ratio_max": round(float(train_ratios.max()), 6),
        "ratio_mean": round(float(train_ratios.mean()), 6),
        "ratio_median": round(float(train_ratios.median()), 6),
        "scaled_mean": round(float(scaled.mean()), 6),
        "scaled_std": round(float(scaled.std()), 6),
        "scaled_min": round(float(scaled.min()), 6),
        "scaled_max": round(float(scaled.max()), 6),
        # What the network is asked to emit for a "typical" day.
        "scaled_for_mean_ratio": round(
            float(target_scaler.transform(np.array([[train_ratios.mean()]]))[0][0]), 6
        ),
        # What that scaled value means once inverted.
        "ratio_implied_by_scaled_mean": round(
            float(target_scaler.inverse_transform(np.array([[scaled.mean()]]))[0][0]), 6
        ),
        # What the network ACTUALLY emits, measured on the hold-out.
        "network_emitted_ratio_mean": None,
    }

    try:
        meta = json.loads((directory / "metadata.json").read_text(encoding="utf-8"))
        report["target_mode_recorded"] = meta.get("target_mode")
    except Exception as exc:  # noqa: BLE001
        logger.warning("No metadata: %s", exc)

    # The ratio the network actually emits on the hold-out.
    from app.forecasting.predictor import predict_symbol

    result = predict_symbol(symbol, "lstm", horizon=5)
    holdout = [p for p in result.get("predictions") or [] if p.get("actual") is not None]
    emitted: list[float] = []
    for index, point in enumerate(holdout):
        reference = point.get("reference_close")
        if reference is None:
            # Python xét index rồi chỉ tính nhánh được chọn để gán cho reference.
            reference = holdout[index - 1]["actual"] if index else point["actual"]
        emitted.append(float(point["predicted"]) / float(reference))
    if emitted:
        report["network_emitted_ratio_mean"] = round(float(np.mean(emitted)), 6)
        report["network_emitted_ratio_std"] = round(float(np.std(emitted)), 6)

    print(json.dumps(report, indent=2, ensure_ascii=False))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
