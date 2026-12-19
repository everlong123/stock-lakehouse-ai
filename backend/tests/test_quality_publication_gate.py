"""Publication must stop when Silver quarantines any OHLCV row."""

from __future__ import annotations

import pandas as pd
import pytest

from app.core.exceptions import DataValidationError
from app.lakehouse import silver as silver_module
from app.lakehouse.local_storage import LocalStorageBackend
from app.lakehouse.silver import SilverLayer
from app.pipelines import orchestrator
from tests.conftest import make_ohlcv


def _persist(storage: LocalStorageBackend, frame: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    layer = SilverLayer(storage=storage)
    clean, quality = layer.transform(frame)
    layer.write(clean, quality)
    return clean, quality


def test_invalid_volume_is_quarantined_and_blocks_gold(tmp_path, monkeypatch):
    storage = LocalStorageBackend(root=tmp_path)
    frame = make_ohlcv(12)
    frame.loc[3, "volume"] = -1
    clean, quality = _persist(storage, frame)

    assert len(clean) == 11
    assert quality["error_count"] == 1
    assert storage.list_objects("silver", "_errors/")
    evidence = storage.read_prefix("silver", "_errors/")
    assert "invalid_volume" in evidence.loc[0, "error_reason"]

    monkeypatch.setattr(silver_module, "get_storage_backend", lambda: storage)
    report = orchestrator.build_quality_report("AAPL")
    assert report["quality_status"] == "failed"
    assert report["invalid_volume_count"] == 1
    with pytest.raises(DataValidationError):
        orchestrator.build_gold_layer("AAPL")


def test_invalid_ohlc_is_quarantined_and_blocks_gold(tmp_path, monkeypatch):
    storage = LocalStorageBackend(root=tmp_path)
    frame = make_ohlcv(12)
    frame.loc[4, "high"] = frame.loc[4, "low"] - 1
    _persist(storage, frame)

    monkeypatch.setattr(silver_module, "get_storage_backend", lambda: storage)
    report = orchestrator.build_quality_report("AAPL")
    assert report["quality_status"] == "failed"
    assert report["invalid_ohlc_count"] == 1
    with pytest.raises(DataValidationError):
        orchestrator.build_gold_layer("AAPL")

