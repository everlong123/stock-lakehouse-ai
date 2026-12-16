"""Validate the cross-sectional signal before the system is built on it.

WHY THIS SCRIPT EXISTS
----------------------
``experiment_cross_sectional.py`` found a cross-sectional Information
Coefficient of +0.0166 with a t-statistic of 2.76 on 120 symbols,
while a random score gave 0.0000 with t = -0.02. That is a real
effect - but it was measured ONCE, on ONE universe slice, at ONE
horizon. Before any of this is written into the system or the thesis,
it has to survive the checks that kill false positives.

THE CHECKS
----------
1. **A bigger universe.** The first run used 120 symbols. The edge is
   measured WITHIN each session, so a wider universe gives a more
   stable rank correlation.
2. **Sessions with enough members.** A Spearman correlation over 12
   symbols is noise. Sessions with fewer than 50 symbols are dropped.
3. **Horizon.** One-day forward returns may carry an edge that a
   five-day horizon does not (or the reverse). Every horizon is
   measured separately.
4. **Stability over time.** An edge that exists only in one sub-period
   is not an edge. The IC is reported per YEAR.
5. **A no-signal control.** A score built from a RANDOM permutation of
   the features must give an IC of zero. If it does not, the
   measurement rig is broken.
6. **Purging.** The last training session's label overlaps the first
   test session's label window, so the split boundary is embargoed.

WHAT A PASS LOOKS LIKE
----------------------
* IC mean clearly above zero, with a t-statistic above 2.
* The IC does not collapse in any single year.
* The random-feature control gives an IC of zero.
* The same sign on more than one horizon.

Run:
    cd backend && .venv/Scripts/python.exe scripts/validate_cross_sectional_signal.py
"""

# Tạo bảng theo mã và phiên rồi tính chuỗi tương quan xếp hạng để đánh giá tín hiệu.
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402
from sklearn.ensemble import GradientBoostingRegressor  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

from app.core.logging_config import get_logger  # noqa: E402
from app.features.target_features import add_target_features  # noqa: E402
from app.lakehouse.gold import GoldLayer  # noqa: E402

logger = get_logger(__name__)

SEED = 20241117
MAX_SYMBOLS = int(os.getenv("IC_SYMBOLS", "300"))
MIN_ROWS = 400
MIN_MEMBERS = 50
HORIZONS = (1, 5, 20)
EMBARGO_SESSIONS = 25

FEATURES = (
    "return",
    "rsi_14",
    "macd",
    "macd_hist",
    "rolling_std_20",
    "volume_ma_20",
    "close_lag_1",
    "close_lag_2",
    "return_lag_1",
    "volume_lag_1",
)


# Chuyển kết quả của reset_index về nơi gọi hàm.
def _panel(universe: list[str]) -> pd.DataFrame:
    layer = GoldLayer()
    frames: list[pd.DataFrame] = []

    for index, symbol in enumerate(universe, start=1):
        try:
            gold = layer.read(symbol)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not read %s: %s", symbol, exc)
            continue
        if gold is None or gold.empty or len(gold) < MIN_ROWS:
            continue
        gold = gold.sort_values("timestamp").reset_index(drop=True)
        gold["timestamp"] = pd.to_datetime(gold["timestamp"], utc=True)
        gold = add_target_features(gold)

        close = pd.to_numeric(gold["close"], errors="coerce")
        frame = pd.DataFrame(
            {
                "symbol": symbol,
                "timestamp": gold["timestamp"],
                "close": close,
                "forward_return": (gold["target_close_next"] / close - 1.0),
            }
        )
        for column in FEATURES:
            if column in gold.columns:
                frame[column] = pd.to_numeric(gold[column], errors="coerce")
        frames.append(frame)
        if index % 50 == 0:
            logger.info("read %s/%s symbols", index, len(universe))

    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True).dropna(subset=["forward_return"]).reset_index(drop=True)


# Chuyển kết quả của sort_index về nơi gọi hàm.
def _ic_series(panel: pd.DataFrame, score_col: str) -> pd.Series:
    """The per-session Spearman correlation, keyed by session."""
    records: dict[pd.Timestamp, float] = {}
    for stamp, group in panel.groupby("timestamp"):
        if len(group) < MIN_MEMBERS:
            continue
        realised = group["forward_return"].to_numpy(dtype=float)
        scores = group[score_col].to_numpy(dtype=float)
        if not np.all(np.isfinite(realised)) or not np.all(np.isfinite(scores)):
            continue
        if np.std(scores) < 1e-12 or np.std(realised) < 1e-12:
            continue
        correlation = spearmanr(scores, realised).statistic
        if np.isfinite(correlation):
            records[stamp] = float(correlation)
    return pd.Series(records, dtype=float).sort_index()


# Kết quả là từ điển với các khóa như sessions, ic_mean, ic_std, ic_t_stat.
def _summarise(series: pd.Series) -> dict:
    if series.empty:
        return {"sessions": 0}
    values = series.to_numpy(dtype=float)
    # Python xét values.size > 1 rồi chỉ tính nhánh được chọn để gán cho std.
    std = float(values.std(ddof=1)) if values.size > 1 else 0.0
    t_stat = float(values.mean() / (std / np.sqrt(values.size))) if std > 0 else 0.0
    return {
        "sessions": int(values.size),
        "ic_mean": round(float(values.mean()), 5),
        "ic_std": round(std, 5),
        "ic_t_stat": round(t_stat, 3),
        "ic_positive_share": round(float((values > 0).mean()), 4),
        "first_session": str(series.index[0]),
        "last_session": str(series.index[-1]),
    }


