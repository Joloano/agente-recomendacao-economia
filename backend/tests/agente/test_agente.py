from decimal import Decimal

import pytest

from app.agente import (
    FABRICA_PADRAO,
    AgenteRecomendador,
    CalculadoraUtilidade,
    Criterio,
    ErroAgente,
    Essencialidade,
    EstrategiaAgua,
    EstrategiaEnergia,
    FabricaEstrategia,
    Recomendacao,
    RecomendacaoJaRespondida,
    Recurso,
    Resposta,
)
from tests.agente.construtor import PESOS_EQUILIBRADOS, oportunidade

CASA = [
    oportunidade(id="E1", nome="Geladeira", categoria="cozinha", consumo_diario="4",
                 essencialidade=Essencialidade.ESSENCIAL, economia_potencial=0, ordem=1),
    oportunidade(id="E2", nome="Lavadora", categoria="lavanderia", consumo_diario="0.7",
                 economia_potencial="0.16", ordem=2),
    oportunidade(id="E3", nome="TV", categoria="entretenimento", consumo_diario="0.5",
                 economia_potencial="0.3", impacto_conforto=1, esforco=1, ordem=3),
    oportunidade(id="E4", nome="Aquecedor", categoria="outra", consumo_diario="2",
                 economia_potencial="0.4", ordem=4),
]  # fmt: skip


@pytest.fixture
def agente() -> AgenteRecomendador:
    return AgenteRecomendador()


def test_percebe_consumo_total_e_pendentes_elegiveis(agente: AgenteRecomendador) -> None:
    estado = agente.perceber(CASA)

    assert estado.consumo_inicial[Recurso.ENERGIA] == Decimal("7.2")
    assert estado.pendentes == {"E2", "E3", "E4"}


def test_recomenda_em_ordem_com_acao_e_contribuicoes(agente: AgenteRecomendador) -> None:
    estado = agente.perceber(CASA)

    recomendacoes = agente.recomendar(CASA, PESOS_EQUILIBRADOS, estado)

    assert [r.oportunidade.id for r in recomendacoes] == ["E3", "E4", "E2"]
    assert recomendacoes[0].acao.startswith("Desligar a TV")
    assert recomendacoes[1].acao == EstrategiaEnergia.ACAO_PADRAO
    assert sum(v for _, v in recomendacoes[0].contribuicoes) == recomendacoes[0].utilidade
    assert recomendacoes[0].contribuicao(Criterio.ECONOMIA) > 0
    assert hash(recomendacoes[0])


def test_aceitar_reduz_consumo_e_tira_dos_pendentes(agente: AgenteRecomendador) -> None:
    estado = agente.perceber(CASA)

    registro = agente.responder(estado, CASA[2], Resposta.ACEITAR)

    assert registro.consumo_depois == Decimal("6.9")
    assert estado.economia_total(Recurso.ENERGIA) == Decimal("0.3")
    assert [r.oportunidade.id for r in agente.recomendar(CASA, PESOS_EQUILIBRADOS, estado)] == [
        "E4",
        "E2",
    ]


def test_rejeitar_mantem_consumo(agente: AgenteRecomendador) -> None:
    estado = agente.perceber(CASA)

    agente.responder(estado, CASA[1], Resposta.REJEITAR)

    assert estado.consumo_estimado[Recurso.ENERGIA] == Decimal("7.2")
    assert estado.rejeitadas == ["E2"]


def test_nota_de_economia_nao_muda_depois_de_responder(agente: AgenteRecomendador) -> None:
    estado = agente.perceber(CASA)
    antes = {
        r.oportunidade.id: r.utilidade for r in agente.recomendar(CASA, PESOS_EQUILIBRADOS, estado)
    }

    agente.responder(estado, CASA[3], Resposta.ACEITAR)  # a de maior economia sai
    depois = {
        r.oportunidade.id: r.utilidade for r in agente.recomendar(CASA, PESOS_EQUILIBRADOS, estado)
    }

    assert depois["E2"] == antes["E2"]


def test_feedback_repetido_nao_e_processado(agente: AgenteRecomendador) -> None:
    estado = agente.perceber(CASA)
    agente.responder(estado, CASA[3], Resposta.ACEITAR)

    with pytest.raises(RecomendacaoJaRespondida):
        agente.responder(estado, CASA[3], Resposta.ACEITAR)
    assert estado.consumo_estimado[Recurso.ENERGIA] == Decimal("6.8")


