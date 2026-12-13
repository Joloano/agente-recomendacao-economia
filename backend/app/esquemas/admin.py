"""Esquemas do painel de administração (indicadores globais)."""

from decimal import Decimal

from pydantic import BaseModel, Field


class IndicadoresUsuarios(BaseModel):
    total: int
    ativos: int
    admins: int


class IndicadoresEquipamentos(BaseModel):
    energia: int
    agua: int
    total: int


class IndicadoresSimulacoes(BaseModel):
    total: int
    ativas: int
    recomendacoes_aceitas: int
    recomendacoes_rejeitadas: int


class EconomiaAceita(BaseModel):
    energia_kwh_dia: Decimal = Field(description="Soma da economia aceita em energia (kWh/dia)")
    agua_litros_dia: Decimal = Field(description="Soma da economia aceita em água (L/dia)")


class DashboardAdmin(BaseModel):
    usuarios: IndicadoresUsuarios
    residencias: int
    equipamentos: IndicadoresEquipamentos
    simulacoes: IndicadoresSimulacoes
    economia_aceita: EconomiaAceita
