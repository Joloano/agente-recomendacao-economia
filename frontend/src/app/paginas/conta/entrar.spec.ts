import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Type } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';

import { SessaoService, UsuarioSessao } from '../../core/sessao.service';
import { Cadastro } from './cadastro';
import { Entrar } from './entrar';

const ANA: UsuarioSessao = { id: '1', nome: 'Ana', email: 'ana@exemplo.com', papel: 'cliente' };
const TOKEN = { access_token: 'jwt', expira_em: new Date(Date.now() + 3_600_000).toISOString() };

function montar<T>(componente: Type<T>) {
  TestBed.configureTestingModule({
    imports: [componente],
    providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
  });
  const navegar = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
  const fixture = TestBed.createComponent(componente);
  fixture.detectChanges();
  return { fixture, http: TestBed.inject(HttpTestingController), navegar };
}

function texto(fixture: ComponentFixture<unknown>): string {
  fixture.detectChanges();
  return (fixture.nativeElement as HTMLElement).textContent ?? '';
}

afterEach(() => sessionStorage.clear());

describe('Entrar', () => {
  it('valida os campos antes de enviar', () => {
    const { fixture, http } = montar(Entrar);

    fixture.componentInstance.entrar();

    http.expectNone('/api/v1/auth/login');
    expect(texto(fixture)).toContain('Informe o e-mail.');
    expect(texto(fixture)).toContain('Informe a senha.');
  });

  it('entra e volta à página que pediu o login', () => {
    const { fixture, http, navegar } = montar(Entrar);
    fixture.componentRef.setInput('returnUrl', '/perfil');
    fixture.componentInstance.formulario.setValue({ email: ' ana@exemplo.com ', senha: 'x' });

    fixture.componentInstance.entrar();
    http.expectOne('/api/v1/auth/login').flush(TOKEN);
    http.expectOne('/api/v1/auth/eu').flush(ANA);

    expect(navegar).toHaveBeenCalledWith('/perfil');
    expect(TestBed.inject(SessaoService).autenticado()).toBe(true);
  });

  it('ignora returnUrl externo e vai ao início', () => {
    const { fixture, http, navegar } = montar(Entrar);
    fixture.componentRef.setInput('returnUrl', '//malicioso.com');
    fixture.componentInstance.formulario.setValue({ email: 'ana@exemplo.com', senha: 'x' });

    fixture.componentInstance.entrar();
    http.expectOne('/api/v1/auth/login').flush(TOKEN);
    http.expectOne('/api/v1/auth/eu').flush(ANA);

    expect(navegar).toHaveBeenCalledWith('/inicio');
  });

  it('mostra a mensagem da API quando a senha está errada', () => {
    const { fixture, http } = montar(Entrar);
    fixture.componentInstance.formulario.setValue({ email: 'ana@exemplo.com', senha: 'x' });

    fixture.componentInstance.entrar();
    http
      .expectOne('/api/v1/auth/login')
      .flush(
        { status: 401, title: 'Unauthorized', detail: 'E-mail ou senha incorretos.' },
        { status: 401, statusText: 'Unauthorized' },
      );

    expect(texto(fixture)).toContain('E-mail ou senha incorretos.');
    expect(fixture.componentInstance.enviando()).toBe(false);
    const elemento = fixture.nativeElement as HTMLElement;
    const senha = elemento.querySelector('input[formcontrolname="senha"]') as HTMLInputElement;
    expect(senha.getAttribute('aria-describedby')).toContain('erro-entrar');
    expect(elemento.querySelector('[role="alert"]')).toBeNull();
  });

  it('tem o link "Esqueci a senha" e mostra/oculta a senha', () => {
    const { fixture } = montar(Entrar);
    const elemento = fixture.nativeElement as HTMLElement;

    expect(elemento.querySelector('a[href="/esqueci-senha"]')?.textContent).toContain(
      'Esqueci a senha',
    );
    const campo = elemento.querySelector('input[formcontrolname="senha"]') as HTMLInputElement;
    expect(campo.type).toBe('password');
    (elemento.querySelector('button[aria-label="Mostrar senha"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(campo.type).toBe('text');
  });
});

describe('Cadastro', () => {
  it('exige senha com o tamanho mínimo', () => {
    const { fixture, http } = montar(Cadastro);
    fixture.componentInstance.formulario.setValue({
      nome: 'Ana',
      email: 'ana@exemplo.com',
      senha: 'curta',
    });

    fixture.componentInstance.criar();

    http.expectNone('/api/v1/auth/registrar');
    expect(texto(fixture)).toContain('pelo menos 10 caracteres');
  });

  it('cria a conta, já entra e avisa da confirmação de e-mail', () => {
    const { fixture, http } = montar(Cadastro);
    fixture.componentInstance.formulario.setValue({
      nome: ' Ana ',
      email: 'ana@exemplo.com',
      senha: 'uma senha bem longa',
    });

    fixture.componentInstance.criar();
    const registro = http.expectOne('/api/v1/auth/registrar');
    expect(registro.request.body).toEqual({
      nome: 'Ana',
      email: 'ana@exemplo.com',
      senha: 'uma senha bem longa',
    });
    registro.flush(ANA, { status: 201, statusText: 'Created' });
    http.expectOne('/api/v1/auth/login').flush(TOKEN);
    http.expectOne('/api/v1/auth/eu').flush(ANA);

    expect(texto(fixture)).toContain('Conta criada! Enviamos um link de confirmação');
    expect(TestBed.inject(SessaoService).autenticado()).toBe(true);
  });

  it('conta criada mas login automático falhou: não reabre o cadastro', () => {
    const { fixture, http } = montar(Cadastro);
    fixture.componentInstance.formulario.setValue({
      nome: 'Ana',
      email: 'ana@exemplo.com',
      senha: 'uma senha bem longa',
    });

    fixture.componentInstance.criar();
    http.expectOne('/api/v1/auth/registrar').flush(ANA, { status: 201, statusText: 'Created' });
    http
      .expectOne('/api/v1/auth/login')
      .flush(null, { status: 429, statusText: 'Too Many Requests' });

    expect(texto(fixture)).toContain('Conta criada; entre com seu e-mail e senha.');
    const elemento = fixture.nativeElement as HTMLElement;
    expect(elemento.querySelector('form')).toBeNull();
    expect(elemento.querySelector('a[href="/entrar"]')).not.toBeNull();
  });

  it('e-mail já cadastrado mostra a mensagem da API', () => {
    const { fixture, http } = montar(Cadastro);
    fixture.componentInstance.formulario.setValue({
      nome: 'Ana',
      email: 'ana@exemplo.com',
      senha: 'uma senha bem longa',
    });

    fixture.componentInstance.criar();
    http
      .expectOne('/api/v1/auth/registrar')
      .flush(
        { status: 409, title: 'Conflict', detail: 'Este e-mail já está cadastrado.' },
        { status: 409, statusText: 'Conflict' },
      );

    expect(texto(fixture)).toContain('Este e-mail já está cadastrado.');
  });
});
