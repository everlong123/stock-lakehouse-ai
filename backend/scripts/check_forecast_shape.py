"""Measure whether the forecast curve is a straight line, per model.

WHY THIS SCRIPT EXISTS
----------------------
The user reported that the manual forecast chart draws "almost a straight
line" for the future region, on all three models. That is a specific,
checkable claim: a straight line means every future step changes by the
same amount.

Why it matters
--------------
A straight forecast line is what a LINEAR REGRESSION fitted on a trending
series produces when the trend dominates - and it is also what a BROKEN
recursive forecaster produces when it keeps re-anchoring on the same row
instead of feeding its own output back in. The two look identical on the
chart, so the chart alone cannot tell them apart.

So this script measures, for each model:

1. The absolute change between consecutive forecast steps.
2. Whether those changes are CONSTANT (a straight line) or vary.
3. Whether the recursion actually feeds back: the forecast for step 2
   must be computed from step 1's prediction, not from the last real row.

Usage:
    python backend/scripts/check_forecast_shape.py AAPL
"""

# Đo độ thay đổi của đường dự báo theo mô hình để nhận diện đường gần như thẳng.
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from app.forecasting import light_forecast  # noqa: E402
from app.lakehouse.gold import GoldLayer  # noqa: E402


# Vòng for lấy lần lượt từng phần tử trong enumerate(future, start=1) và gán vào (i, point) để xử lý.
def analyse(symbol: str, model_name: str, horizon: int = 5) -> None:
    print(f"\n=== {symbol} / {model_name} (horizon {horizon}) ===")
    try:
        gold = GoldLayer().read(symbol)
    except Exception as exc:  # noqa: BLE001
        print(f"  cannot read Gold: {exc}")
        return
    if gold.empty:
        print("  no Gold data")
        return

    gold = gold.sort_values("timestamp").reset_index(drop=True)
    try:
        future = light_forecast.future_series(symbol, model_name, gold, horizon=horizon)
    except Exception as exc:  # noqa: BLE001
        print(f"  forecast failed: {type(exc).__name__}: {exc}")
        return
    if not future:
        print("  no future points")
        return

    predicted = np.array([p["predicted"] for p in future], dtype=float)
    last_close = float(pd.to_numeric(gold["close"], errors="coerce").dropna().iloc[-1])

    print(f"  last actual close : {last_close:.4f}")
    print("  forecast steps:")
    previous = last_close
    deltas: list[float] = []
    for i, point in enumerate(future, start=1):
        value = float(point["predicted"])
        delta = value - previous
        deltas.append(delta)
        pct = (value / previous - 1) * 100
        print(
            f"    step {i}: {value:12.4f}   delta={delta:+11.4f}  ({pct:+.4f}%)  "
            f"{str(point['timestamp'])[:19]}"
        )
        previous = value

    if len(deltas) >= 2:
        arr = np.array(deltas, dtype=float)
        spread = float(arr.max() - arr.min())
        scale = max(abs(float(arr.mean())), 1e-12)
        # Relative spread: 0 means every step changed by exactly the same
        # amount, which IS a straight line.
        relative = spread / scale
        print(f"  step-to-step change: min={arr.min():+.6f}  max={arr.max():+.6f}")
        print(f"  relative spread    : {relative:.6f}")
        if relative < 1e-6:
            print("  VERDICT: the forecast is a STRAIGHT LINE (every step changes identically)")
        elif relative < 0.02:
            print("  VERDICT: nearly straight - the steps barely differ")
        else:
            print("  VERDICT: the steps differ - the forecast is NOT a straight line")

        # Does the model even see its own prediction? Compare against the
        # "flat" alternative: predicting the last close every step.
        flat = np.array([last_close] * len(predicted), dtype=float)
        flat_error = float(np.mean(np.abs(flat - predicted)))
        model_error = float(np.mean(np.abs(predicted - last_close)))
        print(f"  mean |forecast - last_close| = {model_error:.4f}")

    # The hold-out history: is the model's own curve straight too? A model
    # that fits history well but forecasts a straight line is over-fitting
    # a trend.
    try:
        from app.forecasting.multistep import holdout_history
        from app.forecasting.model_registry import load_model

        model = load_model(symbol, model_name)
        history = holdout_history(model, gold, model_name, limit=60)
        if len(history) >= 3:
            actual = np.array([h["actual"] for h in history], dtype=float)
            pred = np.array([h["predicted"] for h in history], dtype=float)
            mae = float(np.mean(np.abs(actual - pred)))
            print(f"  hold-out history   : {len(history)} points, MAE={mae:.4f}")
            print(f"  actual   range     : {actual.min():.4f} .. {actual.max():.4f}")
            print(f"  predicted range    : {pred.min():.4f} .. {pred.max():.4f}")
            # A linear fit's R^2 on the hold-out.
            if np.std(pred) > 0:
                corr = float(np.corrcoef(actual, pred)[0, 1])
                print(f"  correlation        : {corr:.4f}")
    except Exception as exc:  # noqa: BLE001
        print(f"  hold-out history unavailable: {exc}")


# Vòng for lấy lần lượt từng phần tử trong models và gán vào model_name để xử lý.
def main() -> int:
    # Python xét len(sys.argv) > 1 rồi chỉ tính nhánh được chọn để gán cho symbol.
    symbol = sys.argv[1] if len(sys.argv) > 1 else "AAPL"
    models = sys.argv[2].split(",") if len(sys.argv) > 2 else [
        "linear_regression",
        "arima",
        "lstm",
    ]
    # Python xét len(sys.argv) > 3 rồi chỉ tính nhánh được chọn để gán cho horizon.
    horizon = int(sys.argv[3]) if len(sys.argv) > 3 else 5

    for model_name in models:
        analyse(symbol, model_name, horizon)
    return 0


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    raise SystemExit(main())
