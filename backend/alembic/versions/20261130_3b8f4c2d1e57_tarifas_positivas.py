"""tarifas da residência maiores que zero

Revision ID: 3b8f4c2d1e57
Revises: 7d3a1b6e9c42
Create Date: 2026-11-30 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3b8f4c2d1e57"
down_revision: str | Sequence[str] | None = "7d3a1b6e9c42"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Antes da API de residências (#30) não havia como cadastrar tarifa zero pela aplicação;
    # se houver alguma linha assim, a migração para com uma mensagem clara.
    invalidas = op.get_bind().scalar(
        sa.text(
            "SELECT count(*) FROM residencia "
            "WHERE tarifa_energia_rs_kwh <= 0 OR tarifa_agua_rs_m3 <= 0"
        )
    )
    if invalidas:
        raise RuntimeError(
            f"{invalidas} residência(s) com tarifa menor ou igual a zero. Corrija essas "
            "tarifas antes de aplicar esta migração."
        )
    op.drop_constraint(op.f("ck_residencia_tarifas_nao_negativas"), "residencia", type_="check")
    op.create_check_constraint(
        op.f("ck_residencia_tarifas_positivas"),
        "residencia",
        "tarifa_energia_rs_kwh > 0 AND tarifa_agua_rs_m3 > 0",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_residencia_tarifas_positivas"), "residencia", type_="check")
    op.create_check_constraint(
        op.f("ck_residencia_tarifas_nao_negativas"),
        "residencia",
        "tarifa_energia_rs_kwh >= 0 AND tarifa_agua_rs_m3 >= 0",
    )
