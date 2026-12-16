import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatCardModule } from '@angular/material/card';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { ActivatedRoute, RouterLink } from '@angular/router';

import { ErroApi } from '../../core/api.service';
import { Residencia, ResidenciasService } from '../../core/residencias.service';
import {
  EquipamentoNaoRecomendado,
  Recomendacao,
  RecursoSimulacao,
  RespostaFeedback,
  ResumoRecurso,
  Simulacao,
  SimulacoesService,
} from '../../core/simulacoes.service';

interface Retorno {
  tipo: 'sucesso' | 'erro';
  texto: string;
}

/**
 * Percentual visual de progresso em direção à meta diária (0 a 100), usado apenas na barra.
 * Quando o consumo estimado já está menor ou igual à meta, devolve 100%.
 */
export function percentualMeta(resumo: ResumoRecurso): number {
  if (resumo.meta_atingida) {
    return 100;
  }
  const inicial = Number(resumo.consumo_inicial);
  const estimado = Number(resumo.consumo_estimado);
  const meta = Number(resumo.meta_diaria);
  const necessario = inicial - meta;
  if (necessario <= 0) {
    return 100;
  }
  const obtido = Math.max(0, inicial - estimado);
  return Math.min(100, Math.round((obtido / necessario) * 100));
}

@Component({
  selector: 'app-recomendacoes',
  imports: [
    DatePipe,
    DecimalPipe,
    FormsModule,
    RouterLink,
    MatCardModule,
    MatFormFieldModule,
    MatSelectModule,
    MatButtonModule,
    MatButtonToggleModule,
    MatIconModule,
    MatProgressBarModule,
  ],
  templateUrl: './recomendacoes.html',
  styleUrl: './recomendacoes.scss',
})
export class Recomendacoes implements OnInit {
  private readonly rota = inject(ActivatedRoute);
  private readonly residenciasSvc = inject(ResidenciasService);
  private readonly simulacoesSvc = inject(SimulacoesService);

  readonly residencias = signal<Residencia[]>([]);
  readonly residenciaId = signal<string>('');
  readonly recursoEscolhido = signal<RecursoSimulacao>('ambos');

  readonly carregandoResidencias = signal(true);
  readonly carregandoSimulacoes = signal(false);
  readonly iniciando = signal(false);
  readonly encerrando = signal(false);
  readonly respondendoId = signal<string | null>(null);

  readonly historico = signal<Simulacao[]>([]);
  readonly simulacaoAtual = signal<Simulacao | null>(null);
  readonly recomendacoes = signal<Recomendacao[]>([]);
  readonly naoRecomendados = signal<EquipamentoNaoRecomendado[]>([]);
  readonly retorno = signal<Retorno | null>(null);

  readonly temAtiva = computed(() => this.historico().some((s) => s.status === 'ativa'));
  readonly pendentes = computed(() => this.recomendacoes().filter((r) => r.status === 'pendente'));
  readonly respondidas = computed(() =>
    this.recomendacoes().filter((r) => r.status !== 'pendente'),
  );

  ngOnInit(): void {
    const preSelecionada = this.rota.snapshot.queryParamMap.get('residencia');
    this.residenciasSvc.listar().subscribe({
      next: (pagina) => {
        this.residencias.set(pagina.itens);
        this.carregandoResidencias.set(false);
        const alvo =
          pagina.itens.find((r) => r.id === preSelecionada)?.id ?? pagina.itens[0]?.id ?? '';
        if (alvo) {
          this.selecionarResidencia(alvo);
        }
      },
      error: (erro: ErroApi) => {
        this.carregandoResidencias.set(false);
        this.retorno.set({ tipo: 'erro', texto: erro.message });
      },
    });
  }

  selecionarResidencia(id: string): void {
    this.residenciaId.set(id);
    this.simulacaoAtual.set(null);
    this.recomendacoes.set([]);
    this.naoRecomendados.set([]);
    this.retorno.set(null);
    if (!id) {
      this.historico.set([]);
      return;
    }
    this.carregandoSimulacoes.set(true);
    this.simulacoesSvc.listarPorResidencia(id).subscribe({
      next: (pagina) => {
        this.historico.set(pagina.itens);
        this.carregandoSimulacoes.set(false);
        const ativa = pagina.itens.find((s) => s.status === 'ativa') ?? pagina.itens[0] ?? null;
        if (ativa) {
          this.abrirSimulacao(ativa);
        }
      },
      error: (erro: ErroApi) => {
        this.carregandoSimulacoes.set(false);
        this.retorno.set({ tipo: 'erro', texto: erro.message });
      },
    });
  }

