"""Inventory by default. Quarantine reviewed orphan files during a writer freeze."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import pandas as pd
import sqlalchemy as sa

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.lakehouse import catalog
from app.lakehouse.storage_factory import get_storage_backend


def audit(engine, store, now):
    with engine.connect() as conn:
        head = catalog.current(conn)
        pending = conn.scalars(
            sa.select(catalog.batches.c.id).where(catalog.batches.c.status == "PROCESSING")
        ).all()
        required = {
            f"_manifests/{version}/{symbol}.json"
            for version, symbol in conn.execute(
                sa.select(catalog.members.c.version, catalog.members.c.symbol)
            )
            if version
        }
        evidence = set(conn.scalars(sa.select(catalog.evidence.c.version)))
    objects = store.object_times("gold", "")
    manifests = {p for p in objects if p.startswith("_manifests/") and p.endswith(".json")}
    versions = {p.split("/")[1] for p in manifests}
    missing = required - manifests
    missing.update(f"prediction:{v}" for v in evidence - versions)
    referenced = set()
    for path in objects:
        if (
            path in manifests
            or path.endswith("/_published.json")
            or (path.startswith("_committed/") and path.endswith(".json"))
        ):
            data = store.read_json("gold", path)
            if not data.get("partitions") or (
                path in manifests and data.get("version") != path.split("/")[1]
            ):
                raise ValueError(f"Invalid Gold manifest {path}")
            referenced.update(data["partitions"].values())
    missing.update(referenced - objects.keys())
    with engine.connect() as conn:
        changed = catalog.current(conn) != head
    blocked = bool(pending or missing or changed or not head)
    candidates = (
        []
        if blocked
        else sorted(
            path
            for path, stamp in objects.items()
            if path.startswith("_versions/")
            and path.endswith(".parquet")
            and path not in referenced
            and stamp < now - pd.Timedelta(days=30)
            and path.split("/")[1] not in versions | evidence
        )
    )
    plan = json.dumps([head, [(p, objects[p].isoformat()) for p in candidates]])
    return dict(
        plan_id=hashlib.sha256(plan.encode()).hexdigest() if candidates else None,
        head=head,
        dry_run=True,
        blocked=blocked,
        changed=changed,
        processing=pending,
        missing=sorted(missing),
        manifests=len(manifests),
        review_only=candidates,
    )


def quarantine(engine, store, now, plan_id):
    """Never purge data. On versioned MinIO, hide objects with reversible delete markers."""
    from app.lakehouse.local_storage import LocalStorageBackend
    from app.lakehouse.minio_storage import MinioStorageBackend

    with engine.begin() as conn:
        head = catalog.current(conn, lock=True)
        report = audit(engine, store, now)
        if (
            not plan_id
            or report["blocked"]
            or report["plan_id"] != plan_id
            or report["head"] != head
        ):
            raise ValueError("Blocked or stale plan. Repeat inventory.")
        local = isinstance(store, LocalStorageBackend)
        if not local:
            if not isinstance(store, MinioStorageBackend):
                raise ValueError("Unsupported storage")
            bucket = store._bucket("gold")
            if store.client.get_bucket_versioning(bucket).status != "Enabled":
                raise ValueError("MinIO versioning required for reversible quarantine")
        moves = []
        for key in report["review_only"]:
            if not re.fullmatch(r"_versions/[^/]+/.+\.parquet", key) or any(
                part in ("", ".", "..") or "\\" in part or ":" in part for part in key.split("/")
            ):
                raise ValueError("Unsafe object key")
            if local:
                root = store._path("gold", "").resolve()
                src = root / key
                dst = root.parent / "_quarantine" / plan_id / key
                if (
                    src.resolve() != src
                    or dst.resolve() != dst
                    or not src.is_file()
                    or dst.exists()
                    or dst.is_symlink()
                ):
                    raise ValueError("Unsafe quarantine path or destination already exists")
                moves.append((src, dst))
            else:
                obj = store.client.stat_object(bucket, key)
                if not obj.version_id or obj.version_id == "null":
                    raise ValueError("Cannot quarantine an unversioned object")
                moves.append((key, obj.version_id))
        for src, dst in moves:
            if local:
                dst.parent.mkdir(parents=True, exist_ok=True)
                src.rename(dst)
            else:
                if store.client.stat_object(bucket, src).version_id != dst:
                    raise ValueError("Object changed during quarantine")
                # No version_id: place a delete marker, retaining all object versions.
                store.client.remove_object(bucket, src)
            print(json.dumps({"quarantined": str(src), "restore_from": str(dst)}), flush=True)
        return len(moves)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--quarantine", metavar="PLAN_ID")
    parser.add_argument("--writers-paused", action="store_true")
    args = parser.parse_args()
    if not catalog.enabled():
        raise SystemExit("Requires ANCHOR_CATALOG=1")
    if args.quarantine:
        if not args.writers_paused:
            raise SystemExit("Pause writers first and confirm with --writers-paused")
        quarantine(
            catalog.database(), get_storage_backend(), pd.Timestamp.now(tz="UTC"), args.quarantine
        )
        sys.exit(0)
    report = audit(catalog.database(), get_storage_backend(), pd.Timestamp.now(tz="UTC"))
    print(json.dumps(report, indent=2))
    if report["blocked"]:
        sys.exit(1)
