import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response, status

from app.agente.dominio import Recurso
from app.api.dependencias import AdminDep, SessaoDep, UsuarioDep
from app.esquemas.equipamentos import CategoriaAtualizacao, CategoriaCriacao, CategoriaSaida
from app.esquemas.paginacao import Pagina, ParametrosPagina, parametros_pagina
from app.servicos.categorias import ServicoCategorias

# Uma só listagem, para quem está logado: o cliente escolhe a categoria do equipamento e o
# admin usa a mesma rota. Escrita e leitura por id ficam em /admin/categorias.
leitura = APIRouter(prefix="/categorias", tags=["Categorias"])
admin = APIRouter(prefix="/admin/categorias", tags=["Admin: categorias"])

RESPOSTAS: dict[int | str, dict[str, Any]] = {
    401: {"description": "Não autenticado"},
    422: {"description": "Dados inválidos"},
}
RESPOSTAS_ADMIN: dict[int | str, dict[str, Any]] = {
    **RESPOSTAS,
    404: {"description": "Categoria não encontrada"},
    403: {"description": "Não é admin"},
    409: {"description": "Nome repetido no recurso, ou categoria em uso por equipamentos"},
}
FiltroRecurso = Annotated[Recurso | None, Query(description="Filtra por recurso")]


@leitura.get("", response_model=Pagina[CategoriaSaida], responses=RESPOSTAS)
def listar_categorias(
    _usuario: UsuarioDep,
    sessao: SessaoDep,
    pagina: Annotated[ParametrosPagina, Depends(parametros_pagina)],
    recurso: FiltroRecurso = None,
) -> Pagina[CategoriaSaida]:
    itens, total = ServicoCategorias(sessao).listar(pagina, recurso)
    return Pagina(
        itens=[CategoriaSaida.model_validate(c) for c in itens],
        total=total,
        pagina=pagina.pagina,
        tamanho=pagina.tamanho,
    )


@admin.get("", response_model=Pagina[CategoriaSaida], responses=RESPOSTAS_ADMIN)
def listar_categorias_admin(
    _admin: AdminDep,
    sessao: SessaoDep,
    pagina: Annotated[ParametrosPagina, Depends(parametros_pagina)],
    recurso: FiltroRecurso = None,
    incluir_arquivadas: Annotated[
        bool, Query(description="Inclui categorias arquivadas na listagem")
    ] = False,
) -> Pagina[CategoriaSaida]:
    itens, total = ServicoCategorias(sessao).listar(
        pagina, recurso, incluir_arquivadas=incluir_arquivadas
    )
    return Pagina(
        itens=[CategoriaSaida.model_validate(c) for c in itens],
        total=total,
        pagina=pagina.pagina,
        tamanho=pagina.tamanho,
    )


@admin.post(
    "",
    response_model=CategoriaSaida,
    status_code=status.HTTP_201_CREATED,
    responses=RESPOSTAS_ADMIN,
)
def criar_categoria(dados: CategoriaCriacao, _admin: AdminDep, sessao: SessaoDep) -> CategoriaSaida:
    return CategoriaSaida.model_validate(ServicoCategorias(sessao).criar(dados))


@admin.get("/{categoria_id}", response_model=CategoriaSaida, responses=RESPOSTAS_ADMIN)
def obter_categoria(categoria_id: uuid.UUID, _admin: AdminDep, sessao: SessaoDep) -> CategoriaSaida:
    return CategoriaSaida.model_validate(ServicoCategorias(sessao).obter(categoria_id))


@admin.patch("/{categoria_id}", response_model=CategoriaSaida, responses=RESPOSTAS_ADMIN)
def atualizar_categoria(
    categoria_id: uuid.UUID, dados: CategoriaAtualizacao, _admin: AdminDep, sessao: SessaoDep
) -> CategoriaSaida:
    return CategoriaSaida.model_validate(ServicoCategorias(sessao).atualizar(categoria_id, dados))


@admin.delete(
    "/{categoria_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Exclui a categoria ou arquiva se algum equipamento a usa (mesmo removido)",
    responses=RESPOSTAS_ADMIN,
)
def excluir_categoria(categoria_id: uuid.UUID, _admin: AdminDep, sessao: SessaoDep) -> Response:
    ServicoCategorias(sessao).excluir(categoria_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@admin.post(
    "/{categoria_id}/desarquivar",
    response_model=CategoriaSaida,
    summary="Desarquiva a categoria",
    responses=RESPOSTAS_ADMIN,
)
def desarquivar_categoria(
    categoria_id: uuid.UUID, _admin: AdminDep, sessao: SessaoDep
) -> CategoriaSaida:
    return CategoriaSaida.model_validate(ServicoCategorias(sessao).desarquivar(categoria_id))
