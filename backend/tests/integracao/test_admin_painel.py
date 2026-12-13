"""Painel de administração: indicadores globais e consulta de simulações (#39)."""

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.agente import Recurso
from app.core.erros import TIPO_PROBLEMA
from app.modelos import Categoria
from tests.integracao.fabricas import _nova


def _equipamento(
    categoria: Categoria, recurso: str, nome: str, economia: str, consumo_medida: str
) -> dict[str, object]:
    base: dict[str, object] = {
        "nome": nome,
        "categoria_id": str(categoria.id),
        "recurso": recurso,
        "horas_uso_diario": "1",
        "reducao_uso": True,
        "essencialidade": "nao_essencial",
        "impacto_conforto_1a5": 1,
        "flexibilidade_1a5": 5,
        "esforco_1a5": 1,
        "economia_potencial": economia,
    }
    base["potencia_kw" if recurso == "energia" else "vazao_litros_min"] = consumo_medida
    return base


def test_cliente_nao_acessa_o_painel_e_sem_token_responde_401(
    cliente: TestClient, h_ana: dict[str, str]
) -> None:
    for caminho in ("/api/v1/admin/dashboard", "/api/v1/admin/simulacoes"):
        negado = cliente.get(caminho, headers=h_ana)
        assert negado.status_code == 403
        assert negado.headers["content-type"] == TIPO_PROBLEMA
        assert cliente.get(caminho).status_code == 401


def test_dashboard_soma_usuarios_equipamentos_e_economia_aceita(
    cliente: TestClient,
    sessao: Session,
    h_ana: dict[str, str],
    h_admin: dict[str, str],
) -> None:
    cat_e = Categoria(nome="tv", recurso=Recurso.ENERGIA, descricao_acao="Desligar a TV.")
    cat_a = Categoria(nome="banho", recurso=Recurso.AGUA, descricao_acao="Banho curto.")
    sessao.add_all([cat_e, cat_a])
    sessao.flush()

    antes = cliente.get("/api/v1/admin/dashboard", headers=h_admin).json()

    casa = _nova(cliente, h_ana)
    url_eq = f"/api/v1/residencias/{casa['id']}/equipamentos"
    cliente.post(url_eq, json=_equipamento(cat_e, "energia", "TV", "0.05", "0.2"), headers=h_ana)
    cliente.post(url_eq, json=_equipamento(cat_a, "agua", "Chuveiro", "20", "6"), headers=h_ana)
    sim = cliente.post(
        f"/api/v1/residencias/{casa['id']}/simulacoes", json={"recurso": "ambos"}, headers=h_ana
    ).json()
    recs = cliente.get(f"/api/v1/simulacoes/{sim['id']}/recomendacoes", headers=h_ana).json()
    energia = next(r for r in recs if r["recurso"] == "energia")
    agua = next(r for r in recs if r["recurso"] == "agua")
    cliente.post(
        f"/api/v1/recomendacoes/{energia['id']}/feedback",
        json={"resposta": "aceitar"},
        headers=h_ana,
    )
    cliente.post(
        f"/api/v1/recomendacoes/{agua['id']}/feedback",
        json={"resposta": "rejeitar"},
        headers=h_ana,
    )

    depois = cliente.get("/api/v1/admin/dashboard", headers=h_admin)
    assert depois.status_code == 200, depois.text
    corpo = depois.json()
    assert corpo["usuarios"]["total"] == antes["usuarios"]["total"]
    assert corpo["usuarios"]["admins"] >= 1
    assert corpo["residencias"] == antes["residencias"] + 1
    assert corpo["equipamentos"]["energia"] == antes["equipamentos"]["energia"] + 1
    assert corpo["equipamentos"]["agua"] == antes["equipamentos"]["agua"] + 1
    assert corpo["simulacoes"]["total"] == antes["simulacoes"]["total"] + 1
    assert corpo["simulacoes"]["recomendacoes_aceitas"] == (
        antes["simulacoes"]["recomendacoes_aceitas"] + 1
    )
    assert corpo["simulacoes"]["recomendacoes_rejeitadas"] == (
        antes["simulacoes"]["recomendacoes_rejeitadas"] + 1
    )
    ganho_energia = Decimal(corpo["economia_aceita"]["energia_kwh_dia"]) - Decimal(
        antes["economia_aceita"]["energia_kwh_dia"]
    )
    assert ganho_energia == Decimal("0.05")
    # A recomendação de água foi rejeitada: não entra na economia aceita.
    assert (
        corpo["economia_aceita"]["agua_litros_dia"] == antes["economia_aceita"]["agua_litros_dia"]
    )


def test_admin_consulta_simulacoes_de_todos_com_filtros(
    cliente: TestClient,
    sessao: Session,
    h_ana: dict[str, str],
    h_bia: dict[str, str],
    h_admin: dict[str, str],
) -> None:
    categoria = Categoria(nome="tv", recurso=Recurso.ENERGIA, descricao_acao="Desligar a TV.")
    sessao.add(categoria)
    sessao.flush()
    casas = []
    for headers in (h_ana, h_bia):
        casa = _nova(cliente, headers)
        casas.append(casa["id"])
        cliente.post(
            f"/api/v1/residencias/{casa['id']}/equipamentos",
            json=_equipamento(categoria, "energia", "TV", "0.05", "0.2"),
            headers=headers,
        )
        cliente.post(
            f"/api/v1/residencias/{casa['id']}/simulacoes",
            json={"recurso": "energia"},
            headers=headers,
        )

    todas = cliente.get("/api/v1/admin/simulacoes", headers=h_admin).json()
    assert {s["residencia_id"] for s in todas["itens"]} >= set(casas)

    da_bia = cliente.get(
        "/api/v1/admin/simulacoes", params={"residencia_id": casas[1]}, headers=h_admin
    ).json()
    assert [s["residencia_id"] for s in da_bia["itens"]] == [casas[1]]
    assert da_bia["itens"][0]["contagem"]["total"] == 1

    encerradas = cliente.get(
        "/api/v1/admin/simulacoes",
        params={"residencia_id": casas[1], "status": "encerrada"},
        headers=h_admin,
    ).json()
    assert encerradas["total"] == 0
