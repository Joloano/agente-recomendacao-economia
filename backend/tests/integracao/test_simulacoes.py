"""API de simulações, recomendações ordenadas e feedback, contra o PostgreSQL real (#34)."""

import threading
import uuid
from collections.abc import Iterator
from decimal import Decimal
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.agente import Recurso
from app.core.banco import obter_sessao
from app.core.config import obter_configuracoes
from app.core.erros import TIPO_PROBLEMA, NaoEncontrado
from app.fabrica import criar_app
from app.modelos import Categoria, Feedback, Residencia, Usuario
from app.servicos.simulacoes import ServicoSimulacoes
from tests.integracao.fabricas import CONFIG, _auth, _criar_usuario, _nova, _residencia

PESOS_ECONOMIA = {
    "peso_economia": "0.55",
    "peso_conforto": "0.15",
    "peso_flexibilidade": "0.20",
    "peso_baixo_esforco": "0.10",
}


def _url_sim(residencia_id: str) -> str:
    return f"/api/v1/residencias/{residencia_id}/simulacoes"


def _url_eq(residencia_id: str) -> str:
    return f"/api/v1/residencias/{residencia_id}/equipamentos"


@pytest.fixture
def categorias(sessao: Session) -> dict[str, Categoria]:
    itens = {
        "cozinha_e": Categoria(
            nome="cozinha",
            recurso=Recurso.ENERGIA,
            descricao_acao="Manter a geladeira vedada.",
        ),
        "tv": Categoria(
            nome="entretenimento",
            recurso=Recurso.ENERGIA,
            descricao_acao="Desligar a TV quando ninguém estiver assistindo.",
        ),
        "lavanderia": Categoria(
            nome="lavanderia",
            recurso=Recurso.ENERGIA,
            descricao_acao="Acumular roupas e lavar com carga completa.",
        ),
        "banho": Categoria(
            nome="banho",
            recurso=Recurso.AGUA,
            descricao_acao="Reduzir a duração do banho.",
        ),
        "jardim": Categoria(
            nome="jardim",
            recurso=Recurso.AGUA,
            descricao_acao="Regar as plantas com regador.",
        ),
    }
    sessao.add_all(itens.values())
    sessao.flush()
    return itens


def _popular_casa(
    cliente: TestClient, h: dict[str, str], categorias: dict[str, Categoria]
) -> dict[str, Any]:
    casa = _nova(
        cliente,
        h,
        meta_energia_kwh_dia="4.50",
        meta_agua_litros_dia="220.00",
        tarifa_energia_rs_kwh="1.00",
        tarifa_agua_rs_m3="10.00",
    )
    cliente.put(f"/api/v1/residencias/{casa['id']}/preferencias", json=PESOS_ECONOMIA, headers=h)
    url = _url_eq(casa["id"])
    # Inelegível (essencial, economia 0): entra no consumo inicial (4,0 kWh), fora de recomendações.
    assert (
        cliente.post(
            url,
            json={
                "nome": "Geladeira",
                "categoria_id": str(categorias["cozinha_e"].id),
                "recurso": "energia",
                "potencia_kw": "0.20",
                "horas_uso_diario": "20",
                "reducao_uso": False,
                "essencialidade": "essencial",
                "impacto_conforto_1a5": 5,
                "flexibilidade_1a5": 1,
                "esforco_1a5": 1,
                "economia_potencial": "0",
            },
            headers=h,
        ).status_code
        == 201
    )
    # Elegível 1 de energia: consumo 0,6 kWh, economia 0,2 kWh.
    assert (
        cliente.post(
            url,
            json={
                "nome": "TV",
                "categoria_id": str(categorias["tv"].id),
                "recurso": "energia",
                "potencia_kw": "0.12",
                "horas_uso_diario": "5",
                "reducao_uso": True,
                "essencialidade": "nao_essencial",
                "impacto_conforto_1a5": 1,
                "flexibilidade_1a5": 5,
                "esforco_1a5": 1,
                "economia_potencial": "0.20",
            },
            headers=h,
        ).status_code
        == 201
    )
    # Elegível 2 de energia: consumo 0,8 kWh, economia 0,4 kWh (maior economia de energia).
    assert (
        cliente.post(
            url,
            json={
                "nome": "Lavadora",
                "categoria_id": str(categorias["lavanderia"].id),
                "recurso": "energia",
                "potencia_kw": "0.80",
                "horas_uso_diario": "1",
                "reducao_uso": True,
                "essencialidade": "importante",
                "impacto_conforto_1a5": 2,
                "flexibilidade_1a5": 3,
                "esforco_1a5": 2,
                "economia_potencial": "0.40",
            },
            headers=h,
        ).status_code
        == 201
    )
    # Elegível 1 de água: 10 L/min * 60 * 0,3 h = 180 L/dia, economia 60 L.
    assert (
        cliente.post(
            url,
            json={
                "nome": "Chuveiro",
                "categoria_id": str(categorias["banho"].id),
                "recurso": "agua",
                "vazao_litros_min": "10",
                "horas_uso_diario": "0.3",
                "reducao_uso": True,
                "essencialidade": "importante",
                "impacto_conforto_1a5": 2,
                "flexibilidade_1a5": 3,
                "esforco_1a5": 2,
                "economia_potencial": "60",
            },
            headers=h,
        ).status_code
        == 201
    )
    # Elegível 2 de água: 10 L/min * 60 * 0,2 h = 120 L/dia, economia 80 L.
    assert (
        cliente.post(
            url,
            json={
                "nome": "Mangueira",
                "categoria_id": str(categorias["jardim"].id),
                "recurso": "agua",
                "vazao_litros_min": "10",
                "horas_uso_diario": "0.2",
                "reducao_uso": True,
                "essencialidade": "nao_essencial",
                "impacto_conforto_1a5": 1,
                "flexibilidade_1a5": 5,
                "esforco_1a5": 1,
                "economia_potencial": "80",
            },
            headers=h,
        ).status_code
        == 201
    )
    return casa


