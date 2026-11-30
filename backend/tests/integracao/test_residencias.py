"""API de residências e preferências, contra o PostgreSQL real."""

import threading
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agente import Recurso, Resposta
from app.core.banco import obter_sessao
from app.core.config import Ambiente, Configuracoes, obter_configuracoes
from app.core.erros import NaoEncontrado
from app.core.seguranca import gerar_hash
from app.esquemas.residencias import PreferenciaEntrada, ResidenciaAtualizacao
from app.fabrica import criar_app
from app.modelos import (
    Categoria,
    Equipamento,
    Feedback,
    Papel,
    Preferencia,
    Recomendacao,
    Residencia,
    Simulacao,
    Usuario,
)
from app.servicos.residencias import MENSAGEM_DONO_INVALIDO, ServicoResidencias
from tests.integracao.test_modelos import _equipamento, _recomendacao, _residencia, _simulacao

CONFIG = Configuracoes(_env_file=None, ambiente=Ambiente.TESTE, jwt_segredo="t" * 48)
SENHA = "uma senha bem longa"
URL = "/api/v1/residencias"
DADOS: dict[str, Any] = {
    "nome": "Casa da praia",
    "numero_moradores": 3,
    "meta_energia_kwh_dia": "8.5",
    "meta_agua_litros_dia": "450",
    "tarifa_energia_rs_kwh": "0.9312",
    "tarifa_agua_rs_m3": "7.2",
}
PESOS = {
    "peso_economia": "0.4",
    "peso_conforto": "0.3",
    "peso_flexibilidade": "0.2",
    "peso_baixo_esforco": "0.1",
}


@pytest.fixture
def cliente(sessao: Session) -> Iterator[TestClient]:
    app: FastAPI = criar_app(CONFIG)
    app.dependency_overrides[obter_sessao] = lambda: sessao
    app.dependency_overrides[obter_configuracoes] = lambda: CONFIG
    with TestClient(app) as cliente:
        yield cliente


def _criar_usuario(sessao: Session, email: str, papel: Papel = Papel.CLIENTE) -> Usuario:
    usuario = Usuario(nome="Pessoa", email=email, senha_hash=gerar_hash(SENHA), papel=papel)
    sessao.add(usuario)
    sessao.flush()
    return usuario


def _auth(cliente: TestClient, email: str) -> dict[str, str]:
    resposta = cliente.post("/api/v1/auth/login", data={"username": email, "password": SENHA})
    assert resposta.status_code == 200, resposta.text
    return {"Authorization": f"Bearer {resposta.json()['access_token']}"}


@pytest.fixture
def ana(sessao: Session) -> Usuario:
    return _criar_usuario(sessao, "ana@exemplo.com")


@pytest.fixture
def bia(sessao: Session) -> Usuario:
    return _criar_usuario(sessao, "bia@exemplo.com")


@pytest.fixture
def h_ana(cliente: TestClient, ana: Usuario) -> dict[str, str]:
    return _auth(cliente, ana.email)


@pytest.fixture
def h_bia(cliente: TestClient, bia: Usuario) -> dict[str, str]:
    return _auth(cliente, bia.email)


@pytest.fixture
def h_admin(cliente: TestClient, sessao: Session) -> dict[str, str]:
    return _auth(cliente, _criar_usuario(sessao, "chefe@exemplo.com", Papel.ADMIN).email)


def _nova(cliente: TestClient, h: dict[str, str], **mudancas: Any) -> dict[str, Any]:
    resposta = cliente.post(URL, json={**DADOS, **mudancas}, headers=h)
    assert resposta.status_code == 201, resposta.text
    corpo: dict[str, Any] = resposta.json()
    return corpo


