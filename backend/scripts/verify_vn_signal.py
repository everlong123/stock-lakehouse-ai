"""Is the Vietnamese small-cap signal REAL, or is it a fluke?

WHY THIS SCRIPT EXISTS
----------------------
``probe_ceiling_across_symbols.py`` found a striking split:

* US mega caps   : direction accuracy ~52% out of sample
* Vietnamese names: HPG 59.2%, VCB 56.9%, FPT 55.2%

A probe on five standard features beating a coin flip by 9 points on
one symbol is usually a fluke. Before that goes into a thesis it must
survive three tests:

1. MULTIPLE TESTING. Thirteen symbols were probed, so the best one is
   expected to look good by chance alone. The question is whether the
   Vietnamese group is good as a GROUP or whether only HPG is.
2. A DIFFERENT, NON-CHOSEN SAMPLE. Probe the other Vietnamese names
   that were NOT in the first sample. If the signal is real, they
   should show it too.
3. MULTIPLE SPLITS. One 70/30 split is one draw. The accuracy has to
   hold across several split points.

Run:
    cd backend && .venv/Scripts/python.exe scripts/verify_vn_signal.py
"""

# Thử lại tín hiệu nhóm cổ phiếu vốn hóa nhỏ Việt Nam để đánh giá độ ổn định.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.logging_config import get_logger  # noqa: E402

logger = get_logger(__name__)

# The first sample, kept separate from the second so the second is a
# genuine out-of-sample check of the hypothesis.
FIRST_SAMPLE = ("AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "JPM", "XOM", "WMT", "VCB", "FPT", "HPG")
# Names NOT used to form the hypothesis.
SECOND_SAMPLE = ("BID", "CTG", "MBB", "TCB", "VHM", "GAS", "MWG", "ACB", "VIC", "PNJ", "SAB", "DGC")


# Chuyển kết quả của float về nơi gọi hàm.
def _probe(frame, features: list[str], split_ratio: float) -> float:
    import numpy as np
    import pandas as pd
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    data = frame.copy()
    data["ret_1"] = data["close"].pct_change()
    data["ret_5"] = data["close"].pct_change(5)
    data["ret_20"] = data["close"].pct_change(20)
    data["vol_20"] = data["close"].pct_change().rolling(20).std()
    data = data.dropna(subset=features)

    x = data[features].to_numpy(dtype=float)
    y = (data["close"].shift(-1) > data["close"]).astype(int).to_numpy()
    keep = np.isfinite(x).all(axis=1) & np.isfinite(y)
    x, y = x[keep], y[keep]
    if len(x) < 300:
        return float("nan")

    split = int(len(x) * split_ratio)
    scaler = StandardScaler().fit(x[:split])
    probe = LogisticRegression(max_iter=1000).fit(scaler.transform(x[:split]), y[:split])
    return float(probe.score(scaler.transform(x[split:]), y[split:]))


# Vòng for lấy lần lượt từng phần tử trong FIRST_SAMPLE + SECOND_SAMPLE và gán vào symbol để xử lý.
def main() -> None:
    import numpy as np
    import pandas as pd

    from app.lakehouse.gold import GoldLayer

    features = ["ret_1", "ret_5", "ret_20", "vol_20"]
    report: dict = {"splits": [0.6, 0.7, 0.8], "per_symbol": {}}

    for symbol in FIRST_SAMPLE + SECOND_SAMPLE:
        try:
            gold = GoldLayer().read(symbol).sort_values("timestamp").copy()
            if gold.empty:
                continue
            gold["close"] = pd.to_numeric(gold["close"], errors="coerce")
            frame = gold.dropna(subset=["close"]).reset_index(drop=True)

            # Trong biểu thức tạo accuracies, ratio lần lượt nhận từng phần tử của report['splits'].
            accuracies = [_probe(frame, features, ratio) for ratio in report["splits"]]
            valid = [value for value in accuracies if not np.isnan(value)]
            if not valid:
                continue
            report["per_symbol"][symbol] = {
                "accuracies_pct": [round(value * 100, 2) for value in accuracies],
                "mean_pct": round(float(np.mean(valid)) * 100, 2),
                "median_pct": round(float(np.median(valid)) * 100, 2),
                "sample_group": "first" if symbol in FIRST_SAMPLE else "second",
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("Probe failed for %s: %s", symbol, exc)

    # The group comparison that matters.
    # Trong biểu thức tạo first, (name, row) lần lượt nhận từng phần tử của report['per_symbol'].items().
    # Phần if giữ lại các phần tử thỏa điều kiện.
    first = [row["mean_pct"] for name, row in report["per_symbol"].items() if row["sample_group"] == "first"]
    second = [row["mean_pct"] for name, row in report["per_symbol"].items() if row["sample_group"] == "second"]
    if first and second:
        report["group_comparison"] = {
            "first_sample_median_pct": round(float(np.median(first)), 2),
            "second_sample_median_pct": round(float(np.median(second)), 2),
            "second_sample_pct_above_52": round(
                sum(1 for value in second if value > 52) / len(second) * 100, 1
            ),
            "second_sample_pct_above_54": round(
                sum(1 for value in second if value > 54) / len(second) * 100, 1
            ),
            "verdict": (
                "the signal replicates on unseen symbols"
                if sum(1 for value in second if value > 53) / len(second) > 0.6
                else "the signal does NOT replicate - it was a fluke"
            ),
        }

    print(json.dumps(report, indent=2, ensure_ascii=False))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
