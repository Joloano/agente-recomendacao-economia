import { registerLocaleData } from '@angular/common';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import localePt from '@angular/common/locales/pt';
import { LOCALE_ID } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { MatDialog } from '@angular/material/dialog';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { Categoria, Equipamento, Residencia } from '../../core/residencias.service';
import { ResidenciaDetalhe, reequilibrarPesos } from './residencia-detalhe';

registerLocaleData(localePt);

const CASA: Residencia = {
  id: 'res-1',
  usuario_id: 'u-1',
  nome: 'Casa Principal',
  numero_moradores: 4,
  meta_energia_kwh_dia: '9.0000',
  meta_agua_litros_dia: '420.0000',
  tarifa_energia_rs_kwh: '0.9500',
  tarifa_agua_rs_m3: '7.4000',
  perfil_morador: 'economia',
  preferencia: {
    peso_economia: '0.4000',
    peso_conforto: '0.3000',
    peso_flexibilidade: '0.2000',
    peso_baixo_esforco: '0.1000',
  },
  criado_em: '2026-01-01T00:00:00Z',
  atualizado_em: '2026-01-01T00:00:00Z',
};

const CAT_ENERGIA: Categoria = {
  id: 'cat-e',
  nome: 'entretenimento',
  recurso: 'energia',
  descricao_acao: 'Desligar a TV.',
  criado_em: '2026-01-01T00:00:00Z',
  atualizado_em: '2026-01-01T00:00:00Z',
};

const CAT_AGUA: Categoria = {
  id: 'cat-a',
  nome: 'banho',
  recurso: 'agua',
  descricao_acao: 'Reduzir o tempo de banho.',
  criado_em: '2026-01-01T00:00:00Z',
  atualizado_em: '2026-01-01T00:00:00Z',
};

const TV: Equipamento = {
  id: 'eq-e',
  residencia_id: 'res-1',
  categoria_id: 'cat-e',
  nome: 'Televisão',
  recurso: 'energia',
  potencia_kw: '0.1200',
  vazao_litros_min: null,
  horas_uso_diario: '5.0000',
  consumo_diario_estimado: '0.6000',
  reducao_uso: true,
  essencialidade: 'nao_essencial',
  impacto_conforto_1a5: 2,
  flexibilidade_1a5: 4,
  esforco_1a5: 1,
  economia_potencial: '0.2000',
  criado_em: '2026-01-01T00:00:00Z',
  atualizado_em: '2026-01-01T00:00:00Z',
};

const CHUVEIRO: Equipamento = {
  id: 'eq-a',
  residencia_id: 'res-1',
  categoria_id: 'cat-a',
  nome: 'Chuveiro',
  recurso: 'agua',
  potencia_kw: null,
  vazao_litros_min: '9.0000',
  horas_uso_diario: '0.5000',
  consumo_diario_estimado: '270.0000',
  reducao_uso: true,
  essencialidade: 'importante',
  impacto_conforto_1a5: 3,
  flexibilidade_1a5: 3,
  esforco_1a5: 2,
  economia_potencial: '60.0000',
  criado_em: '2026-01-01T00:00:00Z',
  atualizado_em: '2026-01-01T00:00:00Z',
};

function montar() {
  TestBed.configureTestingModule({
    imports: [ResidenciaDetalhe],
    providers: [
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: LOCALE_ID, useValue: 'pt-BR' },
      {
        provide: ActivatedRoute,
        useValue: { snapshot: { paramMap: convertToParamMap({ id: 'res-1' }) } },
      },
    ],
  });
  const fixture = TestBed.createComponent(ResidenciaDetalhe);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();

  http.expectOne('/api/v1/residencias/res-1').flush(CASA);
  http
    .expectOne((r) => r.url === '/api/v1/categorias')
    .flush({ itens: [CAT_ENERGIA, CAT_AGUA], total: 2, pagina: 1, tamanho: 100, paginas: 1 });
  http
    .expectOne((r) => r.url === '/api/v1/residencias/res-1/equipamentos')
    .flush({ itens: [TV, CHUVEIRO], total: 2, pagina: 1, tamanho: 100, paginas: 1 });
  fixture.detectChanges();

  return { fixture, http };
}

function texto(fixture: ComponentFixture<unknown>): string {
  fixture.detectChanges();
  return (fixture.nativeElement as HTMLElement).textContent ?? '';
}

describe('ResidenciaDetalhe', () => {
  it('reequilibra os 4 pesos mantendo sempre soma 100%', () => {
    const iniciais = { economia: 25, conforto: 25, flexibilidade: 25, baixo_esforco: 25 };
    const novos = reequilibrarPesos(iniciais, 'economia', 55);
    expect(novos.economia).toBe(55);
    expect(novos.economia + novos.conforto + novos.flexibilidade + novos.baixo_esforco).toBe(100);

    const extremo = reequilibrarPesos(
      { economia: 100, conforto: 0, flexibilidade: 0, baixo_esforco: 0 },
      'economia',
      40,
    );
    expect(extremo).toEqual({ economia: 40, conforto: 20, flexibilidade: 20, baixo_esforco: 20 });
  });

  it('salva as prioridades em formato decimal somando 1', () => {
    const { fixture, http } = montar();
    fixture.componentInstance.alterarPeso('economia', 70);
    expect(fixture.componentInstance.somaPesos()).toBe(100);

    fixture.componentInstance.salvarPesos();
    const put = http.expectOne('/api/v1/residencias/res-1/preferencias');
    expect(put.request.method).toBe('PUT');
    expect(put.request.body.peso_economia).toBe('0.70');
    put.flush(CASA);
    expect(texto(fixture)).toContain('Prioridades salvas.');
  });

  it('filtra equipamentos por recurso e adapta o formulário entre potência e vazão', () => {
    const { fixture, http } = montar();
    expect(fixture.componentInstance.equipamentosFiltrados().length).toBe(2);

    fixture.componentInstance.filtroRecurso.set('agua');
    expect(fixture.componentInstance.equipamentosFiltrados().map((e) => e.nome)).toEqual([
      'Chuveiro',
    ]);

    fixture.componentInstance.abrirNovoEquipamento();
    expect(fixture.componentInstance.recursoFormulario()).toBe('agua');
    expect(texto(fixture)).toContain('Vazão (litros por minuto)');

    fixture.componentInstance.formEquipamento.controls.nome.setValue('Torneira');
    fixture.componentInstance.formEquipamento.controls.medida.setValue('6');
    fixture.componentInstance.salvarEquipamento();

    const post = http.expectOne('/api/v1/residencias/res-1/equipamentos');
    expect(post.request.body.recurso).toBe('agua');
    expect(post.request.body.vazao_litros_min).toBe('6');
    expect(post.request.body.potencia_kw).toBeUndefined();
    post.flush({ ...CHUVEIRO, id: 'eq-novo', nome: 'Torneira' });
    expect(texto(fixture)).toContain('Equipamento cadastrado.');
  });

  it('pede confirmação antes de remover equipamento', () => {
    const { fixture, http } = montar();
    const dialog = fixture.debugElement.injector.get(MatDialog);
    const spy = vi.spyOn(dialog, 'open');

    spy.mockReturnValue({ afterClosed: () => of(true) } as never);
    fixture.componentInstance.pedirExclusaoEquipamento(TV);

    const del = http.expectOne('/api/v1/residencias/res-1/equipamentos/eq-e');
    expect(del.request.method).toBe('DELETE');
    del.flush(null, { status: 204, statusText: 'No Content' });
    expect(fixture.componentInstance.equipamentos().length).toBe(1);
  });
});
