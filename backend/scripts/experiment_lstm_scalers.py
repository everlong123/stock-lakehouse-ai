"""Does the LSTM's out-of-range feature scaling cause the flat forecast?

WHY THIS SCRIPT EXISTS
----------------------
The LSTM predicts the ratio ``next_close / close`` and on the hold-out
it said "down" on 100% of 120 sessions, while the training window's own
drift was POSITIVE (+0.128%/session).

The suspect is the FEATURE scaler. ``app/forecasting/lstm.py`` already
fixed the TARGET (it predicts a ratio instead of the absolute price),
but the FEATURES were left on a plain ``MinMaxScaler`` fitted on the
TRAINING rows.

Measured on AAPL (see ``scripts/diagnose_lstm_saturation.py``):

    feature        train range          hold-out range        scaled hold-out
    close          26.43 .. 196.45      246.63 .. 356.27      1.30 .. 1.94
    sma_20         27.49 .. 192.63      169.37 .. 347.74      0.86 .. 1.94
    ema_12         27.43 .. 193.94      168.61 .. 350.38      0.85 .. 1.94
    bb_middle      27.49 .. 192.63      169.37 .. 347.74      0.86 .. 1.94

100% of the hold-out rows have at least one feature outside the training
range, and 47% of all feature VALUES are outside it. The network is
being fed an input region it never saw, and a network fed an
out-of-distribution input collapses towards a constant output. A
constant output in the scaled-ratio space becomes a constant ratio
slightly below 1 - a straight downward line, forever.

WHAT THIS SCRIPT DOES
---------------------
It retrains the SAME architecture, on the SAME split, with the SAME
seed, under four scalers, and compares them on the SAME hold-out rows:

1. ``minmax_current`` - what the production code does today.
2. ``minmax_clipped`` - the same scaler, but the scaled value is clipped
   to [0, 1]. Cheap, and it keeps the network inside the region it was
   trained on.
3. ``robust`` - a ``RobustScaler`` (median / IQR). Unbounded in the
   sense that it does not clip, but it does not saturate either.
4. ``quantile`` - a ``QuantileTransformer`` to a normal distribution.
   Unbounded and outlier-robust.

It reports, per scaler:
* the hold-out MAE / MAPE against the naive persistence baseline,
* the directional accuracy,
* the share of hold-out sessions predicted DOWN (the bias),
* the standard deviation of the predicted daily ratio (the flatness),
* the fraction of hold-out feature values outside the training range.

Run:
    cd backend && .venv/Scripts/python.exe scripts/experiment_lstm_scalers.py
"""

# Thử các bộ chuẩn hóa khác nhau và đo tỷ lệ đặc trưng vượt phạm vi huấn luyện.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from app.core.constants import LSTM_FEATURE_COLUMNS  # noqa: E402
from app.core.logging_config import get_logger  # noqa: E402
from app.core.seeding import set_global_seed  # noqa: E402
from app.features.target_features import add_target_features  # noqa: E402
from app.forecasting.lstm import LSTMForecastModel  # noqa: E402
from app.forecasting.preprocessing import chronological_split  # noqa: E402
from app.lakehouse.gold import GoldLayer  # noqa: E402

logger = get_logger(__name__)

SYMBOL = "AAPL"


# Chuyển kết quả của copy về nơi gọi hàm.
def _prepare(gold: pd.DataFrame) -> pd.DataFrame:
    feature_cols = [col for col in LSTM_FEATURE_COLUMNS if col in gold.columns]
    needed: list[str] = []
    for col in feature_cols + ["target_close_next", "timestamp"]:
        if col in gold.columns and col not in needed:
            needed.append(col)
    return gold[needed].dropna(subset=feature_cols + ["target_close_next"]).copy()


