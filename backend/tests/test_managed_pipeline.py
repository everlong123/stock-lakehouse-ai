"""No network, persistent database or real market objects."""

from datetime import UTC

import pandas as pd
import pytest
import sqlalchemy as sa

from app.core.exceptions import DataValidationError
from app.features.universe_snapshot import select_inputs
from app.lakehouse import catalog, contracts, frame_cache
from app.lakehouse.bronze import BronzeLayer
from app.lakehouse.gold import GoldLayer
from app.lakehouse.local_storage import LocalStorageBackend
from app.lakehouse.silver import SilverLayer
from app.services import batch_flow
from tests.conftest import make_ohlcv


@pytest.fixture
def env(tmp_path, monkeypatch):
    engine = sa.create_engine("sqlite:///" + (tmp_path / "meta.db").as_posix())
    catalog.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(catalog.head.insert().values(id=1))
    store = LocalStorageBackend(tmp_path)
    monkeypatch.setenv("ANCHOR_CATALOG", "1")
    monkeypatch.delenv("ANCHOR_PIN_RUN", raising=False)
    monkeypatch.setattr(catalog, "database", lambda: engine)
    monkeypatch.setattr(batch_flow, "_memory_headroom_ok", lambda: True)
    frame_cache.invalidate_cached("silver", "AAPL")
    yield engine, store
    engine.dispose()


def member(symbol, version, decision="PASS"):
    return dict(
        symbol=symbol,
        version=version,
        decision=decision,
        details={},
        instrument=contracts.instrument(symbol),
    )


def test_atomic_commit_replay_and_race(env):
    engine, store = env
    first, _ = catalog.begin(engine, "one")
    stale, _ = catalog.begin(engine, "stale")
    assert catalog.pin() == (None, {})
    rows = [member("AAPL", "v1"), member("MSFT", "bad", "FAIL")]
    summary = {"symbols": ["MSFT", "AAPL"]}
    with pytest.raises(ValueError):
        catalog.publish(engine, first, rows[:1], summary)
    assert catalog.pin() == (None, {})
    assert catalog.publish(engine, first, rows, summary) == "PARTIAL_SUCCESS"
    assert catalog.publish(engine, first, rows, summary) == "PARTIAL_SUCCESS"
    with pytest.raises(RuntimeError, match="Stale"):
        catalog.publish(engine, stale, rows, summary)
    assert catalog.pin() == (first, {"AAPL": "v1"})
    with pytest.raises(DataValidationError):
        GoldLayer(store).read("MSFT")
    second, _ = catalog.begin(engine, "two")
    catalog.publish(engine, second, [member("AAPL", None, "FAIL")], {"symbols": ["AAPL"]})
    assert catalog.pin()[0] == first


def test_orphan_never_visible_to_global(env, monkeypatch):
    _, store = env
    monkeypatch.delenv("ANCHOR_CATALOG")
    layer = GoldLayer(store)
    frame = make_ohlcv(12)
    v1 = layer.write(frame)["data_version"]
    layer.write(frame.assign(close=101), candidate=True)
    versions, _ = select_inputs(store, pd.Timestamp.now(tz="UTC") + pd.Timedelta(seconds=1))
    assert layer.read("AAPL").attrs["data_version"] == versions["AAPL"] == v1


def test_gate_never_approves_incomplete_report():
    with pytest.raises(RuntimeError):
        batch_flow.public_errors({"verdict": "unavailable", "checks": {}})
    with pytest.raises(RuntimeError):
        batch_flow.public_errors(
            {
                "verdict": "failed",
                "checks": {"integrity": {"failed": 99, "status": "failed", "offenders": ["AAPL"]}},
            }
        )


