import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response, status

from app.api.dependencias import SessaoDep, UsuarioDep
from app.esquemas.equipamentos import (
    EquipamentoAtualizacao,
    EquipamentoCriacao,
    EquipamentoSaida,
)
from app.esquemas.paginacao import Pagina, ParametrosPagina, parametros_pagina
from app.servicos.equipamentos import ServicoEquipamentos

router = APIRouter(prefix="/residencias/{residencia_id}/equipamentos", tags=["Equipamentos"])

RESPOSTAS: dict[int | str, dict[str, Any]] = {
    401: {"description": "Não autenticado"},
    404: {"description": "Residência ou equipamento não encontrado (ou de outro cliente)"},
    422: {"description": "Dados inválidos (medida, categoria ou escalas)"},
}


@router.get("", response_model=Pagina[EquipamentoSaida], responses=RESPOSTAS)
def listar_equipamentos(
    residencia_id: uuid.UUID,
    usuario: UsuarioDep,
    sessao: SessaoDep,
    pagina: Annotated[ParametrosPagina, Depends(parametros_pagina)],
) -> Pagina[EquipamentoSaida]:
    itens, total = ServicoEquipamentos(sessao).listar(usuario, residencia_id, pagina)
    return Pagina(
        itens=[EquipamentoSaida.model_validate(e) for e in itens],
        total=total,
        pagina=pagina.pagina,
        tamanho=pagina.tamanho,
    )


@router.post(
    "",
    response_model=EquipamentoSaida,
    status_code=status.HTTP_201_CREATED,
    summary="Cadastra um equipamento; o consumo diário estimado é calculado no backend",
    responses=RESPOSTAS,
)
def criar_equipamento(
    residencia_id: uuid.UUID, dados: EquipamentoCriacao, usuario: UsuarioDep, sessao: SessaoDep
) -> EquipamentoSaida:
    equipamento = ServicoEquipamentos(sessao).criar(usuario, residencia_id, dados)
    return EquipamentoSaida.model_validate(equipamento)


@router.get("/{equipamento_id}", response_model=EquipamentoSaida, responses=RESPOSTAS)
def obter_equipamento(
    residencia_id: uuid.UUID, equipamento_id: uuid.UUID, usuario: UsuarioDep, sessao: SessaoDep
) -> EquipamentoSaida:
    equipamento = ServicoEquipamentos(sessao).obter(usuario, residencia_id, equipamento_id)
    return EquipamentoSaida.model_validate(equipamento)


@router.patch("/{equipamento_id}", response_model=EquipamentoSaida, responses=RESPOSTAS)
def atualizar_equipamento(
    residencia_id: uuid.UUID,
    equipamento_id: uuid.UUID,
    dados: EquipamentoAtualizacao,
    usuario: UsuarioDep,
    sessao: SessaoDep,
) -> EquipamentoSaida:
    equipamento = ServicoEquipamentos(sessao).atualizar(
        usuario, residencia_id, equipamento_id, dados
    )
    return EquipamentoSaida.model_validate(equipamento)


@router.delete(
    "/{equipamento_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove o equipamento (exclusão lógica: o histórico de recomendações é mantido)",
    responses=RESPOSTAS,
)
def excluir_equipamento(
    residencia_id: uuid.UUID, equipamento_id: uuid.UUID, usuario: UsuarioDep, sessao: SessaoDep
) -> Response:
    ServicoEquipamentos(sessao).excluir(usuario, residencia_id, equipamento_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
