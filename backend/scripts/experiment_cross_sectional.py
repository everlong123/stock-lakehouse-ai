"""Is there a CROSS-SECTIONAL signal in the lakehouse?

WHY THIS SCRIPT EXISTS
----------------------
The single-symbol experiments answered a question and raised another:

* No single-stock daily target has a positive skill score against
  naive persistence. That is the expected behaviour of a price series
  - it is close to a random walk, so "tomorrow equals today" is a
  strong baseline and beating it is hard.
* So the question becomes: is there any horizon, any target, and any
  universe construction where the data DOES carry a predictable edge?

The literature's answer is that the edge on daily single-name prices is
mostly CROSS-SECTIONAL, not time-series. A model that cannot say
"this stock will go up" can still say "this stock will go up RELATIVE
TO ITS PEERS", and that is a tradable statement - it is exactly what a
long-short equity book is built on.

This script measures that directly, on the real lakehouse data.

THE MEASUREMENT
---------------
For every session in the universe:

1. The model computes a score for every symbol from that session's
   features (all features are known at the close of the session).
2. The scores are turned into CROSS-SECTIONAL RANKS (a percentile
   inside the session's universe). Ranks, not raw values, because a
   raw score is not comparable across symbols with different price
   scales and different volatility.
3. The ranks are correlated against the REALISED next-session
   RETURN, using Spearman's rank correlation - the Information
   Coefficient (IC).
4. The IC is averaged over sessions, and its t-statistic is computed.

THE INTERPRETATION
-------------------
* IC mean near 0        - no cross-sectional edge at this horizon.
* IC mean ~0.02-0.04   - a weak but REAL edge, which is what daily
                         equity literature typically reports.
* IC t-stat > 2         - the edge is unlikely to be noise.

This is a MEASUREMENT, not a claim. Whatever it says is what goes in
the thesis. If the IC is zero, the honest conclusion is that the
system's value is the DATA PIPELINE and the evaluation rigour, not
predictive alpha - and that is a defensible thesis position.

Run:
    cd backend && .venv/Scripts/python.exe scripts/experiment_cross_sectional.py
"""

# Tính tương quan giữa xếp hạng dự báo và lợi suất quan sát giữa các mã theo từng phiên.
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402
from sklearn.ensemble import GradientBoostingRegressor  # noqa: E402
from sklearn.linear_model import Ridge  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

from app.core.logging_config import get_logger  # noqa: E402
from app.features.target_features import add_target_features  # noqa: E402
from app.lakehouse.gold import GoldLayer  # noqa: E402

logger = get_logger(__name__)

SEED = 20241117
MAX_SYMBOLS = int(__import__("os").getenv("IC_SYMBOLS", "120"))
MIN_ROWS = 400


# Chuyển kết quả của reset_index về nơi gọi hàm.
def _panel(universe: list[str]) -> pd.DataFrame:
    """A long panel of features and realised forward returns."""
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
                # The realised forward return: what a long position earns.
                "forward_return": (gold["target_close_next"] / close - 1.0),
            }
        )
        # The features: all of them are known at the close of the session.
        for column in (
            "return",
            "rsi_14",
            "macd",
            "macd_hist",
            "bb_middle",
            "rolling_std_20",
            "volume_ma_20",
            "close_lag_1",
            "close_lag_2",
            "return_lag_1",
            "volume_lag_1",
        ):
            if column in gold.columns:
                frame[column] = pd.to_numeric(gold[column], errors="coerce")
        frames.append(frame)
        if index % 25 == 0:
            logger.info("read %s/%s symbols", index, len(universe))

    if not frames:
        return pd.DataFrame()

    panel = pd.concat(frames, ignore_index=True)
    return panel.dropna(subset=["forward_return", "close"]).reset_index(drop=True)


