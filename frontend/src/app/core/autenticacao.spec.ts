import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, UrlTree, provideRouter } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { ApiService } from './api.service';
import { autenticacaoInterceptor } from './autenticacao.interceptor';
import { AutenticacaoService } from './autenticacao.service';
import { adminGuard, apenasVisitanteGuard, autenticadoGuard, destinoSeguro } from './guards';
import { PerfilService } from './perfil.service';
import { SessaoService, Token, UsuarioSessao } from './sessao.service';

const ANA: UsuarioSessao = { id: '1', nome: 'Ana', email: 'ana@exemplo.com', papel: 'cliente' };

function token(valor = 'jwt-1', minutos = 30): Token {
  return { access_token: valor, expira_em: new Date(Date.now() + minutos * 60_000).toISOString() };
}

function configurar(): HttpTestingController {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      provideHttpClient(withInterceptors([autenticacaoInterceptor])),
      provideHttpClientTesting(),
    ],
  });
  return TestBed.inject(HttpTestingController);
}

afterEach(() => {
  sessionStorage.clear();
  vi.useRealTimers();
});

describe('SessaoService', () => {
  it('guarda o token no sessionStorage e o recupera numa nova instância', () => {
    TestBed.inject(SessaoService).guardarToken(token());

    TestBed.resetTestingModule();
    expect(TestBed.inject(SessaoService).token()).toBe('jwt-1');
  });

  it('descarta um token guardado que já expirou', () => {
    sessionStorage.setItem('agente.sessao', JSON.stringify(token('velho', -1)));

    expect(TestBed.inject(SessaoService).token()).toBeNull();
    expect(sessionStorage.getItem('agente.sessao')).toBeNull();
  });

  it('ao expirar, encerra a sessão e volta ao login lembrando a página', () => {
    vi.useFakeTimers();
    configurar();
    const router = TestBed.inject(Router);
    vi.spyOn(router, 'url', 'get').mockReturnValue('/perfil');
    const navegar = vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
    const sessao = TestBed.inject(SessaoService);
    sessao.guardarToken(token('jwt', 1));
    sessao.iniciar(ANA);

    vi.advanceTimersByTime(61_000);

    expect(sessao.autenticado()).toBe(false);
    expect(sessao.token()).toBeNull();
    expect(router.serializeUrl(navegar.mock.calls[0][0] as UrlTree)).toBe(
      '/entrar?returnUrl=%2Fperfil',
    );
  });

  it('funciona mesmo com o armazenamento bloqueado', () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('bloqueado');
    });
    const sessao = TestBed.inject(SessaoService);

    sessao.guardarToken(token());

    expect(sessao.token()).toBe('jwt-1');
    vi.restoreAllMocks();
  });
});