# ---------- CRUD do cliente ----------
def test_cliente_cria_le_atualiza_e_exclui(
    cliente: TestClient, ana: Usuario, h_ana: dict[str, str]
) -> None:
    criada = _nova(cliente, h_ana)
    assert criada["usuario_id"] == str(ana.id)
    assert Decimal(criada["tarifa_energia_rs_kwh"]) == Decimal("0.9312")
    assert criada["preferencia"] is None
    caminho = f"{URL}/{criada['id']}"

    assert cliente.get(caminho, headers=h_ana).json()["nome"] == "Casa da praia"

    resposta = cliente.patch(
        caminho, json={"nome": "Apartamento", "perfil_morador": "familia"}, headers=h_ana
    )
    assert resposta.status_code == 200
    assert resposta.json()["nome"] == "Apartamento"
    assert resposta.json()["tarifa_agua_rs_m3"] == criada["tarifa_agua_rs_m3"]
    limpo = cliente.patch(caminho, json={"perfil_morador": None}, headers=h_ana)
    assert limpo.json()["perfil_morador"] is None

    assert cliente.delete(caminho, headers=h_ana).status_code == 204
    assert cliente.get(caminho, headers=h_ana).status_code == 404


def test_lista_so_as_proprias_e_ignora_filtro_de_dono(
    cliente: TestClient, bia: Usuario, h_ana: dict[str, str], h_bia: dict[str, str]
) -> None:
    _nova(cliente, h_ana, nome="A1")
    _nova(cliente, h_ana, nome="A2")
    _nova(cliente, h_bia, nome="B1")

    corpo = cliente.get(URL, params={"usuario_id": str(bia.id)}, headers=h_ana).json()

    assert corpo["total"] == 2
    assert {r["nome"] for r in corpo["itens"]} == {"A1", "A2"}


# ---------- autorização ----------
@pytest.mark.parametrize(
    "caso",
    [
        ("get", "", None),
        ("patch", "", {"nome": "Invadida"}),
        ("delete", "", None),
        ("put", "/preferencias", PESOS),
    ],
)
def test_residencia_alheia_responde_404(
    cliente: TestClient,
    h_ana: dict[str, str],
    h_bia: dict[str, str],
    caso: tuple[str, str, dict[str, Any] | None],
) -> None:
    metodo, sufixo, corpo = caso
    da_bia = _nova(cliente, h_bia)
    caminho = f"{URL}/{da_bia['id']}{sufixo}"
    extra = {"json": corpo} if corpo else {}

    alheia = cliente.request(metodo.upper(), caminho, headers=h_ana, **extra)
    inexistente = cliente.request(
        metodo.upper(), f"{URL}/{uuid.uuid4()}{sufixo}", headers=h_ana, **extra
    )

    assert alheia.status_code == inexistente.status_code == 404
    assert alheia.headers["content-type"] == "application/problem+json"
    assert alheia.json()["detail"] == inexistente.json()["detail"]
    # Nada mudou para a dona.
    assert cliente.get(f"{URL}/{da_bia['id']}", headers=h_bia).json()["nome"] == DADOS["nome"]


def test_sem_token_responde_401(cliente: TestClient) -> None:
    assert cliente.get(URL).status_code == 401
    assert cliente.post(URL, json=DADOS).status_code == 401


def test_cliente_nao_cria_para_outra_conta(
    cliente: TestClient, bia: Usuario, h_ana: dict[str, str]
) -> None:
    resposta = cliente.post(URL, json={**DADOS, "usuario_id": str(bia.id)}, headers=h_ana)
    assert resposta.status_code == 403
    assert resposta.headers["content-type"] == "application/problem+json"


def test_cliente_pode_informar_o_proprio_id(
    cliente: TestClient, ana: Usuario, h_ana: dict[str, str]
) -> None:
    assert _nova(cliente, h_ana, usuario_id=str(ana.id))["usuario_id"] == str(ana.id)


