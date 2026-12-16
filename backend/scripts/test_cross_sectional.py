"""Does CROSS-SECTIONAL (relative) prediction work where absolute fails?

WHY THIS SCRIPT EXISTS
----------------------
Established so far, all measured on real lakehouse data:

* Absolute price level: the naive "tomorrow = today" forecast is the
  CEILING. Error is white noise; a supervised probe on five standard
  features reaches only ~52% out-of-sample direction accuracy on US
  mega caps. All three shipped models score NEGATIVE skill vs naive.
* Daily alpha: the apparent +3%/yr Vietnam alpha vanished under a
  strict walk-forward (-11.4%/yr, 18% of symbols positive). It was an
  artefact of one split.

But there is a well-known asymmetry that has NOT been tested here: a
stock's DIRECTION is hard to predict, while its performance RELATIVE
TO ITS PEERS is much easier to predict from momentum. If AAPL and
MSFT both go up, an absolute model must be right about the level; a
relative model only has to rank them correctly.

So the question this script answers: can the model pick the WINNERS
within a peer group - i.e. rank the next-day return - better than it
can predict the absolute next-day return?

The test: on each session, sort the peer group by predicted return,
go long the top 1 and short the bottom 1, and measure whether the
rank correlation with the realised return is positive out of sample.
A positive rank IC is a REAL, defensible result even if absolute
direction accuracy is only 52%.

Run:
    cd backend && .venv/Scripts/python.exe scripts/test_cross_sectional.py
"""

# Thử xếp hạng tương đối giữa các mã bằng đặc trưng giá để đo khả năng dự báo.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.logging_config import get_logger  # noqa: E402

logger = get_logger(__name__)

GROUPS = {
    "us_mega": ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "JPM", "XOM", "WMT", "META", "TSLA", "NFLX", "DIS"],
    "vietnam": ["HPG", "VCB", "FPT", "SAB", "ACB", "DGC", "VIC", "CTG", "MBB", "TCB", "BID", "GAS", "MWG", "PNJ"],
}
FEATURES = ["ret_1", "ret_5", "ret_20", "vol_20"]
# Add a lagged momentum term (momentum excluding the most recent week),
# which is the classic cross-sectional signal.
FEATURE_COLUMNS = ["ret_1", "ret_5", "ret_20", "vol_20", "ret_5_lag5"]


# Biến data giữ kết quả được chuyển về nơi gọi.
def _features(symbol: str):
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
    data = data.dropna(subset=FEATURES + ["next_ret"]).reset_index(drop=True)
    return data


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
                data = _features(symbol)
                if data is None or len(data) < 400:
                    continue
                panels.append(data.assign(symbol=symbol))
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed to load %s: %s", symbol, exc)
        if len(panels) < 4:
            continue

        panel = pd.concat(panels, ignore_index=True)
        panel["ret_5_lag5"] = panel.groupby("symbol")["ret_5"].shift(5)
        panel = panel.dropna(subset=FEATURE_COLUMNS)

        x = panel[FEATURE_COLUMNS].to_numpy(dtype=float)
        y = panel["next_ret"].to_numpy(dtype=float)
        timestamps = panel["timestamp"].to_numpy()
        symbols_array = panel["symbol"].to_numpy()

        # Strict chronological split.
        order = np.argsort(timestamps)
        x, y, timestamps, symbols_array = x[order], y[order], timestamps[order], symbols_array[order]
        split = int(len(x) * 0.7)

        scaler = StandardScaler().fit(x[:split])
        model = GradientBoostingRegressor(
            n_estimators=200, max_depth=3, learning_rate=0.05, random_state=42
        ).fit(scaler.transform(x[:split]), y[:split])

        test = pd.DataFrame(
            {
                "timestamp": timestamps[split:],
                "symbol": symbols_array[split:],
                "actual": y[split:],
                "pred": model.predict(scaler.transform(x[split:])),
            }
        )

        # ── Rank IC per session (the cross-sectional skill measure) ──
        ics = []
        for _, chunk in test.groupby("timestamp"):
            if len(chunk) < 4:
                continue
            if chunk["actual"].std() < 1e-12 or chunk["pred"].std() < 1e-12:
                continue
            rank = chunk["actual"].rank().corr(chunk["pred"].rank())
            if np.isfinite(rank):
                ics.append(float(rank))
        ics_array = np.array(ics)

        # ── Long top-1 / short bottom-1 spread ──
        spreads = []
        for _, chunk in test.groupby("timestamp"):
            if len(chunk) < 4:
                continue
            ordered = chunk.sort_values("pred")
            spread = float(ordered["actual"].iloc[-1] - ordered["actual"].iloc[0])
            spreads.append(spread)
        spreads_array = np.array(spreads)

        # ── Same measurement for a random ranking, as the null ──
        rng = np.random.default_rng(42)
        null_spreads = []
        for _, chunk in test.groupby("timestamp"):
            if len(chunk) < 4:
                continue
            shuffled = chunk.sample(frac=1.0, random_state=int(rng.integers(0, 10**6)))
            null_spreads.append(float(shuffled["actual"].iloc[-1] - shuffled["actual"].iloc[0]))
        null_array = np.array(null_spreads)

        report[group] = {
            "symbols": int(panel["symbol"].nunique()),
            "test_sessions": int(test["timestamp"].nunique()),
            "rank_ic_mean": round(float(ics_array.mean()), 4) if ics_array.size else None,
            "rank_ic_std": round(float(ics_array.std()), 4) if ics_array.size else None,
            "rank_ic_t_stat": (
                round(float(ics_array.mean() / (ics_array.std() / np.sqrt(ics_array.size))), 2)
                if ics_array.size > 1 and ics_array.std() > 1e-12
                else None
            ),
            "pct_sessions_positive_ic": round(float((ics_array > 0).mean() * 100), 1)
            if ics_array.size
            else None,
            "top1_short_bottom1_spread_daily_pct": round(float(spreads_array.mean()) * 100, 4)
            if spreads_array.size
            else None,
            "spread_annualised_pct": round(float(spreads_array.mean()) * 252 * 100, 2)
            if spreads_array.size
            else None,
            "null_random_spread_daily_pct": round(float(null_array.mean()) * 100, 4)
            if null_array.size
            else None,
            "spread_vs_null_annualised_pct": round(
                float((spreads_array.mean() - null_array.mean()) * 252 * 100), 2
            )
            if spreads_array.size
            else None,
        }

    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
