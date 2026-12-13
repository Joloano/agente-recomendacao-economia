import { Component, OnInit, inject, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';

import { ConfirmarExclusao } from '../../compartilhado/confirmar-exclusao';
import { AdminService } from '../../core/admin.service';
import { ErroApi } from '../../core/api.service';
import { Categoria, Recurso } from '../../core/residencias.service';

interface Retorno {
  tipo: 'sucesso' | 'erro';
  texto: string;
}

/** Gestão das categorias e da descrição da ação recomendada de cada uma (só admin). */
@Component({
  selector: 'app-admin-categorias',
  imports: [
    ReactiveFormsModule,
    MatCardModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatIconModule,
    MatDialogModule,
  ],
  template: `
    <div class="cabecalho">
      <h1>Categorias</h1>
      <button
        mat-stroked-button
        type="button"
        data-testid="alternar-arquivadas"
        (click)="alternarArquivadas()"
      >
        {{ mostrarArquivadas() ? 'Ocultar arquivadas' : 'Mostrar arquivadas' }}
      </button>
    </div>

    <div aria-live="polite">
      @if (retorno(); as r) {
        <p [class]="r.tipo" [attr.role]="r.tipo === 'erro' ? 'alert' : null">{{ r.texto }}</p>
      }
    </div>

    <mat-card appearance="outlined" class="painel">
      <h2>{{ editandoId() ? 'Editar categoria' : 'Nova categoria' }}</h2>
      <form [formGroup]="form" (ngSubmit)="salvar()" novalidate class="grade">
        <mat-form-field appearance="outline">
          <mat-label>Nome</mat-label>
          <input matInput formControlName="nome" required />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Recurso</mat-label>
          <mat-select formControlName="recurso">
            <mat-option value="energia">Energia</mat-option>
            <mat-option value="agua">Água</mat-option>
          </mat-select>
        </mat-form-field>
        <mat-form-field appearance="outline" class="largo">
          <mat-label>Ação recomendada</mat-label>
          <textarea matInput rows="2" formControlName="descricao_acao" required></textarea>
          @if (form.controls.descricao_acao.hasError('minlength')) {
            <mat-error>Descreva a ação com pelo menos 5 caracteres.</mat-error>
          }
        </mat-form-field>
        <div class="acoes">
          @if (editandoId()) {
            <button mat-button type="button" (click)="cancelar()">Cancelar</button>
          }
          <button mat-flat-button type="submit" data-testid="salvar-categoria">
            {{ editandoId() ? 'Salvar alterações' : 'Criar categoria' }}
          </button>
        </div>
      </form>
    </mat-card>

    <div class="lista">
      @for (c of categorias(); track c.id) {
        <mat-card appearance="outlined" class="linha" data-testid="categoria">
          <div>
            <strong>{{ c.nome }}</strong>
            <span [class]="c.recurso">{{ c.recurso === 'energia' ? 'Energia' : 'Água' }}</span>
            @if (c.arquivada_em) {
              <span class="arquivada">Arquivada</span>
            }
            <p class="descricao">{{ c.descricao_acao }}</p>
          </div>
          <div class="acoes">
            <button mat-stroked-button type="button" (click)="editar(c)">Editar</button>
            @if (c.arquivada_em) {
              <button
                mat-stroked-button
                type="button"
                data-testid="desarquivar-categoria"
                (click)="desarquivar(c)"
              >
                Desarquivar
              </button>
            } @else {
              <button mat-stroked-button type="button" class="excluir" (click)="pedirExclusao(c)">
                Excluir
              </button>
            }
          </div>
        </mat-card>
      }
    </div>
  `,
  styles: `
    :host {
      display: flex;
      flex-direction: column;
      gap: 1rem;
    }
    .cabecalho {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 0.75rem;
    }
    h1 {
      margin: 0;
    }
    h2 {
      margin-top: 0;
      font: var(--mat-sys-title-large);
    }
    .painel {
      padding: 1.25rem;
    }
    .grade {
      display: grid;
      gap: 0.75rem 1rem;
      grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
    }
    .largo {
      grid-column: 1 / -1;
    }
    .acoes {
      display: flex;
      gap: 0.5rem;
      grid-column: 1 / -1;
      justify-content: flex-end;
    }
    .lista {
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
    }
    .linha {
      display: flex;
      flex-direction: row;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 1rem;
      padding: 0.85rem 1.25rem;
    }
    .descricao {
      margin: 0.2rem 0 0;
      color: var(--mat-sys-on-surface-variant);
    }
    .energia {
      margin-left: 0.5rem;
      color: var(--cor-energia);
    }
    .agua {
      margin-left: 0.5rem;
      color: var(--cor-agua);
    }
    .excluir {
      color: var(--mat-sys-error);
    }
    .arquivada {
      margin-left: 0.5rem;
      color: var(--mat-sys-on-surface-variant);
      font-size: 0.85rem;
    }
    .sucesso {
      color: var(--mat-sys-primary);
      margin: 0;
    }
    .erro {
      color: var(--mat-sys-error);
      margin: 0;
    }
  `,
})
export class AdminCategorias implements OnInit {
  private readonly admin = inject(AdminService);
  private readonly dialog = inject(MatDialog);

  readonly categorias = signal<Categoria[]>([]);
  readonly editandoId = signal<string | null>(null);
  readonly mostrarArquivadas = signal(false);
  readonly retorno = signal<Retorno | null>(null);

  readonly form = new FormGroup({
    nome: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.minLength(2), Validators.maxLength(60)],
    }),
    recurso: new FormControl<Recurso>('energia', { nonNullable: true }),
    descricao_acao: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.minLength(5), Validators.maxLength(500)],
    }),
  });

  ngOnInit(): void {
    this.carregar();
  }

  carregar(): void {
    this.admin.listarCategorias(this.mostrarArquivadas()).subscribe({
      next: (pagina) => this.categorias.set(pagina.itens),
      error: (e: ErroApi) => this.retorno.set({ tipo: 'erro', texto: e.message }),
    });
  }

  alternarArquivadas(): void {
    this.mostrarArquivadas.update((v) => !v);
    this.carregar();
  }

  editar(c: Categoria): void {
    this.editandoId.set(c.id);
    this.form.setValue({ nome: c.nome, recurso: c.recurso, descricao_acao: c.descricao_acao });
  }

  cancelar(): void {
    this.editandoId.set(null);
    this.form.reset({ nome: '', recurso: 'energia', descricao_acao: '' });
  }

  salvar(): void {
    this.form.markAllAsTouched();
    if (this.form.invalid) {
      return;
    }
    const dados = this.form.getRawValue();
    const id = this.editandoId();
    const requisicao = id
      ? this.admin.atualizarCategoria(id, dados)
      : this.admin.criarCategoria(dados);
    requisicao.subscribe({
      next: (salva) => {
        this.categorias.update((lista) =>
          id ? lista.map((c) => (c.id === salva.id ? salva : c)) : [...lista, salva],
        );
        this.cancelar();
        this.retorno.set({ tipo: 'sucesso', texto: `Categoria "${salva.nome}" salva.` });
      },
      error: (e: ErroApi) => this.retorno.set({ tipo: 'erro', texto: e.message }),
    });
  }

  pedirExclusao(c: Categoria): void {
    this.dialog
      .open(ConfirmarExclusao, {
        data: {
          titulo: `Excluir "${c.nome}"?`,
          mensagem:
            'Categorias em uso por equipamentos serão arquivadas; as demais serão excluídas.',
          rotuloConfirmar: 'Excluir categoria',
        },
      })
      .afterClosed()
      .subscribe((confirmado: boolean) => {
        if (confirmado) {
          this.excluir(c);
        }
      });
  }

  desarquivar(c: Categoria): void {
    this.admin.desarquivarCategoria(c.id).subscribe({
      next: (salva) => {
        this.categorias.update((lista) => lista.map((x) => (x.id === salva.id ? salva : x)));
        this.retorno.set({ tipo: 'sucesso', texto: `Categoria "${salva.nome}" desarquivada.` });
      },
      error: (e: ErroApi) => this.retorno.set({ tipo: 'erro', texto: e.message }),
    });
  }

  private excluir(c: Categoria): void {
    this.admin.excluirCategoria(c.id).subscribe({
      next: () => {
        if (this.mostrarArquivadas()) {
          this.carregar();
        } else {
          this.categorias.update((lista) => lista.filter((x) => x.id !== c.id));
        }
        this.retorno.set({
          tipo: 'sucesso',
          texto: `Categoria "${c.nome}" removida ou arquivada.`,
        });
      },
      error: (e: ErroApi) => this.retorno.set({ tipo: 'erro', texto: e.message }),
    });
  }
}