def test_benchmark_revision_and_target_rebuild():
    silver = make_ohlcv(120)
    index = make_ohlcv(120, seed=23).assign(symbol="^GSPC")
    old, _, _ = contracts.compute(silver, index)
    index.loc[72, "close"] *= 1.12
    incremental, mode, since = contracts.compute(silver, index, old)
    assert mode == "market_only" and since is not None
    pd.testing.assert_frame_equal(incremental, contracts.compute(silver, index)[0])
    silver.loc[86, "close"] *= 1.001
    revised, mode, since = contracts.compute(silver, index, incremental)
    assert since == silver.timestamp.iloc[85].date()
    assert mode == "full"
    contracts.validate_features(revised, "AAPL")
    assert not set(contracts.LABELS).intersection(contracts.inference_features(revised))


def test_end_to_end_versioned_publication(env, monkeypatch):
    engine, store = env
    monkeypatch.setattr(store, "parquet_fingerprint", lambda layer, prefix: "stable", raising=False)
    batch = batch_flow.Batch(engine, store, "eod")
    symbols = ["AAPL", "^GSPC"]
    batch.put("initialize", {"active": symbols, "symbols": symbols})
    batch.put("silver", {s: {} for s in symbols})
    batch.put(
        "reconcile",
        {
            "repaired": {},
            "unresolved": {},
            "errors": [],
            "unconfirmed_market_dates": {},
            "missing": 0,
        },
    )
    for s in symbols:
        frame = make_ohlcv(88).assign(symbol=s, source="yahoo_http")
        raw = BronzeLayer(store)
        raw.append(frame)
        silver = SilverLayer(store)
        clean, quality = silver.transform(raw.read(s))
        silver.write(clean, quality)
    batch.put("freeze", batch.freeze())
    result = batch.gold()
    assert all(r.get("version") for r in result.values()), result
    batch.put("gold", result)
    batch.put(
        "quality_gate",
        {
            "issues": {},
            "unchecked": [],
            "verdict": "passed",
            "freeze": batch.get("freeze"),
            "candidates": {s: result[s]["version"] for s in symbols},
        },
    )
    assert catalog.pin()[0] is None
    assert batch.commit_snapshot()["approved"] == 2
    reader = GoldLayer(store)
    frame = reader.read("AAPL")
    assert frame.attrs["snapshot_id"] == batch.key
    assert contracts.digest(frame) == result["AAPL"]["checksum"]
    versions, _ = select_inputs(store, pd.Timestamp.now(tz="UTC"))
    assert versions["AAPL"] == frame.attrs["data_version"]
    from scripts.manage_snapshot import manage

    assert manage(engine, store, batch.key)["verified"] == 2
    assert catalog.pin()[0] == batch.key
    with pytest.raises(ValueError, match="expected-head"):
        manage(engine, store, batch.key, apply=True, expected_head="wrong")
    archive = manage(engine, store, batch.key, archive="AAPL", apply=True, expected_head=batch.key)
    assert store.read_json("gold", archive["archive"])["checksum"] == result["AAPL"]["checksum"]
    assert catalog.pin()[0] == batch.key
    restored = manage(engine, store, batch.key, apply=True, expected_head=batch.key)
    assert restored["new_head"] != batch.key
    assert catalog.pin() == (restored["new_head"], {s: versions[s] for s in symbols})
    failed = batch_flow.Batch(engine, store, "next")
    failed.put("initialize", batch.get("initialize"))
    failed.put("freeze", failed.freeze())
    replay = failed.gold()
    assert replay["AAPL"]["mode"] == "reuse", replay
    assert replay["AAPL"]["skipped_silver_history"]
    with monkeypatch.context() as changed:
        changed.setattr(contracts, "FEATURE_REVISION", contracts.FEATURE_REVISION + 1)
        assert failed.gold()["AAPL"]["mode"] == "full"
    monkeypatch.setattr(store, "parquet_fingerprint", lambda layer, prefix: "revision")
    assert not failed.gold()["AAPL"]["skipped_silver_history"]
    tokens = iter(["stable", "revision"])
    monkeypatch.setattr(store, "parquet_fingerprint", lambda layer, prefix: next(tokens))
    failed.put("initialize", {"active": ["AAPL"], "symbols": ["AAPL"]})
    assert "Silver changed" in failed.gold()["AAPL"]["error"]
    assert reader.read("AAPL").attrs["data_version"] == replay["AAPL"]["version"]


