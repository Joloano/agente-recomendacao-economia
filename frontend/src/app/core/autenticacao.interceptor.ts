import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, throwError } from 'rxjs';

import { environment } from '../../environments/environment';
import { MANTER_SESSAO_EM_401 } from './api.service';
import { SessaoService } from './sessao.service';

/**
 * Envia o JWT às chamadas da nossa API e, num 401 (token expirado ou revogado), encerra a
 * sessão e volta ao login, lembrando a página atual para voltar a ela depois.
 */
export const autenticacaoInterceptor: HttpInterceptorFn = (requisicao, proximo) => {
  const sessao = inject(SessaoService);
  const token = sessao.token();
  if (!token || !requisicao.url.startsWith(environment.urlApi)) {
    return proximo(requisicao);
  }
  const autenticada = requisicao.clone({ setHeaders: { Authorization: `Bearer ${token}` } });
  return proximo(autenticada).pipe(
    catchError((erro: unknown) => {
      // Só a primeira resposta 401 encerra e navega: as concorrentes não sobrescrevem o returnUrl.
      if (erro instanceof HttpErrorResponse && erro.status === 401 && sessao.autenticado()) {
        if (tokenRecusado(erro) || !requisicao.context.get(MANTER_SESSAO_EM_401)) {
          sessao.encerrarEVoltarAoLogin();
        }
      }
      return throwError(() => erro);
    }),
  );
};

/**
 * Token expirado ou revogado: a API responde `WWW-Authenticate: Bearer error="invalid_token"`.
 * Já "senha atual incorreta" é um 401 sem esse erro, e a sessão continua.
 */
function tokenRecusado(erro: HttpErrorResponse): boolean {
  return erro.headers.get('WWW-Authenticate')?.includes('invalid_token') ?? false;
}