# ---------- ciclo completo: criar, listar recomendações, feedback, encerrar e histórico ----------
def test_cria_simulacao_lista_recomendacoes_ordenadas_e_bloqueia_segunda_ativa(
    cliente: TestClient,
    h_ana: dict[str, str],
    categorias: dict[str, Categoria],
) -> None:
    casa = _popular_casa(cliente, h_ana, categorias)
    criada = cliente.post(_url_sim(casa["id"]), json={"recurso": "energia"}, headers=h_ana)
    assert criada.status_code == 201, criada.text
    sim = criada.json()
    sim_id = sim["id"]

    assert sim["status"] == "ativa"
    assert Decimal(sim["consumo_inicial_energia"]) == Decimal("5.4")
    assert Decimal(sim["consumo_estimado_energia"]) == Decimal("5.4")
    assert sim["consumo_inicial_agua"] is None
    assert sim["meta_agua_litros_dia"] is None
    assert sim["contagem"] == {"aceitas": 0, "rejeitadas": 0, "pendentes": 2, "total": 2}

    duplicada = cliente.post(_url_sim(casa["id"]), json={"recurso": "agua"}, headers=h_ana)
    assert duplicada.status_code == 409
    assert duplicada.headers["content-type"] == TIPO_PROBLEMA

    recs = cliente.get(f"/api/v1/simulacoes/{sim_id}/recomendacoes", headers=h_ana).json()
    assert len(recs) == 2
    assert [r["posicao"] for r in recs] == [1, 2]
    assert Decimal(recs[0]["utilidade"]) >= Decimal(recs[1]["utilidade"])
    lavadora = next(r for r in recs if r["equipamento_nome"] == "Lavadora")
    assert lavadora["unidade"] == "kWh"
    assert Decimal(lavadora["economia_diaria"]) == Decimal("0.4")
    assert Decimal(lavadora["economia_diaria_rs"]) == Decimal("0.40")
    assert Decimal(lavadora["economia_mensal_rs"]) == Decimal("12.00")
    assert Decimal(lavadora["notas"]["economia"]) == Decimal("5")
    assert lavadora["acao"] == "Acumular roupas e lavar com carga completa."


