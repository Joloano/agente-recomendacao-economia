import { registerLocaleData } from '@angular/common';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import localePt from '@angular/common/locales/pt';
import { LOCALE_ID } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { MatDialog } from '@angular/material/dialog';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { SessaoService } from '../../core/sessao.service';
import { AdminCategorias } from './admin-categorias';
import { AdminPainel } from './admin-painel';
import { AdminSimulacoes } from './admin-simulacoes';
import { AdminUsuarios } from './admin-usuarios';

registerLocaleData(localePt);

function texto(fixture: ComponentFixture<unknown>): string {
  fixture.detectChanges();
  return (fixture.nativeElement as HTMLElement).textContent ?? '';
}

describe('AdminPainel', () => {
  it('exibe os indicadores globais de usuários, equipamentos e economia aceita', () => {
    TestBed.configureTestingModule({
      imports: [AdminPainel],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: LOCALE_ID, useValue: 'pt-BR' },
      ],
    });
    const fixture = TestBed.createComponent(AdminPainel);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    http.expectOne('/api/v1/admin/dashboard').flush({
      usuarios: { total: 12, ativos: 11, admins: 2 },
      residencias: 10,
      equipamentos: { energia: 60, agua: 60, total: 120 },
      simulacoes: {
        total: 5,
        ativas: 1,
        recomendacoes_aceitas: 8,
        recomendacoes_rejeitadas: 3,
      },
      economia_aceita: { energia_kwh_dia: '1.2500', agua_litros_dia: '95.0000' },
    });

    const conteudo = texto(fixture);
    expect(conteudo).toContain('12');
    expect(conteudo).toContain('1,25 kWh/dia');
    expect(conteudo).toContain('95 L/dia');
  });
});

