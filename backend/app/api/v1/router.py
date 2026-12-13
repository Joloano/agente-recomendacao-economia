from fastapi import APIRouter

from app.api.v1.rotas import (
    admin,
    autenticacao,
    categorias,
    conta,
    equipamentos,
    residencias,
    saude,
    simulacoes,
    usuarios,
)

router = APIRouter(prefix="/api/v1")
router.include_router(saude.router)
router.include_router(autenticacao.router)
router.include_router(conta.router)
router.include_router(usuarios.perfil)
router.include_router(usuarios.admin)
router.include_router(residencias.router)
router.include_router(equipamentos.router)
router.include_router(categorias.leitura)
router.include_router(categorias.admin)
router.include_router(admin.router)
router.include_router(simulacoes.por_residencia)
router.include_router(simulacoes.simulacoes)
router.include_router(simulacoes.recomendacoes)
