import { registerLocaleData } from '@angular/common';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import localePt from '@angular/common/locales/pt';
import { LOCALE_ID } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';

import { Residencia } from '../../core/residencias.service';
import { Recomendacao, Simulacao } from '../../core/simulacoes.service';
import { Recomendacoes, percentualMeta } from './recomendacoes';

registerLocaleData(localePt);

const CASA: Residencia = {
  id: 'res-1',
  usuario_id: 'u-1',
  nome: 'Casa Solar',
  numero_moradores: 3,
  meta_energia_kwh_dia: '5.0000',
  meta_agua_litros_dia: '250.0000',
  tarifa_energia_rs_kwh: '1.0000',
  tarifa_agua_rs_m3: '10.0000',
  perfil_morador: 'equilibrio',
  preferencia: null,
  criado_em: '2026-01-01T00:00:00Z',
  atualizado_em: '2026-01-01T00:00:00Z',
};

const SIMULACAO_ATIVA: Simulacao = {
  id: 'sim-1',
  residencia_id: 'res-1',
  recurso: 'ambos',
  status: 'ativa',
  consumo_inicial_energia: '6.0000',
  consumo_estimado_energia: '6.0000',
  meta_energia_kwh_dia: '5.0000',
  consumo_inicial_agua: '300.0000',
  consumo_estimado_agua: '300.0000',
  meta_agua_litros_dia: '250.0000',
  contagem: { aceitas: 0, rejeitadas: 0, pendentes: 2, total: 2 },
  resumo_energia: {
    recurso: 'energia',
    unidade: 'kWh',
    consumo_inicial: '6.0000',
    consumo_estimado: '6.0000',
    meta_diaria: '5.0000',
    meta_atingida: false,
    economia_diaria: '0.0000',
    economia_mensal: '0.0000',
    economia_diaria_rs: '0.00',
    economia_mensal_rs: '0.00',
  },
  resumo_agua: {
    recurso: 'agua',
    unidade: 'L',
    consumo_inicial: '300.0000',
    consumo_estimado: '300.0000',
    meta_diaria: '250.0000',
    meta_atingida: false,
    economia_diaria: '0.0000',
    economia_mensal: '0.0000',
    economia_diaria_rs: '0.00',
    economia_mensal_rs: '0.00',
  },
  economia_total_diaria_rs: '0.00',
  economia_total_mensal_rs: '0.00',
  criado_em: '2026-01-01T10:00:00Z',
  atualizado_em: '2026-01-01T10:00:00Z',
  encerrada_em: null,
};

const REC_ENERGIA: Recomendacao = {
  id: 'rec-1',
  simulacao_id: 'sim-1',
  equipamento_id: 'eq-1',
  posicao: 1,
  status: 'pendente',
  recurso: 'energia',
  unidade: 'kWh',
  equipamento_nome: 'Lavadora',
  categoria_nome: 'lavanderia',
  acao: 'Acumular roupas e lavar com carga completa.',
  essencialidade: 'importante',
  impacto_conforto_1a5: 2,
  flexibilidade_1a5: 3,
  esforco_1a5: 2,
  economia_diaria: '0.5000',
  economia_diaria_rs: '0.50',
  economia_mensal_rs: '15.00',
  notas: { economia: '5.0', conforto: '4.0', flexibilidade: '3.0', baixo_esforco: '4.0' },
  contribuicoes: {
    economia: '2.7500',
    conforto: '0.6000',
    flexibilidade: '0.6000',
    baixo_esforco: '0.4000',
  },
  utilidade: '4.3500',
  explicacao: 'Recomendado porque você prioriza economia e causa pouco impacto no conforto.',
  feedback: null,
};

