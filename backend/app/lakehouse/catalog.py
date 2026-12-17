"""SQL publication boundary. Object writes never move the visible snapshot."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from functools import lru_cache
from hashlib import sha256

import sqlalchemy as sa
from sqlalchemy.dialects.mysql import DATETIME

metadata = sa.MetaData()
head = sa.Table(
    "lake_head",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("snapshot", sa.String(64)),
)
batches = sa.Table(
    "lake_batches",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("run_id", sa.String(250), nullable=False),
    sa.Column("parent", sa.String(64)),
    sa.Column("started", sa.DateTime, nullable=False),
    sa.Column("committed", sa.DateTime().with_variant(DATETIME(fsp=6), "mysql"), index=True),
    sa.Column("status", sa.String(24), nullable=False),
    sa.Column("summary", sa.JSON),
)
members = sa.Table(
    "lake_members",
    metadata,
    sa.Column("snapshot", sa.String(64), primary_key=True),
    sa.Column("symbol", sa.String(32), primary_key=True),
    sa.Column("instrument", sa.String(64), nullable=False),
    sa.Column("version", sa.String(64), index=True),
    sa.Column("decision", sa.String(16), nullable=False),
    sa.Column("details", sa.JSON, nullable=False),
)
sa.Index("ix_lake_members_symbol_snapshot", members.c.symbol, members.c.snapshot)
tasks = sa.Table(
    "lake_tasks",
    metadata,
    sa.Column("batch", sa.String(64), primary_key=True),
    sa.Column("stage", sa.String(32), primary_key=True),
    sa.Column("attempt", sa.Integer, primary_key=True),
    sa.Column("started", sa.DateTime, nullable=False),
    sa.Column("status", sa.String(16), nullable=False),
    sa.Column("seconds", sa.Float),
    sa.Column("metrics", sa.JSON),
)
evidence = sa.Table(
    "lake_prediction_evidence",
    metadata,
    sa.Column("prediction_id", sa.Integer, primary_key=True),
    sa.Column("kind", sa.String(16), primary_key=True),
    sa.Column("snapshot", sa.String(64), primary_key=True),
    sa.Column("version", sa.String(64), nullable=False, index=True),
    sa.Column("details", sa.JSON, nullable=False),
)


def utcnow():
    return datetime.now(UTC).replace(tzinfo=None)


def enabled():
    return os.environ.get("ANCHOR_CATALOG") == "1"


def batch_id(run_id):
    return sha256(run_id.encode()).hexdigest()


def database():
    from app.database.session import get_engine

    return get_engine()


def current(conn, *, lock=False):
    query = sa.select(head.c.snapshot).where(head.c.id == 1)
    return conn.execute(query.with_for_update() if lock else query).scalar_one()


def begin(engine, run_id):
    key = batch_id(run_id)
    with engine.begin() as conn:
        parent = current(conn, lock=True)
        row = conn.execute(sa.select(batches).where(batches.c.id == key)).mappings().first()
        if row is None:
            conn.execute(
                batches.insert().values(
                    id=key, parent=parent, started=utcnow(), status="PROCESSING", run_id=run_id
                )
            )
        else:
            parent = row["parent"]
    return key, parent


def publish(engine, key, rows, summary):
    """Compare-and-swap the head in the same transaction as the complete membership."""
    approved = [r for r in rows if r["decision"] in ("PASS", "WARNING")]
    if any(r["decision"] not in {"PASS", "WARNING", "FAIL"} for r in rows):
        raise ValueError("Unknown quality decision")
    expected = set(summary["symbols"])
    if len(rows) != len(expected) or {r["symbol"] for r in rows} != expected:
        raise ValueError("Incomplete snapshot membership")
    if any(not r["version"] for r in approved):
        raise ValueError("Missing Gold version")
    with engine.begin() as conn:
        parent = current(conn, lock=True)
        row = conn.execute(sa.select(batches).where(batches.c.id == key)).mappings().one()
        if row["committed"]:
            return row["status"]
        if row["parent"] != parent:
            raise RuntimeError("Stale batch. Rebase from the latest published snapshot.")
        conn.execute(members.delete().where(members.c.snapshot == key))
        for offset in range(0, len(rows), 50):
            conn.execute(
                members.insert(), [dict(r, snapshot=key) for r in rows[offset : offset + 50]]
            )
        status = "SUCCESS" if len(approved) == len(rows) else "PARTIAL_SUCCESS"
        if not approved:
            status = "FAILED"
        conn.execute(
            batches.update()
            .where(batches.c.id == key)
            .values(status=status, summary=summary, committed=utcnow() if approved else None)
        )
        if approved:
            previous = head.c.snapshot == parent
            changed = conn.execute(
                head.update().where(head.c.id == 1, previous).values(snapshot=key)
            )
            if changed.rowcount != 1:
                raise RuntimeError("Concurrent snapshot publication")
    return status


def resolve(engine=None, *, cutoff=None, key=None):
    """A scheduled task pins its own batch. Historical callers can request an earlier cutoff."""
    with (engine or database()).connect() as conn:
        if key is None and cutoff is None:
            key = current(conn)
        if cutoff is not None:
            query = sa.select(batches.c.id).where(batches.c.committed <= cutoff)
            if key:
                query = query.where(batches.c.id == key)
            key = conn.scalar(
                query.order_by(batches.c.committed.desc(), batches.c.started.desc()).limit(1)
            )
        if not key:
            return None, {}
        versions = dict(
            conn.execute(
                sa.select(members.c.symbol, members.c.version)
                .join(batches, batches.c.id == members.c.snapshot)
                .where(
                    members.c.snapshot == key,
                    batches.c.committed.is_not(None),
                    members.c.decision.in_(("PASS", "WARNING")),
                )
            ).all()
        )
        if not versions:
            raise RuntimeError("No approved snapshot for requested batch")
        return key, versions


@lru_cache(maxsize=8)
def _approved(engine, key):
    # Only committed memberships are immutable. Always look up the current head.
    return resolve(engine, key=key)[1]


def pin():
    if not enabled():
        return None, {}
    run = os.getenv("ANCHOR_PIN_RUN")
    engine = database()
    if run:
        key = batch_id(run)
    else:
        with engine.connect() as conn:
            key = current(conn)
    return (key, _approved(engine, key).copy()) if key else (None, {})


def record_evidence(session, prediction, kind, snapshot, version, **details):
    if not snapshot:
        return
    if not version:
        raise ValueError("Missing version for prediction evidence")
    if kind == "forecast" and prediction.data_version != version:
        raise ValueError("Forecast input mismatch")
    details.update(
        symbol=prediction.symbol,
        model_name=prediction.model_name,
        target=prediction.target_session.isoformat(),
    )
    identity = dict(prediction_id=prediction.id, kind=kind, snapshot=snapshot)
    exists = sa.select(evidence.c.version).filter_by(**identity)
    if session.scalar(exists) is None:
        session.execute(evidence.insert().values(**identity, version=version, details=details))
