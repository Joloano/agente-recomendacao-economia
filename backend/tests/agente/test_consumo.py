from decimal import Decimal

import pytest

from app.agente.consumo import consumo_diario_estimado, valor_economia_rs
from app.agente.dominio import ErroAgente, Recurso


def test_energia_e_potencia_vezes_horas() -> None:
    assert consumo_diario_estimado(
        Recurso.ENERGIA, Decimal("5"), potencia_kw=Decimal("0.12")
    ) == Decimal("0.6000")


def test_agua_converte_vazao_por_minuto_em_litros_por_dia() -> None:
    assert consumo_diario_estimado(
        Recurso.AGUA, Decimal("0.25"), vazao_litros_min=Decimal("9")
    ) == Decimal("135.0000")


def test_arredonda_a_quatro_casas_meio_para_cima() -> None:
    assert consumo_diario_estimado(
        Recurso.ENERGIA, Decimal("0.5"), potencia_kw=Decimal("0.00015")
    ) == Decimal("0.0001")


@pytest.mark.parametrize(
    ("recurso", "potencia", "vazao"),
    [
        (Recurso.ENERGIA, None, None),
        (Recurso.ENERGIA, Decimal(1), Decimal(1)),
        (Recurso.AGUA, None, None),
        (Recurso.AGUA, Decimal(1), Decimal(1)),
        (Recurso.ENERGIA, Decimal(-1), None),
    ],
)
def test_medida_incoerente_com_o_recurso_e_recusada(
    recurso: Recurso, potencia: Decimal | None, vazao: Decimal | None
) -> None:
    with pytest.raises(ErroAgente):
        consumo_diario_estimado(recurso, Decimal(1), potencia_kw=potencia, vazao_litros_min=vazao)


@pytest.mark.parametrize("horas", [Decimal(25), Decimal(-1), Decimal("NaN")])
def test_horas_fora_do_dia_sao_recusadas(horas: Decimal) -> None:
    with pytest.raises(ErroAgente):
        consumo_diario_estimado(Recurso.ENERGIA, horas, potencia_kw=Decimal(1))


def test_valor_economia_energia_multiplica_kwh_pela_tarifa() -> None:
    assert valor_economia_rs(Recurso.ENERGIA, Decimal("0.6"), Decimal("0.93")) == Decimal("0.56")


def test_valor_economia_agua_converte_litros_para_m3_e_arredonda_centavos() -> None:
    # 75 L = 0,075 m³; 0,075 * R$ 7,50/m³ = R$ 0,5625 → R$ 0,56; 100 L * 7,55/1000 = 0,755 → 0,76
    assert valor_economia_rs(Recurso.AGUA, Decimal("75"), Decimal("7.50")) == Decimal("0.56")
    assert valor_economia_rs(Recurso.AGUA, Decimal("100"), Decimal("7.55")) == Decimal("0.76")
    assert valor_economia_rs(Recurso.AGUA, Decimal(0), Decimal("7.20")) == Decimal("0.00")


@pytest.mark.parametrize(
    ("economia", "tarifa"),
    [
        (Decimal("-1"), Decimal("1")),
        (Decimal("10"), Decimal(0)),
        (Decimal("10"), Decimal("-5")),
        (Decimal("NaN"), Decimal("1")),
    ],
)
def test_valor_economia_recusa_economia_negativa_ou_tarifa_nao_positiva(
    economia: Decimal, tarifa: Decimal
) -> None:
    with pytest.raises(ErroAgente):
        valor_economia_rs(Recurso.AGUA, economia, tarifa)