# Duyệt sorted(set(years)), lần lượt đặt mỗi phần tử vào year để tạo kết quả.
def _yearly(series: pd.Series) -> dict:
    if series.empty:
        return {}
    years = series.index.year
    return {str(year): _summarise(series[years == year]) for year in sorted(set(years))}


# Vòng for lấy lần lượt từng phần tử trong HORIZONS và gán vào horizon để xử lý.
def main() -> None:
    from app.forecasting.universe_training import list_gold_symbols

    universe = list_gold_symbols()
    logger.info("Gold universe: %s symbols", len(universe))
    panel = _panel(universe[:MAX_SYMBOLS])
    if panel.empty:
        print(json.dumps({"error": "No panel could be built."}, indent=2))
        return

    panel = panel.dropna(subset=[c for c in FEATURES if c in panel.columns]).reset_index(drop=True)
    # Trong biểu thức tạo feature_cols, c lần lượt nhận từng phần tử của FEATURES. Phần if giữ lại các
    # phần tử thỏa điều kiện.
    feature_cols = [c for c in FEATURES if c in panel.columns]

    report: dict = {
        "universe_size": int(panel["symbol"].nunique()),
        "panel_rows": int(len(panel)),
        "min_members_per_session": MIN_MEMBERS,
        "features": feature_cols,
        "horizons": {},
    }

    # The sessions with enough members - the cross-sectional ranking is
    # only meaningful on a wide enough universe.
    counts = panel.groupby("timestamp")["symbol"].transform("size")
    panel = panel[counts >= MIN_MEMBERS].reset_index(drop=True)
    sessions = sorted(panel["timestamp"].unique())
    report["sessions_with_enough_members"] = int(len(sessions))
    if len(sessions) < 400:
        print(json.dumps({"error": f"Only {len(sessions)} usable sessions."}, indent=2))
        return

    split_index = int(len(sessions) * 0.7)
    split_at = sessions[split_index]
    # The embargo: the labels of the last training sessions overlap the
    # first test sessions' forward windows, so the boundary is purged.
    embargo_at = sessions[max(0, split_index - EMBARGO_SESSIONS)]
    report["train_sessions"] = int((panel["timestamp"] < embargo_at).sum() and len(sessions[:split_index]))
    report["embargo_sessions"] = EMBARGO_SESSIONS

    train = panel[panel["timestamp"] < embargo_at]
    test = panel[panel["timestamp"] >= split_at]
    report["test_sessions"] = int(test["timestamp"].nunique())

    for horizon in HORIZONS:
        # The label is the return over `horizon` sessions, realised from
        # the close of the session the score is computed on.
        frame = panel.copy()
        future_close = frame["close"].shift(-horizon)
        frame["label"] = (future_close / frame["close"] - 1.0)
        frame = frame.dropna(subset=["label"])

        train_h = frame[frame["timestamp"] < embargo_at]
        test_h = frame[frame["timestamp"] >= split_at]

        model = GradientBoostingRegressor(
            loss="absolute_error",
            n_estimators=200,
            max_depth=3,
            learning_rate=0.05,
            random_state=SEED,
        )
        model.fit(train_h[feature_cols], train_h["label"])
        scored = test_h.copy()
        scored["score"] = model.predict(test_h[feature_cols])

        series = _ic_series(scored, "score")

        # The control: a score built from a RANDOMLY PERMUTED feature
        # set. It must give an IC of zero.
        rng = np.random.default_rng(SEED)
        control_scored = scored.copy()
        control_scored["score"] = rng.permutation(scored["score"].to_numpy())

        entry = {
            "model": _summarise(series),
            "model_ic_by_year": _yearly(series),
            "control_random_permutation": _summarise(_ic_series(control_scored, "score")),
        }

        # The economic translation: the long-short decile spread.
        spreads: list[float] = []
        for _, group in scored.groupby("timestamp"):
            if len(group) < MIN_MEMBERS:
                continue
            ordered = group.sort_values("score")
            k = max(1, len(ordered) // 10)
            long_leg = ordered.tail(k)["label"].to_numpy(dtype=float)
            short_leg = ordered.head(k)["label"].to_numpy(dtype=float)
            spreads.append(float(long_leg.mean() - short_leg.mean()))
        if spreads:
            values = np.array(spreads, dtype=float)
            entry["long_short_spread"] = {
                "sessions": int(values.size),
                "mean_pct_per_period": round(float(values.mean() * 100), 5),
                "hit_rate": round(float((values > 0).mean()), 4),
                "t_stat": round(
                    float(values.mean() / (values.std(ddof=1) / np.sqrt(values.size))), 3
                )
                if values.size > 1 and values.std() > 0
                else None,
            }

        report["horizons"][str(horizon)] = entry
        logger.info("horizon %s -> %s", horizon, entry["model"])

    print(json.dumps(report, indent=2, ensure_ascii=False))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