def test_feedback_atualiza_consumo_repetido_da_409_e_encerrar_gera_resumo(
    cliente: TestClient,
    sessao: Session,
    h_ana: dict[str, str],
    categorias: dict[str, Categoria],
) -> None:
    casa = _popular_casa(cliente, h_ana, categorias)
    sim = cliente.post(_url_sim(casa["id"]), json={"recurso": "energia"}, headers=h_ana).json()
    sim_id = sim["id"]
    recs = cliente.get(f"/api/v1/simulacoes/{sim_id}/recomendacoes", headers=h_ana).json()
    lavadora = next(r for r in recs if r["equipamento_nome"] == "Lavadora")
    tv = next(r for r in recs if r["equipamento_nome"] == "TV")

    fb1 = cliente.post(
        f"/api/v1/recomendacoes/{lavadora['id']}/feedback",
        json={"resposta": "aceitar"},
        headers=h_ana,
    )
    assert fb1.status_code == 200, fb1.text
    corpo_fb1 = fb1.json()
    assert corpo_fb1["recomendacao"]["status"] == "aceita"
    assert Decimal(corpo_fb1["recomendacao"]["feedback"]["consumo_antes"]) == Decimal("5.4")
    assert Decimal(corpo_fb1["recomendacao"]["feedback"]["consumo_depois"]) == Decimal("5.0")
    assert Decimal(corpo_fb1["simulacao"]["consumo_estimado_energia"]) == Decimal("5.0")
    assert corpo_fb1["simulacao"]["contagem"] == {
        "aceitas": 1,
        "rejeitadas": 0,
        "pendentes": 1,
        "total": 2,
    }

    # Feedback repetido responde 409 e não desconta duas vezes.
    repetido = cliente.post(
        f"/api/v1/recomendacoes/{lavadora['id']}/feedback",
        json={"resposta": "aceitar"},
        headers=h_ana,
    )
    assert repetido.status_code == 409
    assert repetido.headers["content-type"] == TIPO_PROBLEMA
    estado_atual = cliente.get(f"/api/v1/simulacoes/{sim_id}", headers=h_ana).json()
    assert Decimal(estado_atual["consumo_estimado_energia"]) == Decimal("5.0")
    assert sessao.scalar(select(func.count()).select_from(Feedback)) == 1

    so_pendentes = cliente.get(
        f"/api/v1/simulacoes/{sim_id}/recomendacoes",
        params={"status": "pendente"},
        headers=h_ana,
    ).json()
    assert [r["id"] for r in so_pendentes] == [tv["id"]]

    encerrada = cliente.post(f"/api/v1/simulacoes/{sim_id}/encerrar", headers=h_ana)
    assert encerrada.status_code == 200, encerrada.text
    resumo = encerrada.json()
    assert resumo["status"] == "encerrada"
    assert resumo["encerrada_em"] is not None
    assert Decimal(resumo["resumo_energia"]["economia_diaria"]) == Decimal("0.4")
    assert Decimal(resumo["resumo_energia"]["economia_mensal"]) == Decimal("12.0")
    assert Decimal(resumo["economia_total_diaria_rs"]) == Decimal("0.40")
    assert Decimal(resumo["economia_total_mensal_rs"]) == Decimal("12.00")

    assert cliente.post(f"/api/v1/simulacoes/{sim_id}/encerrar", headers=h_ana).status_code == 409
    apos_encerrar = cliente.post(
        f"/api/v1/recomendacoes/{tv['id']}/feedback",
        json={"resposta": "rejeitar"},
        headers=h_ana,
    )
    assert apos_encerrar.status_code == 409


