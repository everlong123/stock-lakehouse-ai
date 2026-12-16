"""Which target can actually be predicted on this data?

WHY THIS SCRIPT EXISTS
----------------------
The forecast curve is a straight line for all three models, and the
skill score against the naive persistence baseline is negative. Before
designing new features or new architectures, the question that decides
everything is:

    WHAT IS PREDICTABLE ON THIS DATA AT ALL?

The answer decides the whole design. If nothing is predictable at the
price level, then no amount of extra model capacity will produce a
wavy forecast, and building one would be dishonest. If something IS
predictable - but only at a different granularity, or only as a
probability, or only as an interval - then the design has to change to
match the data instead of fighting it.

WHAT THIS SCRIPT MEASURES
--------------------------
Seven target formulations, each trained on the SAME chronological
split, each scored on the SAME hold-out rows, each compared against
the naive persistence baseline ("tomorrow equals today"):

1. ``price_level``      - predict tomorrow's close (what the code does now).
2. ``next_return``      - predict tomorrow's return in PERCENT.
3. ``next_log_return``  - predict tomorrow's log return.
4. ``direction_3class`` - classify up / flat / down (a threshold band).
5. ``direction_binary`` - classify up / down.
6. ``volatility``       - predict the 20-session rolling volatility
                           (a level the market genuinely moves).
7. ``range_position``   - predict where the close sits inside its 20-day
                           range (0 = the low, 1 = the high).

The models are deliberately simple - ordinary least squares, a gradient
boosting tree, and a logistic regression - because the point is to
measure the SIGNAL, not to win a model competition. A signal that a
linear model cannot find is a signal a deep model will not find
reliably either.

THE METRICS
-----------
* ``skill_score``  - 1 - MAE_model / MAE_baseline, on the model's own
  target scale. Positive means the model beats "do nothing".
* ``r2_vs_naive``  - the same comparison expressed as explained
  variance, which is the quantity that says whether the forecast
  carries information beyond persistence.
* ``directional_accuracy`` - for the direction targets, how often the
  predicted sign matched the realised sign.

Run:
    cd backend && .venv/Scripts/python.exe scripts/experiment_predictable_targets.py
"""

# Đánh giá các biến mục tiêu qua bài toán hồi quy và phân loại để kiểm tra khả năng dự báo.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.ensemble import GradientBoostingRegressor  # noqa: E402
from sklearn.linear_model import LinearRegression, LogisticRegression  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

from app.core.constants import LSTM_FEATURE_COLUMNS  # noqa: E402
from app.core.logging_config import get_logger  # noqa: E402
from app.features.target_features import add_target_features  # noqa: E402
from app.forecasting.preprocessing import chronological_split  # noqa: E402
from app.lakehouse.gold import GoldLayer  # noqa: E402

logger = get_logger(__name__)

SYMBOL = "AAPL"
SEED = 20241117


# Chuyển kết quả của reset_index về nơi gọi hàm.
def _frame(symbol: str = SYMBOL) -> pd.DataFrame:
    gold = GoldLayer().read(symbol).sort_values("timestamp").reset_index(drop=True)
    gold["timestamp"] = pd.to_datetime(gold["timestamp"], utc=True)
    gold = add_target_features(gold)

    # Trong biểu thức tạo feature_cols, c lần lượt nhận từng phần tử của LSTM_FEATURE_COLUMNS. Phần if giữ
    # lại các phần tử thỏa điều kiện.
    feature_cols = [c for c in LSTM_FEATURE_COLUMNS if c in gold.columns]
    frame = gold[feature_cols].copy()
    frame["close"] = gold["close"]
    frame["target_close_next"] = gold["target_close_next"]

    # The derived targets.
    frame["next_return"] = gold["target_close_next"] / gold["close"] - 1.0
    frame["next_log_return"] = np.log(gold["target_close_next"] / gold["close"])
    realised = frame["next_return"]
    frame["target_direction_3class"] = pd.cut(
        realised, bins=[-np.inf, -0.005, 0.005, np.inf], labels=[0, 1, 2]
    ).astype(float)
    frame.loc[realised.isna(), "target_direction_3class"] = np.nan
    frame["target_direction_binary"] = (realised > 0).astype(float)
    frame.loc[realised.isna(), "target_direction_binary"] = np.nan

    # The 20-session rolling volatility, shifted forward so it is a
    # KNOWN quantity at prediction time.
    frame["volatility_20"] = frame["close"].pct_change().rolling(20, min_periods=20).std()

    # Where the close sits inside its own 20-day range.
    low = frame["close"].rolling(20, min_periods=20).min()
    high = frame["close"].rolling(20, min_periods=20).max()
    frame["range_position"] = (frame["close"] - low) / (high - low).replace(0.0, np.nan)

    frame["target_volatility"] = frame["volatility_20"].shift(-1)
    frame["target_range_position"] = frame["range_position"].shift(-1)

    return frame.dropna(subset=feature_cols).reset_index(drop=True)


