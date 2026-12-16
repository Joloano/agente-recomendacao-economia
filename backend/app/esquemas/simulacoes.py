"""Esquemas de simulações, recomendações ordenadas, feedback e resumo de encerramento."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.agente.dominio import Essencialidade, Recurso
from app.agente.simulacao import Resposta
from app.modelos.enums import RecursoSimulacao, StatusRecomendacao, StatusSimulacao


class SimulacaoCriacao(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recurso: RecursoSimulacao = Field(
        description="Recurso avaliado na simulação: energia, agua ou ambos"
    )


class FeedbackEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resposta: Resposta = Field(description="Decisão do morador: aceitar ou rejeitar")


class ResumoRecursoSaida(BaseModel):
    """Consumo, meta e economia calculada de um recurso (energia ou água)."""

    recurso: Recurso
    unidade: str = Field(description="kWh (energia) ou L (água)")
    consumo_inicial: Decimal
    consumo_estimado: Decimal
    meta_diaria: Decimal
    meta_atingida: bool
    economia_diaria: Decimal
    economia_mensal: Decimal = Field(description="Estimativa para 30 dias na unidade do recurso")
    economia_diaria_rs: Decimal
    economia_mensal_rs: Decimal = Field(description="Estimativa para 30 dias em R$")


class ContagemRecomendacoesSaida(BaseModel):
    aceitas: int
    rejeitadas: int
    pendentes: int
    total: int


class SimulacaoSaida(BaseModel):
    """Estado completo da simulação, com placar de recomendações e resumo por recurso."""

    id: uuid.UUID
    residencia_id: uuid.UUID
    recurso: RecursoSimulacao
    status: StatusSimulacao
    consumo_inicial_energia: Decimal | None
    consumo_estimado_energia: Decimal | None
    meta_energia_kwh_dia: Decimal | None
    consumo_inicial_agua: Decimal | None
    consumo_estimado_agua: Decimal | None
    meta_agua_litros_dia: Decimal | None
    contagem: ContagemRecomendacoesSaida
    resumo_energia: ResumoRecursoSaida | None
    resumo_agua: ResumoRecursoSaida | None
    economia_total_diaria_rs: Decimal
    economia_total_mensal_rs: Decimal
    criado_em: datetime
    atualizado_em: datetime
    encerrada_em: datetime | None


class NotasSaida(BaseModel):
    economia: Decimal
    conforto: Decimal
    flexibilidade: Decimal
    baixo_esforco: Decimal


class FeedbackSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    usuario_id: uuid.UUID | None
    resposta: Resposta
    consumo_antes: Decimal
    consumo_depois: Decimal
    registrado_em: datetime


class RecomendacaoSaida(BaseModel):
    id: uuid.UUID
    simulacao_id: uuid.UUID
    equipamento_id: uuid.UUID
    posicao: int
    status: StatusRecomendacao
    recurso: Recurso
    unidade: str = Field(description="kWh (energia) ou L (água)")
    equipamento_nome: str
    categoria_nome: str
    acao: str
    essencialidade: Essencialidade
    impacto_conforto_1a5: int
    flexibilidade_1a5: int
    esforco_1a5: int
    economia_diaria: Decimal = Field(description="kWh/dia (energia) ou L/dia (água)")
    economia_diaria_rs: Decimal
    economia_mensal_rs: Decimal
    notas: NotasSaida
    contribuicoes: NotasSaida
    utilidade: Decimal
    explicacao: str
    feedback: FeedbackSaida | None


class EquipamentoNaoRecomendadoSaida(BaseModel):
    equipamento_id: uuid.UUID
    equipamento_nome: str
    categoria_nome: str
    recurso: Recurso
    motivo: str
    explicacao: str


class ResultadoFeedbackSaida(BaseModel):
    """Retorno ao responder uma recomendação: o item atualizado e o novo estado da simulação."""

    recomendacao: RecomendacaoSaida
    simulacao: SimulacaoSaida
