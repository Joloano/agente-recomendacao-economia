import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.agente import Essencialidade, Recurso, Resposta
from app.esquemas.simulacoes import FeedbackEntrada, SimulacaoCriacao
from app.modelos import (
    Categoria,
    Equipamento,
    Feedback,
    Preferencia,
    Recomendacao,
    RecursoSimulacao,
    Residencia,
    Simulacao,
    StatusRecomendacao,
    StatusSimulacao,
    Usuario,
)
from app.servicos.simulacoes import (
    PESOS_EQUILIBRADOS,
    _pesos_da_residencia,
    montar_recomendacao_saida,
    montar_simulacao_saida,
)


@pytest.mark.parametrize("recurso", ["energia", "agua", "ambos"])
def test_simulacao_criacao_aceita_recursos_validos(recurso: str) -> None:
    dados = SimulacaoCriacao.model_validate({"recurso": recurso})
    assert dados.recurso.value == recurso


@pytest.mark.parametrize("invalido", [{"recurso": "gas"}, {"recurso": "energia", "extra": 1}, {}])
def test_simulacao_criacao_recusa_recurso_invalido_ou_extra(invalido: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        SimulacaoCriacao.model_validate(invalido)


@pytest.mark.parametrize("resposta", ["aceitar", "rejeitar"])
def test_feedback_entrada_aceita_respostas_validas(resposta: str) -> None:
    dados = FeedbackEntrada.model_validate({"resposta": resposta})
    assert dados.resposta.value == resposta


@pytest.mark.parametrize("invalido", [{"resposta": "talvez"}, {"resposta": "aceitar", "x": 1}, {}])
def test_feedback_entrada_recusa_resposta_invalida_ou_extra(invalido: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        FeedbackEntrada.model_validate(invalido)


def test_pesos_da_residencia_usa_equilibrados_quando_sem_preferencia() -> None:
    assert _pesos_da_residencia(None) == PESOS_EQUILIBRADOS
    pref = Preferencia(
        peso_economia=Decimal("0.5"),
        peso_conforto=Decimal("0.2"),
        peso_flexibilidade=Decimal("0.2"),
        peso_baixo_esforco=Decimal("0.1"),
    )
    assert _pesos_da_residencia(pref).economia == Decimal("0.5")


def test_montar_saidas_calcula_resumo_metas_e_economia_em_reais() -> None:
    agora = datetime.now(UTC)
    dona = Usuario(id=uuid.uuid4(), nome="Ana", email="ana@exemplo.com", senha_hash="h")
    casa = Residencia(
        id=uuid.uuid4(),
        usuario=dona,
        nome="Casa",
        numero_moradores=3,
        meta_energia_kwh_dia=Decimal("0.5000"),
        meta_agua_litros_dia=Decimal("300.0000"),
        tarifa_energia_rs_kwh=Decimal("1.0000"),
        tarifa_agua_rs_m3=Decimal("10.0000"),
    )
    cat_e = Categoria(
        id=uuid.uuid4(),
        nome="entretenimento",
        recurso=Recurso.ENERGIA,
        descricao_acao="Desligar a TV.",
    )
    cat_a = Categoria(
        id=uuid.uuid4(),
        nome="banho",
        recurso=Recurso.AGUA,
        descricao_acao="Reduzir o tempo de banho.",
    )
    tv = Equipamento(
        id=uuid.uuid4(),
        residencia=casa,
        categoria=cat_e,
        nome="TV",
        recurso=Recurso.ENERGIA,
        potencia_kw=Decimal("0.12"),
        horas_uso_diario=Decimal(5),
        consumo_diario_estimado=Decimal("0.6000"),
        reducao_uso=True,
        essencialidade=Essencialidade.NAO_ESSENCIAL,
        impacto_conforto_1a5=2,
        flexibilidade_1a5=4,
        esforco_1a5=1,
        economia_potencial=Decimal("0.2000"),
    )
    chuveiro = Equipamento(
        id=uuid.uuid4(),
        residencia=casa,
        categoria=cat_a,
        nome="Chuveiro",
        recurso=Recurso.AGUA,
        vazao_litros_min=Decimal(10),
        horas_uso_diario=Decimal("0.5"),
        consumo_diario_estimado=Decimal("300.0000"),
        reducao_uso=True,
        essencialidade=Essencialidade.IMPORTANTE,
        impacto_conforto_1a5=2,
        flexibilidade_1a5=3,
        esforco_1a5=2,
        economia_potencial=Decimal("50.0000"),
    )
    sim = Simulacao(
        id=uuid.uuid4(),
        residencia=casa,
        recurso=RecursoSimulacao.AMBOS,
        status=StatusSimulacao.ATIVA,
        consumo_inicial_energia=Decimal("0.6000"),
        consumo_estimado_energia=Decimal("0.4000"),
        consumo_inicial_agua=Decimal("300.0000"),
        consumo_estimado_agua=Decimal("300.0000"),
        criado_em=agora,
        atualizado_em=agora,
    )
    rec_e = Recomendacao(
        id=uuid.uuid4(),
        simulacao=sim,
        equipamento=tv,
        nota_economia=Decimal(5),
        nota_conforto=Decimal(4),
        nota_flexibilidade=Decimal(4),
        nota_baixo_esforco=Decimal(5),
        utilidade=Decimal("4.5000"),
        posicao=1,
        status=StatusRecomendacao.ACEITA,
    )
    rec_e.feedback = Feedback(
        id=uuid.uuid4(),
        usuario_id=dona.id,
        resposta=Resposta.ACEITAR,
        consumo_antes=Decimal("0.6000"),
        consumo_depois=Decimal("0.4000"),
        registrado_em=agora,
    )
    rec_a = Recomendacao(
        id=uuid.uuid4(),
        simulacao=sim,
        equipamento=chuveiro,
        nota_economia=Decimal(5),
        nota_conforto=Decimal(4),
        nota_flexibilidade=Decimal(3),
        nota_baixo_esforco=Decimal(4),
        utilidade=Decimal("4.0000"),
        posicao=2,
        status=StatusRecomendacao.PENDENTE,
    )

    saida_sim = montar_simulacao_saida(sim)
    assert saida_sim.contagem.aceitas == 1
    assert saida_sim.contagem.pendentes == 1
    assert saida_sim.contagem.total == 2
    assert saida_sim.resumo_energia is not None
    assert saida_sim.resumo_energia.meta_atingida is True
    assert saida_sim.resumo_energia.economia_diaria == Decimal("0.2000")
    assert saida_sim.resumo_energia.economia_mensal == Decimal("6.0000")
    assert saida_sim.resumo_energia.economia_diaria_rs == Decimal("0.20")
    assert saida_sim.resumo_energia.economia_mensal_rs == Decimal("6.00")
    assert saida_sim.economia_total_mensal_rs == Decimal("6.00")

    saida_rec_a = montar_recomendacao_saida(rec_a, casa)
    assert saida_rec_a.unidade == "L"
    assert saida_rec_a.economia_diaria_rs == Decimal("0.50")  # 50 L = 0,05 m³ * R$ 10
    assert saida_rec_a.economia_mensal_rs == Decimal("15.00")  # 1,5 m³ * R$ 10
    assert saida_rec_a.feedback is None

    saida_rec_e = montar_recomendacao_saida(rec_e, casa)
    assert saida_rec_e.feedback is not None
    assert saida_rec_e.feedback.resposta is Resposta.ACEITAR
