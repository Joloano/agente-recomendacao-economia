import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.dependencias import SessaoDep, UsuarioDep
from app.esquemas.paginacao import Pagina, ParametrosPagina, parametros_pagina
from app.esquemas.residencias import (
    PreferenciaEntrada,
    ResidenciaAtualizacao,
    ResidenciaCriacao,
    ResidenciaSaida,
)
from app.servicos.residencias import ServicoResidencias

router = APIRouter(prefix="/residencias", tags=["Residências"])

RESPOSTAS: dict[int | str, dict[str, Any]] = {
    401: {"description": "Não autenticado"},
    404: {"description": "Residência não encontrada (ou de outro cliente)"},
    422: {"description": "Dados inválidos"},
}


@router.get("", response_model=Pagina[ResidenciaSaida], responses=RESPOSTAS)
def listar_residencias(
    usuario: UsuarioDep,
    sessao: SessaoDep,
    pagina: Annotated[ParametrosPagina, Depends(parametros_pagina)],
    usuario_id: Annotated[
        uuid.UUID | None, Query(description="Filtra pelo dono (só admin; ignorado para cliente)")
    ] = None,
) -> Pagina[ResidenciaSaida]:
    itens, total = ServicoResidencias(sessao).listar(usuario, pagina, usuario_id)
    return Pagina(
        itens=[ResidenciaSaida.model_validate(r) for r in itens],
        total=total,
        pagina=pagina.pagina,
        tamanho=pagina.tamanho,
    )


@router.post(
    "",
    response_model=ResidenciaSaida,
    status_code=status.HTTP_201_CREATED,
    responses={**RESPOSTAS, 403: {"description": "Cliente tentou cadastrar para outra conta"}},
)
def criar_residencia(
    dados: ResidenciaCriacao, usuario: UsuarioDep, sessao: SessaoDep
) -> ResidenciaSaida:
    return ResidenciaSaida.model_validate(ServicoResidencias(sessao).criar(usuario, dados))


@router.get("/{residencia_id}", response_model=ResidenciaSaida, responses=RESPOSTAS)
def obter_residencia(
    residencia_id: uuid.UUID, usuario: UsuarioDep, sessao: SessaoDep
) -> ResidenciaSaida:
    return ResidenciaSaida.model_validate(ServicoResidencias(sessao).obter(usuario, residencia_id))


@router.patch("/{residencia_id}", response_model=ResidenciaSaida, responses=RESPOSTAS)
def atualizar_residencia(
    residencia_id: uuid.UUID, dados: ResidenciaAtualizacao, usuario: UsuarioDep, sessao: SessaoDep
) -> ResidenciaSaida:
    residencia = ServicoResidencias(sessao).atualizar(usuario, residencia_id, dados)
    return ResidenciaSaida.model_validate(residencia)


@router.delete(
    "/{residencia_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Exclui a residência com equipamentos, simulações e histórico (definitivo)",
    responses=RESPOSTAS,
)
def excluir_residencia(
    residencia_id: uuid.UUID, usuario: UsuarioDep, sessao: SessaoDep
) -> Response:
    ServicoResidencias(sessao).excluir(usuario, residencia_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put(
    "/{residencia_id}/preferencias",
    response_model=ResidenciaSaida,
    summary="Define os 4 pesos (0 a 1, somando 1 com tolerância de 0,001)",
    responses=RESPOSTAS,
)
def definir_preferencias(
    residencia_id: uuid.UUID, dados: PreferenciaEntrada, usuario: UsuarioDep, sessao: SessaoDep
) -> ResidenciaSaida:
    residencia = ServicoResidencias(sessao).definir_preferencias(usuario, residencia_id, dados)
    return ResidenciaSaida.model_validate(residencia)
