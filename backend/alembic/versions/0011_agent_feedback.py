"""Lưu phản hồi ngay trên lượt chat và tách báo cáo hằng ngày khỏi lịch sử."""

import sqlalchemy as sa

from alembic import op

revision = "0011_agent_feedback"
down_revision = "0010_chat_owner"
branch_labels = None
depends_on = None

TABLE = "agent_conversations"
INDEX = "ix_agent_conversations_feedback_at"
COLUMNS = {"feedback": sa.String(4), "feedback_reason": sa.String(24),
           "feedback_at": sa.DateTime(), "selected_symbol": sa.String(32)}


def upgrade():
    # MySQL có thể đã tạo một phần cột nếu lần chạy trước bị ngắt.
    inspector = None if op.get_context().as_sql else sa.inspect(op.get_bind())
    existing = {col["name"] for col in inspector.get_columns(TABLE)} if inspector else set()
    for name, kind in COLUMNS.items():
        if name not in existing:
            op.add_column(TABLE, sa.Column(name, kind, nullable=True))
    if not inspector or INDEX not in {idx["name"] for idx in inspector.get_indexes(TABLE)}:
        op.create_index(INDEX, TABLE, ["feedback_at"])
    if not inspector or not inspector.has_table("agent_quality_daily"):
        op.create_table("agent_quality_daily", sa.Column("day", sa.Date(), primary_key=True),
                        sa.Column("metrics", sa.JSON(), nullable=False))


def downgrade():
    # Chỉ gỡ phần đánh giá, giữ lại nội dung hội thoại cũ.
    op.drop_table("agent_quality_daily")
    op.drop_index(INDEX, table_name=TABLE)
    for name in reversed(COLUMNS):
        op.drop_column(TABLE, name)
