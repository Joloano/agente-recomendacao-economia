"""adiciona arquivada_em em categoria

Revision ID: 4e8a1b2c3d45
Revises: 9a4d7c1e2f83
Create Date: 2026-12-13 23:25:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "4e8a1b2c3d45"
down_revision: str | None = "9a4d7c1e2f83"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "categoria",
        sa.Column("arquivada_em", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("categoria", "arquivada_em")
