"""Explicabilidade das recomendações do agente em linguagem simples (#101)."""

from decimal import Decimal

from app.agente.calculadora import CalculadoraUtilidade
from app.agente.dominio import Criterio, Notas, Pesos

LIMIAR_PRIORIDADE_ALTA = Decimal("0.35")

_TEXTO_PRIORIDADE: dict[Criterio, str] = {
    Criterio.ECONOMIA: "você prioriza economia",
    Criterio.CONFORTO: "você prioriza conforto",
    Criterio.FLEXIBILIDADE: "você prioriza flexibilidade",
    Criterio.BAIXO_ESFORCO: "você prioriza baixo esforço",
}

_TEXTO_MERITO: dict[Criterio, str] = {
    Criterio.ECONOMIA: "oferece boa economia",
    Criterio.CONFORTO: "causa pouco impacto no conforto",
    Criterio.FLEXIBILIDADE: "tem uso flexível",
    Criterio.BAIXO_ESFORCO: "exige pouco esforço",
}


def _motivo_criterio(criterio: Criterio, peso: Decimal) -> str:
    if peso >= LIMIAR_PRIORIDADE_ALTA:
        return _TEXTO_PRIORIDADE[criterio]
    return _TEXTO_MERITO[criterio]


def gerar_explicacao(notas: Notas, pesos: Pesos) -> str:
    """Explica por que uma oportunidade recebeu boa utilidade (até 2 critérios principais)."""
    contribuicoes = CalculadoraUtilidade().contribuicoes(notas, pesos)
    pesos_dict = pesos.como_dict()
    positivas = [par for par in contribuicoes if par[1] > 0]
    candidatas = positivas if positivas else list(contribuicoes)
    ordenadas = sorted(candidatas, key=lambda par: par[1], reverse=True)
    motivos = [_motivo_criterio(criterio, pesos_dict[criterio]) for criterio, _ in ordenadas[:2]]
    if len(motivos) == 1:
        return f"Recomendado porque {motivos[0]}."
    return f"Recomendado porque {motivos[0]} e {motivos[1]}."
