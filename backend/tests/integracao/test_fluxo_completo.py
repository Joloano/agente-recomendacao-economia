"""Fluxo completo de ponta a ponta e factories com PostgreSQL real (#77)."""

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.agente import Recurso
from tests.integracao.fabricas import (
    SENHA,
    CategoriaFactory,
    EquipamentoFactory,
    ResidenciaFactory,
    SimulacaoFactory,
    UsuarioFactory,
    persistir,
)


def _registrar_e_entrar(cliente: TestClient, nome: str, email: str) -> dict[str, str]:
    reg = cliente.post(
        "/api/v1/auth/registrar",
        json={"nome": nome, "email": email, "senha": SENHA},
    )
    assert reg.status_code == 201, reg.text
    login = cliente.post("/api/v1/auth/login", data={"username": email, "password": SENHA})
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_factories_constroem_e_persistem_entidades_validas(sessao: Session) -> None:
    usuario = persistir(sessao, UsuarioFactory())
    categoria = persistir(sessao, CategoriaFactory())
    residencia = persistir(sessao, ResidenciaFactory(usuario=usuario))
    equipamento = persistir(sessao, EquipamentoFactory(residencia=residencia, categoria=categoria))
    simulacao = persistir(sessao, SimulacaoFactory(residencia=residencia))

    assert usuario.id is not None
    assert residencia.usuario_id == usuario.id
    assert equipamento.categoria_id == categoria.id
    assert simulacao.residencia_id == residencia.id


def test_fluxo_completo_registrar_residencia_equipamentos_simular_aceitar_resumo_e_isolamento(
    cliente: TestClient, sessao: Session
) -> None:
    cat_e = persistir(sessao, CategoriaFactory(nome="Entretenimento", recurso=Recurso.ENERGIA))
    cat_a = persistir(sessao, CategoriaFactory(nome="Banho", recurso=Recurso.AGUA))

    assert cliente.get("/api/v1/residencias").status_code == 401
    h_ana = _registrar_e_entrar(cliente, "Ana", "ana.fluxo@exemplo.com")
    assert cliente.get("/api/v1/admin/dashboard", headers=h_ana).status_code == 403

    res_resp = cliente.post(
        "/api/v1/residencias",
        json={
            "nome": "Casa Solar",
            "numero_moradores": 3,
            "meta_energia_kwh_dia": "4.00",
            "meta_agua_litros_dia": "200.00",
            "tarifa_energia_rs_kwh": "1.00",
            "tarifa_agua_rs_m3": "10.00",
        },
        headers=h_ana,
    )
    assert res_resp.status_code == 201, res_resp.text
    res_id = res_resp.json()["id"]

    # Pesos inválidos (não somam 1) -> 422
    assert (
        cliente.put(
            f"/api/v1/residencias/{res_id}/preferencias",
            json={
                "peso_economia": "0.50",
                "peso_conforto": "0.50",
                "peso_flexibilidade": "0.50",
                "peso_baixo_esforco": "0.10",
            },
            headers=h_ana,
        ).status_code
        == 422
    )
    assert (
        cliente.put(
            f"/api/v1/residencias/{res_id}/preferencias",
            json={
                "peso_economia": "0.40",
                "peso_conforto": "0.20",
                "peso_flexibilidade": "0.20",
                "peso_baixo_esforco": "0.20",
            },
            headers=h_ana,
        ).status_code
        == 200
    )

    eq_e = cliente.post(
        f"/api/v1/residencias/{res_id}/equipamentos",
        json={
            "nome": "TV Sala",
            "categoria_id": str(cat_e.id),
            "recurso": "energia",
            "potencia_kw": "0.20",
            "horas_uso_diario": "5",
            "reducao_uso": True,
            "essencialidade": "nao_essencial",
            "impacto_conforto_1a5": 1,
            "flexibilidade_1a5": 5,
            "esforco_1a5": 1,
            "economia_potencial": "0.40",
        },
        headers=h_ana,
    )
    assert eq_e.status_code == 201, eq_e.text

    eq_a = cliente.post(
        f"/api/v1/residencias/{res_id}/equipamentos",
        json={
            "nome": "Chuveiro",
            "categoria_id": str(cat_a.id),
            "recurso": "agua",
            "vazao_litros_min": "10",
            "horas_uso_diario": "0.5",
            "reducao_uso": True,
            "essencialidade": "importante",
            "impacto_conforto_1a5": 2,
            "flexibilidade_1a5": 4,
            "esforco_1a5": 2,
            "economia_potencial": "60",
        },
        headers=h_ana,
    )
    assert eq_a.status_code == 201, eq_a.text

    # Isolamento entre clientes: Bruno não enxerga nada de Ana
    h_bruno = _registrar_e_entrar(cliente, "Bruno", "bruno.fluxo@exemplo.com")
    assert cliente.get("/api/v1/residencias", headers=h_bruno).json()["total"] == 0
    assert cliente.get(f"/api/v1/residencias/{res_id}", headers=h_bruno).status_code == 404
    assert (
        cliente.get(f"/api/v1/residencias/{res_id}/equipamentos", headers=h_bruno).status_code
        == 404
    )

    # Simulação combinada + recomendações + feedback + encerramento automático
    sim_resp = cliente.post(
        f"/api/v1/residencias/{res_id}/simulacoes",
        json={"recurso": "ambos"},
        headers=h_ana,
    )
    assert sim_resp.status_code == 201, sim_resp.text
    sim_id = sim_resp.json()["id"]
    assert cliente.get(f"/api/v1/simulacoes/{sim_id}", headers=h_bruno).status_code == 404

    recs = cliente.get(f"/api/v1/simulacoes/{sim_id}/recomendacoes", headers=h_ana).json()
    assert len(recs) == 2
    assert (
        cliente.post(
            f"/api/v1/recomendacoes/{recs[0]['id']}/feedback",
            json={"resposta": "aceitar"},
            headers=h_bruno,
        ).status_code
        == 404
    )

    assert (
        cliente.post(
            f"/api/v1/recomendacoes/{recs[0]['id']}/feedback",
            json={"resposta": "aceitar"},
            headers=h_ana,
        ).status_code
        == 200
    )
    assert (
        cliente.post(
            f"/api/v1/recomendacoes/{recs[1]['id']}/feedback",
            json={"resposta": "rejeitar"},
            headers=h_ana,
        ).status_code
        == 200
    )

    resumo = cliente.get(f"/api/v1/simulacoes/{sim_id}", headers=h_ana).json()
    assert resumo["status"] == "encerrada"
    assert resumo["contagem"] == {"aceitas": 1, "rejeitadas": 1, "pendentes": 0, "total": 2}
    assert Decimal(resumo["economia_total_diaria_rs"]) > 0
    assert Decimal(resumo["economia_total_mensal_rs"]) > 0
