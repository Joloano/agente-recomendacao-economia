"""Casos de uso de residências e das preferências dos moradores.

Cliente só enxerga e altera as próprias residências (as alheias respondem 404);
admin enxerga todas e pode filtrar por dono.
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.dependencias import garantir_acesso
from app.core.erros import AcessoNegado, DadosRecusados
from app.esquemas.paginacao import ParametrosPagina
from app.esquemas.residencias import PreferenciaEntrada, ResidenciaAtualizacao, ResidenciaCriacao
from app.modelos import Papel, Preferencia, Residencia, Usuario

RECURSO = "Residência"


class DonoInvalido(DadosRecusados):
    """O admin indicou um dono que não existe."""


class ServicoResidencias:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def listar(
        self, solicitante: Usuario, pagina: ParametrosPagina, usuario_id: uuid.UUID | None = None
    ) -> tuple[Sequence[Residencia], int]:
        filtros = []
        if solicitante.papel is not Papel.ADMIN:
            # O filtro por dono é só do admin; para o cliente vale sempre ele mesmo.
            filtros.append(Residencia.usuario_id == solicitante.id)
        elif usuario_id is not None:
            filtros.append(Residencia.usuario_id == usuario_id)
        total = (
            self._sessao.scalar(select(func.count()).select_from(Residencia).where(*filtros)) or 0
        )
        itens = self._sessao.scalars(
            select(Residencia)
            .where(*filtros)
            .options(selectinload(Residencia.preferencia))
            .order_by(Residencia.criado_em.desc(), Residencia.id)
            .offset(pagina.deslocamento)
            .limit(pagina.tamanho)
        ).all()
        return itens, total

    def obter(self, solicitante: Usuario, residencia_id: uuid.UUID) -> Residencia:
        residencia = self._sessao.get(Residencia, residencia_id)
        garantir_acesso(solicitante, residencia.usuario_id if residencia else None, RECURSO)
        assert residencia is not None  # noqa: S101 - garantido por garantir_acesso
        return residencia

    def criar(self, solicitante: Usuario, dados: ResidenciaCriacao) -> Residencia:
        dono_id = dados.usuario_id or solicitante.id
        if dono_id != solicitante.id:
            if solicitante.papel is not Papel.ADMIN:
                raise AcessoNegado("Você só pode cadastrar residências para a sua conta.")
            if self._sessao.get(Usuario, dono_id) is None:
                raise DonoInvalido("O usuário indicado como dono não existe.")
        residencia = Residencia(usuario_id=dono_id, **dados.model_dump(exclude={"usuario_id"}))
        self._sessao.add(residencia)
        self._sessao.commit()
        self._sessao.refresh(residencia)
        return residencia

    def atualizar(
        self, solicitante: Usuario, residencia_id: uuid.UUID, dados: ResidenciaAtualizacao
    ) -> Residencia:
        residencia = self.obter(solicitante, residencia_id)
        for campo, valor in dados.model_dump(exclude_unset=True).items():
            setattr(residencia, campo, valor)
        self._sessao.commit()
        self._sessao.refresh(residencia)
        return residencia

    def excluir(self, solicitante: Usuario, residencia_id: uuid.UUID) -> None:
        """Exclusão definitiva: o banco apaga em cascata preferência, equipamentos,
        simulações, recomendações e feedbacks da residência."""
        self._sessao.delete(self.obter(solicitante, residencia_id))
        self._sessao.commit()

    def definir_preferencias(
        self, solicitante: Usuario, residencia_id: uuid.UUID, dados: PreferenciaEntrada
    ) -> Residencia:
        """Cria ou substitui os pesos da residência (PUT idempotente)."""
        residencia = self.obter(solicitante, residencia_id)
        valores = dados.model_dump()
        if residencia.preferencia is None:
            residencia.preferencia = Preferencia(**valores)
        else:
            for campo, valor in valores.items():
                setattr(residencia.preferencia, campo, valor)
        self._sessao.commit()
        self._sessao.refresh(residencia)
        return residencia
