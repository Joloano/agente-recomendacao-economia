"""Testes unitários da explicabilidade das recomendações."""

from decimal import Decimal

from app.agente import Criterio, Notas, Pesos, gerar_explicacao


def test_explica_destacando_prioridade_alta_e_segundo_criterio() -> None:
    notas = Notas(
        economia=Decimal("5"),
        conforto=Decimal("3"),
        flexibilidade=Decimal("3"),
        baixo_esforco=Decimal("5"),
    )
    pesos = Pesos(
        economia=Decimal("0.55"),
        conforto=Decimal("0.15"),
        flexibilidade=Decimal("0.10"),
        baixo_esforco=Decimal("0.20"),
    )

    texto = gerar_explicacao(notas, pesos)

    assert texto == "Recomendado porque você prioriza economia e exige pouco esforço."


def test_explica_com_apenas_um_criterio_positivo() -> None:
    notas = Notas(
        economia=Decimal("1"),
        conforto=Decimal("4"),
        flexibilidade=Decimal("2"),
        baixo_esforco=Decimal("1"),
    )
    pesos = Pesos(
        economia=Decimal("0"),
        conforto=Decimal("1"),
        flexibilidade=Decimal("0"),
        baixo_esforco=Decimal("0"),
    )

    texto = gerar_explicacao(notas, pesos)

    assert texto == "Recomendado porque você prioriza conforto."


def test_explica_com_pesos_equilibrados() -> None:
    notas = Notas(
        economia=Decimal("5"),
        conforto=Decimal("2"),
        flexibilidade=Decimal("4"),
        baixo_esforco=Decimal("2"),
    )
    pesos = Pesos(
        economia=Decimal("0.25"),
        conforto=Decimal("0.25"),
        flexibilidade=Decimal("0.25"),
        baixo_esforco=Decimal("0.25"),
    )

    texto = gerar_explicacao(notas, pesos)

    assert texto == "Recomendado porque oferece boa economia e tem uso flexível."
    assert set(Criterio)
