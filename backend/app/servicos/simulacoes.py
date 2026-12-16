"""Casos de uso de simulações, recomendações ordenadas e feedback dos moradores (#34).

- Acesso: o da residência (cliente só vê/atua nas suas; alheias respondem 404; admin vê todas).
- Uma residência tem no máximo uma simulação ativa por vez (índice único parcial → 409).
- Sem preferências definidas na residência, usa pesos equilibrados (0,25 por critério).
- Equipamentos removidos (`removido_em IS NOT NULL`) não entram em novas simulações, mas continuam
  legíveis em simulações antigas (histórico preservado).
- Feedback repetido responde 409 sem descontar duas vezes; simulação já encerrada recusa novo
  feedback com 409; quando não restam recomendações pendentes, a simulação encerra automaticamente.
- A descrição da ação prioriza `categoria.descricao_acao` cadastrada no banco.
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.orm.exc import StaleDataError

from app.agente import (
    AgenteRecomendador,
    CalculadoraUtilidade,
    Criterio,
    EstadoSimulacao,
    Notas,
    Oportunidade,
    Pesos,
    RecomendacaoJaRespondida,
    Recurso,
    Resposta,
    gerar_explicacao,
    valor_economia_rs,
)
from app.agente.consumo import CASAS_CONSUMO, CASAS_DINHEIRO
from app.core.banco import nome_constraint
from app.core.erros import Conflito, NaoEncontrado
from app.esquemas.paginacao import ParametrosPagina
from app.esquemas.simulacoes import (
    ContagemRecomendacoesSaida,
    EquipamentoNaoRecomendadoSaida,
    FeedbackEntrada,
    FeedbackSaida,
    NotasSaida,
    RecomendacaoSaida,
    ResultadoFeedbackSaida,
    ResumoRecursoSaida,
    SimulacaoCriacao,
    SimulacaoSaida,
)
from app.modelos import (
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
from app.servicos.autorizacao import garantir_acesso
from app.servicos.residencias import MENSAGEM_NAO_ENCONTRADA as RESIDENCIA_NAO_ENCONTRADA
from app.servicos.residencias import ServicoResidencias

DIAS_POR_MES = Decimal(30)
PESO_PADRAO = Decimal("0.25")
PESOS_EQUILIBRADOS = Pesos(PESO_PADRAO, PESO_PADRAO, PESO_PADRAO, PESO_PADRAO)

RECURSO_SIMULACAO = "Simulação"
RECURSO_RECOMENDACAO = "Recomendação"
MENSAGEM_SIMULACAO_NAO_ENCONTRADA = f"{RECURSO_SIMULACAO} não encontrado(a)."
MENSAGEM_RECOMENDACAO_NAO_ENCONTRADA = f"{RECURSO_RECOMENDACAO} não encontrado(a)."
MENSAGEM_SIMULACAO_ATIVA = (
    "Já existe uma simulação ativa para esta residência. Encerre-a antes de iniciar outra."
)
MENSAGEM_SIMULACAO_ENCERRADA = "A simulação já está encerrada e não aceita novas respostas."
MENSAGEM_JA_ENCERRADA = "A simulação já está encerrada."
MENSAGEM_FEEDBACK_REPETIDO = "Esta recomendação já foi respondida."

UQ_SIMULACAO_ATIVA = "uq_simulacao_uma_ativa_por_residencia"
UQ_FEEDBACK_RECOMENDACAO = "uq_feedback_recomendacao_id"
FK_SIMULACAO_RESIDENCIA = "fk_simulacao_residencia_id_residencia"

_RECURSOS_DO_MODO: dict[RecursoSimulacao, tuple[Recurso, ...]] = {
    RecursoSimulacao.ENERGIA: (Recurso.ENERGIA,),
    RecursoSimulacao.AGUA: (Recurso.AGUA,),
    RecursoSimulacao.AMBOS: (Recurso.ENERGIA, Recurso.AGUA),
}
_STATUS_POR_RESPOSTA = {
    Resposta.ACEITAR: StatusRecomendacao.ACEITA,
    Resposta.REJEITAR: StatusRecomendacao.REJEITADA,
}


def _opcoes_simulacao() -> tuple[object, ...]:
    return (
        selectinload(Simulacao.residencia).selectinload(Residencia.preferencia),
        selectinload(Simulacao.recomendacoes)
        .selectinload(Recomendacao.equipamento)
        .selectinload(Equipamento.categoria),
        selectinload(Simulacao.recomendacoes).selectinload(Recomendacao.feedback),
    )


def _pesos_da_residencia(preferencia: Preferencia | None) -> Pesos:
    if preferencia is None:
        return PESOS_EQUILIBRADOS
    return Pesos(
        economia=preferencia.peso_economia,
        conforto=preferencia.peso_conforto,
        flexibilidade=preferencia.peso_flexibilidade,
        baixo_esforco=preferencia.peso_baixo_esforco,
    )


def _para_oportunidade(equipamento: Equipamento, ordem: int) -> Oportunidade:
    return Oportunidade(
        id=str(equipamento.id),
        nome=equipamento.nome,
        categoria=equipamento.categoria.nome,
        recurso=equipamento.recurso,
        consumo_diario=equipamento.consumo_diario_estimado,
        reducao_uso=equipamento.reducao_uso,
        essencialidade=equipamento.essencialidade,
        impacto_conforto=equipamento.impacto_conforto_1a5,
        flexibilidade=equipamento.flexibilidade_1a5,
        esforco=equipamento.esforco_1a5,
        economia_potencial=equipamento.economia_potencial,
        ordem=ordem,
    )


def _resumo_recurso(
    recurso: Recurso,
    inicial: Decimal | None,
    estimado: Decimal | None,
    meta: Decimal,
    tarifa: Decimal,
) -> ResumoRecursoSaida | None:
    if inicial is None or estimado is None:
        return None
    economia_dia = max(Decimal(0), inicial - estimado).quantize(
        CASAS_CONSUMO, rounding=ROUND_HALF_UP
    )
    economia_mes = (economia_dia * DIAS_POR_MES).quantize(CASAS_CONSUMO, rounding=ROUND_HALF_UP)
    economia_dia_rs = valor_economia_rs(recurso, economia_dia, tarifa)
    economia_mes_rs = valor_economia_rs(recurso, economia_mes, tarifa)
    return ResumoRecursoSaida(
        recurso=recurso,
        unidade=recurso.unidade,
        consumo_inicial=inicial,
        consumo_estimado=estimado,
        meta_diaria=meta,
        meta_atingida=estimado <= meta,
        economia_diaria=economia_dia,
        economia_mensal=economia_mes,
        economia_diaria_rs=economia_dia_rs,
        economia_mensal_rs=economia_mes_rs,
    )


def montar_simulacao_saida(simulacao: Simulacao) -> SimulacaoSaida:
    residencia = simulacao.residencia
    aceitas = sum(1 for r in simulacao.recomendacoes if r.status is StatusRecomendacao.ACEITA)
    rejeitadas = sum(1 for r in simulacao.recomendacoes if r.status is StatusRecomendacao.REJEITADA)
    pendentes = sum(1 for r in simulacao.recomendacoes if r.status is StatusRecomendacao.PENDENTE)

    tem_energia = simulacao.consumo_inicial_energia is not None
    tem_agua = simulacao.consumo_inicial_agua is not None

    resumo_energia = _resumo_recurso(
        Recurso.ENERGIA,
        simulacao.consumo_inicial_energia,
        simulacao.consumo_estimado_energia,
        residencia.meta_energia_kwh_dia,
        residencia.tarifa_energia_rs_kwh,
    )
    resumo_agua = _resumo_recurso(
        Recurso.AGUA,
        simulacao.consumo_inicial_agua,
        simulacao.consumo_estimado_agua,
        residencia.meta_agua_litros_dia,
        residencia.tarifa_agua_rs_m3,
    )

    total_dia_rs = (
        (resumo_energia.economia_diaria_rs if resumo_energia else Decimal(0))
        + (resumo_agua.economia_diaria_rs if resumo_agua else Decimal(0))
    ).quantize(CASAS_DINHEIRO, rounding=ROUND_HALF_UP)
    total_mes_rs = (
        (resumo_energia.economia_mensal_rs if resumo_energia else Decimal(0))
        + (resumo_agua.economia_mensal_rs if resumo_agua else Decimal(0))
    ).quantize(CASAS_DINHEIRO, rounding=ROUND_HALF_UP)

    return SimulacaoSaida(
        id=simulacao.id,
        residencia_id=simulacao.residencia_id or residencia.id,
        recurso=simulacao.recurso,
        status=simulacao.status,
        consumo_inicial_energia=simulacao.consumo_inicial_energia,
        consumo_estimado_energia=simulacao.consumo_estimado_energia,
        meta_energia_kwh_dia=residencia.meta_energia_kwh_dia if tem_energia else None,
        consumo_inicial_agua=simulacao.consumo_inicial_agua,
        consumo_estimado_agua=simulacao.consumo_estimado_agua,
        meta_agua_litros_dia=residencia.meta_agua_litros_dia if tem_agua else None,
        contagem=ContagemRecomendacoesSaida(
            aceitas=aceitas,
            rejeitadas=rejeitadas,
            pendentes=pendentes,
            total=len(simulacao.recomendacoes),
        ),
        resumo_energia=resumo_energia,
        resumo_agua=resumo_agua,
        economia_total_diaria_rs=total_dia_rs,
        economia_total_mensal_rs=total_mes_rs,
        criado_em=simulacao.criado_em,
        atualizado_em=simulacao.atualizado_em,
        encerrada_em=simulacao.encerrada_em,
    )


def montar_recomendacao_saida(rec: Recomendacao, residencia: Residencia) -> RecomendacaoSaida:
    equipamento = rec.equipamento
    recurso = equipamento.recurso
    tarifa = (
        residencia.tarifa_energia_rs_kwh
        if recurso is Recurso.ENERGIA
        else residencia.tarifa_agua_rs_m3
    )
    economia_dia = equipamento.economia_potencial
    economia_dia_rs = valor_economia_rs(recurso, economia_dia, tarifa)
    economia_mes_rs = valor_economia_rs(recurso, economia_dia * DIAS_POR_MES, tarifa)
    notas = NotasSaida(
        economia=rec.nota_economia,
        conforto=rec.nota_conforto,
        flexibilidade=rec.nota_flexibilidade,
        baixo_esforco=rec.nota_baixo_esforco,
    )
    notas_dominio = Notas(
        economia=rec.nota_economia,
        conforto=rec.nota_conforto,
        flexibilidade=rec.nota_flexibilidade,
        baixo_esforco=rec.nota_baixo_esforco,
    )
    pesos = _pesos_da_residencia(residencia.preferencia)
    contribs = dict(CalculadoraUtilidade().contribuicoes(notas_dominio, pesos))
    contribuicoes = NotasSaida(
        economia=contribs[Criterio.ECONOMIA].quantize(CASAS_CONSUMO, rounding=ROUND_HALF_UP),
        conforto=contribs[Criterio.CONFORTO].quantize(CASAS_CONSUMO, rounding=ROUND_HALF_UP),
        flexibilidade=contribs[Criterio.FLEXIBILIDADE].quantize(
            CASAS_CONSUMO, rounding=ROUND_HALF_UP
        ),
        baixo_esforco=contribs[Criterio.BAIXO_ESFORCO].quantize(
            CASAS_CONSUMO, rounding=ROUND_HALF_UP
        ),
    )
    return RecomendacaoSaida(
        id=rec.id,
        simulacao_id=rec.simulacao_id or rec.simulacao.id,
        equipamento_id=rec.equipamento_id or equipamento.id,
        posicao=rec.posicao,
        status=rec.status,
        recurso=recurso,
        unidade=recurso.unidade,
        equipamento_nome=equipamento.nome,
        categoria_nome=equipamento.categoria.nome,
        acao=equipamento.categoria.descricao_acao,
        essencialidade=equipamento.essencialidade,
        impacto_conforto_1a5=equipamento.impacto_conforto_1a5,
        flexibilidade_1a5=equipamento.flexibilidade_1a5,
        esforco_1a5=equipamento.esforco_1a5,
        economia_diaria=economia_dia,
        economia_diaria_rs=economia_dia_rs,
        economia_mensal_rs=economia_mes_rs,
        notas=notas,
        contribuicoes=contribuicoes,
        utilidade=rec.utilidade,
        explicacao=gerar_explicacao(notas_dominio, pesos),
        feedback=FeedbackSaida.model_validate(rec.feedback) if rec.feedback else None,
    )


class ServicoSimulacoes:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def criar(
        self, solicitante: Usuario, residencia_id: uuid.UUID, dados: SimulacaoCriacao
    ) -> SimulacaoSaida:
        residencia = ServicoResidencias(self._sessao).obter(solicitante, residencia_id)
        recursos = _RECURSOS_DO_MODO[dados.recurso]
        equipamentos = self._equipamentos_ativos(residencia.id, recursos)
        oportunidades = [_para_oportunidade(eq, ordem) for ordem, eq in enumerate(equipamentos)]

        agente = AgenteRecomendador(recursos)
        estado = agente.perceber(oportunidades)
        pesos = _pesos_da_residencia(residencia.preferencia)
        ordenadas = agente.recomendar(oportunidades, pesos, estado)

        agora = datetime.now(UTC)
        sem_pendentes = len(ordenadas) == 0
        simulacao = Simulacao(
            residencia_id=residencia.id,
            recurso=dados.recurso,
            status=StatusSimulacao.ENCERRADA if sem_pendentes else StatusSimulacao.ATIVA,
            consumo_inicial_energia=estado.consumo_inicial.get(Recurso.ENERGIA),
            consumo_estimado_energia=estado.consumo_estimado.get(Recurso.ENERGIA),
            consumo_inicial_agua=estado.consumo_inicial.get(Recurso.AGUA),
            consumo_estimado_agua=estado.consumo_estimado.get(Recurso.AGUA),
            criado_em=agora,
            atualizado_em=agora,
            encerrada_em=agora if sem_pendentes else None,
        )
        por_id = {str(eq.id): eq for eq in equipamentos}
        for posicao, item in enumerate(ordenadas, start=1):
            notas: Notas = item.notas
            simulacao.recomendacoes.append(
                Recomendacao(
                    residencia_id=residencia.id,
                    equipamento=por_id[item.oportunidade.id],
                    nota_economia=notas.economia.quantize(CASAS_CONSUMO, rounding=ROUND_HALF_UP),
                    nota_conforto=notas.conforto.quantize(CASAS_CONSUMO, rounding=ROUND_HALF_UP),
                    nota_flexibilidade=notas.flexibilidade.quantize(
                        CASAS_CONSUMO, rounding=ROUND_HALF_UP
                    ),
                    nota_baixo_esforco=notas.baixo_esforco.quantize(
                        CASAS_CONSUMO, rounding=ROUND_HALF_UP
                    ),
                    utilidade=item.utilidade.quantize(CASAS_CONSUMO, rounding=ROUND_HALF_UP),
                    posicao=posicao,
                )
            )

        self._sessao.add(simulacao)
        self._confirmar_criacao()
        recarregada = self._carregar_simulacao(simulacao.id)
        assert recarregada is not None  # noqa: S101
        return montar_simulacao_saida(recarregada)

    def listar_por_residencia(
        self, solicitante: Usuario, residencia_id: uuid.UUID, pagina: ParametrosPagina
    ) -> tuple[list[SimulacaoSaida], int]:
        ServicoResidencias(self._sessao).obter(solicitante, residencia_id)
        filtro = Simulacao.residencia_id == residencia_id
        total = self._sessao.scalar(select(func.count()).select_from(Simulacao).where(filtro)) or 0
        itens = self._sessao.scalars(
            select(Simulacao)
            .where(filtro)
            .options(*_opcoes_simulacao())  # type: ignore[arg-type]
            .order_by(Simulacao.criado_em.desc(), Simulacao.id)
            .offset(pagina.deslocamento)
            .limit(pagina.tamanho)
        ).all()
        return [montar_simulacao_saida(s) for s in itens], total

    def listar_todas(
        self,
        pagina: ParametrosPagina,
        residencia_id: uuid.UUID | None = None,
        status: StatusSimulacao | None = None,
    ) -> tuple[list[SimulacaoSaida], int]:
        """Visão do admin: simulações de todas as residências, mais recentes primeiro."""
        filtros = []
        if residencia_id is not None:
            filtros.append(Simulacao.residencia_id == residencia_id)
        if status is not None:
            filtros.append(Simulacao.status == status)
        total = (
            self._sessao.scalar(select(func.count()).select_from(Simulacao).where(*filtros)) or 0
        )
        itens = self._sessao.scalars(
            select(Simulacao)
            .where(*filtros)
            .options(*_opcoes_simulacao())  # type: ignore[arg-type]
            .order_by(Simulacao.criado_em.desc(), Simulacao.id)
            .offset(pagina.deslocamento)
            .limit(pagina.tamanho)
        ).all()
        return [montar_simulacao_saida(s) for s in itens], total

    def obter(self, solicitante: Usuario, simulacao_id: uuid.UUID) -> SimulacaoSaida:
        simulacao = self._obter_autorizada(solicitante, simulacao_id)
        return montar_simulacao_saida(simulacao)

    def listar_recomendacoes(
        self,
        solicitante: Usuario,
        simulacao_id: uuid.UUID,
        status_filtro: StatusRecomendacao | None = None,
    ) -> list[RecomendacaoSaida]:
        simulacao = self._obter_autorizada(solicitante, simulacao_id)
        itens = [
            r for r in simulacao.recomendacoes if status_filtro is None or r.status is status_filtro
        ]
        return [montar_recomendacao_saida(r, simulacao.residencia) for r in itens]

    def listar_nao_recomendados(
        self, solicitante: Usuario, simulacao_id: uuid.UUID
    ) -> list[EquipamentoNaoRecomendadoSaida]:
        simulacao = self._obter_autorizada(solicitante, simulacao_id)
        recursos = _RECURSOS_DO_MODO[simulacao.recurso]
        recomendados = {r.equipamento_id for r in simulacao.recomendacoes}
        equipamentos = self._equipamentos_ativos(simulacao.residencia_id, recursos)
        agente = AgenteRecomendador(recursos)
        saida: list[EquipamentoNaoRecomendadoSaida] = []
        for ordem, eq in enumerate(equipamentos):
            if eq.id in recomendados:
                continue
            motivo = agente.explicar_inelegibilidade(_para_oportunidade(eq, ordem))
            if motivo is None:
                continue
            saida.append(
                EquipamentoNaoRecomendadoSaida(
                    equipamento_id=eq.id,
                    equipamento_nome=eq.nome,
                    categoria_nome=eq.categoria.nome,
                    recurso=eq.recurso,
                    motivo=motivo,
                    explicacao=f"Não recomendado porque {motivo}.",
                )
            )
        return saida

    def registrar_feedback(
        self, solicitante: Usuario, recomendacao_id: uuid.UUID, dados: FeedbackEntrada
    ) -> ResultadoFeedbackSaida:
        recomendacao = self._obter_recomendacao_autorizada(solicitante, recomendacao_id)
        # Trava a simulação primeiro e depois a recomendação para serializar feedbacks simultâneos
        # na mesma simulação sem risco de desconto perdido nem deadlock.
        simulacao = self._travar_simulacao(recomendacao.simulacao_id)
        recomendacao = self._travar_recomendacao(recomendacao_id)

        if simulacao.status is StatusSimulacao.ENCERRADA:
            raise Conflito(MENSAGEM_SIMULACAO_ENCERRADA)
        if recomendacao.status is not StatusRecomendacao.PENDENTE or recomendacao.feedback:
            raise Conflito(MENSAGEM_FEEDBACK_REPETIDO)

        estado = self._reconstruir_estado(simulacao)
        oportunidade = _para_oportunidade(recomendacao.equipamento, recomendacao.posicao)
        agente = AgenteRecomendador(_RECURSOS_DO_MODO[simulacao.recurso])
        try:
            registro = agente.responder(estado, oportunidade, dados.resposta)
        except RecomendacaoJaRespondida as erro:  # pragma: no cover - já barrado na trava acima
            raise Conflito(MENSAGEM_FEEDBACK_REPETIDO) from erro

        if oportunidade.recurso is Recurso.ENERGIA:
            simulacao.consumo_estimado_energia = registro.consumo_depois
        else:
            simulacao.consumo_estimado_agua = registro.consumo_depois

        recomendacao.status = _STATUS_POR_RESPOSTA[dados.resposta]
        recomendacao.feedback = Feedback(
            usuario_id=solicitante.id,
            resposta=dados.resposta,
            consumo_antes=registro.consumo_antes,
            consumo_depois=registro.consumo_depois,
        )
        if estado.encerrada:
            simulacao.status = StatusSimulacao.ENCERRADA
            simulacao.encerrada_em = datetime.now(UTC)

        self._confirmar_feedback()
        atualizada = self._carregar_simulacao(simulacao.id)
        assert atualizada is not None  # noqa: S101
        rec_atualizada = next(r for r in atualizada.recomendacoes if r.id == recomendacao.id)
        return ResultadoFeedbackSaida(
            recomendacao=montar_recomendacao_saida(rec_atualizada, atualizada.residencia),
            simulacao=montar_simulacao_saida(atualizada),
        )

    def encerrar(self, solicitante: Usuario, simulacao_id: uuid.UUID) -> SimulacaoSaida:
        self._obter_autorizada(solicitante, simulacao_id)
        simulacao = self._travar_simulacao(simulacao_id)
        if simulacao.status is StatusSimulacao.ENCERRADA:
            raise Conflito(MENSAGEM_JA_ENCERRADA)
        simulacao.status = StatusSimulacao.ENCERRADA
        simulacao.encerrada_em = datetime.now(UTC)
        self._confirmar_ou_404(MENSAGEM_SIMULACAO_NAO_ENCONTRADA)
        atualizada = self._carregar_simulacao(simulacao.id)
        assert atualizada is not None  # noqa: S101
        return montar_simulacao_saida(atualizada)

    # ---------- apoio ----------
    def _equipamentos_ativos(
        self, residencia_id: uuid.UUID, recursos: Sequence[Recurso]
    ) -> Sequence[Equipamento]:
        return self._sessao.scalars(
            select(Equipamento)
            .where(
                Equipamento.residencia_id == residencia_id,
                Equipamento.removido_em.is_(None),
                Equipamento.recurso.in_(recursos),
            )
            .options(selectinload(Equipamento.categoria))
            .order_by(Equipamento.criado_em, Equipamento.id)
        ).all()

    def _carregar_simulacao(self, simulacao_id: uuid.UUID) -> Simulacao | None:
        return self._sessao.scalar(
            select(Simulacao)
            .where(Simulacao.id == simulacao_id)
            .options(*_opcoes_simulacao())  # type: ignore[arg-type]
            .execution_options(populate_existing=True)
        )

    def _obter_autorizada(self, solicitante: Usuario, simulacao_id: uuid.UUID) -> Simulacao:
        simulacao = self._carregar_simulacao(simulacao_id)
        dono_id = simulacao.residencia.usuario_id if simulacao else None
        garantir_acesso(solicitante, dono_id, RECURSO_SIMULACAO)
        assert simulacao is not None  # noqa: S101
        return simulacao

    def _obter_recomendacao_autorizada(
        self, solicitante: Usuario, recomendacao_id: uuid.UUID
    ) -> Recomendacao:
        recomendacao = self._sessao.scalar(
            select(Recomendacao)
            .where(Recomendacao.id == recomendacao_id)
            .options(
                selectinload(Recomendacao.simulacao).selectinload(Simulacao.residencia),
                selectinload(Recomendacao.equipamento).selectinload(Equipamento.categoria),
                selectinload(Recomendacao.feedback),
            )
        )
        dono_id = recomendacao.simulacao.residencia.usuario_id if recomendacao else None
        garantir_acesso(solicitante, dono_id, RECURSO_RECOMENDACAO)
        assert recomendacao is not None  # noqa: S101
        return recomendacao

    def _travar_simulacao(self, simulacao_id: uuid.UUID) -> Simulacao:
        simulacao = self._sessao.scalar(
            select(Simulacao)
            .where(Simulacao.id == simulacao_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if simulacao is None:
            raise NaoEncontrado(MENSAGEM_SIMULACAO_NAO_ENCONTRADA)
        return simulacao

    def _travar_recomendacao(self, recomendacao_id: uuid.UUID) -> Recomendacao:
        recomendacao = self._sessao.scalar(
            select(Recomendacao)
            .where(Recomendacao.id == recomendacao_id)
            .options(
                selectinload(Recomendacao.equipamento).selectinload(Equipamento.categoria),
                selectinload(Recomendacao.feedback),
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if recomendacao is None:
            raise NaoEncontrado(MENSAGEM_RECOMENDACAO_NAO_ENCONTRADA)
        return recomendacao

    def _reconstruir_estado(self, simulacao: Simulacao) -> EstadoSimulacao:
        pendentes = {
            str(id_)
            for id_ in self._sessao.scalars(
                select(Recomendacao.equipamento_id).where(
                    Recomendacao.simulacao_id == simulacao.id,
                    Recomendacao.status == StatusRecomendacao.PENDENTE,
                )
            )
        }
        inicial: dict[Recurso, Decimal] = {}
        estimado: dict[Recurso, Decimal] = {}
        if (
            simulacao.consumo_inicial_energia is not None
            and simulacao.consumo_estimado_energia is not None
        ):
            inicial[Recurso.ENERGIA] = simulacao.consumo_inicial_energia
            estimado[Recurso.ENERGIA] = simulacao.consumo_estimado_energia
        if (
            simulacao.consumo_inicial_agua is not None
            and simulacao.consumo_estimado_agua is not None
        ):
            inicial[Recurso.AGUA] = simulacao.consumo_inicial_agua
            estimado[Recurso.AGUA] = simulacao.consumo_estimado_agua
        return EstadoSimulacao(
            consumo_inicial=inicial, consumo_estimado=estimado, pendentes=pendentes
        )

    def _confirmar_criacao(self) -> None:
        try:
            self._sessao.commit()
        except IntegrityError as erro:
            self._sessao.rollback()
            constraint = nome_constraint(erro)
            if constraint == UQ_SIMULACAO_ATIVA:
                raise Conflito(MENSAGEM_SIMULACAO_ATIVA) from erro
            if constraint == FK_SIMULACAO_RESIDENCIA:
                raise NaoEncontrado(RESIDENCIA_NAO_ENCONTRADA) from erro
            raise

    def _confirmar_feedback(self) -> None:
        try:
            self._sessao.commit()
        except StaleDataError as erro:
            self._sessao.rollback()
            raise NaoEncontrado(MENSAGEM_RECOMENDACAO_NAO_ENCONTRADA) from erro
        except IntegrityError as erro:
            self._sessao.rollback()
            if nome_constraint(erro) == UQ_FEEDBACK_RECOMENDACAO:
                raise Conflito(MENSAGEM_FEEDBACK_REPETIDO) from erro
            raise

    def _confirmar_ou_404(self, mensagem: str) -> None:
        try:
            self._sessao.commit()
        except StaleDataError as erro:
            self._sessao.rollback()
            raise NaoEncontrado(mensagem) from erro
