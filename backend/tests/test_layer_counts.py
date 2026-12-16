"""Layer statistics count published partitions separately from stored objects."""
from types import SimpleNamespace

import pytest

from app.services.quality_gate_service import _filter_checks_to_universe
from scripts.count_layer_objects import inventory


# Bài kiểm thử yêu cầu total bằng 6.
def test_gold_counts_only_active_references_and_flags_missing_files():
    names = ["symbol=AAPL/_published.json", "_versions/v1/file.parquet",
             "_versions/v2/file.parquet", "symbol=AAPL/year=2026/month=11/part.parquet",
             "symbol=ARCHIVED/_published.json", "metadata.json"]
    # Trong biểu thức tạo objects, name lần lượt nhận từng phần tử của names.
    objects = [SimpleNamespace(object_name=name, size=10) for name in names]
    client = SimpleNamespace(list_objects=lambda bucket, recursive: objects)
    storage = SimpleNamespace(
        client=client, _bucket=lambda name: name,
        read_json=lambda layer, key: {"partitions": {
            "2026-11": "_versions/v2/file.parquet", "2026-12": "_versions/missing.parquet"}},
    )
    total, stats = inventory(storage, "gold")
    assert total == 6
    assert stats == {"bytes": 60, "symbols": 1, "partitions": 2, "versions": 2, "missing": 1}


# Bài kiểm thử yêu cầu result['details']['archived_stale'] bằng 1.
def test_old_snapshot_keeps_active_warnings_and_original_coverage():
    check = dict(status="warning", warned=2, checked=992, offenders=["ARCHIVED", "AAPL"])
    result = _filter_checks_to_universe({"freshness": check})["freshness"]
    assert result["offenders"] == ["AAPL"]
    assert result["status"] == "warning"
    assert result["checked"] == 992
    assert result["details"]["archived_stale"] == 1


# assert yêu cầu điều kiện _filter_checks_to_universe({'freshness': check})['freshness'] == check đúng để
# phép kiểm tra này đạt.
@pytest.mark.parametrize("status, warned, missing", [
    ("warning", 100, 0), ("failed", 1, 0), ("warning", 1, 1),
])
def test_truncated_or_failed_reports_are_preserved(status, warned, missing):
    check = dict(status=status, warned=warned, offenders=["ARCHIVED"], details={"missing_symbols": missing})
    assert _filter_checks_to_universe({"freshness": check})["freshness"] == check


# Bài kiểm thử yêu cầu 'ARCHIVED' nằm ngoài report['provider_batch'].
def test_provider_retry_includes_previous_failure_and_next_symbols(monkeypatch):
    from app.core import quality_gate as gate
    from app.services import quality_gate_service as service

    monkeypatch.setattr(service, "load_rotation", lambda: {"cursor": 0})
    monkeypatch.setattr(service, "save_rotation", lambda rotation: None)
    monkeypatch.setattr(service, "persist", lambda report: None)
    monkeypatch.setattr(service, "read_latest", lambda: {
        "checks": {"provider_agreement": {"status": "failed", "offenders": ["BID", "ARCHIVED"]}}})
    monkeypatch.setattr("app.lakehouse.storage_factory.get_storage_backend", lambda: object())
    monkeypatch.setattr(gate, "partition_index", lambda *args: {})
    for name in ("check_plausibility", "check_layer_agreement", "check_integrity", "check_freshness",
                 "check_source_agreement", "check_forming_snapshots"):
        monkeypatch.setattr(gate, name, lambda *args, **kwargs: gate.CheckResult(checked=1))

    # Bài kiểm thử yêu cầu kwargs['batch_size'] bằng len(batch).
    def compare(batch, **kwargs):
        assert kwargs["batch_size"] == len(batch)
        return gate.CheckResult(checked=1), batch

    monkeypatch.setattr(gate, "check_against_provider", compare)
    report = service.run_and_persist(provider_batch=2)
    assert "BID" in report["provider_batch"]
    assert len(report["provider_batch"]) == 3
    assert "ARCHIVED" not in report["provider_batch"]
