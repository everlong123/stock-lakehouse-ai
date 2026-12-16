"""Link published forecasts to their immutable Gold input."""

from alembic import op
import sqlalchemy as sa

revision = "0009_prediction_data_version"
down_revision = "0008_prediction_precision"
branch_labels = None
depends_on = None


# Thêm cột vào bảng 'predictions'.
def upgrade() -> None:
    op.add_column("predictions", sa.Column("data_version", sa.String(64), nullable=True))


# Bỏ cột khỏi bảng 'predictions'.
def downgrade() -> None:
    op.drop_column("predictions", "data_version")
