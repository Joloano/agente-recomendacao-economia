import { DecimalPipe } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';

import { AdminService, DashboardAdmin } from '../../core/admin.service';
import { ErroApi } from '../../core/api.service';

/** Visão geral do sistema para o admin: números globais e economia aceita pelos moradores. */
@Component({
  selector: 'app-admin-painel',
  imports: [DecimalPipe, MatCardModule, MatIconModule],
  template: `
    <h1>Painel de administração</h1>
    @if (erro()) {
      <p class="erro" role="alert">{{ erro() }}</p>
    }
    @if (dados(); as d) {
      <div class="cartoes">
        <mat-card appearance="outlined">
          <mat-card-header>
            <mat-icon matCardAvatar aria-hidden="true">group</mat-icon>
            <mat-card-title>Usuários</mat-card-title>
          </mat-card-header>
          <mat-card-content>
            <p class="numero" data-testid="total-usuarios">{{ d.usuarios.total }}</p>
            <p>{{ d.usuarios.ativos }} ativos · {{ d.usuarios.admins }} admins</p>
          </mat-card-content>
        </mat-card>
        <mat-card appearance="outlined">
          <mat-card-header>
            <mat-icon matCardAvatar aria-hidden="true">house</mat-icon>
            <mat-card-title>Residências</mat-card-title>
          </mat-card-header>
          <mat-card-content>
            <p class="numero">{{ d.residencias }}</p>
            <p>{{ d.equipamentos.total }} equipamentos cadastrados</p>
          </mat-card-content>
        </mat-card>
        <mat-card appearance="outlined">
          <mat-card-header>
            <mat-icon matCardAvatar class="energia" aria-hidden="true">bolt</mat-icon>
            <mat-card-title>Energia</mat-card-title>
          </mat-card-header>
          <mat-card-content>
            <p class="numero" data-testid="economia-energia">
              {{ d.economia_aceita.energia_kwh_dia | number: '1.2-2' }} kWh/dia
            </p>
            <p>economia aceita · {{ d.equipamentos.energia }} equipamentos</p>
          </mat-card-content>
        </mat-card>
        <mat-card appearance="outlined">
          <mat-card-header>
            <mat-icon matCardAvatar class="agua" aria-hidden="true">water_drop</mat-icon>
            <mat-card-title>Água</mat-card-title>
          </mat-card-header>
          <mat-card-content>
            <p class="numero" data-testid="economia-agua">
              {{ d.economia_aceita.agua_litros_dia | number: '1.0-0' }} L/dia
            </p>
            <p>economia aceita · {{ d.equipamentos.agua }} equipamentos</p>
          </mat-card-content>
        </mat-card>
        <mat-card appearance="outlined">
          <mat-card-header>
            <mat-icon matCardAvatar aria-hidden="true">lightbulb</mat-icon>
            <mat-card-title>Simulações</mat-card-title>
          </mat-card-header>
          <mat-card-content>
            <p class="numero">{{ d.simulacoes.total }}</p>
            <p>
              {{ d.simulacoes.ativas }} ativas · {{ d.simulacoes.recomendacoes_aceitas }} aceitas ·
              {{ d.simulacoes.recomendacoes_rejeitadas }} rejeitadas
            </p>
          </mat-card-content>
        </mat-card>
      </div>
    } @else if (!erro()) {
      <p>Carregando indicadores...</p>
    }
  `,
  styles: `
    .cartoes {
      display: grid;
      gap: 1rem;
      grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr));
    }
    .numero {
      font: var(--mat-sys-headline-medium);
      margin: 0.5rem 0 0.25rem;
    }
    .energia {
      color: var(--cor-energia);
    }
    .agua {
      color: var(--cor-agua);
    }
    .erro {
      color: var(--mat-sys-error);
    }
  `,
})
export class AdminPainel implements OnInit {
  private readonly admin = inject(AdminService);

  readonly dados = signal<DashboardAdmin | null>(null);
  readonly erro = signal('');

  ngOnInit(): void {
    this.admin.dashboard().subscribe({
      next: (d) => this.dados.set(d),
      error: (e: ErroApi) => this.erro.set(e.message),
    });
  }
}