def test_consumo_estimado_nunca_fica_negativo(agente: AgenteRecomendador) -> None:
    exagerada = oportunidade(consumo_diario="0.1", economia_potencial="5")
    estado = agente.perceber([exagerada])

    agente.responder(estado, exagerada, Resposta.ACEITAR)

    assert estado.consumo_estimado[Recurso.ENERGIA] == Decimal(0)
    assert estado.encerrada


def test_inelegivel_nunca_entra_nem_pode_ser_respondida(agente: AgenteRecomendador) -> None:
    estado = agente.perceber(CASA)

    with pytest.raises(RecomendacaoJaRespondida):
        agente.responder(estado, CASA[0], Resposta.ACEITAR)
    assert agente.explicar_inelegibilidade(CASA[0]) == "não há economia possível"


def test_recurso_sem_estrategia_ou_repetido_e_recusado() -> None:
    so_energia = FabricaEstrategia([EstrategiaEnergia])
    with pytest.raises(ErroAgente, match="não suportado"):
        AgenteRecomendador([Recurso.AGUA], fabrica=so_energia)
    with pytest.raises(ErroAgente, match="ao menos um"):
        AgenteRecomendador([])
    with pytest.raises(ErroAgente, match="repetidos"):
        AgenteRecomendador([Recurso.ENERGIA, Recurso.ENERGIA])


def test_ids_repetidos_sao_recusados(agente: AgenteRecomendador) -> None:
    with pytest.raises(ErroAgente, match="repetidos: E2"):
        agente.perceber([*CASA, CASA[1]])


def test_explicacao_so_para_recursos_do_agente(agente: AgenteRecomendador) -> None:
    with pytest.raises(ErroAgente, match="não trata"):
        agente.explicar_inelegibilidade(oportunidade(recurso=Recurso.AGUA))


def test_fabrica_e_imutavel_e_recusa_duplicados() -> None:
    so_energia = FabricaEstrategia([EstrategiaEnergia])
    com_agua = so_energia.com(EstrategiaAgua)
    assert so_energia.recursos == {Recurso.ENERGIA}
    assert com_agua.recursos == FABRICA_PADRAO.recursos == {Recurso.ENERGIA, Recurso.AGUA}
    with pytest.raises(ErroAgente, match="duplicada"):
        FabricaEstrategia([EstrategiaEnergia, EstrategiaEnergia])


def test_agua_isolada_usa_regras_descricoes_e_economia_em_litros() -> None:
    agente = AgenteRecomendador([Recurso.AGUA])
    casa_agua = [
        oportunidade(
            id="A1",
            nome="Descarga",
            categoria="banheiro",
            recurso=Recurso.AGUA,
            consumo_diario="90",
            essencialidade=Essencialidade.ESSENCIAL,
            economia_potencial="15",
            ordem=1,
        ),
        oportunidade(
            id="A2",
            nome="Chuveiro",
            categoria="banho",
            recurso=Recurso.AGUA,
            consumo_diario="180",
            economia_potencial="60",
            impacto_conforto=2,
            flexibilidade=4,
            esforco=2,
            ordem=2,
        ),
        oportunidade(
            id="A3",
            nome="Mangueira",
            categoria="jardim",
            recurso=Recurso.AGUA,
            consumo_diario="120",
            economia_potencial="80",
            impacto_conforto=1,
            flexibilidade=5,
            esforco=1,
            ordem=3,
        ),
        oportunidade(
            id="A4",
            nome="Filtro",
            categoria="outra",
            recurso=Recurso.AGUA,
            consumo_diario="20",
            economia_potencial="10",
            impacto_conforto=1,
            flexibilidade=3,
            esforco=1,
            ordem=4,
        ),
        # Equipamento de energia no meio é ignorado quando o agente é só de água.
        CASA[2],
    ]
    estado = agente.perceber(casa_agua)
    assert estado.consumo_inicial == {Recurso.AGUA: Decimal("410")}
    assert estado.pendentes == {"A2", "A3", "A4"}
    assert agente.explicar_inelegibilidade(casa_agua[0]) == "é um equipamento essencial"

    recomendacoes = agente.recomendar(casa_agua, PESOS_EQUILIBRADOS, estado)
    assert [r.oportunidade.id for r in recomendacoes] == ["A3", "A2", "A4"]
    assert all(r.recurso is Recurso.AGUA for r in recomendacoes)
    assert recomendacoes[0].notas.economia == Decimal(5)
    assert recomendacoes[0].acao == EstrategiaAgua.ACOES["jardim"]
    assert recomendacoes[1].acao == EstrategiaAgua.ACOES["banho"]
    assert recomendacoes[2].acao == EstrategiaAgua.ACAO_PADRAO

    registro = agente.responder(estado, casa_agua[2], Resposta.ACEITAR)
    assert registro.consumo_depois == Decimal("330")
    assert estado.economia_total(Recurso.AGUA) == Decimal("80")


