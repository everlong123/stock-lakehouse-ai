"""Does the Vietnamese alpha survive WALK-FORWARD over time?

WHY THIS SCRIPT EXISTS
----------------------
The alpha/beta test showed something unusual and promising: on
Vietnamese names the signal produced +3.07% annualised alpha after
adjusting for beta, positive on 90.9% of symbols, with only 6.3%
market exposure - while US mega caps produced -4.91% alpha (pure
beta disguise).

Before that becomes a thesis claim, it must survive TIME. A single
70/30 split hides regime change, and a signal that only worked
2019-2021 is worthless in 2026. This script runs a strict
walk-forward evaluation: for every point in time, the model is trained
only on data BEFORE that point and predicts the next session.

It also compares against the buy-and-hold baseline and reports the
worst window, because "average alpha is positive" is much weaker than
"alpha is positive in most windows".

Run:
    cd backend && .venv/Scripts/python.exe scripts/walk_forward_alpha.py
"""

# Đánh giá tín hiệu cổ phiếu Việt Nam qua các giai đoạn kiểm tra liên tiếp.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.logging_config import get_logger  # noqa: E402

logger = get_logger(__name__)

VN_SYMBOLS = ("HPG", "VCB", "FPT", "SAB", "ACB", "DGC", "VIC", "CTG", "MBB", "TCB", "BID")
FEATURES = ["ret_1", "ret_5", "ret_20", "vol_20"]
TRAIN_SESSIONS = 504  # ~2 years
RETRAIN_EVERY = 21  # ~1 month


# Vòng for lấy lần lượt từng phần tử trong VN_SYMBOLS và gán vào symbol để xử lý.
def main() -> None:
    import numpy as np
    import pandas as pd
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    from app.lakehouse.gold import GoldLayer

    per_symbol: dict[str, dict] = {}
    for symbol in VN_SYMBOLS:
        try:
            gold = GoldLayer().read(symbol).sort_values("timestamp").copy()
            if gold.empty:
                continue
            gold["close"] = pd.to_numeric(gold["close"], errors="coerce")
            frame = gold.dropna(subset=["close"]).reset_index(drop=True)
            data = frame.copy()
            data["ret_1"] = data["close"].pct_change()
            data["ret_5"] = data["close"].pct_change(5)
            data["ret_20"] = data["close"].pct_change(20)
            data["vol_20"] = data["close"].pct_change().rolling(20).std()
            data["next_ret"] = data["close"].shift(-1) / data["close"] - 1
            data = data.dropna(subset=FEATURES + ["next_ret"]).reset_index(drop=True)

            x = data[FEATURES].to_numpy(dtype=float)
            y = (data["next_ret"] > 0).astype(int).to_numpy()
            if len(x) < TRAIN_SESSIONS + 250:
                continue

            rows = []
            index = TRAIN_SESSIONS
            while index < len(x):
                if index % RETRAIN_EVERY != 0:
                    index += 1
                    continue
                train_x, train_y = x[:index], y[:index]
                scaler = StandardScaler().fit(train_x)
                probe = LogisticRegression(max_iter=1000).fit(scaler.transform(train_x), train_y)
                block = min(RETRAIN_EVERY, len(x) - index)
                block_x = scaler.transform(x[index : index + block])
                probability = probe.predict_proba(block_x)[:, 1]
                for offset in range(block):
                    rows.append(
                        {
                            "timestamp": data["timestamp"].iloc[index + offset],
                            "next_ret": float(data["next_ret"].iloc[index + offset]),
                            "prob": float(probability[offset]),
                            "position": 1.0 if probability[offset] >= 0.52 else 0.0,
                        }
                    )
                index += block

            if not rows:
                continue
            frame_out = pd.DataFrame(rows)
            frame_out["signal_ret"] = frame_out["position"] * frame_out["next_ret"]
            signal_mean = float(frame_out["signal_ret"].mean())
            bench_mean = float(frame_out["next_ret"].mean())
            # Rolling 252-session windows to see the alpha over time.
            frame_out["year"] = pd.to_datetime(frame_out["timestamp"]).dt.year
            yearly = {}
            for year, group in frame_out.groupby("year"):
                yearly[str(year)] = {
                    "sessions": int(len(group)),
                    "signal_daily_pct": round(float(group["signal_ret"].mean()) * 100, 4),
                    "benchmark_daily_pct": round(float(group["next_ret"].mean()) * 100, 4),
                    "exposure_pct": round(float(group["position"].mean()) * 100, 1),
                }
            accuracy = float(
                ((frame_out["prob"] > 0.5).astype(int) == (frame_out["next_ret"] > 0).astype(int)).mean()
            )
            per_symbol[symbol] = {
                "sessions_out_of_sample": int(len(frame_out)),
                "direction_accuracy_pct": round(accuracy * 100, 2),
                "signal_mean_daily_pct": round(signal_mean * 100, 4),
                "benchmark_mean_daily_pct": round(bench_mean * 100, 4),
                "excess_daily_pct": round((signal_mean - bench_mean) * 100, 4),
                "excess_annualised_pct": round((signal_mean - bench_mean) * 252 * 100, 2),
                "exposure_pct": round(float(frame_out["position"].mean()) * 100, 1),
                "yearly": yearly,
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed for %s: %s", symbol, exc)

    if per_symbol:
        # Trong biểu thức tạo excess, row lần lượt nhận từng phần tử của per_symbol.values().
        excess = [row["excess_annualised_pct"] for row in per_symbol.values()]
        accuracies = [row["direction_accuracy_pct"] for row in per_symbol.values()]
        report = {
            "per_symbol": per_symbol,
            "aggregate": {
                "symbols": len(per_symbol),
                "mean_excess_annualised_pct": round(float(np.mean(excess)), 2),
                "median_excess_annualised_pct": round(float(np.median(excess)), 2),
                "pct_symbols_positive_excess": round(float(np.mean(np.array(excess) > 0) * 100), 1),
                "mean_direction_accuracy_pct": round(float(np.mean(accuracies)), 2),
                "mean_exposure_pct": round(float(np.mean([r["exposure_pct"] for r in per_symbol.values()])), 1),
            },
        }
        print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
    else:
        print(json.dumps({"error": "no symbol produced results"}, indent=2))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
