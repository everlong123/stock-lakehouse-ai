"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

# revision identifiers, used by Alembic.
# Alembic nhận diện migration hiện tại qua revision và tìm migration liền trước qua down_revision.
revision: str = ${repr(up_revision)}
down_revision: Union[str, None] = ${repr(down_revision)}
branch_labels: Union[str, Sequence[str], None] = ${repr(branch_labels)}
depends_on: Union[str, Sequence[str], None] = ${repr(depends_on)}


# Alembic chèn các thao tác thay đổi lược đồ khi nâng cấp vào phần thân hàm.
def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


# Alembic chèn các thao tác hoàn tác lược đồ để trở về revision trước đó.
def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
