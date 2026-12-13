import { Component, OnInit, inject, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { RouterLink } from '@angular/router';

import { AdminService, UsuarioAdmin } from '../../core/admin.service';
import { ErroApi } from '../../core/api.service';
import { SessaoService } from '../../core/sessao.service';

interface Retorno {
  tipo: 'sucesso' | 'erro';
  texto: string;
}

/** Gestão de usuários pelo admin: listar, buscar, criar, editar, promover/rebaixar e ativar/desativar. */
@Component({
  selector: 'app-admin-usuarios',
  imports: [
    ReactiveFormsModule,
    RouterLink,
    MatCardModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatIconModule,
  ],
  template: `
    <div class="cabecalho">
      <h1>Usuários</h1>
      <button mat-flat-button type="button" (click)="abrirCriacao()">
        <mat-icon aria-hidden="true">person_add</mat-icon>
        Novo usuário
      </button>
    </div>

    <div aria-live="polite">
      @if (retorno(); as r) {
        <p [class]="r.tipo" [attr.role]="r.tipo === 'erro' ? 'alert' : null">{{ r.texto }}</p>
      }
    </div>

    @if (criando()) {
      <mat-card appearance="outlined" class="painel">
        <h2>Novo usuário</h2>
        <form [formGroup]="form" (ngSubmit)="criar()" novalidate class="grade">
          <mat-form-field appearance="outline">
            <mat-label>Nome</mat-label>
            <input matInput formControlName="nome" required />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>E-mail</mat-label>
            <input matInput type="email" formControlName="email" required />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>Senha inicial</mat-label>
            <input matInput type="password" formControlName="senha" required />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>Papel</mat-label>
            <mat-select formControlName="papel">
              <mat-option value="cliente">Cliente</mat-option>
              <mat-option value="admin">Administrador</mat-option>
            </mat-select>
          </mat-form-field>
          <div class="acoes-form">
            <button mat-button type="button" (click)="criando.set(false)">Cancelar</button>
            <button mat-flat-button type="submit" data-testid="criar-usuario">Criar usuário</button>
          </div>
        </form>
      </mat-card>
    }

    @if (editandoId()) {
      <mat-card appearance="outlined" class="painel">
        <h2>Editar usuário</h2>
        <form [formGroup]="formEdicao" (ngSubmit)="salvarEdicao()" novalidate class="grade">
          <mat-form-field appearance="outline">
            <mat-label>Nome</mat-label>
            <input matInput formControlName="nome" required />
          </mat-form-field>
          <mat-form-field appearance="outline">
            <mat-label>E-mail</mat-label>
            <input matInput type="email" formControlName="email" required />
          </mat-form-field>
          <div class="acoes-form">
            <button mat-button type="button" (click)="editandoId.set(null)">Cancelar</button>
            <button mat-flat-button type="submit" data-testid="salvar-edicao-usuario">
              Salvar dados
            </button>
          </div>
        </form>
      </mat-card>
    }

    <mat-form-field appearance="outline" class="busca">
      <mat-label>Buscar por nome ou e-mail</mat-label>
      <input
        matInput
        [value]="busca()"
        (input)="aoDigitarBusca($any($event.target).value)"
        data-testid="busca"
      />
    </mat-form-field>

    <div class="lista">
      @for (u of usuarios(); track u.id) {
        <mat-card appearance="outlined" class="linha" data-testid="usuario">
          <div>
            <strong>{{ u.nome }}</strong>
            <span class="papel">{{ u.papel === 'admin' ? 'Administrador' : 'Cliente' }}</span>
            @if (!u.ativo) {
              <span class="inativo">Desativado</span>
            }
            <p class="email">{{ u.email }}</p>
          </div>
          <div class="acoes">
            <a
              mat-stroked-button
              routerLink="/residencias"
              [queryParams]="{ usuario: u.id, nome: u.nome }"
            >
              Residências
            </a>
            <button mat-stroked-button type="button" (click)="iniciarEdicao(u)">Editar</button>
            <button
              mat-stroked-button
              type="button"
              (click)="alternarPapel(u)"
              [attr.aria-label]="(u.papel === 'admin' ? 'Rebaixar ' : 'Promover ') + u.nome"
            >
              {{ u.papel === 'admin' ? 'Tornar cliente' : 'Tornar admin' }}
            </button>
            <button
              mat-stroked-button
              type="button"
              (click)="alternarAtivo(u)"
              [attr.aria-label]="(u.ativo ? 'Desativar ' : 'Reativar ') + u.nome"
            >
              {{ u.ativo ? 'Desativar' : 'Reativar' }}
            </button>
          </div>
        </mat-card>
      } @empty {
        <p>Nenhum usuário encontrado.</p>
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
      gap: 1rem;
      h1 {
        margin: 0;
      }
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
      align-items: start;
    }
    .acoes-form {
      display: flex;
      gap: 0.5rem;
      grid-column: 1 / -1;
      justify-content: flex-end;
    }
    .busca {
      max-width: 28rem;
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
    .email {
      margin: 0.2rem 0 0;
      color: var(--mat-sys-on-surface-variant);
    }
    .papel {
      margin-left: 0.5rem;
      color: var(--mat-sys-primary);
    }
    .inativo {
      margin-left: 0.5rem;
      color: var(--mat-sys-error);
    }
    .acoes {
      display: flex;
      gap: 0.5rem;
      flex-wrap: wrap;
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
export class AdminUsuarios implements OnInit {
  private readonly admin = inject(AdminService);
  private readonly sessao = inject(SessaoService);

  readonly usuarios = signal<UsuarioAdmin[]>([]);
  readonly busca = signal('');
  readonly criando = signal(false);
  readonly editandoId = signal<string | null>(null);
  readonly retorno = signal<Retorno | null>(null);
  private temporizador: ReturnType<typeof setTimeout> | undefined;

  readonly form = new FormGroup({
    nome: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
    email: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.email],
    }),
    senha: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
    papel: new FormControl<'cliente' | 'admin'>('cliente', { nonNullable: true }),
  });

  readonly formEdicao = new FormGroup({
    nome: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.minLength(2)],
    }),
    email: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.email],
    }),
  });

  ngOnInit(): void {
    this.carregar();
  }

  carregar(): void {
    this.admin.listarUsuarios({ busca: this.busca() || undefined, tamanho: 100 }).subscribe({
      next: (pagina) => this.usuarios.set(pagina.itens),
      error: (e: ErroApi) => this.retorno.set({ tipo: 'erro', texto: e.message }),
    });
  }

  /** Espera o usuário parar de digitar antes de consultar a API. */
  aoDigitarBusca(texto: string): void {
    this.busca.set(texto.trim());
    clearTimeout(this.temporizador);
    this.temporizador = setTimeout(() => this.carregar(), 300);
  }

  abrirCriacao(): void {
    this.editandoId.set(null);
    this.criando.set(!this.criando());
  }

  iniciarEdicao(u: UsuarioAdmin): void {
    this.criando.set(false);
    this.editandoId.set(u.id);
    this.formEdicao.reset({ nome: u.nome, email: u.email });
  }

  salvarEdicao(): void {
    const id = this.editandoId();
    this.formEdicao.markAllAsTouched();
    if (!id || this.formEdicao.invalid) {
      return;
    }
    const { nome, email } = this.formEdicao.getRawValue();
    this.admin.atualizarUsuario(id, { nome: nome.trim(), email: email.trim() }).subscribe({
      next: (atualizado) => {
        this.usuarios.update((lista) =>
          lista.map((x) => (x.id === atualizado.id ? atualizado : x)),
        );
        this.editandoId.set(null);
        this.retorno.set({ tipo: 'sucesso', texto: `Usuário ${atualizado.nome} atualizado.` });
      },
      error: (e: ErroApi) => this.retorno.set({ tipo: 'erro', texto: e.message }),
    });
  }

  criar(): void {
    this.form.markAllAsTouched();
    if (this.form.invalid) {
      return;
    }
    this.admin.criarUsuario(this.form.getRawValue()).subscribe({
      next: (novo) => {
        this.usuarios.update((lista) => [novo, ...lista]);
        this.form.reset({ nome: '', email: '', senha: '', papel: 'cliente' });
        this.criando.set(false);
        this.retorno.set({ tipo: 'sucesso', texto: `Usuário ${novo.nome} criado.` });
      },
      error: (e: ErroApi) => this.retorno.set({ tipo: 'erro', texto: e.message }),
    });
  }

  alternarPapel(u: UsuarioAdmin): void {
    this.alterar(u, { papel: u.papel === 'admin' ? 'cliente' : 'admin' });
  }

  alternarAtivo(u: UsuarioAdmin): void {
    if (u.id === this.sessao.usuario()?.id && u.ativo) {
      this.retorno.set({ tipo: 'erro', texto: 'Você não pode desativar a própria conta.' });
      return;
    }
    this.alterar(u, { ativo: !u.ativo });
  }

  private alterar(
    u: UsuarioAdmin,
    mudanca: { papel?: 'admin' | 'cliente'; ativo?: boolean },
  ): void {
    this.retorno.set(null);
    this.admin.atualizarUsuario(u.id, mudanca).subscribe({
      next: (atualizado) => {
        this.usuarios.update((lista) =>
          lista.map((x) => (x.id === atualizado.id ? atualizado : x)),
        );
        this.retorno.set({ tipo: 'sucesso', texto: `Usuário ${atualizado.nome} atualizado.` });
      },
      error: (e: ErroApi) => this.retorno.set({ tipo: 'erro', texto: e.message }),
    });
  }
}
