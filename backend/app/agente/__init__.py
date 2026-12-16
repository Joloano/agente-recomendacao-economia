"""Núcleo do agente recomendador: Python puro, sem banco, HTTP ou entrada/saída.

Padrões aplicados (ver docs/padroes-de-projeto.md): Facade (`AgenteRecomendador`),
Strategy + Template Method (`EstrategiaRecurso`), Registry/Simple Factory (`FabricaEstrategia`)
e Chain of Responsibility (regras de elegibilidade).
"""

from app.agente.agente import AgenteRecomendador
from app.agente.calculadora import CalculadoraUtilidade
from app.agente.consumo import consumo_diario_estimado, valor_economia_rs
from app.agente.dominio import (
    Criterio,
    ErroAgente,
    Essencialidade,
    Notas,
    Oportunidade,
    Pesos,
    Recomendacao,
    Recurso,
)
from app.agente.estrategias import (
    FABRICA_PADRAO,
    EstrategiaAgua,
    EstrategiaEnergia,
    EstrategiaRecurso,
    FabricaEstrategia,
)
from app.agente.explicabilidade import gerar_explicacao
from app.agente.simulacao import (
    EstadoSimulacao,
    RecomendacaoJaRespondida,
    RegistroFeedback,
    Resposta,
)

__all__ = [
    "FABRICA_PADRAO",
    "AgenteRecomendador",
    "CalculadoraUtilidade",
    "Criterio",
    "ErroAgente",
    "Essencialidade",
    "EstadoSimulacao",
    "EstrategiaAgua",
    "EstrategiaEnergia",
    "EstrategiaRecurso",
    "FabricaEstrategia",
    "Notas",
    "Oportunidade",
    "Pesos",
    "Recomendacao",
    "RecomendacaoJaRespondida",
    "Recurso",
    "RegistroFeedback",
    "Resposta",
    "consumo_diario_estimado",
    "gerar_explicacao",
    "valor_economia_rs",
]
