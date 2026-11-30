"""Casos de uso de residências e das preferências dos moradores.

Cliente só enxerga e altera as próprias residências (as alheias respondem 404);
admin enxerga todas e pode filtrar por dono.
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.orm.exc import StaleDataError

from app.core.erros import AcessoNegado, CampoRecusado, NaoEncontrado
from app.esquemas.paginacao import ParametrosPagina
from app.esquemas.residencias import PreferenciaEntrada, ResidenciaAtualizacao, ResidenciaCriacao
from app.modelos import Papel, Preferencia, Residencia, Usuario
from app.servicos.autorizacao import garantir_acesso

RECURSO = "Residência"
MENSAGEM_NAO_ENCONTRADA = f"{RECURSO} não encontrado(a)."
MENSAGEM_DONO_INVALIDO = "O usuário indicado como dono não existe ou está inativo."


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
            dono = self._sessao.get(Usuario, dono_id)
            if dono is None or not dono.ativo:
                raise CampoRecusado("usuario_id", MENSAGEM_DONO_INVALIDO)
        residencia = Residencia(usuario_id=dono_id, **dados.model_dump(exclude={"usuario_id"}))
        self._sessao.add(residencia)
        try:
            self._sessao.commit()
        except IntegrityError as erro:
            # O dono foi excluído entre a checagem e o INSERT (FK violada).
            self._sessao.rollback()
            raise CampoRecusado("usuario_id", MENSAGEM_DONO_INVALIDO) from erro
        self._sessao.refresh(residencia)
        return residencia

    def atualizar(
        self, solicitante: Usuario, residencia_id: uuid.UUID, dados: ResidenciaAtualizacao
    ) -> Residencia:
        residencia = self.obter(solicitante, residencia_id)
        for campo, valor in dados.model_dump(exclude_unset=True).items():
            setattr(residencia, campo, valor)
        self._confirmar_ou_404(StaleDataError)
        self._sessao.refresh(residencia)
        return residencia

    def excluir(self, solicitante: Usuario, residencia_id: uuid.UUID) -> None:
        """Exclusão definitiva: o banco apaga em cascata preferência, equipamentos,
        simulações, recomendações e feedbacks da residência."""
        self._sessao.delete(self.obter(solicitante, residencia_id))
        self._confirmar_ou_404(StaleDataError)

    def definir_preferencias(
        self, solicitante: Usuario, residencia_id: uuid.UUID, dados: PreferenciaEntrada
    ) -> Residencia:
        """Cria ou substitui os pesos (PUT idempotente).

        Upsert atômico no banco: dois PUTs simultâneos não colidem na unicidade de
        `residencia_id`; o último a gravar vale.
        """
        try:
            dados.validar_soma()
        except ValueError as erro:
            raise CampoRecusado("preferencia", str(erro)) from erro
        residencia = self.obter(solicitante, residencia_id)
        valores = dados.model_dump()
        comando = insert(Preferencia).values(
            id=uuid.uuid4(), residencia_id=residencia.id, **valores
        )
        comando = comando.on_conflict_do_update(
            index_elements=[Preferencia.residencia_id],
            set_={**valores, "atualizado_em": func.clock_timestamp()},
        )
        self._sessao.execute(comando)
        # A residência sumiu no meio do caminho: a FK da preferência é violada.
        self._confirmar_ou_404(IntegrityError)
        self._sessao.refresh(residencia, ["preferencia"])
        if residencia.preferencia is not None:
            self._sessao.refresh(residencia.preferencia)
        return residencia

    def _confirmar_ou_404(self, erro_esperado: type[Exception]) -> None:
        """Confirma; se a residência foi excluída por outra requisição, responde 404."""
        try:
            self._sessao.commit()
        except erro_esperado as erro:
            self._sessao.rollback()
            raise NaoEncontrado(MENSAGEM_NAO_ENCONTRADA) from erro