# Kết quả là từ điển với các khóa như target, sessions, models.
def _regression_case(
    name: str,
    feature_cols: list[str],
    target_col: str,
    frame: pd.DataFrame,
    split,
    baseline_col: str,
) -> dict:
    """Train a regressor on ``target_col`` and compare it to a baseline."""
    from sklearn.pipeline import make_pipeline

    train = split.train.dropna(subset=[target_col, baseline_col])
    test = split.test.dropna(subset=[target_col, baseline_col])

    results: dict[str, dict] = {}

    for model_name, factory in {
        "ols": lambda: make_pipeline(StandardScaler(), LinearRegression()),
        "gbr": lambda: GradientBoostingRegressor(
            loss="absolute_error", n_estimators=200, max_depth=3, learning_rate=0.05, random_state=SEED
        ),
    }.items():
        model = factory()
        model.fit(train[feature_cols], train[target_col])
        predicted = model.predict(test[feature_cols])
        actual = test[target_col].to_numpy(dtype=float)
        baseline = test[baseline_col].to_numpy(dtype=float)

        mae = float(np.mean(np.abs(actual - predicted)))
        baseline_mae = float(np.mean(np.abs(actual - baseline)))
        # Python xét baseline_mae rồi chỉ tính nhánh được chọn để gán cho skill.
        skill = 1 - mae / baseline_mae if baseline_mae else None

        variance = float(np.var(actual))
        naive_variance = float(np.mean((actual - baseline) ** 2))
        model_variance = float(np.mean((actual - predicted) ** 2))
        # Python xét naive_variance > 1e-18 rồi chỉ tính nhánh được chọn để gán cho r2_vs_naive.
        r2_vs_naive = 1 - model_variance / naive_variance if naive_variance > 1e-18 else 0.0

        results[model_name] = {
            "mae": round(mae, 6),
            "baseline_mae": round(baseline_mae, 6),
            "skill_score": round(skill, 4) if skill is not None else None,
            "r2_vs_naive": round(r2_vs_naive, 4),
            "target_variance": round(variance, 8),
            "predicted_std": round(float(np.std(predicted)), 6),
            "actual_std": round(float(np.std(actual)), 6),
        }

    return {"target": name, "sessions": int(len(test)), "models": results}


# Kết quả là từ điển với các khóa như target, sessions, accuracy, base_rate.
def _classification_case(
    name: str,
    feature_cols: list[str],
    target_col: str,
    frame: pd.DataFrame,
    split,
) -> dict:
    """Train a classifier and measure whether it beats the base rate."""
    from sklearn.pipeline import make_pipeline

    train = split.train.dropna(subset=[target_col])
    test = split.test.dropna(subset=[target_col])

    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, random_state=SEED))
    model.fit(train[feature_cols], train[target_col])
    predicted = model.predict(test[feature_cols])
    actual = test[target_col].to_numpy(dtype=float)

    accuracy = float((predicted == actual).mean())
    # The base rate: always guessing the most common class.
    base_rate = float(train[target_col].value_counts(normalize=True).max())

    return {
        "target": name,
        "sessions": int(len(test)),
        "accuracy": round(accuracy, 4),
        "base_rate": round(base_rate, 4),
        "lift_over_base_rate": round(accuracy - base_rate, 4),
        "predicted_class_distribution": {
            str(k): int(v) for k, v in pd.Series(predicted).value_counts().items()
        },
    }