def test_modo_ambos_e_agua_encerram_automaticamente_ao_responder_tudo(
    cliente: TestClient, h_ana: dict[str, str], categorias: dict[str, Categoria]
) -> None:
    casa = _popular_casa(cliente, h_ana, categorias)

    # 1) Simulação de água isolada
    sim_agua = cliente.post(_url_sim(casa["id"]), json={"recurso": "agua"}, headers=h_ana).json()
    assert Decimal(sim_agua["consumo_inicial_agua"]) == Decimal("300")
    assert sim_agua["consumo_inicial_energia"] is None
    recs_agua = cliente.get(
        f"/api/v1/simulacoes/{sim_agua['id']}/recomendacoes", headers=h_ana
    ).json()
    assert len(recs_agua) == 2
    assert {r["recurso"] for r in recs_agua} == {"agua"}

    # Responder as duas encerra a simulação sozinha (-80 L → 220 L = meta atingida).
    mangueira = next(r for r in recs_agua if r["equipamento_nome"] == "Mangueira")
    chuveiro = next(r for r in recs_agua if r["equipamento_nome"] == "Chuveiro")
    assert Decimal(mangueira["economia_diaria_rs"]) == Decimal("0.80")  # 80 L / 1000 * R$ 10

    cliente.post(
        f"/api/v1/recomendacoes/{mangueira['id']}/feedback",
        json={"resposta": "aceitar"},
        headers=h_ana,
    )
    ultimo = cliente.post(
        f"/api/v1/recomendacoes/{chuveiro['id']}/feedback",
        json={"resposta": "rejeitar"},
        headers=h_ana,
    ).json()
    assert ultimo["simulacao"]["status"] == "encerrada"
    assert ultimo["simulacao"]["encerrada_em"] is not None
    assert ultimo["simulacao"]["resumo_agua"]["meta_atingida"] is True
    assert ultimo["simulacao"]["contagem"] == {
        "aceitas": 1,
        "rejeitadas": 1,
        "pendentes": 0,
        "total": 2,
    }

    # 2) Como a anterior encerrou, já pode abrir uma simulação combinada ("ambos")
    sim_ambos = cliente.post(_url_sim(casa["id"]), json={"recurso": "ambos"}, headers=h_ana)
    assert sim_ambos.status_code == 201, sim_ambos.text
    recs_ambos = cliente.get(
        f"/api/v1/simulacoes/{sim_ambos.json()['id']}/recomendacoes", headers=h_ana
    ).json()
    assert len(recs_ambos) == 4
    assert {r["recurso"] for r in recs_ambos} == {"energia", "agua"}

    # Histórico paginado por residência lista as 2 simulações (mais recente primeiro).
    historico = cliente.get(_url_sim(casa["id"]), params={"tamanho": 1}, headers=h_ana).json()
    assert (historico["total"], historico["paginas"], len(historico["itens"])) == (2, 2, 1)
    assert historico["itens"][0]["id"] == sim_ambos.json()["id"]


def test_casa_sem_oportunidades_elegiveis_nasce_encerrada_e_sem_preferencia_usa_padrao(
    cliente: TestClient, h_ana: dict[str, str], categorias: dict[str, Categoria]
) -> None:
    casa = _nova(cliente, h_ana)
    resposta = cliente.post(_url_sim(casa["id"]), json={"recurso": "energia"}, headers=h_ana)
    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["status"] == "encerrada"
    assert corpo["encerrada_em"] is not None
    assert corpo["contagem"]["total"] == 0

    # Equipamento removido não entra em nova simulação, mas simulação antiga continua legível.
    eq = cliente.post(
        _url_eq(casa["id"]),
        json={
            "nome": "TV",
            "categoria_id": str(categorias["tv"].id),
            "recurso": "energia",
            "potencia_kw": "0.12",
            "horas_uso_diario": "5",
            "reducao_uso": True,
            "essencialidade": "nao_essencial",
            "impacto_conforto_1a5": 2,
            "flexibilidade_1a5": 4,
            "esforco_1a5": 1,
            "economia_potencial": "0.2",
        },
        headers=h_ana,
    ).json()
    ativa = cliente.post(_url_sim(casa["id"]), json={"recurso": "energia"}, headers=h_ana).json()
    assert ativa["status"] == "ativa"
    assert cliente.delete(f"{_url_eq(casa['id'])}/{eq['id']}", headers=h_ana).status_code == 204
    cliente.post(f"/api/v1/simulacoes/{ativa['id']}/encerrar", headers=h_ana)
    recs_historicas = cliente.get(
        f"/api/v1/simulacoes/{ativa['id']}/recomendacoes", headers=h_ana
    ).json()
    assert len(recs_historicas) == 1
    assert recs_historicas[0]["equipamento_nome"] == "TV"

    # Nova simulação agora ignora a TV removida.
    vazia = cliente.post(_url_sim(casa["id"]), json={"recurso": "energia"}, headers=h_ana).json()
    assert vazia["contagem"]["total"] == 0


