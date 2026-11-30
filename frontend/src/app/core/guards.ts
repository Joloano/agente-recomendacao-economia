import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';

import { SessaoService } from './sessao.service';
import { urlDeEntrar } from './url-de-entrar';

export { urlDeEntrar };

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

/** Login e cadastro: quem já entrou vai direto ao início. */
export const apenasVisitanteGuard: CanActivateFn = () =>
  !inject(SessaoService).autenticado() || inject(Router).createUrlTree(['/inicio']);

/** Áreas de admin: quem não entrou vai ao login; cliente volta ao início. */
export const adminGuard: CanActivateFn = (_rota, estado) => {
  const sessao = inject(SessaoService);
  const router = inject(Router);
  if (!sessao.autenticado()) {
    return urlDeEntrar(router, estado.url);
  }
  return sessao.ehAdmin() || router.createUrlTree(['/inicio']);
};