# Trong thân hàm có lời gọi print trong khối xử lý.
def main() -> None:
    from sklearn.pipeline import make_pipeline

    frame = _frame(SYMBOL)
    feature_cols = [c for c in LSTM_FEATURE_COLUMNS if c in frame.columns]

    # The split is chronological and identical for every case, so the
    # numbers are comparable.
    split = chronological_split(frame)

    report: dict = {
        "symbol": SYMBOL,
        "train_rows": int(len(split.train)),
        "test_rows": int(len(split.test)),
        "regression": [],
        "classification": [],
    }

    # --- Regression targets ------------------------------------------------
    # The baseline for each target is the naive "no change" forecast
    # expressed on the SAME scale.
    cases = [
        (
            "price_level",
            "target_close_next",
            "close",
        ),
        (
            "next_return",
            "next_return",
            "next_return",  # the naive baseline for a return is 0, added below
        ),
        (
            "next_log_return",
            "next_log_return",
            "next_log_return",
        ),
        (
            "volatility_20",
            "target_volatility",
            "target_volatility",
        ),
        (
            "range_position",
            "target_range_position",
            "target_range_position",
        ),
    ]

    for name, target_col, baseline_col in cases:
        train = split.train.dropna(subset=[target_col])
        test = split.test.dropna(subset=[target_col])
        if train.empty or test.empty:
            continue

        results: dict[str, dict] = {}
        for model_name, factory in {
            "ols": lambda: make_pipeline(StandardScaler(), LinearRegression()),
            "gbr": lambda: GradientBoostingRegressor(
                loss="absolute_error", n_estimators=200, max_depth=3, learning_rate=0.05, random_state=SEED
            ),
        }.items():
            model = factory()
            model.fit(train[feature_cols], train[target_col])
            predicted = model.predict(test[feature_cols])
            actual = test[target_col].to_numpy(dtype=float)

            # The naive baseline, on the target's own scale:
            #  - a price level persists,
            #  - a return is 0,
            #  - a volatility persists (yesterday's volatility),
            #  - a range position persists.
            if name == "price_level":
                baseline = test["close"].to_numpy(dtype=float)
            elif name in ("next_return", "next_log_return"):
                baseline = np.zeros_like(actual)
            elif name == "volatility_20":
                baseline = test["volatility_20"].to_numpy(dtype=float)
            else:
                baseline = test["range_position"].to_numpy(dtype=float)

            mae = float(np.mean(np.abs(actual - predicted)))
            baseline_mae = float(np.mean(np.abs(actual - baseline)))
            skill = 1 - mae / baseline_mae if baseline_mae else None

            naive_variance = float(np.mean((actual - baseline) ** 2))
            model_variance = float(np.mean((actual - predicted) ** 2))
            r2_vs_naive = 1 - model_variance / naive_variance if naive_variance > 1e-18 else 0.0

            results[model_name] = {
                "mae": round(mae, 6),
                "baseline_mae": round(baseline_mae, 6),
                "skill_score": round(skill, 4) if skill is not None else None,
                "r2_vs_naive": round(r2_vs_naive, 4),
                "predicted_std": round(float(np.std(predicted)), 6),
                "actual_std": round(float(np.std(actual)), 6),
            }

        report["regression"].append(
            {"target": name, "sessions": int(len(test)), "models": results}
        )

    # --- Classification targets -------------------------------------------
    for name, target_col in [
        ("direction_3class", "target_direction_3class"),
        ("direction_binary", "target_direction_binary"),
    ]:
        train = split.train.dropna(subset=[target_col])
        test = split.test.dropna(subset=[target_col])
        if train.empty or test.empty:
            continue
        report["classification"].append(_classification_case(name, feature_cols, target_col, frame, split))

    print(json.dumps(report, indent=2, ensure_ascii=False))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