# Kết quả là từ điển với các khóa như sessions, mae, baseline_mae, skill_score.
def _evaluate(model: LSTMForecastModel, split, feature_cols: list[str]) -> dict:
    """Score the trained model on the hold-out split, the way the trainer does."""
    predicted = model.predict(split.test[feature_cols])
    actual = split.test["target_close_next"].to_numpy()[model.sequence_length - 1 :]
    previous = split.test["close"].to_numpy()[model.sequence_length - 1 :]
    n = min(len(predicted), len(actual), len(previous))

    predicted = predicted[:n]
    actual = actual[:n]
    previous = previous[:n]

    errors = np.abs(actual - predicted)
    baseline_errors = np.abs(actual - previous)
    mae = float(errors.mean())
    baseline_mae = float(baseline_errors.mean())

    actual_dir = np.sign(actual - previous)
    pred_dir = np.sign(predicted - previous)
    mask = actual_dir != 0
    directional = float((actual_dir[mask] == pred_dir[mask]).mean() * 100.0)

    down_share = float((pred_dir < 0).mean() * 100.0)
    up_share = float((pred_dir > 0).mean() * 100.0)

    ratios = predicted / previous
    return {
        "sessions": int(n),
        "mae": round(mae, 4),
        "baseline_mae": round(baseline_mae, 4),
        "skill_score": round(1 - mae / baseline_mae, 4) if baseline_mae else None,
        "mape_pct": round(float((errors / np.maximum(np.abs(actual), 1e-8)).mean() * 100), 4),
        "directional_accuracy_pct": round(directional, 2),
        "pct_predicted_down": round(down_share, 2),
        "pct_predicted_up": round(up_share, 2),
        "predicted_ratio_mean": round(float(ratios.mean()), 6),
        "predicted_ratio_std": round(float(ratios.std()), 6),
        # The flatness of the forward path: the model emits a near-constant
        # ratio, so the recursive forecast is a geometric series - a line.
        "ratio_range_pct": round(float((ratios.max() - ratios.min()) * 100), 4),
    }


# Chuyển kết quả của round về nơi gọi hàm.
def _out_of_range_share(model: LSTMForecastModel, frame: pd.DataFrame, feature_cols: list[str]) -> float:
    scaler = model.feature_scaler
    scaled = scaler.transform(frame[feature_cols])
    outside = (scaled < 0.0) | (scaled > 1.0)
    return round(float(outside.mean() * 100), 2)


# Biến model giữ kết quả được chuyển về nơi gọi.
def _train_with_scaler(scaler_factory, split, feature_cols: list[str]) -> LSTMForecastModel:
    """Train the production LSTM, then swap in a different feature scaler.

    The scaler has to be fitted and the network TRAINED with it, so the
    network sees the same distribution it will be given at inference
    time. This retrains from scratch under the chosen scaler.
    """
    set_global_seed(20241117)
    model = LSTMForecastModel()
    features = split.train[feature_cols]
    targets = split.train["target_close_next"]

    model.feature_names = list(feature_cols)
    scaler = scaler_factory()
    scaled_x = scaler.fit_transform(features)
    model.feature_scaler = scaler
    model.target_mode = "relative"
    ratios = targets.to_numpy(dtype=float) / features["close"].to_numpy(dtype=float)
    model.target_scaler.fit_transform(ratios.reshape(-1, 1))

    from app.forecasting.dataset import SequenceDataset
    import torch
    from torch import nn
    from torch.utils.data import DataLoader

    dataset = SequenceDataset(scaled_x, model.target_scaler.transform(ratios.reshape(-1, 1)).ravel(), model.sequence_length)
    loader = DataLoader(dataset, batch_size=model.batch_size, shuffle=False)

    from app.forecasting.lstm_network import LSTMNetwork

    model.network = LSTMNetwork(
        input_size=len(feature_cols),
        hidden_size=model.hidden_size,
        num_layers=model.num_layers,
        dropout=model.dropout,
    )
    optimizer = torch.optim.Adam(model.network.parameters(), lr=model.learning_rate)
    loss_fn = nn.MSELoss()

    model.network.train()
    for _ in range(model.epochs):
        for batch_x, batch_y in loader:
            optimizer.zero_grad()
            loss = loss_fn(model.network(batch_x), batch_y)
            loss.backward()
            optimizer.step()
    model.network.eval()
    model.is_fitted = True
    return model


