import { inject } from '@angular/core';
import { CanActivateFn, Router, UrlTree } from '@angular/router';

import { SessaoService } from './sessao.service';

/** `/entrar?returnUrl=...`, sem repetir o destino padrão (início) nem o próprio login. */
export function urlDeEntrar(router: Router, destino: string): UrlTree {
  const ignorar = ['', '/', '/inicio'].includes(destino) || destino.startsWith('/entrar');
  return router.createUrlTree(['/entrar'], {
    queryParams: ignorar ? {} : { returnUrl: destino },
  });
}

/** Aceita só caminhos internos: `returnUrl=//site.com` não vira redirecionamento aberto. */
export function destinoSeguro(returnUrl: string | null | undefined): string {
  const interno =
    !!returnUrl &&
    returnUrl.startsWith('/') &&
    !returnUrl.startsWith('//') &&
    !returnUrl.startsWith('/\\');
  return interno ? returnUrl : '/inicio';
}

export const autenticadoGuard: CanActivateFn = (_rota, estado) =>
  inject(SessaoService).autenticado() || urlDeEntrar(inject(Router), estado.url);

/** Áreas de admin: quem não entrou vai ao login; cliente volta ao início. */
export const adminGuard: CanActivateFn = (_rota, estado) => {
  const sessao = inject(SessaoService);
  const router = inject(Router);
  if (!sessao.autenticado()) {
    return urlDeEntrar(router, estado.url);
  }
  return sessao.ehAdmin() || router.createUrlTree(['/inicio']);
};
