"""Casos de uso das categorias de ação (só admin; leitura liberada a quem está logado).

Categoria em uso (por qualquer equipamento, inclusive os removidos com `removido_em`, que
seguem no histórico) não pode trocar de recurso (409), e ao ser excluída via DELETE
passa a ser arquivada (`arquivada_em`) em vez de apagada fisicamente.
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import ColumnElement, exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.agente.dominio import Recurso
from app.core.banco import nome_constraint
from app.core.erros import Conflito, NaoEncontrado
from app.esquemas.equipamentos import CategoriaAtualizacao, CategoriaCriacao
from app.esquemas.paginacao import ParametrosPagina
from app.modelos import Categoria, Equipamento

MENSAGEM_NAO_ENCONTRADA = "Categoria não encontrada."
MENSAGEM_DUPLICADA = "Já existe uma categoria com esse nome para esse recurso."
MENSAGEM_EM_USO = "A categoria está em uso por equipamentos e não pode ser excluída."
MENSAGEM_RECURSO_EM_USO = "A categoria está em uso por equipamentos e não pode trocar de recurso."
UQ_NOME = "uq_categoria_nome_recurso"
FK_EQUIPAMENTO = "fk_equipamento_categoria_mesmo_recurso"


class ServicoCategorias:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def listar(
        self,
        pagina: ParametrosPagina,
        recurso: Recurso | None = None,
        *,
        incluir_arquivadas: bool = False,
    ) -> tuple[Sequence[Categoria], int]:
        filtros: list[ColumnElement[bool]] = []
        if not incluir_arquivadas:
            filtros.append(Categoria.arquivada_em.is_(None))
        if recurso is not None:
            filtros.append(Categoria.recurso == recurso)
        total = (
            self._sessao.scalar(select(func.count()).select_from(Categoria).where(*filtros)) or 0
        )
        itens = self._sessao.scalars(
            select(Categoria)
            .where(*filtros)
            .order_by(Categoria.recurso, Categoria.nome, Categoria.id)
            .offset(pagina.deslocamento)
            .limit(pagina.tamanho)
        ).all()
        return itens, total

    def obter(self, categoria_id: uuid.UUID) -> Categoria:
        categoria = self._sessao.get(Categoria, categoria_id)
        if categoria is None:
            raise NaoEncontrado(MENSAGEM_NAO_ENCONTRADA)
        return categoria

    def criar(self, dados: CategoriaCriacao) -> Categoria:
        categoria = Categoria(**dados.model_dump())
        self._sessao.add(categoria)
        self._confirmar()
        self._sessao.refresh(categoria)
        return categoria

    def atualizar(self, categoria_id: uuid.UUID, dados: CategoriaAtualizacao) -> Categoria:
        categoria = self.obter(categoria_id)
        mudancas = dados.model_dump(exclude_unset=True)
        if mudancas.get("recurso", categoria.recurso) != categoria.recurso and self._em_uso(
            categoria.id
        ):
            raise Conflito(MENSAGEM_RECURSO_EM_USO)
        for campo, valor in mudancas.items():
            setattr(categoria, campo, valor)
        # Unicidade de nome+recurso, ou um equipamento ligado no meio do caminho (FK composta).
        self._confirmar(em_uso=MENSAGEM_RECURSO_EM_USO)
        self._sessao.refresh(categoria)
        return categoria

    def excluir(self, categoria_id: uuid.UUID) -> None:
        categoria = self.obter(categoria_id)
        if self._em_uso(categoria.id):
            self._arquivar(categoria)
            return
        self._sessao.delete(categoria)
        try:
            self._sessao.commit()
        except IntegrityError as erro:
            self._sessao.rollback()
            if nome_constraint(erro) == FK_EQUIPAMENTO:
                self._arquivar(self.obter(categoria_id))
                return
            raise
        except StaleDataError as erro:
            self._sessao.rollback()
            raise NaoEncontrado(MENSAGEM_NAO_ENCONTRADA) from erro

    def _arquivar(self, categoria: Categoria) -> None:
        if categoria.arquivada_em is None:
            categoria.arquivada_em = datetime.now(UTC)
            self._confirmar()

    def desarquivar(self, categoria_id: uuid.UUID) -> Categoria:
        categoria = self.obter(categoria_id)
        if categoria.arquivada_em is not None:
            categoria.arquivada_em = None
            self._confirmar()
            self._sessao.refresh(categoria)
        return categoria

    def _em_uso(self, categoria_id: uuid.UUID) -> bool:
        return bool(
            self._sessao.scalar(select(exists().where(Equipamento.categoria_id == categoria_id)))
        )

    def _confirmar(self, *, em_uso: str = MENSAGEM_EM_USO) -> None:
        """409 por constraint (nome repetido; FK de equipamento que passou a usá-la);
        404 se outra requisição apagou a categoria; outras violações sobem (bug → 500)."""
        try:
            self._sessao.commit()
        except IntegrityError as erro:
            self._sessao.rollback()
            constraint = nome_constraint(erro)
            if constraint == UQ_NOME:
                raise Conflito(MENSAGEM_DUPLICADA) from erro
            if constraint == FK_EQUIPAMENTO:
                raise Conflito(em_uso) from erro
            raise
        except StaleDataError as erro:
            self._sessao.rollback()
            raise NaoEncontrado(MENSAGEM_NAO_ENCONTRADA) from erro
