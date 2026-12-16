"""Cross-layer regressions for the scheduled batch, stored audit and status API."""
from types import SimpleNamespace
from unittest.mock import Mock

import pandas as pd
import pytest
from fastapi import HTTPException

from app.api.v1.endpoints import health, quality
from app.core import quality_gate as gate
from app.services import quality_gate_service as service
from scripts import run_scheduled_job as scheduled


# Kiểm tra đoạn lệnh trong khối có báo lỗi HTTPException như dự kiến.
def test_read_cannot_trigger_expensive_batch(monkeypatch):
    runner = Mock()
    monkeypatch.setattr(service, "run_and_persist", runner)
    with pytest.raises(HTTPException, match="POST"):
        quality.quality_gate(run=True)
    runner.assert_not_called()


# assert yêu cầu điều kiện not storage.mock_calls đúng để phép kiểm tra này đạt.
def test_manual_sample_never_replaces_universe_or_advances_rotation(monkeypatch):
    storage = Mock()
    monkeypatch.setattr(service, "_quality_storage", lambda: storage)
    run = Mock(return_value=gate.QualityGateReport(provider_batch=["AAPL"]))
    monkeypatch.setattr(service, "run_gate", run)
    result = quality.run_quality_gate(symbols=" aapl,AAPL ")["data"]
    assert result["scope"] == "selected"
    assert run.call_args.kwargs["symbols"] == ["AAPL"]
    assert run.call_args.kwargs["provider_batch"] == 1
    assert not storage.mock_calls


# Bài kiểm thử yêu cầu service.ROTATION_KEY nằm ngoài keys.
def test_failed_snapshot_write_never_advances_rotation(monkeypatch):
    store = Mock()
    store.exists.return_value = False
    store.read_json.return_value = {}
    store.write_json.side_effect = [None, OSError("write failed")]
    monkeypatch.setattr(service, "_quality_storage", lambda: store)
    monkeypatch.setattr(service, "run_gate", lambda **kw: gate.QualityGateReport(provider_batch=["AAPL"]))
    # Khối with đạt yêu cầu kiểm thử khi đoạn code bên trong phát sinh OSError.
    with pytest.raises(OSError):
        service.run_and_persist()
    keys = [call.args[1] for call in store.write_json.call_args_list]
    assert keys[-1] == service.LATEST_KEY
    assert service.ROTATION_KEY not in keys


# Bài kiểm thử yêu cầu health._quality_gate_status()['status'] bằng verdict.
@pytest.mark.parametrize("verdict", ["failed", "unavailable"])
def test_api_preserves_gate_severity(monkeypatch, verdict):
    monkeypatch.setattr(service, "read_latest", lambda: {
        "checks": {"storage": {"status": "unavailable"}}, "verdict": verdict})
    monkeypatch.setattr(service, "read_history", lambda **kw: [])
    assert health._quality_gate_status()["status"] == verdict


# Bài kiểm thử yêu cầu result.details['unverified_symbols'] bằng ['AAPL'].
def test_provider_outage_is_not_a_warning(monkeypatch):
    provider = Mock()
    provider.get_historical_data.side_effect = TimeoutError
    monkeypatch.setattr("app.data_sources.factory.get_data_provider", lambda name: provider)
    result, _ = gate.check_against_provider(["AAPL"], storage=object())
    assert result.status == "unavailable"
    assert result.details["unverified_symbols"] == ["AAPL"]


# Bài kiểm thử yêu cầu (result.checked, result.failed) bằng (1, 1).
def test_same_price_elsewhere_cannot_excuse_wrong_session(monkeypatch):
    provider = Mock()
    provider.get_historical_data.return_value = pd.DataFrame({
        "symbol": ["AAPL", "AAPL"], "timestamp": ["2026-01-05T15:00Z", "2026-01-06T15:00Z"],
        "close": [100.5, 100.0], "volume": [200, 200], "high": [101, 101], "low": [99, 99]})
    monkeypatch.setattr("app.data_sources.factory.get_data_provider", lambda name: provider)
    monkeypatch.setattr(gate, "_stored_bars", lambda *a: {
        day: dict(close=100.0, high=101, low=99, volume=200)
        for day in ["2026-01-05", "2026-01-06"]})
    result, _ = gate.check_against_provider(["AAPL"], storage=object())
    assert result.status == "failed"
    assert (result.checked, result.failed) == (1, 1)
    assert result.details["mismatch_sessions"] == result.details["exact_sessions"] == 1


