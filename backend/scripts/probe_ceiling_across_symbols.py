"""Is the naive forecast the ceiling for EVERY symbol, or just AAPL?

WHY THIS SCRIPT EXISTS
----------------------
``probe_forecast_ceiling.py`` found, on AAPL:

* the naive forecast's error is WHITE NOISE (autocorrelation < 0.04),
* a supervised probe on five standard features reaches 51.98% out-of-
  sample direction accuracy - not better than a coin flip.

But AAPL is one large-cap with a decade of history. Before the
conclusion "daily prices carry no exploitable one-day signal" can go
into a thesis, it has to hold across the universe. And the universe
here contains small caps, which are famously MORE predictable than
mega caps.

This script runs the same probe on a sample across exchanges and
reports the DISTRIBUTION, because the honest claim is about the
distribution, not about one symbol.

Run:
    cd backend && .venv/Scripts/python.exe scripts/probe_ceiling_across_symbols.py
"""

# Lặp phép so sánh với dự báo giữ nguyên giá trên nhiều mã để kiểm tra mức độ tổng quát.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.logging_config import get_logger  # noqa: E402

logger = get_logger(__name__)

# A spread across exchanges and capitalisation, so the sample is not
# just US mega caps.
SYMBOLS = (
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL",
    "JPM", "XOM", "WMT",
    "VCB", "FPT", "HPG",
    "0700.HK", "005930.KS",
)


# Vòng for lấy lần lượt từng phần tử trong SYMBOLS và gán vào symbol để xử lý.
def main() -> None:
    import numpy as np
    import pandas as pd

    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    from app.lakehouse.gold import GoldLayer

    results: list[dict] = []
    for symbol in SYMBOLS:
        try:
            gold = GoldLayer().read(symbol).sort_values("timestamp").copy()
            if gold.empty:
                results.append({"symbol": symbol, "status": "no gold data"})
                continue
            gold["close"] = pd.to_numeric(gold["close"], errors="coerce")
            gold["volume"] = pd.to_numeric(gold["volume"], errors="coerce")
            frame = gold.dropna(subset=["close"]).reset_index(drop=True)

            data = frame.copy()
            data["ret_1"] = data["close"].pct_change()
            data["ret_5"] = data["close"].pct_change(5)
            data["ret_20"] = data["close"].pct_change(20)
            data["vol_20"] = data["close"].pct_change().rolling(20).std()
            data = data.dropna(subset=["ret_1", "ret_5", "ret_20", "vol_20"])

            features = ["ret_1", "ret_5", "ret_20", "vol_20"]
            x = data[features].to_numpy(dtype=float)
            y = (data["close"].shift(-1) > data["close"]).astype(int).to_numpy()
            keep = np.isfinite(x).all(axis=1) & np.isfinite(y)
            x, y = x[keep], y[keep]
            if len(x) < 300:
                results.append({"symbol": symbol, "status": f"too few rows ({len(x)})"})
                continue

            split = int(len(x) * 0.7)
            scaler = StandardScaler().fit(x[:split])
            probe = LogisticRegression(max_iter=1000).fit(scaler.transform(x[:split]), y[:split])
            accuracy = float(probe.score(scaler.transform(x[split:]), y[split:]))

            values = data["close"].to_numpy(dtype=float)
            returns = np.diff(np.log(values)) * 100
            error = values[1:] - values[:-1]
            centred = error - error.mean()
            variance = float((centred**2).mean())
            # Python xét variance > 1e-12 rồi chỉ tính nhánh được chọn để gán cho lag1.
            lag1 = (
                float((centred[:-1] * centred[1:]).mean()) / variance if variance > 1e-12 else 0.0
            )

            results.append(
                {
                    "symbol": symbol,
                    "sessions": int(len(x)),
                    "oos_direction_accuracy_pct": round(accuracy * 100, 2),
                    "naive_error_lag1_autocorr": round(lag1, 4),
                    "daily_drift_pct": round(float(returns.mean()), 4),
                    "daily_vol_pct": round(float(returns.std()), 4),
                }
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Probe failed for %s: %s", symbol, exc)
            results.append({"symbol": symbol, "status": f"error: {exc}"})

    # Trong biểu thức tạo measured, row lần lượt nhận từng phần tử của results. Phần if giữ lại các phần
    # tử thỏa điều kiện.
    measured = [row for row in results if "oos_direction_accuracy_pct" in row]
    summary: dict = {"per_symbol": results}
    if measured:
        accuracies = [row["oos_direction_accuracy_pct"] for row in measured]
        summary["summary"] = {
            "symbols_measured": len(measured),
            "direction_accuracy_median_pct": round(float(np.median(accuracies)), 2),
            "direction_accuracy_mean_pct": round(float(np.mean(accuracies)), 2),
            "direction_accuracy_min_pct": round(float(np.min(accuracies)), 2),
            "direction_accuracy_max_pct": round(float(np.max(accuracies)), 2),
            "pct_symbols_above_55_pct": round(
                sum(1 for value in accuracies if value > 55) / len(accuracies) * 100, 1
            ),
            "pct_symbols_below_50_pct": round(
                sum(1 for value in accuracies if value < 50) / len(accuracies) * 100, 1
            ),
        }

    print(json.dumps(summary, indent=2, ensure_ascii=False))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
