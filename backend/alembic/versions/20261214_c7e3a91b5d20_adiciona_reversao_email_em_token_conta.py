"""adiciona reversao_email em token_conta

Revision ID: c7e3a91b5d20
Revises: 4e8a1b2c3d45
Create Date: 2026-12-14 00:15:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c7e3a91b5d20"
down_revision: str | None = "4e8a1b2c3d45"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("ck_token_conta_finalidade_token", "token_conta", type_="check")
    op.create_check_constraint(
        "ck_token_conta_finalidade_token",
        "token_conta",
        "finalidade IN ('verificacao_email', 'recuperacao_senha', 'reversao_email')",
    )


def downgrade() -> None:
    op.execute(sa.text("DELETE FROM token_conta WHERE finalidade = 'reversao_email'"))
    op.drop_constraint("ck_token_conta_finalidade_token", "token_conta", type_="check")
    op.create_check_constraint(
        "ck_token_conta_finalidade_token",
        "token_conta",
        "finalidade IN ('verificacao_email', 'recuperacao_senha')",
    )