# ---------- admin ----------
def test_admin_ve_todas_filtra_por_dono_e_pagina(
    cliente: TestClient,
    ana: Usuario,
    h_ana: dict[str, str],
    h_bia: dict[str, str],
    h_admin: dict[str, str],
) -> None:
    for i in range(3):
        _nova(cliente, h_ana, nome=f"A{i}")
    _nova(cliente, h_bia, nome="Bia")

    todas = cliente.get(URL, headers=h_admin).json()
    da_ana = cliente.get(
        URL, params={"usuario_id": str(ana.id), "tamanho": 2, "pagina": 2}, headers=h_admin
    ).json()

    assert todas["total"] == 4
    assert da_ana["total"] == 3
    assert da_ana["paginas"] == 2
    assert len(da_ana["itens"]) == 1


def test_admin_gerencia_residencia_de_cliente(
    cliente: TestClient, ana: Usuario, h_ana: dict[str, str], h_admin: dict[str, str]
) -> None:
    criada = _nova(cliente, h_admin, usuario_id=str(ana.id))
    caminho = f"{URL}/{criada['id']}"

    assert criada["usuario_id"] == str(ana.id)
    assert cliente.get(caminho, headers=h_ana).status_code == 200
    assert cliente.patch(caminho, json={"numero_moradores": 5}, headers=h_admin).status_code == 200
    assert cliente.put(f"{caminho}/preferencias", json=PESOS, headers=h_admin).status_code == 200
    assert cliente.delete(caminho, headers=h_admin).status_code == 204


def test_admin_com_dono_inexistente_recebe_422(
    cliente: TestClient, h_admin: dict[str, str]
) -> None:
    resposta = cliente.post(URL, json={**DADOS, "usuario_id": str(uuid.uuid4())}, headers=h_admin)
    assert resposta.status_code == 422
    assert resposta.headers["content-type"] == "application/problem+json"
    assert resposta.json()["erros"] == [{"campo": "usuario_id", "mensagem": MENSAGEM_DONO_INVALIDO}]


def test_admin_nao_cria_para_dono_inativo(
    cliente: TestClient, sessao: Session, bia: Usuario, h_admin: dict[str, str]
) -> None:
    bia.ativo = False
    sessao.flush()
    resposta = cliente.post(URL, json={**DADOS, "usuario_id": str(bia.id)}, headers=h_admin)
    assert resposta.status_code == 422
    assert resposta.json()["erros"][0]["campo"] == "usuario_id"


def test_admin_le_residencia_alheia_e_recebe_422_em_pesos_invalidos(
    cliente: TestClient, h_bia: dict[str, str], h_admin: dict[str, str]
) -> None:
    caminho = f"{URL}/{_nova(cliente, h_bia)['id']}"
    assert cliente.get(caminho, headers=h_admin).status_code == 200
    resposta = cliente.put(
        f"{caminho}/preferencias", json={**PESOS, "peso_economia": "0.9"}, headers=h_admin
    )
    assert resposta.status_code == 422
    assert resposta.json()["erros"][0]["campo"] == "preferencia"


# ---------- validação ----------
@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("tarifa_energia_rs_kwh", "0"),
        ("tarifa_agua_rs_m3", "-2"),
        ("meta_energia_kwh_dia", "-1"),
        ("numero_moradores", 0),
        ("nome", " "),
    ],
)
def test_limites_invalidos_respondem_422(
    cliente: TestClient, h_ana: dict[str, str], campo: str, valor: object
) -> None:
    resposta = cliente.post(URL, json={**DADOS, campo: valor}, headers=h_ana)
    assert resposta.status_code == 422
    assert resposta.headers["content-type"] == "application/problem+json"
    assert resposta.json()["erros"][0]["campo"] == campo


def test_patch_vazio_ou_com_dono_responde_422(cliente: TestClient, h_ana: dict[str, str]) -> None:
    caminho = f"{URL}/{_nova(cliente, h_ana)['id']}"
    assert cliente.patch(caminho, json={}, headers=h_ana).status_code == 422
    resposta = cliente.patch(caminho, json={"usuario_id": str(uuid.uuid4())}, headers=h_ana)
    assert resposta.status_code == 422


