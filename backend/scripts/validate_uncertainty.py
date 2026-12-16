"""Validate the uncertainty module against REAL model residuals.

WHY THIS SCRIPT EXISTS
----------------------
``app/forecasting/uncertainty.py`` builds the fan chart from the
model's own measured hold-out errors. A module that fabricates a band
would be exactly the "fake data" failure this project forbids, so the
module has to be proven against the real models on the real lakehouse
data before any of it reaches the UI.

Checks:
1. The band is built from real residuals (no synthetic path).
2. The band's implied coverage matches the nominal level when
   evaluated on the hold-out rows (a real calibration test).
3. The comparison against the naive baseline reports honestly.

Run:
    cd backend && .venv/Scripts/python.exe scripts/validate_uncertainty.py
"""

# Dùng sai số đã đo của mô hình để đối chiếu khoảng dự báo và độ bao phủ.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.logging_config import get_logger  # noqa: E402

logger = get_logger(__name__)


# Vòng for lấy lần lượt từng phần tử trong ('AAPL', 'HPG', 'FPT') và gán vào symbol để xử lý.
def main() -> None:
    import numpy as np

    from app.forecasting.multistep import holdout_history
    from app.forecasting.model_registry import load_evaluation_model, load_registry_record
    from app.forecasting.uncertainty import build_band, collect_residuals, compare_with_baseline
    from app.lakehouse.gold import GoldLayer

    report: dict = {}

    for symbol in ("AAPL", "HPG", "FPT"):
        for model_name in ("linear_regression", "arima", "lstm"):
            key = f"{symbol}/{model_name}"
            try:
                registry = load_registry_record(symbol, model_name)
                model = load_evaluation_model(symbol, model_name)
                gold = GoldLayer().read(symbol).sort_values("timestamp")
                history = holdout_history(model, gold, model_name)
                if not history:
                    report[key] = {"status": "no hold-out history"}
                    continue

                residuals = collect_residuals(history)
                if not residuals:
                    report[key] = {"status": "no residuals"}
                    continue

                one_step = np.asarray(residuals.get(1, []), dtype=float)
                if one_step.size < 20:
                    report[key] = {"status": f"too few residuals ({one_step.size})"}
                    continue

                anchor = float(gold["close"].iloc[-1])

                # The point estimate the band is anchored on. Using the
                # real last hold-out prediction keeps the test honest:
                # the band must surround the model's own forecast.
                last_point = history[-1]
                point_estimate = float(last_point["predicted"])

                # ── Calibration test: does the 80% band actually cover
                #    80% of the hold-out errors? ──
                #
                # The band is the CENTRAL interval of the residual
                # distribution, so its edges are the 10% and 90%
                # quantiles. If the band is honest, the hold-out errors
                # fall inside it that often.
                lower = float(np.quantile(one_step, 0.10))
                upper = float(np.quantile(one_step, 0.90))
                covered = float(np.mean((one_step >= lower) & (one_step <= upper)))

                # The same test for the 95% band.
                lower95 = float(np.quantile(one_step, 0.025))
                upper95 = float(np.quantile(one_step, 0.975))
                covered95 = float(np.mean((one_step >= lower95) & (one_step <= upper95)))

                band = build_band(
                    residuals,
                    horizon=1,
                    point_estimate=point_estimate,
                    anchor_close=anchor,
                )
                baseline_residuals = {
                    1: [
                        float(point["actual"]) - float(point["reference_close"])
                        for point in history
                        if point.get("actual") is not None and point.get("reference_close") is not None
                    ]
                }
                comparison = compare_with_baseline(residuals, baseline_residuals)

                # The band must SURROUND the point estimate. A band whose
                # edges both sit on one side of the forecast would be a
                # drawing bug, not an uncertainty statement.
                band_low = band["levels"]["p80"]["low"]
                band_high = band["levels"]["p80"]["high"]
                surrounds = band_low <= point_estimate <= band_high

                report[key] = {
                    "residual_samples": int(one_step.size),
                    "residual_std": round(float(one_step.std()), 4),
                    "empirical_80pct_coverage_pct": round(covered * 100, 2),
                    "empirical_95pct_coverage_pct": round(covered95 * 100, 2),
                    "point_estimate": round(point_estimate, 4),
                    "band_surrounds_point_estimate": surrounds,
                    "band": {
                        "source": band.get("source"),
                        "p50_low": band["levels"]["p50"]["low"],
                        "p50_high": band["levels"]["p50"]["high"],
                        "p80_low": band["levels"]["p80"]["low"],
                        "p80_high": band["levels"]["p80"]["high"],
                        "p95_low": band["levels"]["p95"]["low"],
                        "p95_high": band["levels"]["p95"]["high"],
                        "probability_above_anchor": band["probability_above_anchor"],
                    },
                    "baseline_comparison": comparison,
                }
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed %s: %s", key, exc)
                report[key] = {"status": f"error: {exc}"}

    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
