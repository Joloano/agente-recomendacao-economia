"""Testes por propriedade do núcleo do agente usando Hypothesis."""

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.agente import AgenteRecomendador, Essencialidade, Oportunidade, Pesos, Recurso, Resposta
from app.agente.simulacao import RecomendacaoJaRespondida

_DECIMAIS_POSITIVOS = st.decimals(
    min_value=Decimal("0.001"),
    max_value=Decimal("1000"),
    allow_nan=False,
    allow_infinity=False,
    places=3,
)
_DECIMAIS_NAO_NEGATIVOS = st.decimals(
    min_value=Decimal("0"),
    max_value=Decimal("1000"),
    allow_nan=False,
    allow_infinity=False,
    places=3,
)
_ESCALA = st.integers(min_value=1, max_value=5)


@st.composite
def _pesos_validos(draw: st.DrawFn) -> Pesos:
    partes = [draw(st.integers(min_value=0, max_value=100)) for _ in range(4)]
    total = sum(partes)
    if total == 0:
        return Pesos(Decimal("1"), Decimal("0"), Decimal("0"), Decimal("0"))
    brutos = [Decimal(p) / Decimal(total) for p in partes[:3]]
    quarto = Decimal("1") - sum(brutos)
    if quarto < 0:
        brutos[0] += quarto
        quarto = Decimal("0")
    return Pesos(brutos[0], brutos[1], brutos[2], quarto)


@st.composite
def _oportunidade(
    draw: st.DrawFn,
    idx: int = 0,
    recurso: Recurso | None = None,
) -> Oportunidade:
    rec = recurso if recurso is not None else draw(st.sampled_from([Recurso.ENERGIA, Recurso.AGUA]))
    return Oportunidade(
        id=f"eq-{idx}",
        nome=f"Equipamento {idx}",
        categoria="geral",
        recurso=rec,
        consumo_diario=draw(_DECIMAIS_NAO_NEGATIVOS),
        reducao_uso=draw(st.booleans()),
        essencialidade=draw(st.sampled_from(list(Essencialidade))),
        impacto_conforto=draw(_ESCALA),
        flexibilidade=draw(_ESCALA),
        esforco=draw(_ESCALA),
        economia_potencial=draw(_DECIMAIS_NAO_NEGATIVOS),
        ordem=idx,
    )


@st.composite
def _lista_oportunidades(draw: st.DrawFn) -> list[Oportunidade]:
    n = draw(st.integers(min_value=1, max_value=12))
    return [draw(_oportunidade(idx=i)) for i in range(n)]


@given(oportunidades=_lista_oportunidades(), pesos=_pesos_validos())
def test_notas_e_utilidade_sempre_entre_1_e_5(
    oportunidades: list[Oportunidade], pesos: Pesos
) -> None:
    agente = AgenteRecomendador(recursos=[Recurso.ENERGIA, Recurso.AGUA])
    estado = agente.perceber(oportunidades)
    recs = agente.recomendar(oportunidades, pesos, estado)

    for rec in recs:
        assert Decimal("1") <= rec.notas.economia <= Decimal("5")
        assert Decimal("1") <= rec.notas.conforto <= Decimal("5")
        assert Decimal("1") <= rec.notas.flexibilidade <= Decimal("5")
        assert Decimal("1") <= rec.notas.baixo_esforco <= Decimal("5")
        assert Decimal("1") <= rec.utilidade <= Decimal("5")


@given(oportunidades=_lista_oportunidades(), pesos=_pesos_validos())
def test_elegibilidade_e_ordenacao_deterministica(
    oportunidades: list[Oportunidade], pesos: Pesos
) -> None:
    agente = AgenteRecomendador(recursos=[Recurso.ENERGIA, Recurso.AGUA])
    estado = agente.perceber(oportunidades)
    recs = agente.recomendar(oportunidades, pesos, estado)

    esperados = {
        o.id
        for o in oportunidades
        if o.reducao_uso
        and o.economia_potencial > 0
        and o.essencialidade != Essencialidade.ESSENCIAL
        and o.impacto_conforto <= 3
    }
    assert {r.oportunidade.id for r in recs} == esperados

    chaves = [
        (-r.utilidade, -r.oportunidade.economia_potencial, r.oportunidade.ordem) for r in recs
    ]
    assert chaves == sorted(chaves)


@given(
    oportunidades=_lista_oportunidades(),
    pesos=_pesos_validos(),
    respostas=st.lists(
        st.tuples(st.integers(min_value=0, max_value=11), st.sampled_from(list(Resposta))),
        min_size=1,
        max_size=20,
    ),
)
def test_consumo_nunca_negativo_e_resposta_repetida_idempotente(
    oportunidades: list[Oportunidade],
    pesos: Pesos,
    respostas: list[tuple[int, Resposta]],
) -> None:
    agente = AgenteRecomendador(recursos=[Recurso.ENERGIA, Recurso.AGUA])
    estado = agente.perceber(oportunidades)

    for idx_bruto, resp in respostas:
        alvo = oportunidades[idx_bruto % len(oportunidades)]
        antes_energia = estado.consumo_estimado.get(Recurso.ENERGIA, Decimal("0"))
        antes_agua = estado.consumo_estimado.get(Recurso.AGUA, Decimal("0"))
        historico_antes = len(estado.historico)

        ja_tratada = alvo.id not in estado.pendentes
        if ja_tratada:
            with pytest.raises(RecomendacaoJaRespondida):
                agente.responder(estado, alvo, resp)
            assert len(estado.historico) == historico_antes
        else:
            agente.responder(estado, alvo, resp)

        assert estado.consumo_estimado.get(Recurso.ENERGIA, Decimal("0")) >= Decimal("0")
        assert estado.consumo_estimado.get(Recurso.AGUA, Decimal("0")) >= Decimal("0")

        if ja_tratada or resp == Resposta.REJEITAR:
            assert estado.consumo_estimado.get(Recurso.ENERGIA, Decimal("0")) == antes_energia
            assert estado.consumo_estimado.get(Recurso.AGUA, Decimal("0")) == antes_agua


@given(
    econ_energia=_DECIMAIS_POSITIVOS,
    econ_agua=_DECIMAIS_POSITIVOS,
    pesos=_pesos_validos(),
)
def test_normalizacao_independente_entre_energia_e_agua(
    econ_energia: Decimal, econ_agua: Decimal, pesos: Pesos
) -> None:
    op_energia = Oportunidade(
        id="e1",
        nome="TV",
        categoria="lazer",
        recurso=Recurso.ENERGIA,
        consumo_diario=Decimal("10"),
        reducao_uso=True,
        essencialidade=Essencialidade.NAO_ESSENCIAL,
        impacto_conforto=1,
        flexibilidade=5,
        esforco=1,
        economia_potencial=econ_energia,
        ordem=0,
    )
    op_agua = Oportunidade(
        id="a1",
        nome="Chuveiro",
        categoria="banho",
        recurso=Recurso.AGUA,
        consumo_diario=Decimal("100"),
        reducao_uso=True,
        essencialidade=Essencialidade.NAO_ESSENCIAL,
        impacto_conforto=1,
        flexibilidade=5,
        esforco=1,
        economia_potencial=econ_agua,
        ordem=1,
    )
    agente = AgenteRecomendador(recursos=[Recurso.ENERGIA, Recurso.AGUA])
    estado = agente.perceber([op_energia, op_agua])
    recs = agente.recomendar([op_energia, op_agua], pesos, estado)
    assert len(recs) == 2
    for rec in recs:
        assert rec.notas.economia == Decimal("5")
