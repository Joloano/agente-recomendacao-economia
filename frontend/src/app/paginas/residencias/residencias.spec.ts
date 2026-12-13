import { registerLocaleData } from '@angular/common';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import localePt from '@angular/common/locales/pt';
import { LOCALE_ID } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { MatDialog } from '@angular/material/dialog';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { Residencia } from '../../core/residencias.service';
import { Residencias } from './residencias';

registerLocaleData(localePt);

const CASA_1: Residencia = {
  id: 'res-1',
  usuario_id: 'u-1',
  nome: 'Casa do Centro',
  numero_moradores: 3,
  meta_energia_kwh_dia: '8.5000',
  meta_agua_litros_dia: '380.0000',
  tarifa_energia_rs_kwh: '0.9500',
  tarifa_agua_rs_m3: '7.5000',
  perfil_morador: 'equilibrio',
  preferencia: null,
  criado_em: '2026-01-01T00:00:00Z',
  atualizado_em: '2026-01-01T00:00:00Z',
};

function montar() {
  TestBed.configureTestingModule({
    imports: [Residencias],
    providers: [
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: LOCALE_ID, useValue: 'pt-BR' },
    ],
  });
  const fixture = TestBed.createComponent(Residencias);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();
  return { fixture, http };
}

function texto(fixture: ComponentFixture<unknown>): string {
  fixture.detectChanges();
  return (fixture.nativeElement as HTMLElement).textContent ?? '';
}

describe('Residencias', () => {
  it('lista as residências cadastradas ao carregar', () => {
    const { fixture, http } = montar();
    http
      .expectOne((r) => r.url === '/api/v1/residencias')
      .flush({ itens: [CASA_1], total: 1, pagina: 1, tamanho: 100, paginas: 1 });

    const pagina = texto(fixture);
    expect(pagina).toContain('Casa do Centro');
    expect(pagina).toContain('3 moradores');
    expect(pagina).toContain('8,50 kWh/dia');
    expect(pagina).toContain('380 L/dia');
  });

  it('cria e edita uma residência com metas e tarifas', () => {
    const { fixture, http } = montar();
    http
      .expectOne((r) => r.url === '/api/v1/residencias')
      .flush({ itens: [], total: 0, pagina: 1, tamanho: 100, paginas: 1 });

    fixture.componentInstance.abrirNova();
    fixture.componentInstance.form.setValue({
      nome: 'Apartamento',
      numero_moradores: 2,
      meta_energia_kwh_dia: '6.20',
      meta_agua_litros_dia: '240',
      tarifa_energia_rs_kwh: '0.92',
      tarifa_agua_rs_m3: '7.10',
      perfil_morador: 'economia',
    });
    fixture.componentInstance.salvar();

    const post = http.expectOne('/api/v1/residencias');
    expect(post.request.method).toBe('POST');
    expect(post.request.body.nome).toBe('Apartamento');
    post.flush({ ...CASA_1, id: 'res-2', nome: 'Apartamento', numero_moradores: 2 });
    expect(texto(fixture)).toContain('Residência cadastrada.');

    fixture.componentInstance.abrirEdicao(fixture.componentInstance.residencias()[0]);
    fixture.componentInstance.form.controls.nome.setValue('Apartamento Sul');
    fixture.componentInstance.salvar();

    const patch = http.expectOne('/api/v1/residencias/res-2');
    expect(patch.request.method).toBe('PATCH');
    patch.flush({ ...CASA_1, id: 'res-2', nome: 'Apartamento Sul', numero_moradores: 2 });
    expect(texto(fixture)).toContain('Apartamento Sul');
  });

  it('pede confirmação antes de excluir a residência', () => {
    const { fixture, http } = montar();
    http
      .expectOne((r) => r.url === '/api/v1/residencias')
      .flush({ itens: [CASA_1], total: 1, pagina: 1, tamanho: 100, paginas: 1 });

    const dialog = fixture.debugElement.injector.get(MatDialog);
    const spy = vi.spyOn(dialog, 'open');

    spy.mockReturnValue({ afterClosed: () => of(false) } as never);
    fixture.componentInstance.pedirExclusao(CASA_1);
    http.expectNone('/api/v1/residencias/res-1');
    expect(fixture.componentInstance.residencias().length).toBe(1);

    spy.mockReturnValue({ afterClosed: () => of(true) } as never);
    fixture.componentInstance.pedirExclusao(CASA_1);
    const del = http.expectOne('/api/v1/residencias/res-1');
    expect(del.request.method).toBe('DELETE');
    del.flush(null, { status: 204, statusText: 'No Content' });
    expect(fixture.componentInstance.residencias().length).toBe(0);
  });
});