@pytest.mark.parametrize(
    "categoria",
    ["banho", "banheiro", "cozinha", "lavanderia", "jardim"],
)
def test_estrategia_agua_tem_acao_especifica_por_categoria(categoria: str) -> None:
    estrategia = EstrategiaAgua()
    op = oportunidade(recurso=Recurso.AGUA, categoria=categoria)
    acao = estrategia.descricao_acao(op)
    assert acao != EstrategiaAgua.ACAO_PADRAO
    assert len(acao) > 15


def test_modo_combinado_normaliza_economia_por_recurso_e_indica_recurso() -> None:
    agente = AgenteRecomendador([Recurso.ENERGIA, Recurso.AGUA])
    # A2 economiza 40 L (metade da maior de água, 80 L → nota 3);
    # E3 economiza 0,3 kWh (3/4 da maior de energia, 0,4 kWh → nota 4).
    # Se comparasse valor bruto (40 vs 0,3), a água esmagaria a energia.
    agua_maior = oportunidade(
        id="A1",
        nome="Mangueira",
        categoria="jardim",
        recurso=Recurso.AGUA,
        consumo_diario="120",
        economia_potencial="80",
        impacto_conforto=3,
        flexibilidade=2,
        esforco=3,
        ordem=1,
    )
    agua_media = oportunidade(
        id="A2",
        nome="Torneira da pia",
        categoria="cozinha",
        recurso=Recurso.AGUA,
        consumo_diario="60",
        economia_potencial="40",
        impacto_conforto=2,
        flexibilidade=4,
        esforco=2,
        ordem=2,
    )
    todas = [*CASA, agua_maior, agua_media]
    estado = agente.perceber(todas)

    recomendacoes = agente.recomendar(todas, PESOS_EQUILIBRADOS, estado)
    por_id = {r.oportunidade.id: r for r in recomendacoes}

    assert set(por_id) == {"E2", "E3", "E4", "A1", "A2"}
    assert por_id["A1"].notas.economia == Decimal(5)
    assert por_id["E4"].notas.economia == Decimal(5)
    assert por_id["A2"].notas.economia == Decimal(3)
    assert por_id["E3"].notas.economia == Decimal(4)
    assert por_id["E3"].recurso is Recurso.ENERGIA
    assert por_id["A2"].recurso is Recurso.AGUA
    assert estado.consumo_inicial == {
        Recurso.ENERGIA: Decimal("7.2"),
        Recurso.AGUA: Decimal("180"),
    }

    # Aceitar água só desconta do consumo de água, mantendo energia intacta.
    agente.responder(estado, agua_media, Resposta.ACEITAR)
    assert estado.consumo_estimado[Recurso.AGUA] == Decimal("140")
    assert estado.consumo_estimado[Recurso.ENERGIA] == Decimal("7.2")


def test_desempate_entre_recursos_usa_nota_normalizada_e_nao_valor_bruto() -> None:
    agente = AgenteRecomendador([Recurso.ENERGIA, Recurso.AGUA])
    # Mesmas notas nos dois recursos: cada uma é a maior economia do seu recurso (nota 5).
    energia = oportunidade(id="E", economia_potencial="0.4", ordem=1)
    agua = oportunidade(id="A", recurso=Recurso.AGUA, economia_potencial="50", ordem=0)
    estado = agente.perceber([energia, agua])

    ordem = [
        r.oportunidade.id for r in agente.recomendar([energia, agua], PESOS_EQUILIBRADOS, estado)
    ]

    # Empate total: decide a ordem dos recursos (energia primeiro), não os 50 L contra 0,4 kWh.
    assert ordem == ["E", "A"]


def test_calculadora_injetada_e_usada_pelas_estrategias() -> None:
    class CalculadoraEspia(CalculadoraUtilidade):
        chamadas = 0

        def notas(self, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
            CalculadoraEspia.chamadas += 1
            return super().notas(*args, **kwargs)  # type: ignore[arg-type]

    agente = AgenteRecomendador(calculadora=CalculadoraEspia())
    recomendacoes: list[Recomendacao] = agente.recomendar(
        CASA, PESOS_EQUILIBRADOS, agente.perceber(CASA)
    )

    assert CalculadoraEspia.chamadas == len(recomendacoes) == 3