describe('AutenticacaoService', () => {
  it('entra com o formulário OAuth2 e carrega o usuário', async () => {
    const http = configurar();
    const resultado = firstValueFrom(
      TestBed.inject(AutenticacaoService).entrar('ana@exemplo.com', 'segredo'),
    );

    const login = http.expectOne('/api/v1/auth/login');
    expect(login.request.body.toString()).toBe('username=ana@exemplo.com&password=segredo');
    login.flush(token());
    const eu = http.expectOne('/api/v1/auth/eu');
    expect(eu.request.headers.get('Authorization')).toBe('Bearer jwt-1');
    eu.flush(ANA);

    expect(await resultado).toEqual(ANA);
    expect(TestBed.inject(SessaoService).usuario()).toEqual(ANA);
  });

  it('senha errada não navega nem deixa sessão', async () => {
    const http = configurar();
    const navegar = vi.spyOn(TestBed.inject(Router), 'navigateByUrl');
    const resultado = firstValueFrom(
      TestBed.inject(AutenticacaoService).entrar('ana@exemplo.com', 'errada'),
    );

    http
      .expectOne('/api/v1/auth/login')
      .flush(
        { status: 401, title: 'Unauthorized', detail: 'E-mail ou senha incorretos.' },
        { status: 401, statusText: 'Unauthorized' },
      );

    await expect(resultado).rejects.toThrow('E-mail ou senha incorretos.');
    expect(navegar).not.toHaveBeenCalled();
    expect(TestBed.inject(SessaoService).token()).toBeNull();
  });

  it('restaura a sessão a partir do token guardado', async () => {
    sessionStorage.setItem('agente.sessao', JSON.stringify(token()));
    const http = configurar();
    const restaurando = TestBed.inject(AutenticacaoService).restaurar();

    http.expectOne('/api/v1/auth/eu').flush(ANA);
    await restaurando;

    expect(TestBed.inject(SessaoService).usuario()).toEqual(ANA);
  });

  it('token revogado na restauração: sessão limpa, sem erro', async () => {
    sessionStorage.setItem('agente.sessao', JSON.stringify(token()));
    const http = configurar();
    const restaurando = TestBed.inject(AutenticacaoService).restaurar();

    http.expectOne('/api/v1/auth/eu').flush(null, { status: 401, statusText: 'Unauthorized' });
    await restaurando;

    expect(TestBed.inject(SessaoService).token()).toBeNull();
  });

  it('falha de rede na restauração mantém o token', async () => {
    sessionStorage.setItem('agente.sessao', JSON.stringify(token()));
    const http = configurar();
    const restaurando = TestBed.inject(AutenticacaoService).restaurar();

    http.expectOne('/api/v1/auth/eu').error(new ProgressEvent('error'), { status: 0 });
    await restaurando;

    expect(TestBed.inject(SessaoService).token()).toBe('jwt-1');
  });

  it('erro 5xx na restauração mantém o token', async () => {
    sessionStorage.setItem('agente.sessao', JSON.stringify(token()));
    const http = configurar();
    const restaurando = TestBed.inject(AutenticacaoService).restaurar();

    http.expectOne('/api/v1/auth/eu').flush(null, { status: 503, statusText: 'Unavailable' });
    await restaurando;

    expect(TestBed.inject(SessaoService).token()).toBe('jwt-1');
  });

  it('sem token guardado, não chama a API', async () => {
    const http = configurar();

    await TestBed.inject(AutenticacaoService).restaurar();

    http.expectNone('/api/v1/auth/eu');
  });

  it('sair revoga o token no servidor e limpa a sessão local', async () => {
    const http = configurar();
    const sessao = TestBed.inject(SessaoService);
    sessao.guardarToken(token('jwt-sair'));
    sessao.iniciar(ANA);

    const promessa = firstValueFrom(TestBed.inject(AutenticacaoService).sair());
    const req = http.expectOne('/api/v1/auth/sair');
    expect(req.request.method).toBe('POST');
    expect(req.request.headers.get('Authorization')).toBe('Bearer jwt-sair');
    req.flush(null, { status: 204, statusText: 'No Content' });
    await promessa;

    expect(sessao.autenticado()).toBe(false);
    expect(sessao.token()).toBeNull();
  });

  it('sair limpa a sessão local mesmo se a API falhar', async () => {
    const http = configurar();
    const sessao = TestBed.inject(SessaoService);
    sessao.guardarToken(token('jwt-erro'));
    sessao.iniciar(ANA);

    const promessa = firstValueFrom(TestBed.inject(AutenticacaoService).sair());
    http.expectOne('/api/v1/auth/sair').flush(null, { status: 500, statusText: 'Error' });
    await promessa;

    expect(sessao.autenticado()).toBe(false);
    expect(sessao.token()).toBeNull();
  });
});

describe('autenticacaoInterceptor', () => {
  it('não envia o token para outros domínios', () => {
    const http = configurar();
    TestBed.inject(SessaoService).guardarToken(token());

    TestBed.inject(ApiService).get('residencias').subscribe();
    TestBed.inject(HttpClient).get('https://outro.site/x').subscribe();

    expect(http.expectOne('/api/v1/residencias').request.headers.has('Authorization')).toBe(true);
    expect(http.expectOne('https://outro.site/x').request.headers.has('Authorization')).toBe(false);
  });

  it('em 401 encerra a sessão e volta ao login com returnUrl', () => {
    const http = configurar();
    const sessao = TestBed.inject(SessaoService);
    sessao.guardarToken(token());
    sessao.iniciar(ANA);
    const router = TestBed.inject(Router);
    vi.spyOn(router, 'url', 'get').mockReturnValue('/residencias');
    const navegar = vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);

    TestBed.inject(ApiService)
      .get('residencias')
      .subscribe({ error: () => undefined });
    http.expectOne('/api/v1/residencias').flush(null, { status: 401, statusText: 'Unauthorized' });

    expect(sessao.autenticado()).toBe(false);
    expect(router.serializeUrl(navegar.mock.calls[0][0] as UrlTree)).toBe(
      '/entrar?returnUrl=%2Fresidencias',
    );
  });

  it('401 de senha atual errada não derruba a sessão', () => {
    const http = configurar();
    const sessao = TestBed.inject(SessaoService);
    sessao.guardarToken(token());
    sessao.iniciar(ANA);

    TestBed.inject(PerfilService)
      .trocarSenha('errada', 'uma senha bem longa')
      .subscribe({ error: () => undefined });
    http
      .expectOne('/api/v1/usuarios/eu/senha')
      .flush(null, { status: 401, statusText: 'Unauthorized' });

    expect(sessao.autenticado()).toBe(true);
  });
});

