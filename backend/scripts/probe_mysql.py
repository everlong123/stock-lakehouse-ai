"""Run real catalog transactions exclusively on session-local temporary tables."""

import json
import sys
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import sqlalchemy as sa

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings
from app.lakehouse import catalog


class Session:
    def __init__(self, conn):
        self.conn = conn

    @contextmanager
    def begin(self):
        with self.conn.begin():
            yield self.conn


class InjectedFailureError(Exception):
    pass


def probe(conn):
    temp = sa.MetaData()
    prefix = "probe_" + uuid4().hex[:12] + "_"
    tables = {}
    for name in ("head", "members", "batches"):
        table = getattr(catalog, name).to_metadata(temp, name=prefix + name)
        ddl = str(sa.schema.CreateTable(table).compile(dialect=conn.dialect)).strip()
        if not ddl.startswith("CREATE TABLE " + prefix):
            raise ValueError("Unexpected DDL")
        conn.exec_driver_sql(
            ddl.replace("CREATE TABLE", "CREATE TEMPORARY TABLE", 1) + " ENGINE=InnoDB"
        )
        tables[name] = table
    version = conn.exec_driver_sql("SELECT VERSION()").scalar_one()
    conn.execute(tables["head"].insert().values(id=1))
    conn.commit()
    db = Session(conn)
    summary = {"symbols": ["AAPL"]}

    def rows(v):
        return [dict(symbol="AAPL", decision="PASS", instrument="US:AAPL", details={}, version=v)]

    def interrupt(conn, cursor, statement, *args):
        if statement.startswith("UPDATE " + prefix + "head "):
            raise InjectedFailureError

    with patch.multiple(catalog, **tables):
        first, _ = catalog.begin(db, "initial")
        catalog.publish(db, first, rows("v1"), summary)
        target, _ = catalog.begin(db, "retry")
        stale, _ = catalog.begin(db, "rival")
        sa.event.listen(conn, "before_cursor_execute", interrupt)
        try:
            catalog.publish(db, target, rows("v2"), summary)
        except InjectedFailureError:
            pass
        else:
            raise RuntimeError("Fault was not injected")
        finally:
            sa.event.remove(conn, "before_cursor_execute", interrupt)
        with db.begin():
            count = conn.scalar(
                sa.select(sa.func.count()).select_from(catalog.members).filter_by(snapshot=target)
            )
            if catalog.current(conn) != first or count != 0:
                raise RuntimeError("Partial publish")
        for _ in range(2):
            catalog.publish(db, target, rows("v2"), summary)
        try:
            catalog.publish(db, stale, rows("v3"), summary)
        except RuntimeError as exc:
            if "Stale batch" not in str(exc):
                raise
        else:
            raise RuntimeError("Stale write accepted")
        with db.begin():
            if catalog.current(conn) != target or conn.execute(
                sa.select(catalog.members.c.version).filter_by(snapshot=target)
            ).scalars().all() != ["v2"]:
                raise RuntimeError("Unexpected final snapshot")
    return dict(
        mysql=version,
        scope="Single connection, temporary InnoDB tables, synthetic versions",
        rollback_before_head=True,
        retry=True,
        idempotent=True,
        stale_rejected=True,
    )


if __name__ == "__main__":
    engine = sa.create_engine(settings.sqlalchemy_url, poolclass=sa.pool.NullPool)
    with engine.connect() as conn:
        result = probe(conn)
    (Path(__file__).resolve().parents[2] / "docs/audits/mysql_probe.json").write_text(
        json.dumps(result, indent=2), encoding="utf8"
    )
    print(result)
