"""Versioned EOD snapshots and prediction evidence."""

import sqlalchemy as sa
from sqlalchemy.dialects.mysql import DATETIME

from alembic import op

revision = "0012_lake_catalog"
down_revision = "0011_agent_feedback"
branch_labels = None
depends_on = None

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


def upgrade():
    bind = op.get_bind()
    online = not op.get_context().as_sql
    for table in metadata.sorted_tables:
        table.create(bind, checkfirst=online)
    if not online or not bind.scalar(sa.select(head.c.id).where(head.c.id == 1)):
        op.bulk_insert(head, [{"id": 1}])


def downgrade():
    for table in reversed(metadata.sorted_tables):
        table.drop(op.get_bind(), checkfirst=not op.get_context().as_sql)
