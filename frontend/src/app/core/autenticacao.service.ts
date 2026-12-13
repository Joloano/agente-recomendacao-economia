import { HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import {
  Observable,
  catchError,
  finalize,
  firstValueFrom,
  map,
  of,
  switchMap,
  tap,
  throwError,
} from 'rxjs';

import { ApiService, ErroApi } from './api.service';
import { SessaoService, Token, UsuarioSessao } from './sessao.service';

/** Login, cadastro e restauração da sessão (JWT do `auth/login`). */
@Injectable({ providedIn: 'root' })
export class AutenticacaoService {
  private readonly api = inject(ApiService);
  private readonly sessao = inject(SessaoService);

  /** Entra e carrega o usuário (`auth/eu`). Se algo falhar, nenhuma sessão fica pela metade. */
  entrar(email: string, senha: string): Observable<UsuarioSessao> {
    // OAuth2 password flow: formulário com "username" (o e-mail) e "password".
    const corpo = new HttpParams().set('username', email).set('password', senha);
    return this.api.post<Token>('auth/login', corpo, { manter401: true }).pipe(
      tap((token) => this.sessao.guardarToken(token)),
      switchMap(() => this.carregarUsuario()),
      catchError((erro: unknown) => {
        this.sessao.encerrar();
        return throwError(() => erro);
      }),
    );
  }

  registrar(nome: string, email: string, senha: string): Observable<UsuarioSessao> {
    return this.api.post<UsuarioSessao>('auth/registrar', { nome, email, senha });
  }

  /** Busca o usuário da sessão atual e o publica no SessaoService. */
  carregarUsuario(): Observable<UsuarioSessao> {
    // O 401 aqui é tratado por quem chama (login ou restauração), sem navegar no meio.
    return this.api
      .get<UsuarioSessao>('auth/eu', undefined, { manter401: true })
      .pipe(tap((u) => this.sessao.iniciar(u)));
  }

  /** Encerra a sessão no servidor (revoga o JWT atual) e limpa o armazenamento local. */
  sair(): Observable<void> {
    if (!this.sessao.token()) {
      this.sessao.encerrar();
      return of(undefined);
    }
    return this.api.post<void>('auth/sair', {}, { manter401: true }).pipe(
      catchError(() => of(undefined)),
      finalize(() => this.sessao.encerrar()),
    );
  }

  /** Ao abrir o app: com um token guardado e ainda válido, recupera o usuário. */
  restaurar(): Promise<void> {
    if (!this.sessao.token()) {
      return Promise.resolve();
    }
    return firstValueFrom(
      this.carregarUsuario().pipe(
        map(() => undefined),
        catchError((erro: unknown) => {
          // Só um token recusado acaba com a sessão; numa queda de rede ou erro 5xx ele fica
          // guardado e vale na próxima abertura (o interceptor cuida de um 401 depois).
          if (erro instanceof ErroApi && (erro.status === 401 || erro.status === 403)) {
            this.sessao.encerrar();
          }
          return of(undefined);
        }),
      ),
    );
  }
}