# Lớp _ClippedMinMaxScaler gom các thao tác như fit_transform, transform, inverse_transform vào cùng một
# kiểu đối tượng.
class _ClippedMinMaxScaler:
    """A MinMaxScaler whose output is clamped to the fitted [0, 1] range."""

    # Khi tạo đối tượng, __init__ gắn các giá trị ban đầu vào self._inner.
    def __init__(self) -> None:
        from sklearn.preprocessing import MinMaxScaler

        self._inner = MinMaxScaler()

    # Chuyển kết quả của self._inner.fit_transform về nơi gọi hàm.
    def fit_transform(self, X, y=None):
        return self._inner.fit_transform(X)

    # Chuyển kết quả của np.clip về nơi gọi hàm.
    def transform(self, X):
        from sklearn.utils.validation import check_array

        return np.clip(self._inner.transform(X), 0.0, 1.0)

    # Chuyển kết quả của self._inner.inverse_transform về nơi gọi hàm.
    def inverse_transform(self, X):
        return self._inner.inverse_transform(X)

    # Lấy giá trị self._inner.data_min_ làm kết quả.
    @property
    def data_min_(self):
        return self._inner.data_min_

    # Lấy giá trị self._inner.data_max_ làm kết quả.
    @property
    def data_max_(self):
        return self._inner.data_max_


# Vòng for lấy lần lượt từng phần tử trong variants.items() và gán vào (name, factory) để xử lý.
def main() -> None:
    from sklearn.preprocessing import MinMaxScaler, RobustScaler, QuantileTransformer

    gold = GoldLayer().read(SYMBOL).sort_values("timestamp").reset_index(drop=True)
    gold["timestamp"] = pd.to_datetime(gold["timestamp"], utc=True)
    gold = add_target_features(gold)
    clean = _prepare(gold)
    # Trong biểu thức tạo feature_cols, col lần lượt nhận từng phần tử của LSTM_FEATURE_COLUMNS. Phần if
    # giữ lại các phần tử thỏa điều kiện.
    feature_cols = [col for col in LSTM_FEATURE_COLUMNS if col in clean.columns]
    split = chronological_split(clean)

    report: dict[str, dict] = {
        "symbol": SYMBOL,
        "train_rows": int(len(split.train)),
        "test_rows": int(len(split.test)),
        "train_close_range": [
            round(float(split.train["close"].min()), 2),
            round(float(split.train["close"].max()), 2),
        ],
        "test_close_range": [
            round(float(split.test["close"].min()), 2),
            round(float(split.test["close"].max()), 2),
        ],
        "train_mean_daily_drift_pct": round(
            float(
                (
                    split.train["target_close_next"].to_numpy(dtype=float)
                    / split.train["close"].to_numpy(dtype=float)
                ).mean()
                - 1
            )
            * 100,
            4,
        ),
        "variants": {},
    }

    variants = {
        "minmax_current": lambda: MinMaxScaler(),
        "minmax_clipped": _ClippedMinMaxScaler,
        "robust": lambda: RobustScaler(),
        "quantile_normal": lambda: QuantileTransformer(
            output_distribution="normal", n_quantiles=500, random_state=20241117
        ),
    }

    # items() lấy từng cặp khóa và giá trị của variants để gán vào (name, factory).
    for name, factory in variants.items():
        try:
            model = _train_with_scaler(factory, split, feature_cols)
            entry = _evaluate(model, split, feature_cols)
            entry["holdout_feature_values_out_of_training_range_pct"] = _out_of_range_share(
                model, split.test, feature_cols
            )
            report["variants"][name] = entry
            logger.info("%s -> %s", name, entry)
        except Exception as exc:  # noqa: BLE001
            report["variants"][name] = {"error": str(exc)}
            logger.warning("%s failed: %s", name, exc)

    print(json.dumps(report, indent=2, ensure_ascii=False))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
