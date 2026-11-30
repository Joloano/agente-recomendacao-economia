import { Component, OnInit, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { RouterLink } from '@angular/router';

import { ErroApi } from '../../core/api.service';
import { ContaService } from '../../core/conta.service';
import { SessaoService } from '../../core/sessao.service';
import { lerTokenDaUrl } from './token-da-url';

type Estado = 'confirmando' | 'confirmado' | 'link-invalido' | 'em-uso' | 'falha-temporaria';

@Component({
  selector: 'app-verificar-email',
  imports: [MatButtonModule, MatIconModule, MatProgressSpinnerModule, RouterLink],
  template: `
    <h1>Confirmação de e-mail</h1>
    <div role="status" aria-live="polite">
      @switch (estado()) {
        @case ('confirmando') {
          <p class="linha">
            <mat-progress-spinner mode="indeterminate" diameter="24" aria-hidden="true" />
            Confirmando seu e-mail...
          </p>
        }
        @case ('confirmado') {
          <p class="linha sucesso">
            <mat-icon aria-hidden="true">check_circle</mat-icon>
            Pronto! Seu e-mail foi confirmado.
          </p>
          @if (autenticado()) {
            <a mat-flat-button routerLink="/perfil">Ver meu perfil</a>
          } @else {
            <a mat-flat-button routerLink="/entrar">Entrar</a>
          }
        }
        @case ('link-invalido') {
          <p class="linha erro">
            <mat-icon aria-hidden="true">error</mat-icon>
            {{ mensagem() }}
          </p>
          <p>Entre na sua conta e peça um novo link de confirmação no seu perfil.</p>
          <a mat-stroked-button routerLink="/entrar" [queryParams]="paraPerfil">Entrar</a>
        }
        @case ('em-uso') {
          <p class="linha erro">
            <mat-icon aria-hidden="true">error</mat-icon>
            {{ mensagem() }}
          </p>
          <p>Entre na sua conta e escolha outro e-mail no seu perfil.</p>
          <a mat-stroked-button routerLink="/entrar" [queryParams]="paraPerfil">Entrar</a>
        }
        @case ('falha-temporaria') {
          <p class="linha erro">
            <mat-icon aria-hidden="true">wifi_off</mat-icon>
            {{ mensagem() }}
          </p>
          <!-- O token já saiu da URL; ele fica guardado aqui para tentar de novo. -->
          <button mat-flat-button type="button" (click)="confirmar()">Tentar de novo</button>
        }
      }
    </div>
  `,
  styleUrl: './conta.scss',
})
export class VerificarEmail implements OnInit {
  private readonly conta = inject(ContaService);
  private readonly sessao = inject(SessaoService);
  private readonly token = lerTokenDaUrl();

  readonly autenticado = this.sessao.autenticado;
  /** Depois de entrar, o perfil é onde se pede outro link ou se troca o e-mail. */
  readonly paraPerfil = { returnUrl: '/perfil' };

  readonly estado = signal<Estado>('confirmando');
  readonly mensagem = signal('');

  ngOnInit(): void {
    this.confirmar();
  }

  confirmar(): void {
    if (!this.token) {
      this.falhar(
        'link-invalido',
        'O link está incompleto. Abra o endereço exatamente como veio no e-mail.',
      );
      return;
    }
    this.estado.set('confirmando');
    this.conta.confirmarEmail(this.token).subscribe({
      next: (usuario) => {
        // Quem está logado vê o e-mail novo na hora (sem pendência) no perfil e na barra.
        const atual = this.sessao.usuario();
        if (atual && atual.id === usuario.id) {
          this.sessao.iniciar(usuario);
        }
        this.estado.set('confirmado');
      },
      error: (erro: ErroApi) => {
        if (erro.status === 0 || erro.status >= 500) {
          this.falhar('falha-temporaria', erro.message);
        } else if (erro.status === 409) {
          this.falhar('em-uso', erro.message);
        } else {
          this.falhar('link-invalido', erro.message);
        }
      },
    });
  }

  private falhar(estado: Estado, mensagem: string): void {
    this.mensagem.set(mensagem);
    this.estado.set(estado);
  }
}
