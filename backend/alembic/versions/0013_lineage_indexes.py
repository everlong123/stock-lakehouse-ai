"""Cover per-symbol publication and forecast version lookups."""

from alembic import op

revision = "0013_lineage_indexes"
down_revision = "0012_lake_catalog"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index("ix_lake_members_symbol_snapshot", "lake_members", ["symbol", "snapshot"])
    op.create_index("ix_predictions_symbol_version", "predictions", ["symbol", "data_version"])


def downgrade():
    op.drop_index("ix_predictions_symbol_version", table_name="predictions")
    op.drop_index("ix_lake_members_symbol_snapshot", table_name="lake_members")
