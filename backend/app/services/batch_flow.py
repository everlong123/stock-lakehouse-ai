"""Restartable EOD stages. Data goes to object storage, only decisions go to SQL."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from time import monotonic, sleep

import pandas as pd
import sqlalchemy as sa

from app.core.constants import CRYPTO_PAIRS
from app.data_sources.factory import get_data_provider
from app.lakehouse import catalog, contracts, frame_cache
from app.lakehouse.bronze import BronzeLayer, symbol_prefix
from app.lakehouse.gold import GoldLayer
from app.lakehouse.market_hours import market_for_symbol
from app.lakehouse.silver import SilverLayer
from app.lakehouse.storage_factory import get_storage_backend
from app.pipelines.orchestrator import transform_to_silver
from app.services.auto_refresh import AutoRefreshService, _memory_headroom_ok, refresh_symbols
from app.services.publication_quality import validate_publication_input
from app.services.session_repair import repair_sessions

GROUPS = ("vn", "us", "international", "crypto")
STAGES = (
    "initialize",
    *("ingest_" + group for group in GROUPS),
    "silver",
    "reconcile",
    "freeze",
    "gold",
    "quality_gate",
    "commit_snapshot",
)


def group_of(symbol):
    venue = market_for_symbol(symbol)
    return venue.lower() if venue in {"US", "VN", "CRYPTO"} else "international"


def public_errors(report):
    """Never infer a pass from a truncated offender list or a missing check."""
    issues = {}
    required = {
        "plausibility",
        "layer_agreement",
        "integrity",
        "freshness",
        "source_agreement",
        "forming_snapshots",
        "provider_agreement",
    }
    if (
        report["verdict"] not in {"passed", "warning", "failed"}
        or not required <= report["checks"].keys()
    ):
        raise RuntimeError("Cannot validate batch")
    for name, check in report["checks"].items():
        if check["status"] not in {"passed", "warning", "failed"}:
            raise RuntimeError(f"Unavailable quality check: {name}")
        if (check.get("details") or {}).get("unreadable_symbols"):
            raise RuntimeError(f"Unreadable partitions during {name}")
        if check["status"] != "failed" and not (name == "freshness" and check.get("warned")):
            continue
        details = check.get("details") or {}
        offenders = details.get("mismatched_symbols") or check["offenders"]
        if name == "freshness" and "stale_symbol_names" in details:
            offenders = details["stale_symbol_names"] + details["missing_symbol_names"]
        if not offenders or len(set(offenders)) < (
            check["warned"] if name == "freshness" else check["failed"]
        ):
            raise RuntimeError(f"Incomplete offender list: {name}")
        for symbol in offenders:
            issues.setdefault(symbol, []).append(name)
    if report["verdict"] == "failed" and not issues:
        raise RuntimeError("Unattributed quality failure")
    return issues


RULE_VERSION = "daily-publication-v1"


def data_error(info):
    return info.get("error_type") in {"DataValidationError", "ValueError", "TypeError", "KeyError"} or info.get("reason") == "provider returned empty frame"


def stage_counts(stage, result):
    """Count observed rows. Skipped or unmeasured work is not a zero error rate."""
    if stage.startswith("ingest_"):
        fields = ("received_rows", "new_rows", "updated_rows", "rejected", "filtered_rows", "duplicates")
    elif stage == "silver":
        fields = ("silver_input", "silver_rows", "invalid", "duplicate_count")
    elif stage == "gold":
        fields = ("gold_input", "rows", "unconfirmed")
    else:
        return {}
    counts = {}
    for name in fields:
        values = [item[name] for item in result.values() if item.get(name) is not None]
        if values:
            counts[name] = sum(values)
    counts["retries"] = sum(bool(item.get("retried")) for item in result.values())
    counts["data_errors"] = sum(bool(item.get("error")) and data_error(item) for item in result.values())
    return counts


class CandidateStore:
    """Expose immutable candidate keys under logical partition names to the existing gate."""

    def __init__(self, storage, versions):
        self.storage = storage
        self.versions = versions
        self.keys = {}
        for symbol, version in versions.items():
            manifest = storage.read_json("gold", f"_manifests/{version}/{symbol}.json")
            self.keys.update(manifest["partitions"])

    def list_objects(self, layer, prefix):
        if layer == "gold":
            return [key for key in self.keys if key.startswith(prefix)]
        return self.storage.list_objects(layer, prefix)

    def read_parquet(self, layer, key):
        return self.storage.read_parquet(layer, self.keys[key] if layer == "gold" else key)

    def read_json(self, layer, key):
        return self.storage.read_json(layer, key)


class Batch:
    def __init__(self, engine, storage, run_id):
        self.engine, self.store = engine, storage
        self.key, self.parent = catalog.begin(engine, run_id)
        self.prefix = f"_batches/{self.key}/"

    def get(self, stage):
        return self.store.read_json("gold", self.prefix + stage + ".json")

    def put(self, stage, payload):
        self.store.write_json(
            "gold", self.prefix + stage + ".json", json.loads(json.dumps(payload, default=str))
        )

    def initialize(self):
        now = datetime.now(UTC)
        symbols = sorted(set(refresh_symbols()))
        if "^GSPC" not in symbols:
            raise ValueError("Batch requires the benchmark ^GSPC")
        # Weekend batches refresh crypto, retaining other committed members.
        weekend = now.weekday() >= 5 and self.parent is not None
        active = [s for s in symbols if not weekend or s in CRYPTO_PAIRS]
        return {
            "symbols": symbols,
            "active": active,
            "as_of": now.isoformat(),
            "lookback": 90 if now.weekday() == 0 and now.hour < 12 else 7,
        }

    def parallel(self, symbols, work, workers=3):
        def safe(symbol):
            try:
                return work(symbol)
            except Exception as exc:
                return {"error_type": type(exc).__name__, "error": f"{type(exc).__name__}: {str(exc)[:240]}"}

        with ThreadPoolExecutor(max_workers=workers) as pool:
            return dict(zip(symbols, pool.map(safe, symbols), strict=True))

    def ingest(self, group):
        plan = self.get("initialize")
        symbols = [s for s in plan["active"] if group_of(s) == group]
        if not symbols:
            return {}
        service, provider, bronze = (
            AutoRefreshService(),
            get_data_provider(),
            BronzeLayer(self.store),
        )
        now = datetime.fromisoformat(plan["as_of"])

        def fetch(symbol):
            result = service._refresh_symbol(
                bronze,
                provider,
                symbol,
                now,
                self.key,
                by_session=True,
                recheck_days=plan["lookback"] if plan["lookback"] > 7 else None,
            )
            if result.get("error") and not data_error(result):
                sleep(1)
                retry = service._refresh_symbol(
                    bronze,
                    provider,
                    symbol,
                    now,
                    self.key,
                    by_session=True,
                    recheck_days=plan["lookback"] if plan["lookback"] > 7 else None,
                )
                retry["retried"] = True
                return retry
            return result

        return self.parallel(symbols, fetch, 5)

    def silver(self):
        inputs = {}
        for group in GROUPS:
            inputs.update(self.get("ingest_" + group))

        def rebuild(symbol):
            info = inputs[symbol]
            if info.get("error"):
                return info
            # A previous task may have died after the Bronze PUT. A changed
            # lineage marker, not just a non-zero row count, invalidates Silver.
            lineage = self.store.read_json("bronze", f"symbol={symbol}/_lineage.json")
            marker = f"symbol={symbol}/_quality.json"
            previous = (
                self.store.read_json("silver", marker)
                if self.store.exists("silver", marker)
                else {}
            )
            sources = previous.get("bronze_inputs", {}).get("versions", [])
            paths = [p["current"] for p in lineage.get("partition_versions", {}).values()]
            if paths and set(paths).issubset(sources) and not info.get("bronze_changed"):
                return {**info, "reused": True}
            if not _memory_headroom_ok():
                raise MemoryError("Insufficient memory for Silver")
            since = pd.Timestamp(info["from"]).date() if previous and info.get("from") else None
            result = transform_to_silver(symbol, changed_since=since)
            quality = result["quality"]
            if quality["quality_status"] != "passed":
                raise ValueError(
                    f"Silver quality gate rejected {symbol}: {quality.get('quality_status')}"
                )
            return {
                **info,
                "silver_at": datetime.now(UTC).isoformat(),
                "silver_input": quality["source_count"],
                "checked_count": quality.get("checked_count"),
                "duplicate_count": quality.get("duplicate_count"),
                "quarantine": quality.get("quarantine"),
                "silver_rows": quality["record_count"],
                "invalid": quality["error_count"],
            }

        return self.parallel(list(inputs), rebuild)

    def reconcile(self):
        plan = self.get("initialize")
        end = pd.Timestamp(plan["as_of"]).date()
        return repair_sessions(
            plan["active"],
            end - timedelta(days=plan["lookback"] - 1),
            end,
            apply=True,
            silver_only=True,
            run_id=self.key,
        )

    def freeze(self):
        cutoff = pd.Timestamp.now(tz="UTC")
        if self.parent and "^GSPC" not in self.get("initialize")["active"]:
            with self.engine.connect() as conn:
                summary = conn.scalar(
                    sa.select(catalog.batches.c.summary).filter_by(id=self.parent)
                )
            return {**summary["freeze"], "cutoff": cutoff.isoformat()}
        bench = contracts.confirmed(SilverLayer(self.store).read("^GSPC"), "^GSPC", cutoff)
        checksum = contracts.digest(bench)
        path = self.prefix + "benchmark-" + checksum + ".parquet"
        self.store.write_parquet("gold", path, bench)
        return {"path": path, "digest": checksum, "cutoff": cutoff.isoformat()}

    def gold(self):
        plan, reference = self.get("initialize"), self.get("freeze")
        bench = self.store.read_parquet("gold", reference["path"])
        if contracts.digest(bench) != reference["digest"]:
            raise ValueError("Benchmark changed after freeze")
        cutoff = pd.Timestamp(reference["cutoff"])
        layer = GoldLayer(self.store)
        previous = catalog.resolve(self.engine, key=self.parent)[1] if self.parent else {}
        silver = SilverLayer(self.store)
        active = set(plan["active"])
        carried = {}
        if self.parent:
            with self.engine.connect() as conn:
                carried = dict(
                    conn.execute(
                        sa.select(catalog.members.c.symbol, catalog.members.c.details).where(
                            catalog.members.c.snapshot == self.parent,
                            catalog.members.c.decision.in_(("PASS", "WARNING")),
                        )
                    ).all()
                )

        def build(symbol):
            if symbol not in active:
                return {
                    **carried.get(symbol, {}),
                    "version": previous.get(symbol),
                    "mode": "carry",
                    "carried_from": self.parent,
                    "benchmark": reference["digest"],
                }
            if not _memory_headroom_ok():
                raise MemoryError("Insufficient memory for Gold")
            token = getattr(self.store, "parquet_fingerprint", None)
            prefix = symbol_prefix(symbol)
            fingerprint = token("silver", prefix) if token else None
            prior = carried.get(symbol, {})
            old = layer.read_version(symbol, previous[symbol]) if symbol in previous else None
            if old is not None:
                contracts.verify_prior(old, prior)
            # Only cache an entirely settled input. An unchanged forming bar
            # can become eligible just because the cutoff has advanced.
            shortcut = bool(
                old is not None
                and fingerprint
                and prior.get("silver_token") == fingerprint
                and prior.get("benchmark") == reference["digest"]
                and prior.get("verified_at")
                and pd.Timestamp(prior["verified_at"]) <= cutoff
                and prior.get("feature_revision") == contracts.FEATURE_REVISION
            )
            if shortcut:
                result, mode, since = old, "reuse", None
                inputs, sources = prior["silver"], prior["sources"]
            else:
                if token:
                    frame_cache.invalidate_cached("silver", symbol)
                raw = silver.read(symbol)
                source = contracts.confirmed(raw, symbol, cutoff)
                baseline = (
                    old if prior.get("feature_revision") == contracts.FEATURE_REVISION else None
                )
                result, mode, since = contracts.compute(source, bench, baseline)
                inputs = result.attrs["silver_inputs"]
                sources = sorted(source.source.unique().tolist())
            contracts.validate_features(result, symbol)
            if mode == "reuse":
                version = previous[symbol]
            else:
                version = layer.write(result, changed_since=since, run_id=self.key, candidate=True)[
                    "data_version"
                ]
            check = old if mode == "reuse" else layer.read_version(symbol, version)
            checksum = prior["checksum"] if shortcut else contracts.digest(result)
            if check.attrs.get("wilder") != result.attrs.get("wilder"):
                raise ValueError("Indicator checkpoint mismatch")
            if (prior["checksum"] if mode == "reuse" else contracts.digest(check)) != checksum:
                raise ValueError("Gold read-back checksum mismatch")
            validate_publication_input(symbol, check, self.store, cutoff=cutoff)
            if fingerprint and fingerprint != token("silver", prefix):
                raise ValueError("Silver changed during Gold validation")
            return {
                "silver_token": fingerprint if shortcut or len(source) == len(raw) else None,
                "verified_at": cutoff.isoformat(),
                "gold_at": datetime.now(UTC).isoformat(),
                "gold_input": None if shortcut else len(raw),
                "unconfirmed": None if shortcut else len(raw) - len(source),
                "feature_revision": contracts.FEATURE_REVISION,
                "skipped_silver_history": shortcut,
                "version": version,
                "mode": mode,
                "checksum": checksum,
                "wilder": check.attrs.get("wilder"),
                "schema_hash": check.attrs["contract"]["sha256"],
                "rows": len(result),
                "watermark": result.timestamp.iloc[-1].isoformat(),
                "changed_since": since,
                "silver": inputs,
                "benchmark": reference["digest"],
                "sources": sources,
            }

        return self.parallel(plan["symbols"], build, workers=2)

    def quality_gate(self):
        from app.services.quality_gate_service import run_and_persist

        gold = self.get("gold")
        versions = {s: data["version"] for s, data in gold.items() if data.get("version")}
        if not versions:
            raise RuntimeError("No Gold candidates")
        report = run_and_persist(storage=CandidateStore(self.store, versions))
        issues = public_errors(report)
        if not issues.keys() <= versions.keys():
            raise RuntimeError("Quality failure outside the candidate set")
        return {
            "issues": issues,
            "verdict": report["verdict"],
            "unchecked": report["checks"]["provider_agreement"]["details"].get(
                "unverified_symbols", []
            ),
            "candidates": versions,
            "freeze": self.get("freeze"),
        }

    def commit_snapshot(self):
        plan, gold, gate = self.get("initialize"), self.get("gold"), self.get("quality_gate")
        repair, silver = self.get("reconcile"), self.get("silver")
        if gate["freeze"] != self.get("freeze"):
            raise ValueError("Benchmark was replaced after validation")
        versions = {s: data["version"] for s, data in gold.items() if data.get("version")}
        if versions != gate["candidates"]:
            raise ValueError("Candidates changed after validation")
        members = []
        errors = {r["symbol"] for r in repair["errors"]}
        for symbol in plan["symbols"]:
            inputs, output = silver.get(symbol, {}), gold[symbol]
            issues = list(gate["issues"].get(symbol, []))
            if symbol in repair["unresolved"] or symbol in errors:
                issues.append("session_gap")
            if inputs.get("error") or inputs.get("rejected"):
                issues.append("ingest_or_silver")
            if not output.get("version"):
                issues.append("no_valid_version")
            warnings = list(output.get("warnings", []))
            if inputs.get("reason") == "provider returned empty frame":
                issues.append("empty_response")
            if symbol in gate["unchecked"]:
                issues.append("provider_unavailable")
            if inputs.get("invalid"):
                # A symbol with quarantined OHLCV rows has incomplete history.
                # Keep Bronze and the quarantine evidence, but do not publish
                # a candidate snapshot for that symbol.
                issues.append("rejected_silver_rows")
            details = {
                **output,
                "issues": issues,
                "rule_version": RULE_VERSION,
                "expected": repair.get("expected", {}).get(symbol),
                "consistent": True if output.get("version") and not output.get("carried_from") else None,
                "coverage_error": symbol in errors,
                "warnings": warnings,
                "ingest": inputs or output.get("ingest", {}),
                "repaired": repair["repaired"].get(symbol, []),
                "missing": repair["unresolved"].get(symbol, []),
                "no_trade": repair.get("no_trade", {}).get(symbol, []),
            }
            decision = "FAIL" if issues else ("WARNING" if warnings else "PASS")
            members.append(
                dict(
                    symbol=symbol,
                    instrument=contracts.instrument(symbol),
                    version=output.get("version"),
                    decision=decision,
                    details=details,
                )
            )
        if any(r["symbol"] == "^GSPC" and r["decision"] == "FAIL" for r in members):
            for row in members:
                row["decision"] = "FAIL"
                row["details"]["issues"].append("benchmark_quarantined")
        summary = {
            "symbols": plan["symbols"],
            "freeze": gate["freeze"],
            "gate": gate["verdict"],
            "approved": sum(r["decision"] != "FAIL" for r in members),
            "repaired": sum(map(len, repair["repaired"].values())),
            "missing": repair["missing"],
            "no_trade": sum(map(len, repair.get("no_trade", {}).values())),
            "unconfirmed_dates": repair["unconfirmed_market_dates"],
        }
        status = catalog.publish(self.engine, self.key, members, summary)
        if status == "FAILED":
            raise RuntimeError("No publishable members or benchmark quarantined")
        return {"snapshot": self.key, "status": status, "approved": summary["approved"]}


def _start_task(conn, key, stage):
    table = catalog.tasks
    attempt = 1 + (
        conn.scalar(
            sa.select(sa.func.max(table.c.attempt)).where(
                table.c.batch == key, table.c.stage == stage
            )
        )
        or 0
    )
    identity = dict(batch=key, stage=stage, attempt=attempt)
    conn.execute(table.insert().values(**identity, status="RUNNING", started=catalog.utcnow()))
    return identity


def start_consumer(stage):
    """A consumer attempt cannot change the status of an already published snapshot."""
    key, _ = catalog.pin()
    if not key:
        raise RuntimeError("Missing committed snapshot for consumer")
    engine = catalog.database()
    with engine.begin() as conn:
        conn.execute(
            sa.select(catalog.batches.c.id).filter_by(id=key).with_for_update()
        ).scalar_one()
        return _start_task(conn, key, stage.replace("-", "_"))


def finish_consumer(identity, success, seconds, metrics):
    with catalog.database().begin() as conn:
        conn.execute(
            catalog.tasks.update()
            .filter_by(**identity)
            .values(
                status="SUCCESS" if success else "FAILED",
                seconds=round(seconds, 3),
                metrics=metrics,
            )
        )


def execute(stage):
    if stage not in STAGES:
        raise ValueError(stage)
    if not catalog.enabled():
        raise RuntimeError("Managed stages require ANCHOR_CATALOG=1")
    batch = Batch(catalog.database(), get_storage_backend(), os.environ["BATCH_RUN_ID"])
    table = catalog.tasks
    started = monotonic()
    with batch.engine.begin() as conn:
        row = (
            conn.execute(
                sa.select(catalog.batches)
                .where(catalog.batches.c.id == batch.key)
                .with_for_update()
            )
            .mappings()
            .one()
        )
        if row["committed"]:
            return {"status": row["status"], "snapshot": batch.key}
        if catalog.current(conn) != batch.parent:
            raise RuntimeError("Superseded batch")
        identity = _start_task(conn, batch.key, stage)
        conn.execute(
            catalog.batches.update()
            .where(catalog.batches.c.id == batch.key)
            .values(status="PROCESSING")
        )
    metrics = {}
    status = "FAILED"
    try:
        result = batch.ingest(stage[7:]) if stage.startswith("ingest_") else getattr(batch, stage)()
        batch.put(stage, result)
        errors = sum(isinstance(r, dict) and bool(r.get("error")) for r in result.values())
        metrics = {"items": len(result), "errors": errors, **stage_counts(stage, result)}
        if (
            stage.startswith("ingest_")
            and result
            and errors == len(result)
            and metrics["data_errors"] < errors
            and identity["attempt"] == 1
        ):
            raise RuntimeError(f"Retry provider group: {stage}")
        if result and errors == len(result) and stage in {"silver", "gold"}:
            raise RuntimeError(f"All symbols failed during {stage}")
        status = "PARTIAL_SUCCESS" if errors else "SUCCESS"
        return {"stage": stage, "batch": batch.key, **metrics}
    except Exception as exc:
        metrics["exception"] = type(exc).__name__
        raise
    finally:
        with batch.engine.begin() as conn:
            if status == "FAILED":
                conn.execute(
                    catalog.batches.update()
                    .where(catalog.batches.c.id == batch.key, catalog.batches.c.committed.is_(None))
                    .values(status="FAILED")
                )
            conn.execute(
                table.update()
                .filter_by(**identity)
                .values(status=status, metrics=metrics, seconds=round(monotonic() - started, 3))
            )