const REC_AGUA: Recomendacao = {
  id: 'rec-2',
  simulacao_id: 'sim-1',
  equipamento_id: 'eq-2',
  posicao: 2,
  status: 'pendente',
  recurso: 'agua',
  unidade: 'L',
  equipamento_nome: 'Mangueira',
  categoria_nome: 'jardim',
  acao: 'Regar com regador no início da manhã.',
  essencialidade: 'nao_essencial',
  impacto_conforto_1a5: 1,
  flexibilidade_1a5: 5,
  esforco_1a5: 1,
  economia_diaria: '50.0000',
  economia_diaria_rs: '0.50',
  economia_mensal_rs: '15.00',
  notas: { economia: '5.0', conforto: '5.0', flexibilidade: '5.0', baixo_esforco: '5.0' },
  contribuicoes: {
    economia: '2.0000',
    conforto: '0.8000',
    flexibilidade: '0.8000',
    baixo_esforco: '0.6000',
  },
  utilidade: '4.2000',
  explicacao: 'Recomendado porque oferece boa economia e causa pouco impacto no conforto.',
  feedback: null,
};

function montar(historicoInicial: Simulacao[] = [SIMULACAO_ATIVA]) {
  TestBed.configureTestingModule({
    imports: [Recomendacoes],
    providers: [
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: LOCALE_ID, useValue: 'pt-BR' },
      {
        provide: ActivatedRoute,
        useValue: { snapshot: { queryParamMap: convertToParamMap({ residencia: 'res-1' }) } },
      },
    ],
  });
  const fixture = TestBed.createComponent(Recomendacoes);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();

  http
    .expectOne((r) => r.url === '/api/v1/residencias')
    .flush({ itens: [CASA], total: 1, pagina: 1, tamanho: 100, paginas: 1 });
  http
    .expectOne((r) => r.url === '/api/v1/residencias/res-1/simulacoes')
    .flush({
      itens: historicoInicial,
      total: historicoInicial.length,
      pagina: 1,
      tamanho: 20,
      paginas: 1,
    });
  if (historicoInicial.length > 0) {
    http
      .expectOne(`/api/v1/simulacoes/${historicoInicial[0].id}/recomendacoes`)
      .flush([REC_ENERGIA, REC_AGUA]);
    http.expectOne(`/api/v1/simulacoes/${historicoInicial[0].id}/nao-recomendados`).flush([
      {
        equipamento_id: 'eq-geladeira',
        equipamento_nome: 'Geladeira',
        categoria_nome: 'cozinha',
        recurso: 'energia',
        motivo: 'é um equipamento essencial',
        explicacao: 'Não recomendado porque é um equipamento essencial.',
      },
    ]);
  }
  fixture.detectChanges();

  return { fixture, http };
}

function texto(fixture: ComponentFixture<unknown>): string {
  fixture.detectChanges();
  return (fixture.nativeElement as HTMLElement).textContent ?? '';
}

