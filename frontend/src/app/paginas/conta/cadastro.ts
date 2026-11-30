import { Component, ElementRef, inject, signal, viewChild } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { RouterLink } from '@angular/router';
import { switchMap, tap } from 'rxjs';

import { ErroApi } from '../../core/api.service';
import { AutenticacaoService } from '../../core/autenticacao.service';
import { criarFocoAposRender } from './foco';
import { SENHA_MAXIMA, SENHA_MINIMA } from './senha';

@Component({
  selector: 'app-cadastro',
  imports: [
    ReactiveFormsModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
    RouterLink,
  ],
  template: `
    <h1>Criar conta</h1>
    <div aria-live="polite">
      @if (criadaPara()) {
        <p class="linha sucesso" #confirmacao tabindex="-1">
          <mat-icon aria-hidden="true">mark_email_read</mat-icon>
          Conta criada! Enviamos um link de confirmação para {{ criadaPara() }}.
        </p>
        <p>Você já pode usar o sistema. Confira também a caixa de spam.</p>
        <a mat-flat-button routerLink="/inicio">Começar</a>
      } @else if (semLogin()) {
        <p class="linha sucesso" #confirmacao tabindex="-1">
          <mat-icon aria-hidden="true">check_circle</mat-icon>
          Conta criada; entre com seu e-mail e senha.
        </p>
        <p>Enviamos também um link de confirmação para o seu e-mail.</p>
        <a mat-flat-button routerLink="/entrar">Entrar</a>
      }
    </div>
    @if (!criadaPara() && !semLogin()) {
      <form [formGroup]="formulario" (ngSubmit)="criar()" novalidate>
        <mat-form-field appearance="outline" class="campo">
          <mat-label>Nome</mat-label>
          <input matInput autocomplete="name" formControlName="nome" required />
          @if (formulario.controls.nome.hasError('required')) {
            <mat-error>Informe seu nome.</mat-error>
          } @else if (formulario.controls.nome.hasError('minlength')) {
            <mat-error>O nome precisa ter pelo menos 2 letras.</mat-error>
          } @else if (formulario.controls.nome.hasError('maxlength')) {
            <mat-error>O nome pode ter no máximo 120 caracteres.</mat-error>
          }
        </mat-form-field>
        <mat-form-field appearance="outline" class="campo">
          <mat-label>E-mail</mat-label>
          <input matInput type="email" autocomplete="email" formControlName="email" required />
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
          <mat-hint>Use pelo menos {{ senhaMinima }} caracteres; uma frase é ótima.</mat-hint>
          @if (formulario.controls.senha.hasError('required')) {
            <mat-error>Crie uma senha.</mat-error>
          } @else if (formulario.controls.senha.hasError('minlength')) {
            <mat-error>A senha precisa ter pelo menos {{ senhaMinima }} caracteres.</mat-error>
          } @else if (formulario.controls.senha.hasError('maxlength')) {
            <mat-error>A senha pode ter no máximo {{ senhaMaxima }} caracteres.</mat-error>
          }
        </mat-form-field>
        @if (erro()) {
          <p class="erro" role="alert">{{ erro() }}</p>
        }
        <button mat-flat-button type="submit" [disabled]="enviando()">
          {{ enviando() ? 'Criando conta...' : 'Criar conta' }}
        </button>
      </form>
      <p>Já tem conta? <a routerLink="/entrar">Entrar</a></p>
    }
  `,
  styleUrl: './conta.scss',
})
export class Cadastro {
  private readonly autenticacao = inject(AutenticacaoService);
  private readonly focar = criarFocoAposRender();
  private readonly confirmacao = viewChild<ElementRef<HTMLElement>>('confirmacao');

  readonly senhaMinima = SENHA_MINIMA;
  readonly senhaMaxima = SENHA_MAXIMA;
  readonly formulario = new FormGroup({
    nome: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.minLength(2), Validators.maxLength(120)],
    }),
    email: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.email],
    }),
    senha: new FormControl('', {
      nonNullable: true,
      validators: [
        Validators.required,
        Validators.minLength(SENHA_MINIMA),
        Validators.maxLength(SENHA_MAXIMA),
      ],
    }),
  });
  readonly visivel = signal(false);
  readonly enviando = signal(false);
  readonly criadaPara = signal('');
  /** A conta foi criada, mas o login automático falhou: não se cadastra de novo. */
  readonly semLogin = signal(false);
  readonly erro = signal('');

  criar(): void {
    const { nome, email } = this.formulario.controls;
    nome.setValue(nome.value.trim());
    email.setValue(email.value.trim());
    this.formulario.markAllAsTouched();
    if (this.formulario.invalid || this.enviando()) {
      return;
    }
    this.enviando.set(true);
    this.erro.set('');
    const { senha } = this.formulario.getRawValue();
    // Com a conta criada, já entra: ninguém precisa digitar tudo de novo.
    let criada = false;
    this.autenticacao
      .registrar(nome.value, email.value, senha)
      .pipe(
        tap(() => (criada = true)),
        switchMap(() => this.autenticacao.entrar(email.value, senha)),
      )
      .subscribe({
        next: (usuario) => {
          this.criadaPara.set(usuario.email);
          this.focar(() => this.confirmacao());
        },
        error: (erro: ErroApi) => {
          if (criada) {
            this.semLogin.set(true);
            this.focar(() => this.confirmacao());
            return;
          }
          this.erro.set(erro.message);
          this.enviando.set(false);
        },
      });
  }
}
