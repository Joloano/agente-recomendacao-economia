import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.api.dependencias import AdminDep, SessaoDep
from app.esquemas.admin import DashboardAdmin
from app.esquemas.paginacao import Pagina, ParametrosPagina, parametros_pagina
from app.esquemas.simulacoes import SimulacaoSaida
from app.modelos.enums import StatusSimulacao
from app.servicos.admin import ServicoAdmin
from app.servicos.simulacoes import ServicoSimulacoes

router = APIRouter(prefix="/admin", tags=["Admin: painel"])

RESPOSTAS: dict[int | str, dict[str, Any]] = {
    401: {"description": "Não autenticado"},
    403: {"description": "Não é admin"},
}


@router.get(
    "/dashboard",
    response_model=DashboardAdmin,
    summary="Indicadores globais: usuários, residências, equipamentos e economia aceita",
    responses=RESPOSTAS,
)
def dashboard(_admin: AdminDep, sessao: SessaoDep) -> DashboardAdmin:
    return ServicoAdmin(sessao).dashboard()


@router.get(
    "/simulacoes",
    response_model=Pagina[SimulacaoSaida],
    summary="Consulta as simulações de todos os clientes (com filtros)",
    responses=RESPOSTAS,
)
def listar_simulacoes(
    _admin: AdminDep,
    sessao: SessaoDep,
    pagina: Annotated[ParametrosPagina, Depends(parametros_pagina)],
    residencia_id: Annotated[uuid.UUID | None, Query(description="Filtra por residência")] = None,
    status: Annotated[StatusSimulacao | None, Query(description="ativa ou encerrada")] = None,
) -> Pagina[SimulacaoSaida]:
    itens, total = ServicoSimulacoes(sessao).listar_todas(pagina, residencia_id, status)
    return Pagina(itens=itens, total=total, pagina=pagina.pagina, tamanho=pagina.tamanho)