@pytest.mark.parametrize("n", [37, 87])
def test_causal_prefix(n):
    history = make_ohlcv(117)
    market = make_ohlcv(117, seed=27)
    past = contracts.compute(history.iloc[:n], market.iloc[:n])[0]
    complete = contracts.compute(history, market)[0]
    pd.testing.assert_frame_equal(
        contracts.inference_features(past), contracts.inference_features(complete.iloc[:n])
    )


def test_abort_before_head_swap(env):
    engine, _ = env
    original = catalog.begin(engine, "original")[0]
    initial = {"symbols": ["AAPL"]}
    catalog.publish(engine, original, [member("AAPL", "first")], initial)
    interrupted = catalog.begin(engine, "interrupted")[0]

    def fail(conn, cursor, statement, *args):
        if statement.startswith("UPDATE lake_head"):
            raise RuntimeError("simulated disconnect")

    sa.event.listen(engine, "before_cursor_execute", fail)
    try:
        with pytest.raises(RuntimeError, match="disconnect"):
            catalog.publish(engine, interrupted, [member("AAPL", "second")], initial)
    finally:
        sa.event.remove(engine, "before_cursor_execute", fail)
    assert catalog.pin() == (original, {"AAPL": "first"})
    with engine.connect() as conn:
        assert conn.scalar(sa.select(sa.func.count()).select_from(catalog.members)) == 1
    for _ in range(5):
        catalog.publish(engine, interrupted, [member("AAPL", "second")], initial)
    assert catalog.pin() == (interrupted, {"AAPL": "second"})


def test_migration_upgrade_and_rollback(tmp_path):
    import runpy
    from pathlib import Path

    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    migration = runpy.run_path(
        str(Path(__file__).resolve().parents[1] / "alembic/versions/0012_lake_catalog.py")
    )
    engine = sa.create_engine("sqlite:///" + (tmp_path / "migration.db").as_posix())
    with engine.begin() as conn, Operations.context(MigrationContext.configure(conn)):
        migration["upgrade"]()
        assert catalog.current(conn) is None
        for name, table in catalog.metadata.tables.items():
            assert list(table.c.keys()) == [
                col["name"] for col in sa.inspect(conn).get_columns(name)
            ]
        migration["downgrade"]()
        assert sa.inspect(conn).get_table_names() == []
    engine.dispose()


def test_real_stages_with_fake_adapter(env, monkeypatch):
    from app.data_sources import factory
    from app.lakehouse import storage_factory
    from app.services import session_repair, snapshot_status

    engine, store = env
    monkeypatch.setattr(storage_factory, "_cached_backend", store)
    monkeypatch.setattr(batch_flow, "refresh_symbols", lambda: ["AAPL", "^GSPC", "MSFT"])
    monkeypatch.setenv("BATCH_RUN_ID", "integration")
    now = pd.Timestamp.now(tz="UTC")
    history = make_ohlcv(90).assign(
        timestamp=pd.bdate_range(end=now.normalize() - pd.Timedelta(days=1), periods=90),
        source="yahoo_http",
        ingestion_time=now,
    )
    attempts = []

    class Adapter:
        source_name = "yahoo_http"

        def get_historical_data(self, symbol, *args, **kwargs):
            attempts.append(symbol)
            if symbol == "MSFT" or (symbol == "AAPL" and attempts.count(symbol) == 1):
                raise ConnectionError("provider offline")
            data = history.assign(symbol=symbol, ingestion_time=pd.Timestamp.now(tz="UTC"))
            if symbol == "AAPL" and attempts.count(symbol) == 2:
                return data.drop(index=88)
            return data

    for mod in (batch_flow, factory, session_repair):
        monkeypatch.setattr(mod, "get_data_provider", lambda *args: Adapter())
    for stage in batch_flow.STAGES:
        batch_flow.execute(stage)
    key, versions = catalog.pin()
    assert set(versions) == {"AAPL", "^GSPC"}
    report = snapshot_status.batches()
    assert report["head"] == key
    assert report["batch"]["status"] == "PARTIAL_SUCCESS"
    assert report["batch"]["summary"]["repaired"] == 1, report
    assert len(report["tasks"]) == len(batch_flow.STAGES)
    assert snapshot_status.lineage(key, "AAPL")["bronze"]
    from app.services.session_trace import trace
    audit = trace("AAPL")
    assert audit["selected"]["snapshot"] == key
    assert audit["bronze"]["observations"][0]["close"] == audit["prices"]["close"]
    assert audit["silver"]["manifest"] and not audit.get("matched_legacy")
    assert audit["selected"]["timing"]["bronze_at"]
    assert trace("AAPL", versions["AAPL"], audit["session"])["row_checksum"] == audit["row_checksum"]
    with pytest.raises(LookupError):
        trace("AAPL", "unpublished")
    assert batch_flow.execute("commit_snapshot")["snapshot"] == key
    assert catalog.pin() == (key, versions)
    monkeypatch.setenv("BATCH_RUN_ID", "integration-next")
    for stage in batch_flow.STAGES:
        batch_flow.execute(stage)
    new_key, new_versions = catalog.pin()
    assert new_key != key
    assert new_versions == versions
    monkeypatch.setenv("ANCHOR_PIN_RUN", "integration")
    assert catalog.pin() == (key, versions)


