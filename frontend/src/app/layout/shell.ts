import { BreakpointObserver, Breakpoints } from '@angular/cdk/layout';
import { Component, ElementRef, computed, inject, viewChild } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatListModule } from '@angular/material/list';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatToolbarModule } from '@angular/material/toolbar';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { map } from 'rxjs';

import { AutenticacaoService } from '../core/autenticacao.service';
import { SessaoService } from '../core/sessao.service';
import { ITENS_NAVEGACAO } from './navegacao';

/** Layout da aplicação: barra superior, menu lateral responsivo e área de conteúdo. */
@Component({
  selector: 'app-shell',
  imports: [
    RouterOutlet,
    RouterLink,
    RouterLinkActive,
    MatToolbarModule,
    MatSidenavModule,
    MatListModule,
    MatIconModule,
    MatButtonModule,
  ],
  templateUrl: './shell.html',
  styleUrl: './shell.scss',
})
export class Shell {
  private readonly autenticacao = inject(AutenticacaoService);
  private readonly sessao = inject(SessaoService);
  private readonly router = inject(Router);
  private readonly conteudo = viewChild.required<ElementRef<HTMLElement>>('conteudo');

  readonly usuario = this.sessao.usuario;
  // O BreakpointObserver emite na inscrição, então o valor inicial já é o real.
  readonly celular = toSignal(
    inject(BreakpointObserver)
      .observe(Breakpoints.Handset)
      .pipe(map((resultado) => resultado.matches)),
    { requireSync: true },
  );
  readonly itens = computed(() =>
    ITENS_NAVEGACAO.filter((item) => !item.soAdmin || this.sessao.ehAdmin()),
  );

  sair(): void {
    this.autenticacao.sair().subscribe(() => {
      void this.router.navigateByUrl('/entrar');
    });
  }

  /** Leva o foco ao conteúdo sem mudar a URL (um href="#..." recarregaria a SPA por causa do <base>). */
  pularParaConteudo(): void {
    this.conteudo().nativeElement.focus();
  }
}
