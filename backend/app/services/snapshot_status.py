"""Read-only observability over the publication transaction and immutable inputs."""

import sqlalchemy as sa

from app.lakehouse import catalog, gold_schema
from app.lakehouse.storage_factory import get_storage_backend

# Initial operational targets in seconds per attempt. Tune against recorded runs.
BUDGET = {
    "initialize": 60,
    "ingest_vn": 1800,
    "ingest_us": 1800,
    "ingest_international": 1800,
    "ingest_crypto": 900,
    "silver": 1800,
    "reconcile": 1800,
    "freeze": 120,
    "gold": 3600,
    "quality_gate": 1800,
    "commit_snapshot": 120,
    "universe_forecast": 3600,
    "global_forecast": 3600,
    "walk_forward": 7200,
    "settle": 900,
    "serving": 900,
}


def timing(task, now):
    budget = BUDGET.get(task["stage"])
    elapsed = task["seconds"]
    if elapsed is None:
        elapsed = max(0, (now - task["started"]).total_seconds())
    return {
        **task,
        "budget_seconds": budget,
        "elapsed_seconds": round(elapsed, 3),
        "over_budget": elapsed > budget if budget is not None else None,
    }


def batches(key=None):
    if not catalog.enabled():
        return {"enabled": False, "recent": []}
    b, m, t = catalog.batches, catalog.members, catalog.tasks
    with catalog.database().connect() as conn:
        head = catalog.current(conn)
        fields = [b.c.id, b.c.status, b.c.started, b.c.committed]
        recent = (
            conn.execute(sa.select(*fields).order_by(b.c.started.desc()).limit(20)).mappings().all()
        )
        response = {"enabled": True, "head": head, "recent": [dict(row) for row in recent]}
        if not recent:
            return response
        key = key or recent[0]["id"]
        batch = conn.execute(sa.select(b).where(b.c.id == key)).mappings().first()
        if not batch:
            raise LookupError("Unknown batch")
        summary = batch["summary"] or {}
        response["batch"] = {
            **dict(batch),
            "summary": {
                k: summary.get(k)
                for k in (
                    "approved",
                    "missing",
                    "repaired",
                    "freeze",
                    "gate",
                    "unconfirmed_dates",
                    "restored_from",
                )
            },
        }
        now = catalog.utcnow()
        response["tasks"] = [
            timing(row, now)
            for row in conn.execute(
                sa.select(t).where(t.c.batch == key).order_by(t.c.started, t.c.stage, t.c.attempt)
            ).mappings()
        ]
        response["members"] = []
        for row in conn.execute(
            sa.select(m).where(m.c.snapshot == key).order_by(m.c.symbol)
        ).mappings():
            details = row["details"]
            response["members"].append(
                {
                    "symbol": row["symbol"],
                    "decision": row["decision"],
                    "mode": details.get("mode"),
                    "watermark": details.get("watermark"),
                    "version": row["version"],
                    "rule_version": details.get("rule_version"),
                    "rows": details.get("rows"),
                    "expected": None if details.get("coverage_error") else details.get("expected"),
                    "consistent": details.get("consistent"),
                    **{name: (details.get("ingest") or {}).get(name)
                       for name in ("checked_count", "invalid", "duplicate_count", "updated_rows", "rejected")},
                    **{
                        k: details.get(k) or []
                        for k in ("issues", "warnings", "missing", "repaired", "no_trade")
                    },
                }
            )
    return response


def lineage(key, symbol):
    if not catalog.enabled():
        raise LookupError("Catalog disabled")
    m, e = catalog.members, catalog.evidence
    with catalog.database().connect() as conn:
        row = conn.execute(sa.select(m).filter_by(snapshot=key, symbol=symbol)).mappings().first()
        if not row:
            raise LookupError("Unknown batch member")
        details = row["details"]
        # Versions may be reused for many snapshots. Only show events from this batch.
        events = (
            conn.execute(
                sa.select(e)
                .filter_by(snapshot=key, version=row["version"])
                .order_by(e.c.prediction_id.desc())
                .limit(100)
            )
            .mappings()
            .all()
        )
    response = {k: row[k] for k in ("instrument", "version", "decision", "snapshot")}
    response.update(
        {
            k: details.get(k)
            for k in (
                "checksum",
                "benchmark",
                "carried_from",
                "sources",
                "rows",
                "watermark",
                "changed_since",
                "issues",
                "warnings",
                "missing",
                "repaired",
                "no_trade",
            )
        }
    )
    response["predictions"] = [dict(event) for event in events]
    ingest = details.get("ingest") or {}
    response["landing"] = ingest.get("landing")
    response["bronze_manifest"] = ingest.get("bronze_manifest")
    if row["version"]:
        store = get_storage_backend()
        manifest = store.read_json("gold", f"_manifests/{row['version']}/{symbol}.json")
        response["contract"] = manifest.get("contract")
        fields = (manifest.get("contract") or {}).get("fields", {})
        response["column_lineage"] = {
            name: refs for name, refs in gold_schema.LINEAGE.items() if name in fields
        }
        response["silver"] = manifest.get("silver_inputs") or {}
        response["benchmark_inputs"] = manifest.get("benchmark_inputs")
        response["bronze"] = {}
        for path in response["silver"].get("versions", []):
            inputs = store.read_json("silver", path).get("bronze_inputs", {})
            response["bronze"][path] = inputs
    return response
