import { Component, ElementRef, inject, signal, viewChild } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { RouterLink } from '@angular/router';

import { ErroApi } from '../../core/api.service';
import { ContaService } from '../../core/conta.service';
import { criarFocoAposRender } from './foco';
import {
  ConfirmacaoErrorStateMatcher,
  SENHA_MAXIMA as TAMANHO_MAXIMO,
  SENHA_MINIMA as TAMANHO_MINIMO,
  senhasIguais,
} from './senha';
import { lerTokenDaUrl } from './token-da-url';

@Component({
  selector: 'app-reverter-email',
  imports: [
    ReactiveFormsModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
    RouterLink,
  ],
  template: `
    <h1>Desfazer troca de e-mail</h1>
    <p>Restaure seu endereço original e defina uma nova senha para proteger a conta.</p>
    <div aria-live="polite">
      @if (concluido()) {
        <p class="linha sucesso" #confirmacao tabindex="-1">
          <mat-icon aria-hidden="true">check_circle</mat-icon>
          E-mail restaurado e senha alterada! Por segurança, você saiu de todos os aparelhos.
        </p>
        <a mat-flat-button routerLink="/entrar">Entrar</a>
      }
    </div>
    @if (!concluido()) {
      @if (!token) {
        <p class="linha erro" role="alert">
          <mat-icon aria-hidden="true">error</mat-icon>
          O link está incompleto.
        </p>
        <a mat-stroked-button routerLink="/entrar">Voltar para entrar</a>
      } @else {
        <form [formGroup]="formulario" (ngSubmit)="salvar()" novalidate>
          <mat-form-field appearance="outline" class="campo">
            <mat-label>Nova senha</mat-label>
            <input
              matInput
              [type]="visivel() ? 'text' : 'password'"
              autocomplete="new-password"
              formControlName="senha"
              required
            />
            <button
              mat-icon-button
              matSuffix
              type="button"
              (click)="visivel.set(!visivel())"
              aria-label="Mostrar senha"
              [attr.aria-pressed]="visivel()"
            >
              <mat-icon>{{ visivel() ? 'visibility_off' : 'visibility' }}</mat-icon>
            </button>
            <mat-hint>Use pelo menos {{ tamanhoMinimo }} caracteres; uma frase é ótima.</mat-hint>
            @if (formulario.controls.senha.hasError('required')) {
              <mat-error>Crie uma senha.</mat-error>
            } @else if (formulario.controls.senha.hasError('minlength')) {
              <mat-error>A senha precisa ter pelo menos {{ tamanhoMinimo }} caracteres.</mat-error>
            } @else if (formulario.controls.senha.hasError('maxlength')) {
              <mat-error>A senha pode ter no máximo {{ tamanhoMaximo }} caracteres.</mat-error>
            }
          </mat-form-field>
          <mat-form-field appearance="outline" class="campo">
            <mat-label>Repita a nova senha</mat-label>
            <input
              matInput
              [type]="visivel() ? 'text' : 'password'"
              autocomplete="new-password"
              formControlName="confirmacao"
              [errorStateMatcher]="confirmacaoMatcher"
              required
            />
            @if (formulario.controls.confirmacao.hasError('required')) {
              <mat-error>Repita a senha.</mat-error>
            } @else if (formulario.hasError('diferentes')) {
              <mat-error>As senhas não são iguais.</mat-error>
            }
          </mat-form-field>
          @if (erro()) {
            <p class="erro" role="alert">{{ erro() }}</p>
          }
          <button mat-flat-button type="submit" [disabled]="salvando()">
            {{ salvando() ? 'Salvando...' : 'Restaurar e-mail e salvar senha' }}
          </button>
        </form>
      }
    }
  `,
  styleUrl: './conta.scss',
})
export class ReverterEmail {
  private readonly conta = inject(ContaService);
  private readonly focar = criarFocoAposRender();
  private readonly confirmacao = viewChild<ElementRef<HTMLElement>>('confirmacao');

  readonly token = lerTokenDaUrl();
  readonly tamanhoMinimo = TAMANHO_MINIMO;
  readonly tamanhoMaximo = TAMANHO_MAXIMO;
  readonly confirmacaoMatcher = new ConfirmacaoErrorStateMatcher();
  readonly formulario = new FormGroup(
    {
      senha: new FormControl('', {
        nonNullable: true,
        validators: [
          Validators.required,
          Validators.minLength(TAMANHO_MINIMO),
          Validators.maxLength(TAMANHO_MAXIMO),
        ],
      }),
      confirmacao: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
    },
    { validators: senhasIguais },
  );
  readonly visivel = signal(false);
  readonly salvando = signal(false);
  readonly concluido = signal(false);
  readonly erro = signal('');

  salvar(): void {
    this.formulario.markAllAsTouched();
    if (!this.token || this.formulario.invalid || this.salvando()) {
      return;
    }
    this.salvando.set(true);
    this.erro.set('');
    this.conta.reverterEmail(this.token, this.formulario.controls.senha.value).subscribe({
      next: () => {
        this.concluido.set(true);
        this.focar(() => this.confirmacao());
      },
      error: (erro: ErroApi) => {
        this.erro.set(erro.message);
        this.salvando.set(false);
      },
    });
  }
}