def test_weekend_and_late_benchmark(env, monkeypatch):
    from datetime import datetime

    from app.features.macro_features import add_market_asof_features

    class Saturday(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 19, 8, 30, tzinfo=UTC)

    engine, store = env
    first, _ = catalog.begin(engine, "friday")
    catalog.publish(
        engine,
        first,
        [member("^GSPC", "friday")],
        {"symbols": ["^GSPC"], "freeze": {"digest": "abc", "path": "index"}},
    )
    monkeypatch.setattr(batch_flow, "datetime", Saturday)
    monkeypatch.setattr(batch_flow, "refresh_symbols", lambda: ["^GSPC", "BTC-USD", "AAPL"])
    batch = batch_flow.Batch(engine, store, "saturday")
    plan = batch.initialize()
    batch.put("initialize", plan)
    assert plan["active"] == ["BTC-USD"]
    assert batch.freeze()["digest"] == "abc"
    frame = make_ohlcv(4)
    bench = frame.assign(symbol="^GSPC", available_at=frame.timestamp + pd.Timedelta(days=1))
    actual = add_market_asof_features(frame, bench)
    assert pd.isna(actual.index_close.iloc[0])
    assert actual.index_close.iloc[1] == bench.close.iloc[0]


def test_failed_or_unverified_providers_cannot_publish_a_new_version(env):
    engine, store = env
    symbols = ["AAPL", "PARA", "HNG", "IDC"]
    first, _ = catalog.begin(engine, "last-good")
    catalog.publish(engine, first, [member(s, "good") for s in symbols], {"symbols": symbols})
    batch = batch_flow.Batch(engine, store, "provider-errors")
    batch.put("initialize", {"symbols": symbols, "active": symbols})
    batch.put("gold", {s: {"version": "new"} for s in symbols})
    batch.put("silver", {s: {} for s in symbols})
    batch.put("reconcile", {"repaired": {}, "unresolved": {}, "errors": [],
                            "unconfirmed_market_dates": {}, "missing": 0})
    batch.put("freeze", {"digest": "candidate"})
    batch.put("quality_gate", {
        "issues": {"PARA": ["provider_agreement"]}, "unchecked": ["HNG", "IDC"],
        "freeze": batch.get("freeze"), "verdict": "failed", "candidates": dict.fromkeys(symbols, "new"),
    })
    assert batch.commit_snapshot()["approved"] == 1
    assert catalog.pin() == (batch.key, {"AAPL": "new"})
    assert catalog.resolve(engine, key=first)[1] == dict.fromkeys(symbols, "good")


