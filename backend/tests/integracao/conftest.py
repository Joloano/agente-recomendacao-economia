"""Testes de integração com PostgreSQL real.

Defina `TESTE_BANCO_URL` (ex.: postgresql+psycopg://agente:agente@localhost:5432/agente_teste)
para rodá-los; sem a variável, são pulados. O CI sempre a define.
O banco é recriado do zero pelas migrações a cada sessão de testes.
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url
from sqlalchemy.orm import Session

from app.core.banco import obter_sessao
from app.core.config import obter_configuracoes
from app.fabrica import criar_app
from app.modelos import Papel, Usuario
from tests.integracao.fabricas import CONFIG, _auth, _criar_usuario

URL = os.environ.get("TESTE_BANCO_URL")
PASTA_BACKEND = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.skipif(URL is None, reason="TESTE_BANCO_URL não definida")


def configuracao_alembic(url: str) -> Config:
    config = Config(str(PASTA_BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(PASTA_BACKEND / "alembic"))
    # "%" precisa ser escapado: o arquivo .ini usa interpolação.
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return config


@pytest.fixture(scope="session")
def url_banco() -> str:
    if URL is None:
        pytest.skip("TESTE_BANCO_URL não definida")
    # Proteção: os testes apagam e recriam o banco inteiro.
    if not (make_url(URL).database or "").endswith("_teste"):
        pytest.exit("TESTE_BANCO_URL precisa apontar para um banco terminado em _teste", 2)
    return URL


@pytest.fixture(scope="session")
def engine(url_banco: str) -> Iterator[Engine]:
    config = configuracao_alembic(url_banco)
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    engine = create_engine(url_banco)
    yield engine
    engine.dispose()


@pytest.fixture
def sessao(engine: Engine) -> Iterator[Session]:
    """Sessão dentro de uma transação desfeita ao fim de cada teste."""
    with engine.connect() as conexao:
        transacao = conexao.begin()
        with Session(bind=conexao, join_transaction_mode="create_savepoint") as sessao:
            yield sessao
        transacao.rollback()


# ---------- API: app, usuários e cabeçalhos de autenticação ----------
@pytest.fixture
def cliente(sessao: Session) -> Iterator[TestClient]:
    app: FastAPI = criar_app(CONFIG)
    app.dependency_overrides[obter_sessao] = lambda: sessao
    app.dependency_overrides[obter_configuracoes] = lambda: CONFIG
    with TestClient(app) as cliente:
        yield cliente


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
