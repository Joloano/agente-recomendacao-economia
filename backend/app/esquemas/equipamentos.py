"""Esquemas de equipamentos (energia e água) e das categorias de ação."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, ClassVar

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.agente.dominio import ESCALA_MAXIMA, ESCALA_MINIMA, Essencialidade, Recurso
from app.esquemas.autenticacao import Nome
from app.esquemas.usuarios import AtualizacaoParcial

Escala = Annotated[int, Field(ge=ESCALA_MINIMA, le=ESCALA_MAXIMA)]
# Mesma precisão das colunas: Numeric(10, 4) para medidas e Numeric(14, 4) para quantidades.
Medida = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=4)]
Horas = Annotated[Decimal, Field(ge=0, le=24, max_digits=6, decimal_places=4)]
Economia = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=4)]
NomeCategoria = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)
]
DescricaoAcao = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)
]


# ---------- categorias ----------
class CategoriaCriacao(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nome: NomeCategoria
    recurso: Recurso
    descricao_acao: DescricaoAcao = Field(description="Ação recomendada aos moradores")


class CategoriaAtualizacao(AtualizacaoParcial):
    """Trocar o `recurso` de uma categoria em uso responde 409."""

    nome: NomeCategoria | None = None
    recurso: Recurso | None = None
    descricao_acao: DescricaoAcao | None = None


class CategoriaSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nome: str
    recurso: Recurso
    descricao_acao: str
    arquivada_em: datetime | None = None
    criado_em: datetime
    atualizado_em: datetime


# ---------- equipamentos ----------
class EquipamentoCriacao(BaseModel):
    """Energia exige `potencia_kw`; água exige `vazao_litros_min` (validado no serviço,
    para o 422 apontar o campo certo). O consumo diário é calculado no backend."""

    model_config = ConfigDict(extra="forbid")

    nome: Nome
    categoria_id: uuid.UUID
    recurso: Recurso
    potencia_kw: Medida | None = None
    vazao_litros_min: Medida | None = None
    horas_uso_diario: Horas
    reducao_uso: bool
    essencialidade: Essencialidade
    impacto_conforto_1a5: Escala
    flexibilidade_1a5: Escala
    esforco_1a5: Escala
    economia_potencial: Economia = Field(
        description="Economia possível por dia, na unidade do consumo: kWh/dia (energia) ou "
        "L/dia (água); no máximo o consumo diário estimado"
    )


class EquipamentoAtualizacao(AtualizacaoParcial):
    """`potencia_kw`/`vazao_litros_min: null` limpam a medida (ao trocar de recurso)."""

    campos_anulaveis: ClassVar[frozenset[str]] = frozenset({"potencia_kw", "vazao_litros_min"})

    nome: Nome | None = None
    categoria_id: uuid.UUID | None = None
    recurso: Recurso | None = None
    potencia_kw: Medida | None = None
    vazao_litros_min: Medida | None = None
    horas_uso_diario: Horas | None = None
    reducao_uso: bool | None = None
    essencialidade: Essencialidade | None = None
    impacto_conforto_1a5: Escala | None = None
    flexibilidade_1a5: Escala | None = None
    esforco_1a5: Escala | None = None
    economia_potencial: Economia | None = None


class EquipamentoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    residencia_id: uuid.UUID
    categoria_id: uuid.UUID
    nome: str
    recurso: Recurso
    potencia_kw: Decimal | None
    vazao_litros_min: Decimal | None
    horas_uso_diario: Decimal
    consumo_diario_estimado: Decimal = Field(description="kWh/dia (energia) ou litros/dia (água)")
    reducao_uso: bool
    essencialidade: Essencialidade
    impacto_conforto_1a5: int
    flexibilidade_1a5: int
    esforco_1a5: int
    economia_potencial: Decimal = Field(
        description="Economia possível por dia, na unidade do consumo: kWh/dia ou L/dia"
    )
    criado_em: datetime
    atualizado_em: datetime