def test_failed_benchmark_never_moves_head(env):
    engine, store = env
    first, _ = catalog.begin(engine, "good")
    symbols = ["^GSPC", "AAPL"]
    catalog.publish(engine, first, [member(s, "good") for s in symbols], {"symbols": symbols})
    batch = batch_flow.Batch(engine, store, "bad-index")
    batch.put("initialize", {"symbols": symbols, "active": symbols})
    batch.put("gold", {s: {"version": "bad"} for s in symbols})
    batch.put("silver", {s: {} for s in symbols})
    batch.put(
        "reconcile",
        {
            "repaired": {},
            "unresolved": {},
            "errors": [],
            "unconfirmed_market_dates": {},
            "missing": 0,
        },
    )
    batch.put("freeze", {"digest": "candidate"})
    batch.put(
        "quality_gate",
        {
            "issues": {"^GSPC": ["mismatch"]},
            "unchecked": [],
            "freeze": batch.get("freeze"),
            "verdict": "failed",
            "candidates": {s: "bad" for s in symbols},
        },
    )
    with pytest.raises(RuntimeError, match="benchmark quarantined"):
        batch.commit_snapshot()
    assert catalog.pin()[0] == first
    from app.services.snapshot_status import batches

    assert all(r["decision"] == "FAIL" for r in batches(batch.key)["members"])


def test_invalid_row_lands_but_cannot_enter_gold(env):
    _, store = env
    broken = make_ohlcv(8).assign(high=-1)
    with pytest.raises(DataValidationError):
        BronzeLayer(store).append(broken)
    assert len(store.list_objects("bronze", "_landing/")) == 2
    with pytest.raises(DataValidationError):
        contracts.validate_features(broken, "AAPL")
    assert not store.list_objects("gold", "_manifests/")


def test_sql_evidence_and_api(env):
    from datetime import date
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session

    from app.api.v1.endpoints.quality import router

    engine, _ = env
    key, _ = catalog.begin(engine, "prediction")
    catalog.publish(engine, key, [member("AAPL", "v")], {"symbols": ["AAPL"]})
    with Session(engine) as db:
        forecast = SimpleNamespace(
            id=3,
            data_version="v",
            symbol="AAPL",
            model_name="linear_regression",
            target_session=date(2026, 11, 30),
        )
        for kind in ("forecast", "forecast", "settlement"):
            catalog.record_evidence(db, forecast, kind, key, "v")
        db.commit()
        assert db.scalar(sa.select(sa.func.count()).select_from(catalog.evidence)) == 2
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    assert client.get("/quality/batches").json()["data"]["head"] == key
    assert client.get("/quality/batches?batch=invalid").status_code == 422
    assert (
        client.get("/quality/lineage", params={"batch": key, "symbol": "MSFT"}).status_code == 404
    )


def test_worker_quarantines_individual_errors(monkeypatch):
    from app.core.config import settings
    from scripts import run_scheduled_job as worker

    monkeypatch.setattr(settings, "storage_backend", "local")
    monkeypatch.setattr(worker, "setup_logging", lambda: None)
    monkeypatch.setattr(worker, "_log_line", lambda line: None)
    monkeypatch.setitem(worker.JOBS, "stage", lambda args: {"errors": 1, "items": 3})
    assert worker.main(["stage", "--stage", "silver"]) == 0
    monkeypatch.setitem(worker.JOBS, "stage", lambda args: {"status": "FAILED"})
    assert worker.main(["stage", "--stage", "commit_snapshot"]) == 1


def test_duplicate_receipts_are_idempotent_but_corrections_propagate(env):
    _, store = env
    bronze = BronzeLayer(store)
    now = pd.Timestamp.now(tz="UTC")
    data = make_ohlcv(30).assign(source="yahoo_http", ingestion_time=now - pd.Timedelta(hours=1))
    data.loc[29, "ingestion_time"] = data.timestamp.iloc[29]
    bronze.append(data)
    refreshed = data.assign(ingestion_time=now)

    def ingest(frame):
        return bronze.append(frame, landing=bronze.land(frame, {}))

    assert ingest(refreshed)["partition_versions"]
    rows = bronze.read("AAPL")
    assert rows.ingestion_time.iloc[0] == data.ingestion_time.iloc[0]
    assert rows.ingestion_time.iloc[-1] == now
    assert not ingest(refreshed)["partition_versions"]
    refreshed.loc[3, "volume"] += 10
    assert ingest(refreshed)["partition_versions"]
    assert bronze.read("AAPL").volume.iloc[3] == refreshed.volume.iloc[3]


