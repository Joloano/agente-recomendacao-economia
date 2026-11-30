"""Regras de acesso compartilhadas pelos serviços (sem depender da camada HTTP)."""

import uuid

from app.core.erros import NaoEncontrado
from app.modelos import Papel, Usuario


def garantir_acesso(usuario: Usuario, dono_id: uuid.UUID | None, recurso: str) -> None:
    """Cliente só acessa o que é seu; admin acessa tudo.

    Para quem não é dono, responde 404 (e não 403) para não revelar que o recurso existe.
    """
    if usuario.papel is Papel.ADMIN or (dono_id is not None and dono_id == usuario.id):
        return
    raise NaoEncontrado(f"{recurso} não encontrado(a).")
