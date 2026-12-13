import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatCardModule } from '@angular/material/card';

import { AdminService } from '../../core/admin.service';
import { ErroApi } from '../../core/api.service';
import {
  Recomendacao,
  Simulacao,
  SimulacoesService,
  StatusSimulacao,
} from '../../core/simulacoes.service';

/** Consulta de simulações, recomendações e feedbacks de todos os clientes (só admin). */
@Component({
  selector: 'app-admin-simulacoes',
  imports: [DatePipe, DecimalPipe, MatCardModule, MatButtonModule, MatButtonToggleModule],
  template: `
    <h1>Simulações</h1>

    <mat-button-toggle-group
      [value]="filtro()"
      (change)="trocarFiltro($event.value)"
      aria-label="Filtrar simulações por situação"
    >
      <mat-button-toggle value="todas">Todas</mat-button-toggle>
      <mat-button-toggle value="ativa">Em andamento</mat-button-toggle>
      <mat-button-toggle value="encerrada">Encerradas</mat-button-toggle>
    </mat-button-toggle-group>

    @if (erro()) {
      <p class="erro" role="alert">{{ erro() }}</p>
    }

    <p class="total">{{ total() }} simulações</p>
    <div class="lista">
      @for (s of simulacoes(); track s.id) {
        <mat-card appearance="outlined" class="cartao-sim" data-testid="simulacao">
          <div class="linha">
            <div>
              <strong>{{ rotulo(s) }}</strong>
              · {{ s.status === 'ativa' ? 'Em andamento' : 'Encerrada' }}
              <p class="detalhe">
                {{ s.criado_em | date: 'short' }} · {{ s.contagem.aceitas }} aceitas ·
                {{ s.contagem.rejeitadas }} rejeitadas · {{ s.contagem.pendentes }} pendentes
              </p>
            </div>
            <div class="direita">
              <span class="economia">
                R$ {{ s.economia_total_mensal_rs | number: '1.2-2' }}/mês
              </span>
              <button
                mat-stroked-button
                type="button"
                (click)="alternarDetalhes(s)"
                data-testid="ver-feedbacks"
              >
                {{ expandidaId() === s.id ? 'Ocultar feedbacks' : 'Ver feedbacks' }}
              </button>
            </div>
          </div>

          @if (expandidaId() === s.id) {
            <div class="feedbacks">
              @if (recomendacoes().length === 0) {
                <p class="detalhe">Nenhuma recomendação gerada nesta simulação.</p>
              } @else {
                @for (r of recomendacoes(); track r.id) {
                  <div class="item-fb" data-testid="item-feedback">
                    <span>
                      <strong>{{ r.posicao }}. {{ r.equipamento_nome }}</strong> ({{
                        r.recurso === 'energia' ? 'Energia' : 'Água'
                      }}) — {{ r.economia_diaria | number: '1.2-2' }} {{ r.unidade }}/dia
                    </span>
                    <span class="situacao">
                      @if (r.feedback; as fb) {
                        {{ fb.resposta === 'aceitar' ? 'Aceita' : 'Rejeitada' }} ({{
                          fb.consumo_antes | number: '1.2-2'
                        }}
                        → {{ fb.consumo_depois | number: '1.2-2' }} {{ r.unidade }}/dia)
                      } @else {
                        Pendente
                      }
                    </span>
                  </div>
                }
              }
            </div>
          }
        </mat-card>
      } @empty {
        <p>Nenhuma simulação encontrada.</p>
      }
    </div>
  `,
  styles: `
    :host {
      display: flex;
      flex-direction: column;
      gap: 1rem;
    }
    h1 {
      margin: 0;
    }
    .total {
      margin: 0;
      color: var(--mat-sys-on-surface-variant);
    }
    .lista {
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
    }
    .cartao-sim {
      padding: 0.85rem 1.25rem;
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
    }
    .linha {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 1rem;
    }
    .direita {
      display: flex;
      align-items: center;
      gap: 0.75rem;
      flex-wrap: wrap;
    }
    .detalhe {
      margin: 0.2rem 0 0;
      color: var(--mat-sys-on-surface-variant);
    }
    .economia {
      font: var(--mat-sys-title-medium);
      color: var(--mat-sys-primary);
    }
    .feedbacks {
      border-top: 1px solid var(--mat-sys-outline-variant);
      padding-top: 0.75rem;
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
    }
    .item-fb {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 0.5rem;
      font: var(--mat-sys-body-small);
    }
    .situacao {
      color: var(--mat-sys-on-surface-variant);
    }
    .erro {
      color: var(--mat-sys-error);
    }
  `,
})
export class AdminSimulacoes implements OnInit {
  private readonly admin = inject(AdminService);
  private readonly simulacoesSvc = inject(SimulacoesService);

  readonly simulacoes = signal<Simulacao[]>([]);
  readonly total = signal(0);
  readonly filtro = signal<'todas' | StatusSimulacao>('todas');
  readonly expandidaId = signal<string | null>(null);
  readonly recomendacoes = signal<Recomendacao[]>([]);
  readonly erro = signal('');

  ngOnInit(): void {
    this.carregar();
  }

  trocarFiltro(valor: 'todas' | StatusSimulacao): void {
    this.filtro.set(valor);
    this.expandidaId.set(null);
    this.carregar();
  }

  carregar(): void {
    const filtro = this.filtro();
    this.erro.set('');
    this.admin.listarSimulacoes(filtro === 'todas' ? undefined : filtro, 1, 100).subscribe({
      next: (pagina) => {
        this.simulacoes.set(pagina.itens);
        this.total.set(pagina.total);
      },
      error: (e: ErroApi) => this.erro.set(e.message),
    });
  }

  alternarDetalhes(s: Simulacao): void {
    if (this.expandidaId() === s.id) {
      this.expandidaId.set(null);
      this.recomendacoes.set([]);
      return;
    }
    this.expandidaId.set(s.id);
    this.recomendacoes.set([]);
    this.simulacoesSvc.listarRecomendacoes(s.id).subscribe({
      next: (itens) => this.recomendacoes.set(itens),
      error: (e: ErroApi) => this.erro.set(e.message),
    });
  }

  rotulo(s: Simulacao): string {
    if (s.recurso === 'energia') return 'Energia';
    if (s.recurso === 'agua') return 'Água';
    return 'Energia e água';
  }
}