def test_unmanaged_stage_stops_before_database_access(monkeypatch):
    monkeypatch.delenv("ANCHOR_CATALOG", raising=False)
    monkeypatch.setattr(catalog, "database", lambda: pytest.fail("unexpected SQL"))
    with pytest.raises(RuntimeError, match="ANCHOR_CATALOG"):
        batch_flow.execute("initialize")


def test_downstream_failure_and_retry_keep_published_snapshot(env, monkeypatch):
    from app.core.config import settings
    from app.services.snapshot_status import batches
    from scripts import run_scheduled_job as worker

    engine, _ = env
    key, _ = catalog.begin(engine, "published")
    catalog.publish(engine, key, [member("AAPL", "v1")], {"symbols": ["AAPL"]})
    monkeypatch.setenv("ANCHOR_PIN_RUN", "published")
    monkeypatch.setattr(settings, "storage_backend", "local")
    monkeypatch.setattr(worker, "setup_logging", lambda: None)
    monkeypatch.setattr(worker, "_log_line", lambda line: None)

    def fail(args):
        raise ConnectionError("temporary interruption")

    monkeypatch.setitem(worker.JOBS, "settle", fail)
    assert worker.main(["settle"]) == 1
    monkeypatch.setitem(worker.JOBS, "settle", lambda args: {"scored": 7})
    assert worker.main(["settle"]) == 0
    report = batches(key)
    assert report["batch"]["status"] == "SUCCESS"
    assert report["head"] == key
    assert [r["status"] for r in report["tasks"]] == ["FAILED", "SUCCESS"]
    assert report["tasks"][1]["metrics"]["scored"] == 7
    catalog.pin()[1].clear()
    assert catalog.pin() == (key, {"AAPL": "v1"})


def test_entire_ingest_group_retries_before_quarantine(env, monkeypatch):
    _, store = env
    monkeypatch.setattr(batch_flow, "get_storage_backend", lambda: store)
    monkeypatch.setenv("BATCH_RUN_ID", "provider-outage")
    monkeypatch.setattr(
        batch_flow.Batch, "ingest", lambda self, group: {"AAPL": {"error": "offline"}}
    )
    with pytest.raises(RuntimeError, match="Retry provider group"):
        batch_flow.execute("ingest_us")
    assert batch_flow.execute("ingest_us")["errors"] == 1
    assert catalog.pin() == (None, {})


def test_gate_attributes_all_failures_beyond_the_ui_limit():
    symbols = [f"M{i}" for i in range(80)]
    checks = {
        name: {"status": "passed", "offenders": [], "failed": 0, "warned": 0}
        for name in (
            "plausibility",
            "layer_agreement",
            "integrity",
            "freshness",
            "source_agreement",
            "forming_snapshots",
            "provider_agreement",
        )
    }
    checks["freshness"].update(
        status="warning",
        warned=80,
        offenders=symbols[:50],
        details={"stale_symbol_names": symbols[:60], "missing_symbol_names": symbols[60:]},
    )
    checks["integrity"].update(
        status="failed", failed=80, offenders=symbols[:50], details={"mismatched_symbols": symbols}
    )
    report = {"checks": checks, "verdict": "failed"}
    issues = batch_flow.public_errors(report)
    assert set(issues) == set(symbols)
    assert set(issues["M79"]) == {"freshness", "integrity"}
    checks["integrity"].pop("details")
    with pytest.raises(RuntimeError, match="Incomplete offender list"):
        batch_flow.public_errors(report)