# Kết quả là từ điển với các khóa như sessions, ic_mean, ic_std, ic_t_stat.
def _cross_sectional_ic(panel: pd.DataFrame, score_col: str = "score") -> dict:
    """The Information Coefficient, session by session."""
    ics: list[float] = []
    counts: list[int] = []

    for _, group in panel.groupby("timestamp"):
        if len(group) < 20:
            continue
        realised = group["forward_return"].to_numpy(dtype=float)
        scores = group[score_col].to_numpy(dtype=float)
        if not np.all(np.isfinite(realised)) or not np.all(np.isfinite(scores)):
            continue
        if np.std(scores) < 1e-12 or np.std(realised) < 1e-12:
            continue
        correlation = spearmanr(scores, realised).statistic
        if np.isfinite(correlation):
            ics.append(float(correlation))
            counts.append(int(len(group)))

    if not ics:
        return {"sessions": 0}

    values = np.array(ics, dtype=float)
    mean = float(values.mean())
    # Python xét values.size > 1 rồi chỉ tính nhánh được chọn để gán cho std.
    std = float(values.std(ddof=1)) if values.size > 1 else 0.0
    t_stat = mean / (std / np.sqrt(values.size)) if std > 0 else 0.0
    return {
        "sessions": int(values.size),
        "ic_mean": round(mean, 5),
        "ic_std": round(std, 5),
        "ic_t_stat": round(t_stat, 3),
        "ic_abs_mean": round(float(np.abs(values).mean()), 5),
        "ic_positive_share": round(float((values > 0).mean()), 4),
        "mean_universe_size": int(np.mean(counts)) if counts else 0,
    }


# Vòng for lấy lần lượt từng phần tử trong factories.items() và gán vào (name, factory) để xử lý.
def main() -> None:
    from app.forecasting.universe_training import list_gold_symbols

    universe = list_gold_symbols()
    logger.info("Gold universe: %s symbols", len(universe))
    if not universe:
        print(json.dumps({"error": "The Gold layer has no symbols."}, indent=2))
        return

    panel = _panel(universe[:MAX_SYMBOLS])
    if panel.empty:
        print(json.dumps({"error": "No panel could be built."}, indent=2))
        return

    feature_cols = [
        c
        for c in (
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
        if c in panel.columns
    ]

    panel = panel.dropna(subset=feature_cols).reset_index(drop=True)
    sessions = sorted(panel["timestamp"].unique())
    if len(sessions) < 200:
        print(json.dumps({"error": f"Only {len(sessions)} sessions with complete features."}, indent=2))
        return

    split_at = sessions[int(len(sessions) * 0.7)]
    train = panel[panel["timestamp"] < split_at]
    test = panel[panel["timestamp"] >= split_at]

    report: dict = {
        "universe_size": int(panel["symbol"].nunique()),
        "total_sessions": int(len(sessions)),
        "train_sessions": int(len(train["timestamp"].unique())),
        "test_sessions": int(len(test["timestamp"].unique())),
        "features": feature_cols,
        "models": {},
    }

    factories = {
        "ridge": lambda: make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
        "gbr": lambda: GradientBoostingRegressor(
            loss="absolute_error", n_estimators=150, max_depth=3, learning_rate=0.05, random_state=SEED
        ),
    }

    # items() lấy từng cặp khóa và giá trị của factories để gán vào (name, factory).
    for name, factory in factories.items():
        model = factory()
        model.fit(train[feature_cols], train["forward_return"])
        scores = model.predict(test[feature_cols])
        scored = test.copy()
        scored["score"] = scores

        entry = _cross_sectional_ic(scored, "score")

        # The equal-weight top-decile portfolio, long the best 10% and
        # short the worst 10%, rebalanced every session. This is the
        # economic translation of the IC.
        picks: list[float] = []
        for _, group in scored.groupby("timestamp"):
            if len(group) < 20:
                continue
            ordered = group.sort_values("score")
            k = max(1, len(ordered) // 10)
            long_leg = ordered.tail(k)["forward_return"].to_numpy(dtype=float)
            short_leg = ordered.head(k)["forward_return"].to_numpy(dtype=float)
            picks.append(float(long_leg.mean() - short_leg.mean()))
        if picks:
            values = np.array(picks, dtype=float)
            report["models"][name] = {
                **entry,
                "long_short_mean_return_pct": round(float(values.mean() * 100), 5),
                "long_short_hit_rate": round(float((values > 0).mean()), 4),
                "long_short_t_stat": round(
                    float(values.mean() / (values.std(ddof=1) / np.sqrt(values.size))), 3
                )
                if values.size > 1 and values.std() > 0
                else None,
            }
        else:
            report["models"][name] = entry

    # The null: what does the IC look like with NO model at all, i.e. the
    # correlation between a random score and the realised return? It has
    # to be near zero, otherwise the measurement is broken.
    rng = np.random.default_rng(SEED)
    null_scored = test.copy()
    null_scored["score"] = rng.normal(size=len(null_scored))
    report["null_random_score"] = _cross_sectional_ic(null_scored, "score")

    print(json.dumps(report, indent=2, ensure_ascii=False))


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    main()
