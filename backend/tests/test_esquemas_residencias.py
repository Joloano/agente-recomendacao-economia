from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from app.esquemas.residencias import PreferenciaEntrada, ResidenciaAtualizacao, ResidenciaCriacao

PESOS = {
    "peso_economia": "0.4",
    "peso_conforto": "0.3",
    "peso_flexibilidade": "0.2",
    "peso_baixo_esforco": "0.1",
}
RESIDENCIA: dict[str, Any] = {
    "nome": "Casa",
    "numero_moradores": 3,
    "meta_energia_kwh_dia": "10",
    "meta_agua_litros_dia": "300",
    "tarifa_energia_rs_kwh": "0.95",
    "tarifa_agua_rs_m3": "8.5",
}


def test_pesos_validos() -> None:
    pesos = PreferenciaEntrada.model_validate(PESOS).como_pesos()
    assert pesos.economia == Decimal("0.4")


@pytest.mark.parametrize("ultimo", ["0.1009", "0.0991"])
def test_soma_dentro_da_tolerancia(ultimo: str) -> None:
    PreferenciaEntrada.model_validate({**PESOS, "peso_baixo_esforco": ultimo})


@pytest.mark.parametrize("ultimo", ["0.1011", "0.0989", "0.5"])
def test_soma_fora_da_tolerancia_tem_mensagem_clara(ultimo: str) -> None:
    with pytest.raises(ValidationError, match="Os pesos devem somar 1") as erro:
        PreferenciaEntrada.model_validate({**PESOS, "peso_baixo_esforco": ultimo})
    assert "A soma enviada foi" in str(erro.value)


@pytest.mark.parametrize("valor", ["-0.1", "1.1"])
def test_peso_fora_de_0_a_1(valor: str) -> None:
    with pytest.raises(ValidationError):
        PreferenciaEntrada.model_validate({**PESOS, "peso_economia": valor})


def test_peso_faltando_ou_extra() -> None:
    with pytest.raises(ValidationError):
        PreferenciaEntrada.model_validate({k: v for k, v in PESOS.items() if k != "peso_conforto"})
    with pytest.raises(ValidationError):
        PreferenciaEntrada.model_validate({**PESOS, "outro": "0"})


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("tarifa_energia_rs_kwh", "0"),
        ("tarifa_agua_rs_m3", "-1"),
        ("meta_energia_kwh_dia", "-0.1"),
        ("numero_moradores", 0),
        ("numero_moradores", 51),
        ("tarifa_energia_rs_kwh", "0.00001"),
    ],
)
def test_limites_da_residencia(campo: str, valor: object) -> None:
    with pytest.raises(ValidationError):
        ResidenciaCriacao.model_validate({**RESIDENCIA, campo: valor})


def test_meta_zero_e_aceita() -> None:
    dados = ResidenciaCriacao.model_validate({**RESIDENCIA, "meta_agua_litros_dia": "0"})
    assert dados.meta_agua_litros_dia == 0


def test_atualizacao_parcial_permite_limpar_so_o_perfil() -> None:
    assert ResidenciaAtualizacao.model_validate({"perfil_morador": None}).perfil_morador is None
    with pytest.raises(ValidationError, match="não podem ser nulos"):
        ResidenciaAtualizacao.model_validate({"nome": None})
    with pytest.raises(ValidationError, match="ao menos um campo"):
        ResidenciaAtualizacao.model_validate({})
