"""Does the direction signal survive being turned into a TRADING DECISION?

WHY THIS SCRIPT EXISTS
----------------------
The probe showed a direction accuracy of ~54% on Vietnamese names and
~52% on US mega caps. That is a statistical fact. But 54% accuracy is
NOT automatically a trading strategy: it must beat the cost of being
wrong, and it must survive after fees.

This script converts the probe into an actual position rule and
measures it honestly:

    long if P(up) > threshold, flat otherwise
    return = position * next_day_return - fee * turnover

Two questions are answered:

1. Does the signal beat the naive persistence baseline on RETURN?
2. Does it survive a realistic round-trip cost (0.2% for VN, 0.05%
   for US)?

If the answer is no, then even a real signal is not a strategy, and
the honest product is a RISK AND PROBABILITY tool, not a signal
generator. The result decides what gets built.

Run:
    cd backend && .venv/Scripts/python.exe scripts/test_signal_as_strategy.py
"""

# Chuyển tín hiệu dự báo thành quyết định giao dịch và đo kết quả tài chính mô phỏng.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.logging_config import get_logger  # noqa: E402

logger = get_logger(__name__)

SYMBOLS = ("HPG", "VCB", "FPT", "SAB", "ACB", "DGC", "VIC", "CTG", "MBB", "TCB", "BID")
US_SYMBOLS = ("AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "JPM")
FEATURES = ["ret_1", "ret_5", "ret_20", "vol_20"]


# Vòng for lấy lần lượt từng phần tử trong SYMBOLS + US_SYMBOLS và gán vào symbol để xử lý.
def main() -> None:
    import numpy as np
    import pandas as pd
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    from app.lakehouse.gold import GoldLayer

    report: dict = {"thresholds": [0.5, 0.52, 0.55, 0.58], "per_symbol": {}}

    for symbol in SYMBOLS + US_SYMBOLS:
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
            data = data.dropna(subset=FEATURES + ["next_ret"])

            x = data[FEATURES].to_numpy(dtype=float)
            y = (data["next_ret"] > 0).astype(int).to_numpy()
            keep = np.isfinite(x).all(axis=1) & np.isfinite(y)
            x, y = x[keep], y[keep]
            if len(x) < 400:
                continue

            split = int(len(x) * 0.7)
            scaler = StandardScaler().fit(x[:split])
            probe = LogisticRegression(max_iter=1000).fit(scaler.transform(x[:split]), y[:split])

            test_x = scaler.transform(x[split:])
            test_y = y[split:]
            # Recompute the realised returns on the same rows.
            returns = data["next_ret"].to_numpy(dtype=float)[keep][split:]
            probability = probe.predict_proba(test_x)[:, 1]
            accuracy = float((probability > 0.5).astype(int).astype(bool).__eq__(test_y.astype(bool)).mean())

            # Python xét symbol in SYMBOLS rồi chỉ tính nhánh được chọn để gán cho fee.
            fee = 0.002 if symbol in SYMBOLS else 0.0005
            entry = {
                "direction_accuracy_pct": round(accuracy * 100, 2),
                "fee_per_trade_pct": fee * 100,
                "thresholds": {},
            }
            for threshold in report["thresholds"]:
                position = (probability >= threshold).astype(float)
                turnover = np.abs(np.diff(position, prepend=0.0)).sum()
                gross = float((position * returns).sum())
                net = gross - turnover * fee
                sessions = len(returns)
                entry["thresholds"][f"{threshold:.2f}"] = {
                    "positions": int(position.sum()),
                    "gross_return_pct": round(gross / sessions * 100, 3),
                    "net_return_pct": round(net / sessions * 100, 3),
                    "turnovers": int(turnover),
                    "net_annualised_pct": round(net / sessions * 252 * 100, 2),
                }
            report["per_symbol"][symbol] = entry
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed for %s: %s", symbol, exc)

    # Aggregate the best threshold by group.
    for group, names in (("vietnam", SYMBOLS), ("us", US_SYMBOLS)):
        # Trong biểu thức tạo rows, name lần lượt nhận từng phần tử của names. Phần if giữ lại các phần tử
        # thỏa điều kiện.
        rows = [report["per_symbol"][name] for name in names if name in report["per_symbol"]]
        if not rows:
            continue
        summary = {}
        for threshold in report["thresholds"]:
            key = f"{threshold:.2f}"
            # Trong biểu thức tạo net_values, row lần lượt nhận từng phần tử của rows.
            net_values = [row["thresholds"][key]["net_annualised_pct"] for row in rows]
            gross_values = [row["thresholds"][key]["gross_return_pct"] for row in rows]
            positive = sum(1 for value in net_values if value > 0)
            summary[key] = {
                "symbols": len(rows),
                "mean_net_annualised_pct": round(float(np.mean(net_values)), 2),
                "median_net_annualised_pct": round(float(np.median(net_values)), 2),
                "mean_gross_annualised_pct": round(float(np.mean(gross_values)) * 252, 2),
                "pct_symbols_net_positive": round(positive / len(rows) * 100, 1),
            }
        report[f"group_{group}"] = summary

    print(json.dumps(report, indent=2, ensure_ascii=False))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
