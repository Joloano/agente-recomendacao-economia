import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencias import SessaoDep, UsuarioDep
from app.esquemas.paginacao import Pagina, ParametrosPagina, parametros_pagina
from app.esquemas.simulacoes import (
    EquipamentoNaoRecomendadoSaida,
    FeedbackEntrada,
    RecomendacaoSaida,
    ResultadoFeedbackSaida,
    SimulacaoCriacao,
    SimulacaoSaida,
)
from app.modelos.enums import StatusRecomendacao
from app.servicos.simulacoes import ServicoSimulacoes

por_residencia = APIRouter(prefix="/residencias/{residencia_id}/simulacoes", tags=["Simulações"])
simulacoes = APIRouter(prefix="/simulacoes", tags=["Simulações"])
recomendacoes = APIRouter(prefix="/recomendacoes", tags=["Simulações"])

RESPOSTAS_BASE: dict[int | str, dict[str, Any]] = {
    401: {"description": "Não autenticado"},
    404: {"description": "Recurso não encontrado (ou de outro cliente)"},
    422: {"description": "Dados inválidos"},
}


@por_residencia.post(
    "",
    response_model=SimulacaoSaida,
    status_code=status.HTTP_201_CREATED,
    summary="Inicia uma simulação para a residência (energia, agua ou ambos)",
    responses={
        **RESPOSTAS_BASE,
        409: {"description": "Já existe uma simulação ativa para esta residência"},
    },
)
def criar_simulacao(
    residencia_id: uuid.UUID, dados: SimulacaoCriacao, usuario: UsuarioDep, sessao: SessaoDep
) -> SimulacaoSaida:
    return ServicoSimulacoes(sessao).criar(usuario, residencia_id, dados)


@por_residencia.get(
    "",
    response_model=Pagina[SimulacaoSaida],
    summary="Histórico paginado de simulações da residência",
    responses=RESPOSTAS_BASE,
)
def listar_simulacoes(
    residencia_id: uuid.UUID,
    usuario: UsuarioDep,
    sessao: SessaoDep,
    pagina: Annotated[ParametrosPagina, Depends(parametros_pagina)],
) -> Pagina[SimulacaoSaida]:
    itens, total = ServicoSimulacoes(sessao).listar_por_residencia(usuario, residencia_id, pagina)
    return Pagina(itens=itens, total=total, pagina=pagina.pagina, tamanho=pagina.tamanho)


@simulacoes.get(
    "/{simulacao_id}",
    response_model=SimulacaoSaida,
    summary="Estado atual da simulação (consumo, metas, contagem e economia estimada)",
    responses=RESPOSTAS_BASE,
)
def obter_simulacao(
    simulacao_id: uuid.UUID, usuario: UsuarioDep, sessao: SessaoDep
) -> SimulacaoSaida:
    return ServicoSimulacoes(sessao).obter(usuario, simulacao_id)


@simulacoes.get(
    "/{simulacao_id}/recomendacoes",
    response_model=list[RecomendacaoSaida],
    summary="Recomendações ordenadas por utilidade, com notas e economia em kWh/L e R$",
    responses=RESPOSTAS_BASE,
)
def listar_recomendacoes(
    simulacao_id: uuid.UUID,
    usuario: UsuarioDep,
    sessao: SessaoDep,
    status_filtro: Annotated[
        StatusRecomendacao | None,
        Query(alias="status", description="Filtra por status (pendente, aceita ou rejeitada)"),
    ] = None,
) -> list[RecomendacaoSaida]:
    return ServicoSimulacoes(sessao).listar_recomendacoes(usuario, simulacao_id, status_filtro)


@simulacoes.get(
    "/{simulacao_id}/nao-recomendados",
    response_model=list[EquipamentoNaoRecomendadoSaida],
    summary="Equipamentos ativos da residência fora das recomendações, com o motivo",
    responses=RESPOSTAS_BASE,
)
def listar_nao_recomendados(
    simulacao_id: uuid.UUID, usuario: UsuarioDep, sessao: SessaoDep
) -> list[EquipamentoNaoRecomendadoSaida]:
    return ServicoSimulacoes(sessao).listar_nao_recomendados(usuario, simulacao_id)


@simulacoes.post(
    "/{simulacao_id}/encerrar",
    response_model=SimulacaoSaida,
    summary="Encerra a simulação ativa e devolve o resumo de economia por dia e por mês",
    responses={
        **RESPOSTAS_BASE,
        409: {"description": "A simulação já está encerrada"},
    },
)
def encerrar_simulacao(
    simulacao_id: uuid.UUID, usuario: UsuarioDep, sessao: SessaoDep
) -> SimulacaoSaida:
    return ServicoSimulacoes(sessao).encerrar(usuario, simulacao_id)


@recomendacoes.post(
    "/{recomendacao_id}/feedback",
    response_model=ResultadoFeedbackSaida,
    summary="Aceita ou rejeita a recomendação, atualizando o consumo estimado e o histórico",
    responses={
        **RESPOSTAS_BASE,
        409: {"description": "Recomendação já respondida ou simulação já encerrada"},
    },
)
def registrar_feedback(
    recomendacao_id: uuid.UUID, dados: FeedbackEntrada, usuario: UsuarioDep, sessao: SessaoDep
) -> ResultadoFeedbackSaida:
    return ServicoSimulacoes(sessao).registrar_feedback(usuario, recomendacao_id, dados)