  iniciarSimulacao(): void {
    const resId = this.residenciaId();
    if (!resId || this.iniciando()) {
      return;
    }
    this.iniciando.set(true);
    this.retorno.set(null);
    this.simulacoesSvc.criar(resId, this.recursoEscolhido()).subscribe({
      next: (nova) => {
        this.iniciando.set(false);
        this.historico.update((lista) => [nova, ...lista]);
        this.abrirSimulacao(nova);
      },
      error: (erro: ErroApi) => {
        this.iniciando.set(false);
        this.retorno.set({ tipo: 'erro', texto: erro.message });
      },
    });
  }

  abrirSimulacao(sim: Simulacao): void {
    this.simulacaoAtual.set(sim);
    this.simulacoesSvc.listarRecomendacoes(sim.id).subscribe({
      next: (itens) => {
        this.recomendacoes.set(itens);
      },
      error: (erro: ErroApi) => {
        this.retorno.set({ tipo: 'erro', texto: erro.message });
      },
    });
    this.simulacoesSvc.listarNaoRecomendados(sim.id).subscribe({
      next: (itens) => {
        this.naoRecomendados.set(itens);
      },
      error: () => {
        this.naoRecomendados.set([]);
      },
    });
  }

  responder(rec: Recomendacao, resposta: RespostaFeedback): void {
    if (this.respondendoId()) {
      return;
    }
    this.respondendoId.set(rec.id);
    this.retorno.set(null);
    this.simulacoesSvc.responder(rec.id, resposta).subscribe({
      next: ({ recomendacao, simulacao }) => {
        this.respondendoId.set(null);
        this.simulacaoAtual.set(simulacao);
        this.historico.update((lista) =>
          lista.map((item) => (item.id === simulacao.id ? simulacao : item)),
        );
        this.recomendacoes.update((lista) =>
          lista.map((item) => (item.id === recomendacao.id ? recomendacao : item)),
        );
      },
      error: (erro: ErroApi) => {
        this.respondendoId.set(null);
        this.retorno.set({ tipo: 'erro', texto: erro.message });
      },
    });
  }

  encerrarAtual(): void {
    const sim = this.simulacaoAtual();
    if (!sim || sim.status === 'encerrada' || this.encerrando()) {
      return;
    }
    this.encerrando.set(true);
    this.retorno.set(null);
    this.simulacoesSvc.encerrar(sim.id).subscribe({
      next: (encerrada) => {
        this.encerrando.set(false);
        this.simulacaoAtual.set(encerrada);
        this.historico.update((lista) =>
          lista.map((item) => (item.id === encerrada.id ? encerrada : item)),
        );
        this.retorno.set({ tipo: 'sucesso', texto: 'Simulação encerrada.' });
      },
      error: (erro: ErroApi) => {
        this.encerrando.set(false);
        this.retorno.set({ tipo: 'erro', texto: erro.message });
      },
    });
  }

  progresso(resumo: ResumoRecurso): number {
    return percentualMeta(resumo);
  }

  faltaParaMeta(resumo: ResumoRecurso): number {
    return Math.max(0, Number(resumo.consumo_estimado) - Number(resumo.meta_diaria));
  }

  rotuloRecurso(recurso: RecursoSimulacao): string {
    if (recurso === 'energia') return 'Energia';
    if (recurso === 'agua') return 'Água';
    return 'Energia e água';
  }

  barrasContribuicao(rec: Recomendacao): { rotulo: string; valor: number; percentual: number }[] {
    const utilidade = Number(rec.utilidade);
    const criterios: [string, string][] = [
      ['Economia', rec.contribuicoes.economia],
      ['Conforto', rec.contribuicoes.conforto],
      ['Flexibilidade', rec.contribuicoes.flexibilidade],
      ['Baixo esforço', rec.contribuicoes.baixo_esforco],
    ];
    return criterios.map(([rotulo, bruto]) => {
      const valor = Number(bruto);
      const percentual =
        utilidade > 0 ? Math.min(100, Math.max(0, Math.round((valor / utilidade) * 100))) : 0;
      return { rotulo, valor, percentual };
    });
  }
}