# ---------- preferências ----------
def test_define_e_substitui_preferencias(
    cliente: TestClient, sessao: Session, h_ana: dict[str, str]
) -> None:
    caminho = f"{URL}/{_nova(cliente, h_ana)['id']}/preferencias"

    primeira = cliente.put(caminho, json=PESOS, headers=h_ana)
    novos = {**PESOS, "peso_economia": "0.1", "peso_baixo_esforco": "0.4"}
    segunda = cliente.put(caminho, json=novos, headers=h_ana)

    assert primeira.status_code == segunda.status_code == 200
    assert Decimal(segunda.json()["preferencia"]["peso_economia"]) == Decimal("0.1")
    assert sessao.scalar(select(func.count()).select_from(Preferencia)) == 1


def test_pesos_que_nao_somam_1_respondem_422_com_mensagem_clara(
    cliente: TestClient, h_ana: dict[str, str]
) -> None:
    caminho = f"{URL}/{_nova(cliente, h_ana)['id']}/preferencias"

    resposta = cliente.put(caminho, json={**PESOS, "peso_economia": "0.5"}, headers=h_ana)

    assert resposta.status_code == 422
    assert resposta.headers["content-type"] == "application/problem+json"
    assert resposta.json()["erros"][0]["campo"] == "preferencia"
    mensagem = resposta.json()["erros"][0]["mensagem"]
    assert "Os pesos devem somar 1" in mensagem
    assert "1.1" in mensagem


def test_peso_acima_de_1_responde_422(cliente: TestClient, h_ana: dict[str, str]) -> None:
    caminho = f"{URL}/{_nova(cliente, h_ana)['id']}/preferencias"
    resposta = cliente.put(caminho, json={**PESOS, "peso_conforto": "1.2"}, headers=h_ana)
    assert resposta.status_code == 422
    assert resposta.json()["erros"][0]["campo"] == "peso_conforto"


def test_soma_no_limite_da_tolerancia_e_aceita(cliente: TestClient, h_ana: dict[str, str]) -> None:
    caminho = f"{URL}/{_nova(cliente, h_ana)['id']}/preferencias"
    resposta = cliente.put(caminho, json={**PESOS, "peso_baixo_esforco": "0.101"}, headers=h_ana)
    assert resposta.status_code == 200


# ---------- exclusão em cascata e banco ----------
def test_exclusao_apaga_equipamentos_simulacoes_e_historico(
    cliente: TestClient, sessao: Session, ana: Usuario, bia: Usuario, h_ana: dict[str, str]
) -> None:
    categoria = Categoria(nome="tv", recurso=Recurso.ENERGIA, descricao_acao="Desligar a TV.")
    ids = {}
    for dona in (ana, bia):
        residencia = _residencia(dona)
        equipamento = _equipamento(residencia, categoria)
        removido = _equipamento(residencia, categoria, nome="Velho", removido_em=datetime.now(UTC))
        recomendacao = _recomendacao(_simulacao(residencia), equipamento)
        recomendacao.feedback = Feedback(
            usuario=dona,
            resposta=Resposta.ACEITAR,
            consumo_antes=Decimal("0.6"),
            consumo_depois=Decimal("0.4"),
        )
        residencia.preferencia = Preferencia(**{k: Decimal(v) for k, v in PESOS.items()})
        sessao.add_all([residencia, removido, recomendacao])
        sessao.flush()
        ids[dona.id] = residencia.id
    sessao.expunge_all()

    assert cliente.delete(f"{URL}/{ids[ana.id]}", headers=h_ana).status_code == 204

    # Só a residência da Bia sobra, com tudo o que é dela (2 equipamentos, 1 de cada resto).
    esperado = {
        Residencia: 1,
        Preferencia: 1,
        Equipamento: 2,
        Simulacao: 1,
        Recomendacao: 1,
        Feedback: 1,
        Categoria: 1,
    }
    for modelo, quantidade in esperado.items():
        assert sessao.scalar(select(func.count()).select_from(modelo)) == quantidade, modelo
    assert sessao.scalar(select(Residencia.id)) == ids[bia.id]
    assert set(sessao.scalars(select(Equipamento.residencia_id))) == {ids[bia.id]}