describe('autenticacaoInterceptor: casos de 401', () => {
  function logado() {
    const http = configurar();
    const sessao = TestBed.inject(SessaoService);
    sessao.guardarToken(token());
    sessao.iniciar(ANA);
    const navegar = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    return { http, sessao, navegar };
  }
  const recusado = { 'WWW-Authenticate': 'Bearer error="invalid_token"' };

  it('várias respostas 401 ao mesmo tempo navegam uma vez só', () => {
    const { http, navegar } = logado();
    const api = TestBed.inject(ApiService);
    api.get('a').subscribe({ error: () => undefined });
    api.get('b').subscribe({ error: () => undefined });

    http.expectOne('/api/v1/a').flush(null, { status: 401, statusText: 'Unauthorized' });
    http.expectOne('/api/v1/b').flush(null, { status: 401, statusText: 'Unauthorized' });

    expect(navegar).toHaveBeenCalledTimes(1);
  });

  it('PATCH do perfil sem senha: 401 é sessão expirada', () => {
    const { http, sessao } = logado();

    TestBed.inject(PerfilService)
      .atualizar({ nome: 'Ana' })
      .subscribe({ error: () => undefined });
    http.expectOne('/api/v1/usuarios/eu').flush(null, { status: 401, statusText: 'Unauthorized' });

    expect(sessao.autenticado()).toBe(false);
  });

  it('PATCH do perfil com senha errada mantém a sessão', () => {
    const { http, sessao } = logado();

    TestBed.inject(PerfilService)
      .atualizar({ email: 'nova@exemplo.com', senha_atual: 'errada' })
      .subscribe({ error: () => undefined });
    http.expectOne('/api/v1/usuarios/eu').flush(null, {
      status: 401,
      statusText: 'Unauthorized',
      headers: { 'WWW-Authenticate': 'Bearer' },
    });

    expect(sessao.autenticado()).toBe(true);
  });

  it('token revogado durante a troca de senha encerra a sessão', () => {
    const { http, sessao } = logado();

    TestBed.inject(PerfilService)
      .trocarSenha('atual', 'uma senha bem longa')
      .subscribe({ error: () => undefined });
    http
      .expectOne('/api/v1/usuarios/eu/senha')
      .flush(null, { status: 401, statusText: 'Unauthorized', headers: recusado });

    expect(sessao.autenticado()).toBe(false);
  });
});

describe('PerfilService', () => {
  it('troca de senha substitui o token da sessão', () => {
    const http = configurar();
    const sessao = TestBed.inject(SessaoService);
    sessao.guardarToken(token('antigo'));

    TestBed.inject(PerfilService).trocarSenha('atual', 'uma senha bem longa').subscribe();
    const req = http.expectOne('/api/v1/usuarios/eu/senha');
    expect(req.request.body).toEqual({ senha_atual: 'atual', nova_senha: 'uma senha bem longa' });
    req.flush(token('novo'));

    expect(sessao.token()).toBe('novo');
  });
});

describe('guards', () => {
  const executar = (guard: typeof autenticadoGuard, url: string) =>
    TestBed.runInInjectionContext(() => guard({} as never, { url } as never));

  it('autenticado: sem sessão, manda ao login lembrando o destino', () => {
    configurar();
    const resultado = executar(autenticadoGuard, '/perfil') as UrlTree;

    expect(TestBed.inject(Router).serializeUrl(resultado)).toBe('/entrar?returnUrl=%2Fperfil');
  });

  it('autenticado: com sessão, libera', () => {
    configurar();
    TestBed.inject(SessaoService).iniciar(ANA);

    expect(executar(autenticadoGuard, '/perfil')).toBe(true);
  });

  it('admin: cliente volta ao início; admin passa', () => {
    configurar();
    const sessao = TestBed.inject(SessaoService);
    sessao.iniciar(ANA);
    const resultado = executar(adminGuard, '/admin/usuarios') as UrlTree;
    expect(TestBed.inject(Router).serializeUrl(resultado)).toBe('/inicio');

    sessao.iniciar({ ...ANA, papel: 'admin' });
    expect(executar(adminGuard, '/admin/usuarios')).toBe(true);
  });

  it('apenasVisitante: quem já entrou vai ao início', () => {
    configurar();
    expect(executar(apenasVisitanteGuard, '/entrar')).toBe(true);

    TestBed.inject(SessaoService).iniciar(ANA);
    const resultado = executar(apenasVisitanteGuard, '/entrar') as UrlTree;
    expect(TestBed.inject(Router).serializeUrl(resultado)).toBe('/inicio');
  });

  it('admin: sem sessão, vai ao login', () => {
    configurar();
    const resultado = executar(adminGuard, '/admin/usuarios') as UrlTree;

    expect(TestBed.inject(Router).serializeUrl(resultado)).toBe(
      '/entrar?returnUrl=%2Fadmin%2Fusuarios',
    );
  });

  it('destinoSeguro recusa endereços externos', () => {
    expect(destinoSeguro('/perfil')).toBe('/perfil');
    expect(destinoSeguro('//malicioso.com')).toBe('/inicio');
    expect(destinoSeguro('https://malicioso.com')).toBe('/inicio');
    expect(destinoSeguro(undefined)).toBe('/inicio');
  });
});
