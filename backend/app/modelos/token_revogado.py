from datetime import datetime

from sqlalchemy import String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.modelos.base import Base, ComId


class TokenRevogado(ComId, Base):
    """Lista de `jti` de JWTs encerrados explicitamente via `POST /auth/sair` (#149).

    As linhas expiradas são removidas periodicamente quando novos logouts acontecem.
    """

    __tablename__ = "token_revogado"

    jti: Mapped[str] = mapped_column(String(64), unique=True)
    expira_em: Mapped[datetime] = mapped_column(index=True)
    revogado_em: Mapped[datetime] = mapped_column(server_default=func.now())
