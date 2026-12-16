"""Fast walk-forward check of the cross-sectional ranking signal.

WHY THIS SCRIPT EXISTS
----------------------
``verify_cross_sectional.py`` uses GradientBoosting and retrain every
21 sessions, which takes far too long to iterate on. This script is
the SAME experiment with a linear ranker, which is fast enough to
run many times - and, because a linear ranker has far less capacity,
it is a BETTER test of whether the signal is real: if a simple model
cannot find it, a complex one probably found noise.

It also reports the metric that actually matters for a product: the
top-1 / bottom-1 spread versus the SAME strategy on RANDOMLY SHUFFLED
predictions, so the null hypothesis is measured, not assumed.

Run:
    cd backend && .venv/Scripts/python.exe scripts/fast_cross_sectional.py
"""

# Đánh giá nhanh tín hiệu xếp hạng tương đối qua các cửa sổ thời gian.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.logging_config import get_logger  # noqa: E402

logger = get_logger(__name__)

GROUPS = {
    "vietnam": ["HPG", "VCB", "FPT", "SAB", "ACB", "DGC", "VIC", "CTG", "MBB", "TCB", "BID", "GAS", "MWG", "PNJ"],
    "us_mega": ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "JPM", "XOM", "WMT", "META", "TSLA", "NFLX", "DIS"],
}
BASE_FEATURES = ["ret_1", "ret_5", "ret_20", "vol_20"]
FEATURE_COLUMNS = BASE_FEATURES + ["ret_5_lag5"]
TRAIN_SESSIONS = 504
RETRAIN_EVERY = 21


# Biến data giữ kết quả được chuyển về nơi gọi.
def _load(symbol: str):
    import numpy as np
    import pandas as pd
    from app.lakehouse.gold import GoldLayer

    gold = GoldLayer().read(symbol).sort_values("timestamp").copy()
    if gold.empty:
        return None
    gold["close"] = pd.to_numeric(gold["close"], errors="coerce")
    frame = gold.dropna(subset=["close"]).reset_index(drop=True)
    data = frame.copy()
    data["ret_1"] = data["close"].pct_change()
    data["ret_5"] = data["close"].pct_change(5)
    data["ret_20"] = data["close"].pct_change(20)
    data["vol_20"] = data["close"].pct_change().rolling(20).std()
    data["next_ret"] = data["close"].shift(-1) / data["close"] - 1
    data = data.dropna(subset=BASE_FEATURES + ["next_ret"]).reset_index(drop=True)
    data["ret_5_lag5"] = data["ret_5"].shift(5)
    data = data.dropna(subset=FEATURE_COLUMNS).reset_index(drop=True)
    return data


# Vòng for lấy lần lượt từng phần tử trong GROUPS.items() và gán vào (group, symbols) để xử lý.
def main() -> None:
    import numpy as np
    import pandas as pd
    from sklearn.linear_model import Ridge
    from sklearn.preprocessing import StandardScaler

    report: dict = {}

    # items() lấy từng cặp khóa và giá trị của GROUPS để gán vào (group, symbols).
    for group, symbols in GROUPS.items():
        panels = []
        for symbol in symbols:
            try:
                data = _load(symbol)
                if data is None or len(data) < TRAIN_SESSIONS + 250:
                    continue
                panels.append(data.assign(symbol=symbol))
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed %s: %s", symbol, exc)
        if len(panels) < 4:
            continue

        panel = pd.concat(panels, ignore_index=True).sort_values("timestamp").reset_index(drop=True)
        x = panel[FEATURE_COLUMNS].to_numpy(dtype=float)
        y = panel["next_ret"].to_numpy(dtype=float)
        timestamps = panel["timestamp"].to_numpy()

        rows = []
        index = TRAIN_SESSIONS
        while index < len(x):
            if index % RETRAIN_EVERY != 0:
                index += 1
                continue
            scaler = StandardScaler().fit(x[:index])
            model = Ridge(alpha=1.0).fit(scaler.transform(x[:index]), y[:index])
            block = min(RETRAIN_EVERY, len(x) - index)
            predictions = model.predict(scaler.transform(x[index : index + block]))
            for offset in range(block):
                rows.append(
                    {
                        "timestamp": timestamps[index + offset],
                        "symbol": panel["symbol"].iloc[index + offset],
                        "actual": float(y[index + offset]),
                        "pred": float(predictions[offset]),
                    }
                )
            index += block

        frame = pd.DataFrame(rows)
        frame["year"] = pd.to_datetime(frame["timestamp"]).dt.year

        spreads: list[float] = []
        null_spreads: list[float] = []
        ics: list[float] = []
        for _, chunk in frame.groupby("timestamp"):
            if len(chunk) < 4:
                continue
            ordered = chunk.sort_values("pred")
            spreads.append(float(ordered["actual"].iloc[-1] - ordered["actual"].iloc[0]))
            shuffled = chunk.sample(frac=1.0, random_state=42)
            null_spreads.append(float(shuffled["actual"].iloc[-1] - shuffled["actual"].iloc[0]))
            if chunk["actual"].std() > 1e-12 and chunk["pred"].std() > 1e-12:
                rank = float(chunk["actual"].rank().corr(chunk["pred"].rank()))
                if np.isfinite(rank):
                    ics.append(rank)

        spreads_array = np.array(spreads)
        null_array = np.array(null_spreads)
        ics_array = np.array(ics)

        yearly = {}
        for year, group_frame in frame.groupby("year"):
            year_spreads = []
            for _, chunk in group_frame.groupby("timestamp"):
                if len(chunk) < 4:
                    continue
                ordered = chunk.sort_values("pred")
                year_spreads.append(float(ordered["actual"].iloc[-1] - ordered["actual"].iloc[0]))
            if year_spreads:
                yearly[str(year)] = {
                    "sessions": len(year_spreads),
                    "spread_daily_pct": round(float(np.mean(year_spreads)) * 100, 4),
                    "annualised_pct": round(float(np.mean(year_spreads)) * 252 * 100, 2),
                }

        report[group] = {
            "symbols": int(panel["symbol"].nunique()),
            "walk_forward_sessions": int(frame["timestamp"].nunique()),
            "rank_ic_mean": round(float(ics_array.mean()), 4) if ics_array.size else None,
            "rank_ic_t_stat": (
                round(float(ics_array.mean() / (ics_array.std() / np.sqrt(ics_array.size))), 2)
                if ics_array.size > 1 and ics_array.std() > 1e-12
                else None
            ),
            "pct_sessions_positive_ic": round(float((ics_array > 0).mean() * 100), 1)
            if ics_array.size
            else None,
            "spread_daily_pct": round(float(spreads_array.mean()) * 100, 4) if spreads_array.size else None,
            "spread_annualised_pct": round(float(spreads_array.mean()) * 252 * 100, 2)
            if spreads_array.size
            else None,
            "null_spread_annualised_pct": round(float(null_array.mean()) * 252 * 100, 2)
            if null_array.size
            else None,
            "excess_over_null_annualised_pct": round(
                float((spreads_array.mean() - null_array.mean()) * 252 * 100), 2
            )
            if spreads_array.size
            else None,
            "pct_years_positive": round(
                float(np.mean([1.0 if v["spread_daily_pct"] > 0 else 0.0 for v in yearly.values()]) * 100), 1
            ),
            "yearly": yearly,
        }

    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
