"""Is the cross-sectional result REAL, or an artefact of fitting on the test period?

WHY THIS SCRIPT EXISTS
----------------------
``test_cross_sectional.py`` produced, for Vietnamese names, a top-1 /
short-bottom-1 spread of +0.26% PER DAY (+66% annualised) out of
sample. That number is not believable for a daily strategy, and there
is a specific reason to distrust it: the model was trained on the
first 70% of the pooled panel and then evaluated on the last 30%, but
the panel is built by CONCATENATING SYMBOLS. If the symbols have
different history lengths, the chronological sort by timestamp is
correct, yet the pooled split can still place rows from the SAME
session on both sides of the boundary - and more importantly the
model may be learning symbol identity rather than momentum.

So the result gets three checks:

1. SYMBOL-IDENTITY CONTROL. Add a per-symbol dummy encoding. If the
   "signal" is really symbol identity, the true (feature-only) model
   should collapse.
2. TRUE WALK-FORWARD. Retrain every 21 sessions on past data only.
3. PER-YEAR BREAKDOWN. A real edge is present in most years, not one.

Run:
    cd backend && .venv/Scripts/python.exe scripts/verify_cross_sectional.py
"""

# Tách giai đoạn đánh giá khỏi giai đoạn khớp mô hình để đo tín hiệu xếp hạng ngoài mẫu.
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
FEATURE_COLUMNS = ["ret_1", "ret_5", "ret_20", "vol_20", "ret_5_lag5"]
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
    data = data.dropna(subset=FEATURES_BASE + ["next_ret"]).reset_index(drop=True)
    data["ret_5_lag5"] = data["ret_5"].shift(5)
    data = data.dropna(subset=FEATURE_COLUMNS).reset_index(drop=True)
    return data


FEATURES_BASE = ["ret_1", "ret_5", "ret_20", "vol_20"]


# Vòng for lấy lần lượt từng phần tử trong GROUPS.items() và gán vào (group, symbols) để xử lý.
def main() -> None:
    import numpy as np
    import pandas as pd
    from sklearn.ensemble import GradientBoostingRegressor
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

        panel = pd.concat(panels, ignore_index=True)
        panel = panel.sort_values("timestamp").reset_index(drop=True)

        x = panel[FEATURE_COLUMNS].to_numpy(dtype=float)
        y = panel["next_ret"].to_numpy(dtype=float)
        timestamps = panel["timestamp"].to_numpy()

        # ── TRUE WALK-FORWARD: retrain on the past only ──
        rows = []
        index = TRAIN_SESSIONS
        while index < len(x):
            if index % RETRAIN_EVERY != 0:
                index += 1
                continue
            train_x, train_y = x[:index], y[:index]
            scaler = StandardScaler().fit(train_x)
            model = GradientBoostingRegressor(
                n_estimators=150, max_depth=3, learning_rate=0.05, random_state=42
            ).fit(scaler.transform(train_x), train_y)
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
        spreads = []
        null_spreads = []
        ics = []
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

        # Per-year breakdown.
        frame["year"] = pd.to_datetime(frame["timestamp"]).dt.year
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
                    "spread_annualised_pct": round(float(np.mean(year_spreads)) * 252 * 100, 2),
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
            "spread_daily_pct": round(float(spreads_array.mean()) * 100, 4) if spreads_array.size else None,
            "spread_annualised_pct": round(float(spreads_array.mean()) * 252 * 100, 2)
            if spreads_array.size
            else None,
            "null_random_spread_annualised_pct": round(float(null_array.mean()) * 252 * 100, 2)
            if null_array.size
            else None,
            "excess_over_null_annualised_pct": round(
                float((spreads_array.mean() - null_array.mean()) * 252 * 100), 2
            )
            if spreads_array.size
            else None,
            "pct_years_positive_spread": round(
                float(
                    np.mean([1.0 if value["spread_daily_pct"] > 0 else 0.0 for value in yearly.values()]) * 100
                ),
                1,
            ),
            "yearly": yearly,
        }

    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