def test_banco_recusa_tarifa_zero(sessao: Session, ana: Usuario) -> None:
    residencia = _residencia(ana)
    residencia.tarifa_agua_rs_m3 = Decimal(0)
    sessao.add(residencia)
    with pytest.raises(IntegrityError, match="tarifas_positivas"):
        sessao.flush()


# ---------- concorrência (transações reais, fora do rollback por teste) ----------
@pytest.fixture
def confirmados(engine: Engine) -> Iterator[tuple[Usuario, Residencia]]:
    """Dona e residência confirmadas no banco, apagadas ao fim (cascata pelo usuário)."""
    with Session(engine, expire_on_commit=False) as sessao:
        dona = _criar_usuario(sessao, f"{uuid.uuid4().hex}@exemplo.com")
        residencia = _residencia(dona)
        sessao.add(residencia)
        sessao.commit()
    try:
        yield dona, residencia
    finally:
        with Session(engine) as limpeza:
            limpeza.execute(delete(Usuario).where(Usuario.id == dona.id))
            limpeza.commit()


def test_puts_simultaneos_de_preferencias_nao_dao_500(
    engine: Engine, confirmados: tuple[Usuario, Residencia]
) -> None:
    dona, residencia = confirmados
    app: FastAPI = criar_app(CONFIG)

    def sessao_por_requisicao() -> Iterator[Session]:
        with Session(engine) as sessao:
            yield sessao

    app.dependency_overrides[obter_sessao] = sessao_por_requisicao
    app.dependency_overrides[obter_configuracoes] = lambda: CONFIG
    barreira = threading.Barrier(2)
    respostas: list[int] = []
    trava = threading.Lock()
    caminho = f"{URL}/{residencia.id}/preferencias"

    with TestClient(app) as cliente:
        h = _auth(cliente, dona.email)

        def enviar(pesos: dict[str, str]) -> None:
            barreira.wait()
            codigo = cliente.put(caminho, json=pesos, headers=h).status_code
            with trava:
                respostas.append(codigo)

        outros = {**PESOS, "peso_economia": "0.1", "peso_baixo_esforco": "0.4"}
        threads = [threading.Thread(target=enviar, args=(p,)) for p in (PESOS, outros)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)

    assert respostas == [200, 200]
    with Session(engine) as sessao:
        total = sessao.scalar(
            select(func.count())
            .select_from(Preferencia)
            .where(Preferencia.residencia_id == residencia.id)
        )
    assert total == 1


@pytest.mark.parametrize("acao", ["patch", "put"])
def test_alterar_residencia_excluida_por_outra_requisicao_da_404(
    engine: Engine, confirmados: tuple[Usuario, Residencia], acao: str
) -> None:
    dona, residencia = confirmados
    with Session(engine) as primeira, Session(engine) as segunda:
        servico = ServicoResidencias(primeira)
        solicitante = primeira.get(Usuario, dona.id)
        assert solicitante is not None
        servico.obter(solicitante, residencia.id)  # carregada antes da exclusão
        segunda.execute(delete(Residencia).where(Residencia.id == residencia.id))
        segunda.commit()

        with pytest.raises(NaoEncontrado):
            if acao == "patch":
                dados = ResidenciaAtualizacao(numero_moradores=2)
                servico.atualizar(solicitante, residencia.id, dados)
            else:
                pesos = PreferenciaEntrada.model_validate(PESOS)
                servico.definir_preferencias(solicitante, residencia.id, pesos)