# ---------- autorização ----------
def test_simulacoes_e_recomendacoes_alheias_respondem_404_e_admin_acessa(
    cliente: TestClient,
    h_ana: dict[str, str],
    h_bia: dict[str, str],
    h_admin: dict[str, str],
    categorias: dict[str, Categoria],
) -> None:
    casa = _popular_casa(cliente, h_ana, categorias)
    sim = cliente.post(_url_sim(casa["id"]), json={"recurso": "energia"}, headers=h_ana).json()
    rec_id = cliente.get(f"/api/v1/simulacoes/{sim['id']}/recomendacoes", headers=h_ana).json()[0][
        "id"
    ]

    for resposta in (
        cliente.get(_url_sim(casa["id"]), headers=h_bia),
        cliente.post(_url_sim(casa["id"]), json={"recurso": "energia"}, headers=h_bia),
        cliente.get(f"/api/v1/simulacoes/{sim['id']}", headers=h_bia),
        cliente.get(f"/api/v1/simulacoes/{sim['id']}/recomendacoes", headers=h_bia),
        cliente.post(
            f"/api/v1/recomendacoes/{rec_id}/feedback",
            json={"resposta": "aceitar"},
            headers=h_bia,
        ),
        cliente.post(f"/api/v1/simulacoes/{sim['id']}/encerrar", headers=h_bia),
    ):
        assert resposta.status_code == 404
        assert resposta.headers["content-type"] == TIPO_PROBLEMA

    assert cliente.get(f"/api/v1/simulacoes/{uuid.uuid4()}").status_code == 401
    assert cliente.get(f"/api/v1/simulacoes/{sim['id']}", headers=h_admin).status_code == 200
    assert (
        cliente.post(
            f"/api/v1/recomendacoes/{rec_id}/feedback",
            json={"resposta": "rejeitar"},
            headers=h_admin,
        ).status_code
        == 200
    )


# ---------- concorrência (transações reais) ----------
@pytest.fixture
def cenario_concorrente(
    engine: Engine,
) -> Iterator[tuple[Usuario, Residencia, Categoria]]:
    with Session(engine, expire_on_commit=False) as sessao:
        dona = _criar_usuario(sessao, f"{uuid.uuid4().hex}@exemplo.com")
        residencia = _residencia(dona)
        categoria = Categoria(
            nome=f"cat_{uuid.uuid4().hex[:8]}",
            recurso=Recurso.ENERGIA,
            descricao_acao="Desligar aparelho.",
        )
        sessao.add_all([residencia, categoria])
        sessao.commit()
    try:
        yield dona, residencia, categoria
    finally:
        with Session(engine) as limpeza:
            limpeza.execute(delete(Usuario).where(Usuario.id == dona.id))
            limpeza.execute(delete(Categoria).where(Categoria.id == categoria.id))
            limpeza.commit()


def test_feedbacks_simultaneos_na_mesma_recomendacao_dao_um_200_e_um_409_sem_descontar_duas_vezes(
    engine: Engine, cenario_concorrente: tuple[Usuario, Residencia, Categoria]
) -> None:
    dona, residencia, categoria = cenario_concorrente
    app: FastAPI = criar_app(CONFIG)

    def sessao_por_requisicao() -> Iterator[Session]:
        with Session(engine) as sessao:
            yield sessao

    app.dependency_overrides[obter_sessao] = sessao_por_requisicao
    app.dependency_overrides[obter_configuracoes] = lambda: CONFIG

    with TestClient(app) as cli:
        h = _auth(cli, dona.email)
        cli.post(
            _url_eq(str(residencia.id)),
            json={
                "nome": "TV",
                "categoria_id": str(categoria.id),
                "recurso": "energia",
                "potencia_kw": "0.20",
                "horas_uso_diario": "5",
                "reducao_uso": True,
                "essencialidade": "nao_essencial",
                "impacto_conforto_1a5": 1,
                "flexibilidade_1a5": 5,
                "esforco_1a5": 1,
                "economia_potencial": "0.30",
            },
            headers=h,
        )
        sim = cli.post(_url_sim(str(residencia.id)), json={"recurso": "energia"}, headers=h).json()
        rec_id = cli.get(f"/api/v1/simulacoes/{sim['id']}/recomendacoes", headers=h).json()[0]["id"]

        barreira = threading.Barrier(2)
        codigos: list[int] = []
        trava = threading.Lock()

        def responder() -> None:
            barreira.wait()
            resp = cli.post(
                f"/api/v1/recomendacoes/{rec_id}/feedback",
                json={"resposta": "aceitar"},
                headers=h,
            )
            with trava:
                codigos.append(resp.status_code)

        threads = [threading.Thread(target=responder) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)

        assert sorted(codigos) == [200, 409]
        final = cli.get(f"/api/v1/simulacoes/{sim['id']}", headers=h).json()
        assert Decimal(final["consumo_estimado_energia"]) == Decimal("0.70")


