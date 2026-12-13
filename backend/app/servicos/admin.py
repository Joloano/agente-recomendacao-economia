"""Indicadores globais do painel de administração (somente leitura)."""

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agente.dominio import Recurso
from app.agente.simulacao import Resposta
from app.esquemas.admin import (
    DashboardAdmin,
    EconomiaAceita,
    IndicadoresEquipamentos,
    IndicadoresSimulacoes,
    IndicadoresUsuarios,
)
from app.modelos import (
    Equipamento,
    Feedback,
    Papel,
    Recomendacao,
    Residencia,
    Simulacao,
    StatusRecomendacao,
    StatusSimulacao,
    Usuario,
)


class ServicoAdmin:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def dashboard(self) -> DashboardAdmin:
        return DashboardAdmin(
            usuarios=IndicadoresUsuarios(
                total=self._contar(Usuario),
                ativos=self._contar(Usuario, Usuario.ativo.is_(True)),
                admins=self._contar(Usuario, Usuario.papel == Papel.ADMIN),
            ),
            residencias=self._contar(Residencia),
            equipamentos=self._equipamentos(),
            simulacoes=IndicadoresSimulacoes(
                total=self._contar(Simulacao),
                ativas=self._contar(Simulacao, Simulacao.status == StatusSimulacao.ATIVA),
                recomendacoes_aceitas=self._contar(
                    Recomendacao, Recomendacao.status == StatusRecomendacao.ACEITA
                ),
                recomendacoes_rejeitadas=self._contar(
                    Recomendacao, Recomendacao.status == StatusRecomendacao.REJEITADA
                ),
            ),
            economia_aceita=self._economia_aceita(),
        )

    def _contar(self, modelo: type, *filtros: object) -> int:
        consulta = select(func.count()).select_from(modelo)
        if filtros:
            consulta = consulta.where(*filtros)  # type: ignore[arg-type]
        return self._sessao.scalar(consulta) or 0

    def _equipamentos(self) -> IndicadoresEquipamentos:
        ativos = Equipamento.removido_em.is_(None)
        energia = self._contar(Equipamento, ativos, Equipamento.recurso == Recurso.ENERGIA)
        agua = self._contar(Equipamento, ativos, Equipamento.recurso == Recurso.AGUA)
        return IndicadoresEquipamentos(energia=energia, agua=agua, total=energia + agua)

    def _economia_aceita(self) -> EconomiaAceita:
        """Soma `consumo_antes - consumo_depois` dos feedbacks aceitos, por recurso."""
        linhas = self._sessao.execute(
            select(
                Equipamento.recurso,
                func.coalesce(func.sum(Feedback.consumo_antes - Feedback.consumo_depois), 0),
            )
            .join(Recomendacao, Recomendacao.id == Feedback.recomendacao_id)
            .join(Equipamento, Equipamento.id == Recomendacao.equipamento_id)
            .where(Feedback.resposta == Resposta.ACEITAR)
            .group_by(Equipamento.recurso)
        ).all()
        totais = {recurso: Decimal(valor) for recurso, valor in linhas}
        return EconomiaAceita(
            energia_kwh_dia=totais.get(Recurso.ENERGIA, Decimal(0)),
            agua_litros_dia=totais.get(Recurso.AGUA, Decimal(0)),
        )