# Bài kiểm thử yêu cầu scheduled.main(['eod']) bằng 1.
def test_worker_refuses_ephemeral_store(monkeypatch):
    monkeypatch.setattr(health.settings, "storage_backend", "minio")
    monkeypatch.setattr("app.lakehouse.storage_factory.get_storage_backend",
                        lambda: SimpleNamespace(backend_name="local"))
    monkeypatch.setattr(scheduled, "setup_logging", lambda: None)
    monkeypatch.setattr(scheduled, "_log_line", lambda line: None)
    runner = Mock()
    monkeypatch.setitem(scheduled.JOBS, "eod", runner)
    assert scheduled.main(["eod"]) == 1
    runner.assert_not_called()


# Bài kiểm thử yêu cầu status['airflow'] trỏ đến đúng đối tượng None.
def test_cached_client_is_not_evidence_of_connectivity(monkeypatch):
    client = SimpleNamespace(backend_name="minio", health=lambda: {"available": False})
    monkeypatch.setattr(health, "get_storage_backend", lambda: client)
    monkeypatch.setattr(health, "check_database_connection", lambda: True)
    monkeypatch.setattr(health, "_layer_counts_snapshot", lambda: ({}, "empty"))
    monkeypatch.setattr(health, "_last_pipeline_run", lambda: None)
    monkeypatch.setattr(health.settings, "orchestrator", "cron")
    status = health.system_status()["data"]
    assert status["minio"]["status"] == "disconnected"
    assert status["data_quality"]["status"] == "unknown"
    assert status["airflow"] is None


# Bài kiểm thử yêu cầu service.run_and_persist()['verdict'] bằng 'unavailable'.
def test_no_provider_coverage_keeps_same_rotation(monkeypatch):
    store = Mock()
    store.exists.return_value = False
    store.read_json.return_value = {}
    monkeypatch.setattr(service, "_quality_storage", lambda: store)
    monkeypatch.setattr(service, "run_gate", lambda **kw: gate.QualityGateReport(
        verdict="unavailable", provider_batch=["AAPL"]))
    assert service.run_and_persist()["verdict"] == "unavailable"
    assert [call.args[1] for call in store.write_json.call_args_list][-1] == service.LATEST_KEY


# Bài kiểm thử yêu cầu health._quality_gate_status()['status'] bằng 'unavailable'.
def test_unavailable_and_failed_checks_match_the_stored_verdict(monkeypatch):
    monkeypatch.setattr(service, "read_latest", lambda: {
        "verdict": "unavailable",
        "checks": {"integrity": {"status": "failed"}, "provider_agreement": {"status": "unavailable"}}})
    monkeypatch.setattr(service, "read_history", lambda **kw: [])
    assert health._quality_gate_status()["status"] == "unavailable"


# Bài kiểm thử yêu cầu service.summary()['airflow_run_id'] trỏ đến đúng đối tượng None.
def test_airflow_run_id_survives_roundtrip_and_manual_check_clears_it(monkeypatch):
    store = Mock()
    objects = {}
    store.exists.side_effect = lambda layer, key: key in objects
    store.read_json.side_effect = lambda layer, key: objects[key]
    store.write_json.side_effect = lambda layer, key, payload: objects.update({key: payload})
    monkeypatch.setattr(service, "_quality_storage", lambda: store)
    monkeypatch.setattr(service, "read_history", lambda **kw: [])
    monkeypatch.setattr(service, "run_gate", lambda **kw: gate.QualityGateReport())
    monkeypatch.setenv("BATCH_RUN_ID", "scheduled__example")
    service.run_and_persist()
    assert service.summary()["airflow_run_id"] == "scheduled__example"
    monkeypatch.delenv("BATCH_RUN_ID")
    service.run_and_persist()
    assert service.summary()["airflow_run_id"] is None


# assert yêu cầu điều kiện result['verdict'] == result['checks']['gate']['status'] == 'unavailable' đúng
# để phép kiểm tra này đạt.
def test_crashed_audit_is_unavailable(monkeypatch):
    monkeypatch.setattr(service, "run_gate", Mock(side_effect=OSError("unreadable")))
    result = service.run_and_persist(symbols=["AAPL"])
    assert result["verdict"] == result["checks"]["gate"]["status"] == "unavailable"