def test_incremental_checkpoint_and_correction():
    history = make_ohlcv(250)
    market = make_ohlcv(250, seed=11)
    prior = contracts.compute(history.iloc[:34], market)[0]
    for n in [35, 111, 250]:
        updated, mode, since = contracts.compute(history.iloc[:n], market, prior)
        assert mode == "append"
        assert since == history.timestamp.iloc[len(prior) - 1].date()
        reference = contracts.compute(history.iloc[:n], market)[0]
        pd.testing.assert_frame_equal(updated, reference, check_exact=True)
        assert updated.attrs["wilder"] == reference.attrs["wilder"]
        prior = updated
    history.loc[12, "close"] *= 1.02
    corrected, mode, _ = contracts.compute(history, market, prior)
    assert mode == "full"
    pd.testing.assert_frame_equal(
        corrected, contracts.compute(history, market)[0], check_exact=True
    )


def test_contract_and_checkpoint_tamper():
    from app.lakehouse.gold_schema import describe, evolution, verify

    source = make_ohlcv(90)
    gold = contracts.compute(source, source)[0]
    schema = describe(gold)
    assert evolution(schema, describe(gold.assign(extra=1))) == "additive"
    assert evolution(schema, describe(gold.drop(columns="close"))) == "breaking"
    assert evolution(schema, describe(gold.astype({"close": "float32"}))) == "breaking"
    with pytest.raises(DataValidationError):
        verify(gold, dict(schema, sha256="modified"))
    details = dict(
        checksum=contracts.digest(gold),
        schema_hash=schema["sha256"],
        wilder=dict(gold.attrs["wilder"]),
    )
    contracts.verify_prior(gold, details)
    gold.attrs["wilder"]["gain"] += 1
    with pytest.raises(DataValidationError, match="checkpoint"):
        contracts.verify_prior(gold, details)
    del gold.attrs["contract"]
    assert contracts.compute(source, source, gold)[1] == "full"


def test_prior_allows_only_adjacent_json_floats_in_rsi_state():
    from math import inf, nextafter

    source = make_ohlcv(90)
    gold = contracts.compute(source, source)[0]
    state = gold.attrs["wilder"]
    details = dict(checksum=contracts.digest(gold), schema_hash=gold.attrs["contract"]["sha256"])
    original = state["loss"]
    for direction in (inf, -inf):
        adjacent = nextafter(original, direction)
        details["wilder"] = dict(state, loss=adjacent)
        contracts.verify_prior(gold, details)
        assert state["loss"] == original
        for broken in (nextafter(adjacent, direction), inf, float("nan"), None, str(original)):
            with pytest.raises(DataValidationError, match="checkpoint"):
                contracts.verify_prior(gold, dict(details, wilder=dict(state, loss=broken)))
    for change in ({"schema_hash": "other"}, {"wilder": {}}, {"checksum": "bad"}):
        with pytest.raises(DataValidationError):
            contracts.verify_prior(gold, {**details, **change})


def test_budget_per_attempt():
    from app.services.snapshot_status import timing

    now = catalog.utcnow()
    running = dict(stage="gold", seconds=None, started=now - pd.Timedelta(hours=2))
    assert timing(running, now)["over_budget"]
    assert not timing(dict(running, seconds=15), now)["over_budget"]
    assert timing(dict(running, stage="other"), now)["over_budget"] is None


