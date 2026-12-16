import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { ApiService } from './api.service';
import { Essencialidade, Pagina, Recurso } from './residencias.service';

export type RecursoSimulacao = 'energia' | 'agua' | 'ambos';
export type StatusSimulacao = 'ativa' | 'encerrada';
export type StatusRecomendacao = 'pendente' | 'aceita' | 'rejeitada';
export type RespostaFeedback = 'aceitar' | 'rejeitar';

export interface ResumoRecurso {
  recurso: Recurso;
  unidade: string;
  consumo_inicial: string;
  consumo_estimado: string;
  meta_diaria: string;
  meta_atingida: boolean;
  economia_diaria: string;
  economia_mensal: string;
  economia_diaria_rs: string;
  economia_mensal_rs: string;
}

export interface ContagemRecomendacoes {
  aceitas: number;
  rejeitadas: number;
  pendentes: number;
  total: number;
}

export interface Simulacao {
  id: string;
  residencia_id: string;
  recurso: RecursoSimulacao;
  status: StatusSimulacao;
  consumo_inicial_energia: string | null;
  consumo_estimado_energia: string | null;
  meta_energia_kwh_dia: string | null;
  consumo_inicial_agua: string | null;
  consumo_estimado_agua: string | null;
  meta_agua_litros_dia: string | null;
  contagem: ContagemRecomendacoes;
  resumo_energia: ResumoRecurso | null;
  resumo_agua: ResumoRecurso | null;
  economia_total_diaria_rs: string;
  economia_total_mensal_rs: string;
  criado_em: string;
  atualizado_em: string;
  encerrada_em: string | null;
}

export interface NotasRecomendacao {
  economia: string;
  conforto: string;
  flexibilidade: string;
  baixo_esforco: string;
}

export interface FeedbackRegistrado {
  id: string;
  usuario_id: string | null;
  resposta: RespostaFeedback;
  consumo_antes: string;
  consumo_depois: string;
  registrado_em: string;
}

export interface Recomendacao {
  id: string;
  simulacao_id: string;
  equipamento_id: string;
  posicao: number;
  status: StatusRecomendacao;
  recurso: Recurso;
  unidade: string;
  equipamento_nome: string;
  categoria_nome: string;
  acao: string;
  essencialidade: Essencialidade;
  impacto_conforto_1a5: number;
  flexibilidade_1a5: number;
  esforco_1a5: number;
  economia_diaria: string;
  economia_diaria_rs: string;
  economia_mensal_rs: string;
  notas: NotasRecomendacao;
  contribuicoes: NotasRecomendacao;
  utilidade: string;
  explicacao: string;
  feedback: FeedbackRegistrado | null;
}

export interface EquipamentoNaoRecomendado {
  equipamento_id: string;
  equipamento_nome: string;
  categoria_nome: string;
  recurso: Recurso;
  motivo: string;
  explicacao: string;
}

export interface ResultadoFeedback {
  recomendacao: Recomendacao;
  simulacao: Simulacao;
}

@Injectable({ providedIn: 'root' })
export class SimulacoesService {
  private readonly api = inject(ApiService);

  criar(residenciaId: string, recurso: RecursoSimulacao): Observable<Simulacao> {
    return this.api.post<Simulacao>(`residencias/${residenciaId}/simulacoes`, { recurso });
  }

  listarPorResidencia(
    residenciaId: string,
    pagina = 1,
    tamanho = 20,
  ): Observable<Pagina<Simulacao>> {
    return this.api.get<Pagina<Simulacao>>(`residencias/${residenciaId}/simulacoes`, {
      pagina,
      tamanho,
    });
  }

  obter(simulacaoId: string): Observable<Simulacao> {
    return this.api.get<Simulacao>(`simulacoes/${simulacaoId}`);
  }

  listarRecomendacoes(
    simulacaoId: string,
    status?: StatusRecomendacao,
  ): Observable<Recomendacao[]> {
    const params: Record<string, string> = status ? { status } : {};
    return this.api.get<Recomendacao[]>(`simulacoes/${simulacaoId}/recomendacoes`, params);
  }

  listarNaoRecomendados(simulacaoId: string): Observable<EquipamentoNaoRecomendado[]> {
    return this.api.get<EquipamentoNaoRecomendado[]>(`simulacoes/${simulacaoId}/nao-recomendados`);
  }

  responder(recomendacaoId: string, resposta: RespostaFeedback): Observable<ResultadoFeedback> {
    return this.api.post<ResultadoFeedback>(`recomendacoes/${recomendacaoId}/feedback`, {
      resposta,
    });
  }

  encerrar(simulacaoId: string): Observable<Simulacao> {
    return this.api.post<Simulacao>(`simulacoes/${simulacaoId}/encerrar`, {});
  }
}