def test_criacoes_simultaneas_de_simulacao_ativa_dao_um_201_e_um_409(
    engine: Engine, cenario_concorrente: tuple[Usuario, Residencia, Categoria]
) -> None:
    dona, residencia, categoria = cenario_concorrente
    app: FastAPI = criar_app(CONFIG)

    def sessao_por_requisicao() -> Iterator[Session]:
        with Session(engine) as sessao:
            yield sessao

    app.dependency_overrides[obter_sessao] = sessao_por_requisicao
    app.dependency_overrides[obter_configuracoes] = lambda: CONFIG

    with TestClient(app) as cli:
        h = _auth(cli, dona.email)
        cli.post(
            _url_eq(str(residencia.id)),
            json={
                "nome": "TV",
                "categoria_id": str(categoria.id),
                "recurso": "energia",
                "potencia_kw": "0.20",
                "horas_uso_diario": "5",
                "reducao_uso": True,
                "essencialidade": "nao_essencial",
                "impacto_conforto_1a5": 1,
                "flexibilidade_1a5": 5,
                "esforco_1a5": 1,
                "economia_potencial": "0.30",
            },
            headers=h,
        )
        barreira = threading.Barrier(2)
        codigos: list[int] = []
        trava = threading.Lock()

        def criar() -> None:
            barreira.wait()
            resp = cli.post(_url_sim(str(residencia.id)), json={"recurso": "energia"}, headers=h)
            with trava:
                codigos.append(resp.status_code)

        threads = [threading.Thread(target=criar) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)

        assert sorted(codigos) == [201, 409]


def test_erros_inesperados_de_integridade_sobem_e_stale_data_vira_404(
    sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    servico = ServicoSimulacoes(sessao)

    def falhar_integridade() -> None:
        raise IntegrityError("x", {}, Exception("desconhecida"))

    monkeypatch.setattr(sessao, "commit", falhar_integridade)
    with pytest.raises(IntegrityError):
        servico._confirmar_criacao()
    with pytest.raises(IntegrityError):
        servico._confirmar_feedback()

    def falhar_stale() -> None:
        raise StaleDataError("linha sumiu")

    monkeypatch.setattr(sessao, "commit", falhar_stale)
    with pytest.raises(NaoEncontrado):
        servico._confirmar_feedback()
    with pytest.raises(NaoEncontrado):
        servico._confirmar_ou_404("Simulação não encontrado(a).")


def test_explicabilidade_contribuicoes_e_equipamentos_nao_recomendados(
    cliente: TestClient,
    h_ana: dict[str, str],
    h_bruno: dict[str, str],
    categorias: dict[str, Categoria],
) -> None:
    casa = _popular_casa(cliente, h_ana, categorias)
    sim = cliente.post(_url_sim(casa["id"]), json={"recurso": "energia"}, headers=h_ana).json()
    recs = cliente.get(f"/api/v1/simulacoes/{sim['id']}/recomendacoes", headers=h_ana).json()

    assert recs
    for rec in recs:
        contribs = rec["contribuicoes"]
        soma = sum(Decimal(v) for v in contribs.values())
        assert abs(soma - Decimal(rec["utilidade"])) <= Decimal("0.01")
        assert rec["explicacao"].startswith("Recomendado porque ")

    nao_recs = cliente.get(f"/api/v1/simulacoes/{sim['id']}/nao-recomendados", headers=h_ana).json()
    assert len(nao_recs) == 1
    assert nao_recs[0]["equipamento_nome"] == "Geladeira"
    assert nao_recs[0]["motivo"] == "o uso não pode ser reduzido"
    assert nao_recs[0]["explicacao"] == "Não recomendado porque o uso não pode ser reduzido."

    assert (
        cliente.get(f"/api/v1/simulacoes/{sim['id']}/nao-recomendados", headers=h_bruno).status_code
        == 404
    )
