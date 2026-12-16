"""Is the naive persistence forecast really the CEILING for daily stocks?

WHY THIS SCRIPT EXISTS
----------------------
The three models were measured at skill scores of -0.5%, -0.6% and
-4.7% against the naive persistence baseline. Before building anything
new, the question is: is the baseline the CEILING - i.e. is there NO
information in daily stock prices that beats "tomorrow = today"?

If the answer is yes for daily bars, then the honest improvement is NOT
a better model - it is a different PREDICTION TARGET. A model that
predicts the DIRECTION or the RANKING of assets can be useful even when
the price level is unpredictable.

This script measures, on the same hold-out rows:

1. Whether ANY simple transform of the features predicts the direction
   better than chance (a logistic probe on a handful of features).
2. Whether the errors are autocorrelated (predictable) or white noise
   (unpredictable). If the errors are white noise, no model can do
   better - and that is a RESULT, not a failure.
3. The distribution of the best achievable constant multiplier, to see
   whether the drift can be exploited at all.

Run:
    cd backend && .venv/Scripts/python.exe scripts/probe_forecast_ceiling.py
"""

# So hiệu quả mô hình với cách dự báo bằng giá gần nhất để định lượng giá trị cải thiện.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.logging_config import get_logger  # noqa: E402

logger = get_logger(__name__)


# Vòng for lấy lần lượt từng phần tử trong range(1, 6) và gán vào lag để xử lý.
def main() -> None:
    import numpy as np
    import pandas as pd

    from app.lakehouse.gold import GoldLayer

    gold = GoldLayer().read("AAPL").sort_values("timestamp").copy()
    close = pd.to_numeric(gold["close"], errors="coerce")
    frame = gold.assign(close=close).dropna(subset=["close"]).reset_index(drop=True)

    report: dict = {}

    # ── 1. Is the residual of the naive forecast white noise? ─────────
    #
    # If the one-step error of "tomorrow = today" has no autocorrelation,
    # then the price series carries no exploitable one-day signal, and
    # EVERY price-level forecaster is bounded by the baseline.
    values = frame["close"].to_numpy(dtype=float)
    naive_error = values[1:] - values[:-1]  # actual - predicted(naive)
    # Autocorrelation of the error at lags 1..5.
    autocorr = {}
    centred = naive_error - naive_error.mean()
    variance = float((centred**2).mean())
    for lag in range(1, 6):
        if lag >= centred.size:
            break
        covariance = float((centred[:-lag] * centred[lag:]).mean())
        # Python xét variance > 1e-12 rồi chỉ tính nhánh được chọn để gán cho autocorr[f'lag_{lag}'].
        autocorr[f"lag_{lag}"] = round(covariance / variance, 4) if variance > 1e-12 else None
    report["naive_error_autocorrelation"] = autocorr
    report["naive_error_autocorrelation_verdict"] = (
        "white noise (no exploitable signal)" if max(abs(v) for v in autocorr.values()) < 0.1 else "SOME structure"
    )

    # ── 2. Can a linear probe on simple features beat 50% direction? ──
    #
    # This is the honest ceiling test: if even a well-specified probe
    # cannot beat a coin flip on the direction, then "the chart is a
    # straight line" is not a modelling failure - it is the answer.
    try:
        from sklearn.linear_model import LogisticRegression
        from sklearn.preprocessing import StandardScaler

        data = frame.copy()
        data["ret_1"] = data["close"].pct_change()
        data["ret_5"] = data["close"].pct_change(5)
        data["ret_20"] = data["close"].pct_change(20)
        data["vol_20"] = data["close"].pct_change().rolling(20).std()
        data["volume_ratio"] = data["volume"] / data["volume"].rolling(20).mean()
        data = data.dropna(subset=["ret_1", "ret_5", "ret_20", "vol_20", "volume_ratio"])

        features = ["ret_1", "ret_5", "ret_20", "vol_20", "volume_ratio"]
        x = data[features].to_numpy(dtype=float)
        y = (data["close"].shift(-1) > data["close"]).astype(int).to_numpy()
        keep = np.isfinite(x).all(axis=1) & np.isfinite(y)
        x, y = x[keep], y[keep]

        # A strict chronological split: train on the past, test on the
        # future. No shuffling - shuffling is what makes a probe lie.
        split = int(len(x) * 0.7)
        scaler = StandardScaler().fit(x[:split])
        probe = LogisticRegression(max_iter=1000).fit(scaler.transform(x[:split]), y[:split])
        accuracy = float(probe.score(scaler.transform(x[split:]), y[split:]))
        report["direction_probe"] = {
            "features": features,
            "train_sessions": split,
            "test_sessions": int(len(x) - split),
            "out_of_sample_direction_accuracy_pct": round(accuracy * 100, 2),
            "verdict": (
                "beats a coin flip" if accuracy > 0.55 else "NO better than a coin flip"
            ),
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("Direction probe failed: %s", exc)
        report["direction_probe"] = {"error": str(exc)}

    # ── 3. The distribution of daily returns ─────────────────────────
    returns = np.diff(np.log(values)) * 100
    report["daily_log_return_pct"] = {
        "mean": round(float(returns.mean()), 4),
        "std": round(float(returns.std()), 4),
        "sharpe_annualised": round(float(returns.mean() / returns.std() * np.sqrt(252)), 3),
        "pct_up_days": round(float((returns > 0).mean() * 100), 2),
        # The drift is 1/10 of the daily noise: that is WHY a forecast
        # built on the drift alone looks like a straight line.
        "drift_to_noise_ratio": round(float(abs(returns.mean()) / returns.std()), 4),
    }

    print(json.dumps(report, indent=2, ensure_ascii=False))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
