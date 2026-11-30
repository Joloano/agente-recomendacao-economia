import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';

import { environment } from '../../environments/environment';
import { MANTER_SESSAO_EM_401 } from './api.service';
import { urlDeEntrar } from './guards';
import { SessaoService } from './sessao.service';

/**
 * Envia o JWT às chamadas da nossa API e, num 401 (token expirado ou revogado), encerra a
 * sessão e volta ao login, lembrando a página atual para voltar a ela depois.
 */
export const autenticacaoInterceptor: HttpInterceptorFn = (requisicao, proximo) => {
  const sessao = inject(SessaoService);
  const router = inject(Router);
  const token = sessao.token();
  if (!token || !requisicao.url.startsWith(environment.urlApi)) {
    return proximo(requisicao);
  }
  const autenticada = requisicao.clone({ setHeaders: { Authorization: `Bearer ${token}` } });
  return proximo(autenticada).pipe(
    catchError((erro: unknown) => {
      if (
        erro instanceof HttpErrorResponse &&
        erro.status === 401 &&
        !requisicao.context.get(MANTER_SESSAO_EM_401)
      ) {
        sessao.encerrar();
        void router.navigateByUrl(urlDeEntrar(router, router.url));
      }
      return throwError(() => erro);
    }),
  );
};
