import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { SessaoService, UsuarioSessao } from '../core/sessao.service';
import { Perfil } from './perfil';

const ANA: UsuarioSessao = {
  id: '1',
  nome: 'Ana',
  email: 'ana@exemplo.com',
  papel: 'cliente',
  email_verificado_em: '2026-01-01T00:00:00Z',
  email_pendente: null,
};

function montar(usuario: UsuarioSessao = ANA) {
  TestBed.configureTestingModule({
    imports: [Perfil],
    providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
  });
  TestBed.inject(SessaoService).iniciar(usuario);
  const fixture = TestBed.createComponent(Perfil);
  fixture.detectChanges();
  return { fixture, http: TestBed.inject(HttpTestingController) };
}

function texto(fixture: ComponentFixture<unknown>): string {
  fixture.detectChanges();
  return (fixture.nativeElement as HTMLElement).textContent ?? '';
}

afterEach(() => sessionStorage.clear());

describe('Perfil', () => {
  it('salva só o nome quando o e-mail não muda', () => {
    const { fixture, http } = montar();
    fixture.componentInstance.dados.controls.nome.setValue('Ana Maria');

    fixture.componentInstance.salvarDados();
    const req = http.expectOne('/api/v1/usuarios/eu');
    expect(req.request.method).toBe('PATCH');
    expect(req.request.body).toEqual({ nome: 'Ana Maria' });
    req.flush({ ...ANA, nome: 'Ana Maria' });

    expect(texto(fixture)).toContain('Dados salvos.');
    expect(TestBed.inject(SessaoService).usuario()?.nome).toBe('Ana Maria');
  });

  it('o mesmo e-mail com maiúsculas e espaços não conta como troca', () => {
    const { fixture } = montar();

    fixture.componentInstance.dados.controls.email.setValue(' ANA@Exemplo.com ');

    expect(fixture.componentInstance.emailMudou()).toBe(false);
  });

  it('trocar o e-mail pede a senha atual e deixa o novo pendente', () => {
    const { fixture, http } = montar();
    const { email, senhaAtual } = fixture.componentInstance.dados.controls;
    email.setValue('nova@exemplo.com');

    fixture.componentInstance.salvarDados();
    http.expectNone('/api/v1/usuarios/eu');
    expect(texto(fixture)).toContain('Informe a senha atual para trocar o e-mail.');

    senhaAtual.setValue('minha senha');
    fixture.componentInstance.salvarDados();
    const req = http.expectOne('/api/v1/usuarios/eu');
    expect(req.request.body).toEqual({ email: 'nova@exemplo.com', senha_atual: 'minha senha' });
    req.flush({ ...ANA, email_pendente: 'nova@exemplo.com' });

    const pagina = texto(fixture);
    expect(pagina).toContain('o e-mail muda quando você confirmar');
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('[data-testid="a-confirmar"]')
        ?.textContent,
    ).toBe('nova@exemplo.com');
  });

  it('reenvia a confirmação do e-mail pendente', () => {
    const { fixture, http } = montar({ ...ANA, email_pendente: 'nova@exemplo.com' });

    const botao = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('button'),
    ).find((b) => b.textContent?.includes('Reenviar confirmação')) as HTMLButtonElement;
    botao.click();
    http
      .expectOne('/api/v1/auth/verificacao/solicitar')
      .flush(null, { status: 202, statusText: 'Accepted' });

    expect(texto(fixture)).toContain('Enviamos um novo link para nova@exemplo.com');
  });

  it('e-mail já confirmado e sem troca: não mostra o reenvio', () => {
    const { fixture } = montar();

    expect(texto(fixture)).not.toContain('Reenviar confirmação');
  });

  it('troca a senha e guarda o token novo', () => {
    const { fixture, http } = montar();
    fixture.componentInstance.senha.setValue({
      atual: 'senha antiga',
      nova: 'uma senha bem longa',
      confirmacao: 'uma senha bem longa',
    });

    fixture.componentInstance.trocarSenha();
    http.expectOne('/api/v1/usuarios/eu/senha').flush({
      access_token: 'novo',
      expira_em: new Date(Date.now() + 3_600_000).toISOString(),
    });

    expect(texto(fixture)).toContain('Senha alterada');
    expect(TestBed.inject(SessaoService).token()).toBe('novo');
  });

  it('senhas diferentes não chegam à API', () => {
    const { fixture, http } = montar();
    fixture.componentInstance.senha.setValue({
      atual: 'senha antiga',
      nova: 'uma senha bem longa',
      confirmacao: 'outra senha longa',
    });

    fixture.componentInstance.trocarSenha();

    http.expectNone('/api/v1/usuarios/eu/senha');
    expect(texto(fixture)).toContain('As senhas não são iguais');
  });

  it('senha atual errada mostra a mensagem da API', () => {
    const { fixture, http } = montar();
    fixture.componentInstance.senha.setValue({
      atual: 'errada',
      nova: 'uma senha bem longa',
      confirmacao: 'uma senha bem longa',
    });

    fixture.componentInstance.trocarSenha();
    http
      .expectOne('/api/v1/usuarios/eu/senha')
      .flush(
        { status: 401, title: 'Unauthorized', detail: 'Senha atual incorreta.' },
        { status: 401, statusText: 'Unauthorized' },
      );

    expect(texto(fixture)).toContain('Senha atual incorreta.');
  });
});