describe('Recomendacoes', () => {
  it('calcula o percentual visual de progresso até a meta', () => {
    expect(percentualMeta(SIMULACAO_ATIVA.resumo_energia!)).toBe(0);
    expect(
      percentualMeta({
        ...SIMULACAO_ATIVA.resumo_energia!,
        consumo_estimado: '5.5000',
      }),
    ).toBe(50);
    expect(
      percentualMeta({
        ...SIMULACAO_ATIVA.resumo_energia!,
        consumo_estimado: '4.8000',
        meta_atingida: true,
      }),
    ).toBe(100);
  });

  it('inicia nova simulação quando não há ativa na residência', () => {
    const { fixture, http } = montar([]);
    fixture.componentInstance.recursoEscolhido.set('energia');
    fixture.componentInstance.iniciarSimulacao();

    const post = http.expectOne('/api/v1/residencias/res-1/simulacoes');
    expect(post.request.body).toEqual({ recurso: 'energia' });
    post.flush({ ...SIMULACAO_ATIVA, recurso: 'energia', resumo_agua: null });
    http.expectOne('/api/v1/simulacoes/sim-1/recomendacoes').flush([REC_ENERGIA]);
    http.expectOne('/api/v1/simulacoes/sim-1/nao-recomendados').flush([]);

    expect(texto(fixture)).toContain('Lavadora');
    expect(texto(fixture)).toContain('Acumular roupas');
    expect(texto(fixture)).toContain('você prioriza economia');
  });

  it('aceita e rejeita recomendações atualizando o estado sem recarregar e encerra', () => {
    const { fixture, http } = montar();
    expect(fixture.componentInstance.pendentes().length).toBe(2);
    expect(texto(fixture)).toContain('Geladeira');
    expect(texto(fixture)).toContain('Não recomendado porque é um equipamento essencial.');
    expect(fixture.componentInstance.barrasContribuicao(REC_ENERGIA)[0].percentual).toBe(63);

    const simAposAceite: Simulacao = {
      ...SIMULACAO_ATIVA,
      consumo_estimado_energia: '5.5000',
      contagem: { aceitas: 1, rejeitadas: 0, pendentes: 1, total: 2 },
      resumo_energia: {
        ...SIMULACAO_ATIVA.resumo_energia!,
        consumo_estimado: '5.5000',
        economia_diaria: '0.5000',
        economia_mensal: '15.0000',
        economia_diaria_rs: '0.50',
        economia_mensal_rs: '15.00',
      },
      economia_total_diaria_rs: '0.50',
      economia_total_mensal_rs: '15.00',
    };

    fixture.componentInstance.responder(REC_ENERGIA, 'aceitar');
    const fb = http.expectOne('/api/v1/recomendacoes/rec-1/feedback');
    expect(fb.request.body).toEqual({ resposta: 'aceitar' });
    fb.flush({
      recomendacao: { ...REC_ENERGIA, status: 'aceita' },
      simulacao: simAposAceite,
    });

    expect(fixture.componentInstance.pendentes().length).toBe(1);
    expect(fixture.componentInstance.respondidas().length).toBe(1);
    expect(texto(fixture)).toContain('15,00/mês');

    fixture.componentInstance.encerrarAtual();
    const enc = http.expectOne('/api/v1/simulacoes/sim-1/encerrar');
    enc.flush({
      ...simAposAceite,
      status: 'encerrada',
      encerrada_em: '2026-01-01T11:00:00Z',
    });
    expect(texto(fixture)).toContain('Simulação encerrada.');
  });

  it('cobre estado vazio, rótulos, rejeição e erros de API', () => {
    TestBed.configureTestingModule({
      imports: [Recomendacoes],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: LOCALE_ID, useValue: 'pt-BR' },
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { queryParamMap: convertToParamMap({}) } },
        },
      ],
    });
    const fixture = TestBed.createComponent(Recomendacoes);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    expect(fixture.componentInstance.carregandoResidencias()).toBe(true);
    http
      .expectOne((r) => r.url === '/api/v1/residencias')
      .flush({ itens: [], total: 0, pagina: 1, tamanho: 100, paginas: 0 });
    expect(fixture.componentInstance.carregandoResidencias()).toBe(false);
    expect(fixture.componentInstance.historico()).toEqual([]);

    expect(fixture.componentInstance.rotuloRecurso('energia')).toBe('Energia');
    expect(fixture.componentInstance.rotuloRecurso('agua')).toBe('Água');
    expect(fixture.componentInstance.rotuloRecurso('ambos')).toBe('Energia e água');
    expect(
      percentualMeta({
        ...SIMULACAO_ATIVA.resumo_energia!,
        consumo_inicial: '4.0000',
        meta_diaria: '5.0000',
      }),
    ).toBe(100);

    fixture.componentInstance.selecionarResidencia('res-1');
    expect(fixture.componentInstance.carregandoSimulacoes()).toBe(true);
    http
      .expectOne((r) => r.url === '/api/v1/residencias/res-1/simulacoes')
      .flush({ detail: 'Falha' }, { status: 500, statusText: 'Error' });
    expect(fixture.componentInstance.carregandoSimulacoes()).toBe(false);
    expect(fixture.componentInstance.retorno()?.tipo).toBe('erro');

    fixture.componentInstance.selecionarResidencia('');
    expect(fixture.componentInstance.historico()).toEqual([]);
  });
});
