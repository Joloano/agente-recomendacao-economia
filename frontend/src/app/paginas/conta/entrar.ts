import { Component, inject, input, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { Router, RouterLink } from '@angular/router';

import { ErroApi } from '../../core/api.service';
import { AutenticacaoService } from '../../core/autenticacao.service';
import { destinoSeguro } from '../../core/guards';

@Component({
  selector: 'app-entrar',
  imports: [
    ReactiveFormsModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
    RouterLink,
  ],
  template: `
    <h1>Entrar</h1>
    @if (returnUrl()) {
      <p>Entre na sua conta para continuar.</p>
    }
    <form [formGroup]="formulario" (ngSubmit)="entrar()" novalidate>
      <mat-form-field appearance="outline" class="campo">
        <mat-label>E-mail</mat-label>
        <input
          matInput
          type="email"
          autocomplete="username"
          formControlName="email"
          aria-describedby="erro-entrar"
          required
        />
        @if (formulario.controls.email.hasError('required')) {
          <mat-error>Informe o e-mail.</mat-error>
        } @else if (formulario.controls.email.hasError('email')) {
          <mat-error>Digite um e-mail válido, como nome&#64;exemplo.com.</mat-error>
        }
      </mat-form-field>
      <mat-form-field appearance="outline" class="campo">
        <mat-label>Senha</mat-label>
        <input
          matInput
          [type]="visivel() ? 'text' : 'password'"
          autocomplete="current-password"
          formControlName="senha"
          aria-describedby="erro-entrar"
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
        @if (formulario.controls.senha.hasError('required')) {
          <mat-error>Informe a senha.</mat-error>
        }
      </mat-form-field>
      <a class="link" routerLink="/esqueci-senha">Esqueci a senha</a>
      <div aria-live="polite">
        @if (erro()) {
          <p class="erro" id="erro-entrar">{{ erro() }}</p>
        }
      </div>
      <button mat-flat-button type="submit" [disabled]="enviando()">
        {{ enviando() ? 'Entrando...' : 'Entrar' }}
      </button>
    </form>
    <p>Ainda não tem conta? <a routerLink="/cadastro">Criar conta</a></p>
  `,
  styleUrl: './conta.scss',
})
export class Entrar {
  private readonly autenticacao = inject(AutenticacaoService);
  private readonly router = inject(Router);

  /** Página que pediu o login (query param), para voltar a ela depois de entrar. */
  readonly returnUrl = input<string>();

  readonly formulario = new FormGroup({
    email: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.email],
    }),
    senha: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
  });
  readonly visivel = signal(false);
  readonly enviando = signal(false);
  readonly erro = signal('');

  entrar(): void {
    const email = this.formulario.controls.email;
    email.setValue(email.value.trim());
    this.formulario.markAllAsTouched();
    if (this.formulario.invalid || this.enviando()) {
      return;
    }
    this.enviando.set(true);
    this.erro.set('');
    const { senha } = this.formulario.getRawValue();
    this.autenticacao.entrar(email.value, senha).subscribe({
      next: () => void this.router.navigateByUrl(destinoSeguro(this.returnUrl())),
      error: (erro: ErroApi) => {
        this.erro.set(erro.message);
        this.enviando.set(false);
      },
    });
  }
}
