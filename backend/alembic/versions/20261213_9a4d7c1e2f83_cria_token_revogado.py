"""cria token_revogado (logout revoga o JWT)

Revision ID: 9a4d7c1e2f83
Revises: 3b8f4c2d1e57
Create Date: 2026-12-13 23:20:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9a4d7c1e2f83"
down_revision: str | Sequence[str] | None = "3b8f4c2d1e57"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "token_revogado",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("jti", sa.String(length=64), nullable=False),
        sa.Column("expira_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "revogado_em",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_token_revogado")),
        sa.UniqueConstraint("jti", name=op.f("uq_token_revogado_jti")),
    )
    op.create_index(
        op.f("ix_token_revogado_expira_em"), "token_revogado", ["expira_em"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_token_revogado_expira_em"), table_name="token_revogado")
    op.drop_table("token_revogado")
