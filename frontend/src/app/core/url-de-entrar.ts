import { Router, UrlTree } from '@angular/router';

/** `/entrar?returnUrl=...`, sem repetir o destino padrão (início) nem o próprio login. */
export function urlDeEntrar(router: Router, destino: string): UrlTree {
  const ignorar = ['', '/', '/inicio'].includes(destino) || destino.startsWith('/entrar');
  return router.createUrlTree(['/entrar'], {
    queryParams: ignorar ? {} : { returnUrl: destino },
  });
}
