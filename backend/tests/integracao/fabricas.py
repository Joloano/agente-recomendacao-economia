"""Construtores e atalhos compartilhados pelos testes de integração."""

from decimal import Decimal
from typing import Any, TypeVar

import factory
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.agente import Essencialidade, Recurso
from app.core.config import Ambiente, Configuracoes
from app.core.seguranca import gerar_hash
from app.modelos import (
    Categoria,
    Equipamento,
    Papel,
    Recomendacao,
    RecursoSimulacao,
    Residencia,
    Simulacao,
    Usuario,
)

CONFIG = Configuracoes(_env_file=None, ambiente=Ambiente.TESTE, jwt_segredo="t" * 48)
SENHA = "uma senha bem longa"
URL_RESIDENCIAS = "/api/v1/residencias"
DADOS: dict[str, Any] = {
    "nome": "Casa da praia",
    "numero_moradores": 3,
    "meta_energia_kwh_dia": "8.5",
    "meta_agua_litros_dia": "450",
    "tarifa_energia_rs_kwh": "0.9312",
    "tarifa_agua_rs_m3": "7.2",
}


def _usuario(email: str = "ana@exemplo.com") -> Usuario:
    return Usuario(nome="Ana", email=email, senha_hash="hash")


def _residencia(usuario: Usuario) -> Residencia:
    return Residencia(
        usuario=usuario,
        nome="Casa",
        numero_moradores=3,
        meta_energia_kwh_dia=Decimal("8.5"),
        meta_agua_litros_dia=Decimal(450),
        tarifa_energia_rs_kwh=Decimal("0.93"),
        tarifa_agua_rs_m3=Decimal("7.2"),
    )


def _equipamento(residencia: Residencia, categoria: Categoria, **mudancas: Any) -> Equipamento:
    dados: dict[str, Any] = {
        "residencia": residencia,
        "categoria": categoria,
        "nome": "TV",
        "recurso": Recurso.ENERGIA,
        "potencia_kw": Decimal("0.12"),
        "horas_uso_diario": Decimal(5),
        "consumo_diario_estimado": Decimal("0.6"),
        "reducao_uso": True,
        "essencialidade": Essencialidade.NAO_ESSENCIAL,
        "impacto_conforto_1a5": 2,
        "flexibilidade_1a5": 4,
        "esforco_1a5": 1,
        "economia_potencial": Decimal("0.2"),
    }
    return Equipamento(**{**dados, **mudancas})


def _simulacao(residencia: Residencia, **mudancas: Any) -> Simulacao:
    dados: dict[str, Any] = {
        "residencia": residencia,
        "recurso": RecursoSimulacao.ENERGIA,
        "consumo_inicial_energia": Decimal("0.6"),
        "consumo_estimado_energia": Decimal("0.6"),
    }
    return Simulacao(**{**dados, **mudancas})


def _recomendacao(simulacao: Simulacao, equipamento: Equipamento, posicao: int = 1) -> Recomendacao:
    return Recomendacao(
        simulacao=simulacao,
        equipamento=equipamento,
        nota_economia=Decimal(5),
        nota_conforto=Decimal(4),
        nota_flexibilidade=Decimal(4),
        nota_baixo_esforco=Decimal(5),
        utilidade=Decimal("4.4"),
        posicao=posicao,
    )


def _criar_usuario(sessao: Session, email: str, papel: Papel = Papel.CLIENTE) -> Usuario:
    usuario = Usuario(nome="Pessoa", email=email, senha_hash=gerar_hash(SENHA), papel=papel)
    sessao.add(usuario)
    sessao.flush()
    return usuario


_T = TypeVar("_T")


def persistir(sessao: Session, instancia: _T) -> _T:
    sessao.add(instancia)
    sessao.flush()
    return instancia


class UsuarioFactory(factory.Factory):
    class Meta:
        model = Usuario

    nome = factory.Sequence(lambda n: f"Pessoa {n}")
    email = factory.Sequence(lambda n: f"usuario{n}@exemplo.com")
    senha_hash = factory.LazyFunction(lambda: gerar_hash(SENHA))
    papel = Papel.CLIENTE


class CategoriaFactory(factory.Factory):
    class Meta:
        model = Categoria

    nome = factory.Sequence(lambda n: f"Categoria {n}")
    recurso = Recurso.ENERGIA
    descricao_acao = "Reduzir o tempo de uso do equipamento."


class ResidenciaFactory(factory.Factory):
    class Meta:
        model = Residencia

    usuario = factory.SubFactory(UsuarioFactory)
    nome = factory.Sequence(lambda n: f"Casa {n}")
    numero_moradores = 3
    meta_energia_kwh_dia = Decimal("8.5000")
    meta_agua_litros_dia = Decimal("450.0000")
    tarifa_energia_rs_kwh = Decimal("0.9300")
    tarifa_agua_rs_m3 = Decimal("7.2000")


class EquipamentoFactory(factory.Factory):
    class Meta:
        model = Equipamento

    residencia = factory.SubFactory(ResidenciaFactory)
    categoria = factory.SubFactory(CategoriaFactory)
    nome = factory.Sequence(lambda n: f"Equipamento {n}")
    recurso = Recurso.ENERGIA
    potencia_kw = Decimal("0.1200")
    horas_uso_diario = Decimal("5.0000")
    consumo_diario_estimado = Decimal("0.6000")
    reducao_uso = True
    essencialidade = Essencialidade.NAO_ESSENCIAL
    impacto_conforto_1a5 = 2
    flexibilidade_1a5 = 4
    esforco_1a5 = 1
    economia_potencial = Decimal("0.2000")


class SimulacaoFactory(factory.Factory):
    class Meta:
        model = Simulacao

    residencia = factory.SubFactory(ResidenciaFactory)
    recurso = RecursoSimulacao.ENERGIA
    consumo_inicial_energia = Decimal("0.6000")
    consumo_estimado_energia = Decimal("0.6000")


def _auth(cliente: TestClient, email: str) -> dict[str, str]:
    resposta = cliente.post("/api/v1/auth/login", data={"username": email, "password": SENHA})
    assert resposta.status_code == 200, resposta.text
    return {"Authorization": f"Bearer {resposta.json()['access_token']}"}


def _nova(cliente: TestClient, h: dict[str, str], **mudancas: Any) -> dict[str, Any]:
    resposta = cliente.post(URL_RESIDENCIAS, json={**DADOS, **mudancas}, headers=h)
    assert resposta.status_code == 201, resposta.text
    corpo: dict[str, Any] = resposta.json()
    return corpo