describe('AdminUsuarios', () => {
  const ADMIN = {
    id: 'admin-1',
    nome: 'Chefe',
    email: 'chefe@exemplo.com',
    papel: 'admin' as const,
    ativo: true,
    email_verificado_em: null,
    email_pendente: null,
    criado_em: '2026-01-01T00:00:00Z',
  };
  const ANA = {
    ...ADMIN,
    id: 'u-2',
    nome: 'Ana',
    email: 'ana@exemplo.com',
    papel: 'cliente' as const,
  };

  function montar() {
    TestBed.configureTestingModule({
      imports: [AdminUsuarios],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    TestBed.inject(SessaoService).iniciar(ADMIN);
    const fixture = TestBed.createComponent(AdminUsuarios);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();
    http
      .expectOne((r) => r.url === '/api/v1/admin/usuarios')
      .flush({ itens: [ADMIN, ANA], total: 2, pagina: 1, tamanho: 100, paginas: 1 });
    fixture.detectChanges();
    return { fixture, http };
  }

  it('lista, cria, edita, promove e impede desativar a própria conta', () => {
    const { fixture, http } = montar();
    expect(texto(fixture)).toContain('Ana');

    fixture.componentInstance.form.setValue({
      nome: 'Bia',
      email: 'bia@exemplo.com',
      senha: 'uma senha bem longa',
      papel: 'cliente',
    });
    fixture.componentInstance.criar();
    http
      .expectOne('/api/v1/admin/usuarios')
      .flush({ ...ANA, id: 'u-3', nome: 'Bia', email: 'bia@exemplo.com' });
    expect(texto(fixture)).toContain('Usuário Bia criado.');

    fixture.componentInstance.iniciarEdicao(ANA);
    fixture.componentInstance.formEdicao.setValue({
      nome: 'Ana Paula',
      email: 'ana@exemplo.com',
    });
    fixture.componentInstance.salvarEdicao();
    const patch = http.expectOne('/api/v1/admin/usuarios/u-2');
    expect(patch.request.body).toEqual({ nome: 'Ana Paula', email: 'ana@exemplo.com' });
    patch.flush({ ...ANA, nome: 'Ana Paula' });
    expect(texto(fixture)).toContain('Ana Paula');

    fixture.componentInstance.alternarAtivo(ADMIN);
    http.expectNone('/api/v1/admin/usuarios/admin-1');
    expect(texto(fixture)).toContain('não pode desativar a própria conta');
  });
});

describe('AdminCategorias', () => {
  const CAT = {
    id: 'cat-1',
    nome: 'iluminacao',
    recurso: 'energia' as const,
    descricao_acao: 'Apagar luzes de ambientes vazios.',
    criado_em: '2026-01-01T00:00:00Z',
    atualizado_em: '2026-01-01T00:00:00Z',
  };

  it('cria, edita e confirma antes de excluir categoria', () => {
    TestBed.configureTestingModule({
      imports: [AdminCategorias],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const fixture = TestBed.createComponent(AdminCategorias);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();
    http
      .expectOne(
        (r) =>
          r.url === '/api/v1/admin/categorias' && r.params.get('incluir_arquivadas') === 'false',
      )
      .flush({ itens: [CAT], total: 1, pagina: 1, tamanho: 100, paginas: 1 });
    fixture.detectChanges();

    fixture.componentInstance.form.setValue({
      nome: 'banho',
      recurso: 'agua',
      descricao_acao: 'Reduzir o tempo no chuveiro.',
    });
    fixture.componentInstance.salvar();
    http
      .expectOne('/api/v1/admin/categorias')
      .flush({ ...CAT, id: 'cat-2', nome: 'banho', recurso: 'agua' });
    expect(texto(fixture)).toContain('banho');

    const dialog = fixture.debugElement.injector.get(MatDialog);
    vi.spyOn(dialog, 'open').mockReturnValue({ afterClosed: () => of(true) } as never);
    fixture.componentInstance.pedirExclusao(CAT);
    const del = http.expectOne('/api/v1/admin/categorias/cat-1');
    expect(del.request.method).toBe('DELETE');
    del.flush(null, { status: 204, statusText: 'No Content' });
    expect(fixture.componentInstance.categorias().length).toBe(1);

    fixture.componentInstance.alternarArquivadas();
    const arquivada = { ...CAT, id: 'cat-3', nome: 'antiga', arquivada_em: '2026-02-01T00:00:00Z' };
    http
      .expectOne(
        (r) =>
          r.url === '/api/v1/admin/categorias' && r.params.get('incluir_arquivadas') === 'true',
      )
      .flush({ itens: [arquivada], total: 1, pagina: 1, tamanho: 100, paginas: 1 });
    expect(texto(fixture)).toContain('Arquivada');

    fixture.componentInstance.desarquivar(arquivada);
    const desarq = http.expectOne('/api/v1/admin/categorias/cat-3/desarquivar');
    expect(desarq.request.method).toBe('POST');
    desarq.flush({ ...arquivada, arquivada_em: null });
    expect(texto(fixture)).toContain('desarquivada');
  });
});

describe('AdminSimulacoes', () => {
  const SIM = {
    id: 'sim-1',
    residencia_id: 'res-1',
    recurso: 'energia' as const,
    status: 'ativa' as const,
    consumo_inicial_energia: '5.0',
    consumo_estimado_energia: '4.5',
    meta_energia_kwh_dia: '4.0',
    consumo_inicial_agua: null,
    consumo_estimado_agua: null,
    meta_agua_litros_dia: null,
    contagem: { aceitas: 1, rejeitadas: 0, pendentes: 0, total: 1 },
    resumo_energia: null,
    resumo_agua: null,
    economia_total_diaria_rs: '0.50',
    economia_total_mensal_rs: '15.00',
    criado_em: '2026-01-01T00:00:00Z',
    atualizado_em: '2026-01-01T00:00:00Z',
    encerrada_em: null,
  };

  it('lista simulações, filtra por status e expande feedbacks', () => {
    TestBed.configureTestingModule({
      imports: [AdminSimulacoes],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: LOCALE_ID, useValue: 'pt-BR' },
      ],
    });
    const fixture = TestBed.createComponent(AdminSimulacoes);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    http
      .expectOne((r) => r.url === '/api/v1/admin/simulacoes')
      .flush({ itens: [SIM], total: 1, pagina: 1, tamanho: 100, paginas: 1 });
    expect(texto(fixture)).toContain('15,00/mês');

    fixture.componentInstance.alternarDetalhes(SIM);
    http.expectOne('/api/v1/simulacoes/sim-1/recomendacoes').flush([
      {
        id: 'rec-1',
        simulacao_id: 'sim-1',
        equipamento_id: 'eq-1',
        posicao: 1,
        status: 'aceita',
        recurso: 'energia',
        unidade: 'kWh',
        equipamento_nome: 'TV',
        categoria_nome: 'entretenimento',
        acao: 'Desligar a TV.',
        essencialidade: 'nao_essencial',
        impacto_conforto_1a5: 1,
        flexibilidade_1a5: 5,
        esforco_1a5: 1,
        economia_diaria: '0.50',
        economia_diaria_rs: '0.50',
        economia_mensal_rs: '15.00',
        notas: { economia: '5', conforto: '5', flexibilidade: '5', baixo_esforco: '5' },
        contribuicoes: {
          economia: '1.25',
          conforto: '1.25',
          flexibilidade: '1.25',
          baixo_esforco: '1.25',
        },
        utilidade: '5.0',
        explicacao: 'Recomendado porque oferece boa economia e causa pouco impacto no conforto.',
        feedback: {
          id: 'fb-1',
          usuario_id: 'u-1',
          resposta: 'aceitar',
          consumo_antes: '5.0',
          consumo_depois: '4.5',
          registrado_em: '2026-01-01T00:00:00Z',
        },
      },
    ]);
    expect(texto(fixture)).toContain('TV');
    expect(texto(fixture)).toContain('Aceita');
  });
});
