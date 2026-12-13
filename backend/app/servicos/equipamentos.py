"""Casos de uso dos equipamentos de uma residência (energia e água).

- Acesso: o da residência (cliente só as suas, alheias respondem 404; admin todas).
- Energia exige `potencia_kw` e recusa `vazao_litros_min`; água o contrário.
- A categoria precisa ser do mesmo recurso do equipamento (o banco garante com FK composta).
- `consumo_diario_estimado` é sempre calculado aqui (núcleo do agente); nunca vem do cliente.
- Exclusão é lógica (`removido_em`): recomendações e simulações antigas apontam para o
  equipamento (FK sem cascata), então o histórico de economia continua íntegro.
  Equipamentos removidos somem da API (listagem e leitura respondem como inexistentes).
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.agente.consumo import consumo_diario_estimado
from app.agente.dominio import Recurso
from app.core.banco import nome_constraint
from app.core.erros import CampoRecusado, NaoEncontrado
from app.esquemas.equipamentos import EquipamentoAtualizacao, EquipamentoCriacao
from app.esquemas.paginacao import ParametrosPagina
from app.modelos import Categoria, Equipamento, Residencia, Usuario
from app.servicos.residencias import MENSAGEM_NAO_ENCONTRADA as RESIDENCIA_NAO_ENCONTRADA
from app.servicos.residencias import ServicoResidencias

MENSAGEM_NAO_ENCONTRADO = "Equipamento não encontrado."
MENSAGEM_CATEGORIA_INVALIDA = "A categoria não existe ou é de outro recurso."
MENSAGEM_TROCA_SEM_CATEGORIA = "Ao trocar o recurso, envie também uma categoria_id do novo recurso."
MENSAGEM_ECONOMIA_MAIOR = "A economia potencial não pode ser maior que o consumo diário estimado."
MENSAGEM_CONSUMO_ABAIXO = (
    "O novo consumo ficou abaixo da economia cadastrada; envie uma economia menor junto."
)
FK_CATEGORIA = "fk_equipamento_categoria_mesmo_recurso"
FK_RESIDENCIA = "fk_equipamento_residencia_id_residencia"
MEDIDA = {Recurso.ENERGIA: "potencia_kw", Recurso.AGUA: "vazao_litros_min"}
NOME_RECURSO = {Recurso.ENERGIA: "Energia", Recurso.AGUA: "Água"}


def validar_estado(estado: dict[str, Any]) -> None:
    """Regras que cruzam campos; levanta CampoRecusado (422 no formato padrão)."""
    recurso: Recurso = estado["recurso"]
    exigido = MEDIDA[recurso]
    (recusado,) = set(MEDIDA.values()) - {exigido}
    if estado.get(exigido) is None:
        raise CampoRecusado(exigido, f"{NOME_RECURSO[recurso]} exige {exigido}.")
    if estado.get(recusado) is not None:
        raise CampoRecusado(recusado, f"{NOME_RECURSO[recurso]} não aceita {recusado}.")


class ServicoEquipamentos:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def listar(
        self, solicitante: Usuario, residencia_id: uuid.UUID, pagina: ParametrosPagina
    ) -> tuple[Sequence[Equipamento], int]:
        self._residencia(solicitante, residencia_id)
        filtros = (Equipamento.residencia_id == residencia_id, Equipamento.removido_em.is_(None))
        total = (
            self._sessao.scalar(select(func.count()).select_from(Equipamento).where(*filtros)) or 0
        )
        itens = self._sessao.scalars(
            select(Equipamento)
            .where(*filtros)
            .order_by(Equipamento.criado_em, Equipamento.id)
            .offset(pagina.deslocamento)
            .limit(pagina.tamanho)
        ).all()
        return itens, total

    def obter(
        self,
        solicitante: Usuario,
        residencia_id: uuid.UUID,
        equipamento_id: uuid.UUID,
        *,
        para_alterar: bool = False,
    ) -> Equipamento:
        """`para_alterar` trava a linha (FOR UPDATE) e relê do banco: um PATCH/DELETE que
        espera outro DELETE concorrente vê o `removido_em` gravado e responde 404."""
        self._residencia(solicitante, residencia_id)
        consulta = select(Equipamento).where(
            Equipamento.id == equipamento_id,
            Equipamento.residencia_id == residencia_id,
            Equipamento.removido_em.is_(None),
        )
        if para_alterar:
            consulta = consulta.with_for_update().execution_options(populate_existing=True)
        equipamento = self._sessao.scalar(consulta)
        if equipamento is None:
            raise NaoEncontrado(MENSAGEM_NAO_ENCONTRADO)
        return equipamento

    def criar(
        self, solicitante: Usuario, residencia_id: uuid.UUID, dados: EquipamentoCriacao
    ) -> Equipamento:
        residencia = self._residencia(solicitante, residencia_id)
        estado = dados.model_dump()
        self._validar(estado)
        equipamento = Equipamento(
            residencia_id=residencia.id,
            consumo_diario_estimado=self._consumo(estado),
            **estado,
        )
        self._sessao.add(equipamento)
        self._confirmar()
        self._sessao.refresh(equipamento)
        return equipamento

    def atualizar(
        self,
        solicitante: Usuario,
        residencia_id: uuid.UUID,
        equipamento_id: uuid.UUID,
        dados: EquipamentoAtualizacao,
    ) -> Equipamento:
        equipamento = self.obter(solicitante, residencia_id, equipamento_id, para_alterar=True)
        mudancas = dados.model_dump(exclude_unset=True)
        novo_recurso = mudancas.get("recurso", equipamento.recurso)
        if novo_recurso != equipamento.recurso:
            if "categoria_id" not in mudancas:
                raise CampoRecusado("categoria_id", MENSAGEM_TROCA_SEM_CATEGORIA)
            # Ao trocar de recurso, a medida antiga cai sozinha se não foi enviada.
            mudancas.setdefault(MEDIDA[equipamento.recurso], None)
        estado = {
            campo: getattr(equipamento, campo) for campo in EquipamentoCriacao.model_fields
        } | mudancas
        self._validar(
            estado,
            economia_enviada="economia_potencial" in mudancas,
            categoria_atual_id=equipamento.categoria_id,
        )
        for campo, valor in mudancas.items():
            setattr(equipamento, campo, valor)
        equipamento.consumo_diario_estimado = self._consumo(estado)
        self._confirmar()
        self._sessao.refresh(equipamento)
        return equipamento

    def excluir(
        self, solicitante: Usuario, residencia_id: uuid.UUID, equipamento_id: uuid.UUID
    ) -> None:
        """Exclusão lógica: preserva recomendações e simulações que citam o equipamento."""
        equipamento = self.obter(solicitante, residencia_id, equipamento_id, para_alterar=True)
        equipamento.removido_em = datetime.now(UTC)
        self._confirmar()

    # ---------- apoio ----------
    def _residencia(self, solicitante: Usuario, residencia_id: uuid.UUID) -> Residencia:
        return ServicoResidencias(self._sessao).obter(solicitante, residencia_id)

    def _validar(
        self,
        estado: dict[str, Any],
        *,
        economia_enviada: bool = True,
        categoria_atual_id: uuid.UUID | None = None,
    ) -> None:
        validar_estado(estado)
        categoria = self._sessao.get(Categoria, estado["categoria_id"])
        if categoria is None or categoria.recurso is not estado["recurso"]:
            raise CampoRecusado("categoria_id", MENSAGEM_CATEGORIA_INVALIDA)
        if categoria.arquivada_em is not None and categoria.id != categoria_atual_id:
            raise CampoRecusado("categoria_id", MENSAGEM_CATEGORIA_INVALIDA)
        if estado["economia_potencial"] > self._consumo(estado):
            mensagem = MENSAGEM_ECONOMIA_MAIOR if economia_enviada else MENSAGEM_CONSUMO_ABAIXO
            raise CampoRecusado("economia_potencial", mensagem)

    @staticmethod
    def _consumo(estado: dict[str, Any]) -> Decimal:
        return consumo_diario_estimado(
            estado["recurso"],
            estado["horas_uso_diario"],
            potencia_kw=estado.get("potencia_kw"),
            vazao_litros_min=estado.get("vazao_litros_min"),
        )

    def _confirmar(self) -> None:
        """Converte corridas com outras requisições em 404/422 (nunca 500).

        - StaleDataError: o equipamento (ou a residência, em cascata) sumiu → 404.
        - IntegrityError, pela constraint: FK da residência (excluída) → 404; FK composta
          da categoria (apagada ou trocou de recurso no meio) → 422 em `categoria_id`.
          Qualquer outra violação é bug e sobe (500).
        """
        try:
            self._sessao.commit()
        except StaleDataError as erro:
            self._sessao.rollback()
            raise NaoEncontrado(MENSAGEM_NAO_ENCONTRADO) from erro
        except IntegrityError as erro:
            self._sessao.rollback()
            constraint = nome_constraint(erro)
            if constraint == FK_RESIDENCIA:
                raise NaoEncontrado(RESIDENCIA_NAO_ENCONTRADA) from erro
            if constraint == FK_CATEGORIA:
                raise CampoRecusado("categoria_id", MENSAGEM_CATEGORIA_INVALIDA) from erro
            raise
