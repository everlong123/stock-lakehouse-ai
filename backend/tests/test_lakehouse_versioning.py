"""Bronze snapshots on restatement, and Gold market as-of join without leakage."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from app.features.feature_engineering import build_gold_features
from app.lakehouse.bronze import BronzeLayer
from app.lakehouse.local_storage import LocalStorageBackend
from app.features.macro_features import add_market_asof_features
from tests.conftest import make_ohlcv


# Chuyển kết quả của BronzeLayer về nơi gọi hàm.
def _bronze(tmp_path: Path) -> BronzeLayer:
    return BronzeLayer(storage=LocalStorageBackend(root=tmp_path))


# assert yêu cầu điều kiện any((k.endswith('.json') for k in manifests)) đúng để phép kiểm tra này đạt.
def test_restatement_keeps_previous_partition(tmp_path: Path) -> None:
    layer = _bronze(tmp_path)
    first = make_ohlcv(5)
    first["timestamp"] = pd.Timestamp("2026-01-15", tz="UTC")
    first = first.iloc[:1].copy()
    first["close"] = 100.0
    layer.append(first, lineage={"run_id": "run-a"})

    restated = first.copy()
    restated["close"] = 101.0
    restated["ingestion_time"] = pd.Timestamp("2026-01-16", tz="UTC")
    layer.append(restated, lineage={"run_id": "run-b"})

    keys = layer.storage.list_objects("bronze", "_versions/")
    assert any(k.endswith(".parquet") for k in keys)
    live = layer.read("AAPL")
    assert float(live["close"].iloc[-1]) == 101.0
    manifests = layer.storage.list_objects("bronze", "_manifests/")
    assert any(k.endswith(".json") for k in manifests)


# Bài kiểm thử yêu cầu 'market_return' nằm trong gold.columns.
def test_market_asof_uses_same_session_not_next() -> None:
    stock = make_ohlcv(10)
    index = stock.copy()
    index["symbol"] = "^GSPC"
    index["close"] = stock["close"] * 1.1
    priced = stock.copy()
    priced["return"] = stock["close"].pct_change()
    gold = add_market_asof_features(priced, index)
    # Last session must not see a future index close.
    last_idx = index["close"].iloc[-1]
    assert float(gold["index_close"].iloc[-1]) == float(last_idx)
    assert "market_return" in gold.columns


# Bài kiểm thử yêu cầu 'excess_return' nằm trong gold.columns.
def test_gold_features_include_market_columns() -> None:
    gold = build_gold_features(make_ohlcv(80), include_macro=False)
    assert "market_return" in gold.columns
    assert "excess_return" in gold.columns
