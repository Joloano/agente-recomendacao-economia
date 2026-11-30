"""Esquemas de residências e das preferências (pesos) dos moradores."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, ClassVar

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.agente.dominio import TOLERANCIA_SOMA_PESOS, ErroAgente, Pesos
from app.esquemas.autenticacao import Nome
from app.esquemas.usuarios import AtualizacaoParcial

MAXIMO_MORADORES = 50

Moradores = Annotated[int, Field(ge=1, le=MAXIMO_MORADORES)]
# Mesma precisão das colunas: Numeric(14, 4) para metas e Numeric(12, 4) para tarifas.
Meta = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=4)]
Tarifa = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=4)]
PerfilMorador = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)
]
Peso = Annotated[Decimal, Field(ge=0, le=1, max_digits=5, decimal_places=4)]


class ResidenciaCriacao(BaseModel):
    """`usuario_id` só pode ser informado pelo admin (cria em nome de um cliente)."""

    model_config = ConfigDict(extra="forbid")

    nome: Nome
    numero_moradores: Moradores
    meta_energia_kwh_dia: Meta
    meta_agua_litros_dia: Meta
    tarifa_energia_rs_kwh: Tarifa
    tarifa_agua_rs_m3: Tarifa
    perfil_morador: PerfilMorador | None = None
    usuario_id: uuid.UUID | None = None


class ResidenciaAtualizacao(AtualizacaoParcial):
    """O dono não muda: residência não troca de usuário. `perfil_morador: null` o limpa."""

    campos_anulaveis: ClassVar[frozenset[str]] = frozenset({"perfil_morador"})

    nome: Nome | None = None
    numero_moradores: Moradores | None = None
    meta_energia_kwh_dia: Meta | None = None
    meta_agua_litros_dia: Meta | None = None
    tarifa_energia_rs_kwh: Tarifa | None = None
    tarifa_agua_rs_m3: Tarifa | None = None
    perfil_morador: PerfilMorador | None = None


class PreferenciaEntrada(BaseModel):
    """Os 4 pesos: cada um entre 0 e 1, somando 1 (tolerância de 0,001)."""

    model_config = ConfigDict(extra="forbid")

    peso_economia: Peso
    peso_conforto: Peso
    peso_flexibilidade: Peso
    peso_baixo_esforco: Peso

    def validar_soma(self) -> None:
        """Soma 1 com tolerância de 0,001; a regra é a do domínio (`Pesos`).

        Fica fora do Pydantic para o 422 apontar o campo `preferencia` (um validador de
        modelo não tem campo e sairia com `campo: ""`). Levanta ValueError.
        """
        try:
            self.como_pesos()
        except ErroAgente as erro:
            soma = (
                self.peso_economia
                + self.peso_conforto
                + self.peso_flexibilidade
                + self.peso_baixo_esforco
            )
            raise ValueError(
                f"{erro} A soma enviada foi {soma.normalize():f} "
                f"(tolerância de {TOLERANCIA_SOMA_PESOS})."
            ) from erro

    def como_pesos(self) -> Pesos:
        return Pesos(
            economia=self.peso_economia,
            conforto=self.peso_conforto,
            flexibilidade=self.peso_flexibilidade,
            baixo_esforco=self.peso_baixo_esforco,
        )


class PreferenciaSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    peso_economia: Decimal
    peso_conforto: Decimal
    peso_flexibilidade: Decimal
    peso_baixo_esforco: Decimal
    atualizado_em: datetime


class ResidenciaSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    usuario_id: uuid.UUID
    nome: str
    numero_moradores: int
    meta_energia_kwh_dia: Decimal
    meta_agua_litros_dia: Decimal
    tarifa_energia_rs_kwh: Decimal
    tarifa_agua_rs_m3: Decimal
    perfil_morador: str | None
    preferencia: PreferenciaSaida | None
    criado_em: datetime
    atualizado_em: datetime
