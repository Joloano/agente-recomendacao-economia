"""Seed do banco contra o PostgreSQL real e integração com simulações (#27)."""

from decimal import Decimal

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agente import Recurso
from app.core.config import Ambiente, Configuracoes
from app.modelos import Categoria, Equipamento, Preferencia, Residencia, Usuario
from app.seed import executar_seed


def test_seed_no_postgres_cria_10_residencias_e_permite_simular_energia_e_agua(
    sessao: Session, cliente: TestClient
) -> None:
    senha_admin = "senha-admin-forte-seed-27"
    config = Configuracoes(
        _env_file=None,
        ambiente=Ambiente.TESTE,
        admin_nome="Admin Seed",
        admin_email="seed-admin@exemplo.com",
        admin_senha=SecretStr(senha_admin),
        jwt_segredo=SecretStr("t" * 48),
    )

    primeiro = executar_seed(sessao, config)
    assert primeiro.admin_criado is True
    assert primeiro.residencias_criadas == 10
    assert primeiro.equipamentos_criados == 120

    # Idempotência no PostgreSQL real (inclusive quando admin existente é atualizado).
    segundo = executar_seed(sessao, config)
    assert (
        segundo.admin_criado,
        segundo.categorias_criadas,
        segundo.residencias_criadas,
        segundo.equipamentos_criados,
    ) == (False, 0, 0, 0)

    admin = sessao.scalar(select(Usuario).where(Usuario.email == "seed-admin@exemplo.com"))
    assert admin is not None
    codigos = set(
        sessao.scalars(select(Residencia.nome).where(Residencia.usuario_id == admin.id)).all()
    )
    assert codigos == {f"R{i:02d}" for i in range(1, 11)}
    assert (sessao.scalar(select(func.count()).select_from(Preferencia)) or 0) >= 10
    assert (sessao.scalar(select(func.count()).select_from(Categoria)) or 0) >= 12

    for codigo in codigos:
        res = sessao.scalar(
            select(Residencia).where(Residencia.usuario_id == admin.id, Residencia.nome == codigo)
        )
        assert res is not None
        por_recurso = {
            recurso: sessao.scalar(
                select(func.count())
                .select_from(Equipamento)
                .where(Equipamento.residencia_id == res.id, Equipamento.recurso == recurso)
            )
            for recurso in Recurso
        }
        assert por_recurso == {Recurso.ENERGIA: 6, Recurso.AGUA: 6}

    # Login com o admin criado pelo seed e simulação combinada ("ambos") em R02.
    login = cliente.post(
        "/api/v1/auth/login",
        data={"username": "seed-admin@exemplo.com", "password": senha_admin},
    )
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    r02 = sessao.scalar(
        select(Residencia).where(Residencia.usuario_id == admin.id, Residencia.nome == "R02")
    )
    assert r02 is not None
    sim = cliente.post(
        f"/api/v1/residencias/{r02.id}/simulacoes",
        json={"recurso": "ambos"},
        headers=headers,
    )
    assert sim.status_code == 201, sim.text
    corpo = sim.json()
    assert corpo["status"] == "ativa"
    assert Decimal(corpo["consumo_inicial_energia"]) > 0
    assert Decimal(corpo["consumo_inicial_agua"]) > 0
    recs = cliente.get(f"/api/v1/simulacoes/{corpo['id']}/recomendacoes", headers=headers).json()
    assert {r["recurso"] for r in recs} == {"energia", "agua"}