def test_retention_inventory(env):
    from scripts.audit_retention import audit, quarantine

    engine, store = env
    batch = catalog.begin(engine, "retention")[0]
    catalog.publish(engine, batch, [member("AAPL", "v2")], {"symbols": ["AAPL"]})
    now = pd.Timestamp.now(tz="UTC")
    later = now + pd.Timedelta(days=31)
    shared = "_versions/v1/prices.parquet"
    orphan = "_versions/abandoned/prices.parquet"
    for key in [shared, orphan]:
        store.write_parquet("gold", key, make_ohlcv(5))
    assert audit(engine, store, later)["blocked"]
    store.write_json(
        "gold", "_manifests/v2/AAPL.json", dict(version="v2", partitions={"a": shared})
    )
    assert not audit(engine, store, now)["review_only"]
    assert audit(engine, store, later)["review_only"] == [orphan]
    assert store.exists("gold", orphan)
    plan = audit(engine, store, later)["plan_id"]
    with pytest.raises(ValueError, match="stale"):
        quarantine(engine, store, later, "wrong")
    assert quarantine(engine, store, later, plan) == 1
    assert not store.exists("gold", orphan)
    assert store.exists("gold", shared)
    saved = store.root / "_quarantine" / plan / orphan
    assert len(pd.read_parquet(saved)) == 5
    saved.rename(store._path("gold", orphan))
    catalog.begin(engine, "active")
    with pytest.raises(ValueError, match="Blocked"):
        quarantine(engine, store, later, plan)
    assert audit(engine, store, later)["blocked"]
    assert not audit(engine, store, later)["review_only"]


def test_minio_partition_identity():
    from types import SimpleNamespace
    from unittest.mock import Mock

    from app.lakehouse.minio_storage import MinioStorageBackend

    storage = object.__new__(MinioStorageBackend)
    storage.client = Mock()
    rows = [
        SimpleNamespace(object_name=k, size=12, etag="a")
        for k in ("symbol=A/x.parquet", "symbol=A/y.parquet", "symbol=A/meta.json")
    ]
    storage.client.list_objects.return_value = rows

    def token():
        return storage.parquet_fingerprint("silver", "symbol=A/")

    first = token()
    rows.reverse()
    rows[0].etag = "b"
    assert first and token() == first
    rows[-1].etag = "b"
    assert token() != first
    rows[-1].etag = None
    assert token() is None
    rows.pop()
    assert token() and token() != first


def test_versioned_quarantine_guard(env, monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import Mock

    from app.lakehouse.minio_storage import MinioStorageBackend
    from scripts import audit_retention

    engine, _ = env
    head = catalog.begin(engine, "published")[0]
    catalog.publish(engine, head, [member("AAPL", "v1")], {"symbols": ["AAPL"]})
    key = "_versions/abandoned/prices.parquet"
    storage = object.__new__(MinioStorageBackend)
    storage.client = client = Mock()
    monkeypatch.setattr(
        audit_retention,
        "audit",
        lambda *args: {"head": head, "blocked": False, "plan_id": "ok", "review_only": [key]},
    )
    args = (engine, storage, pd.Timestamp.now(tz="UTC"), "ok")
    client.get_bucket_versioning.return_value.status = "Suspended"
    with pytest.raises(ValueError, match="versioning"):
        audit_retention.quarantine(*args)
    client.get_bucket_versioning.return_value.status = "Enabled"
    client.stat_object.side_effect = [SimpleNamespace(version_id=v) for v in ("a", "b")]
    with pytest.raises(ValueError, match="changed"):
        audit_retention.quarantine(*args)
    client.remove_object.assert_not_called()
    client.stat_object.side_effect = None
    client.stat_object.return_value.version_id = "a"
    assert audit_retention.quarantine(*args) == 1
    client.remove_object.assert_called_once_with(storage._bucket("gold"), key)


def test_parquet_nulls_and_zero_volume():
    import numpy as np

    from app.lakehouse.storage_base import dataframe_to_parquet_bytes, parquet_bytes_to_dataframe

    data = make_ohlcv(80)
    data.loc[20:21, "volume"] = 0
    gold = contracts.compute(data, data)[0]
    assert gold.volume_change.iloc[20] == -1
    assert gold.volume_change.iloc[21:23].isna().all()
    contracts.validate_features(gold, "AAPL")
    gold.loc[0, "obv_change"] = -np.nan
    after = parquet_bytes_to_dataframe(dataframe_to_parquet_bytes(gold))
    assert contracts.digest(gold) == contracts.digest(after)
    after.loc[0, "obv_change"] = 0.0
    assert contracts.digest(gold) != contracts.digest(after)
