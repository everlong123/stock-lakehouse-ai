"""Scope new conversation rows to their originating browser."""

from alembic import op
import sqlalchemy as sa

revision = "0010_chat_owner"
down_revision = "0009_prediction_data_version"
branch_labels = None
depends_on = None


# Thêm cột vào bảng table.
def upgrade() -> None:
    # MySQL may commit the column before an interrupted index creation.
    table = "agent_conversations"
    index = "ix_agent_conversations_owner_hash"
    inspector = None if op.get_context().as_sql else sa.inspect(op.get_bind())
    if inspector is None or "owner_hash" not in {col["name"] for col in inspector.get_columns(table)}:
        op.add_column(table, sa.Column("owner_hash", sa.String(64), nullable=True))
    if inspector is None or index not in {idx["name"] for idx in inspector.get_indexes(table)}:
        op.create_index(index, table, ["owner_hash"])


# Bỏ cột khỏi bảng 'agent_conversations'.
def downgrade() -> None:
    op.drop_index("ix_agent_conversations_owner_hash", table_name="agent_conversations")
    op.drop_column("agent_conversations", "owner_hash")
