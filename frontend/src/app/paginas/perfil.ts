import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  FormControl,
  FormGroup,
  FormGroupDirective,
  ReactiveFormsModule,
  Validators,
} from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';

import { ErroApi } from '../core/api.service';
import { AlteracaoPerfil, PerfilService } from '../core/perfil.service';
import { SessaoService } from '../core/sessao.service';
import {
  ConfirmacaoErrorStateMatcher,
  SENHA_MAXIMA,
  SENHA_MINIMA,
  senhasIguais,
} from './conta/senha';

/** A API guarda o e-mail em minúsculas; espaços e caixa não contam como troca. */
function normalizar(email: string): string {
  return email.trim().toLowerCase();
}

/** Estado de um envio: mensagem de sucesso ou de erro, anunciada pelo leitor de tela. */
interface Retorno {
  tipo: 'sucesso' | 'erro';
  texto: string;
}

@Component({
  selector: 'app-perfil',
  imports: [
    ReactiveFormsModule,
    MatCardModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
  ],
  templateUrl: './perfil.html',
  styleUrls: ['./conta/conta.scss', './perfil.scss'],
})
export class Perfil {
  private readonly perfil = inject(PerfilService);
  private readonly sessao = inject(SessaoService);

  readonly usuario = this.sessao.usuario;
  /** E-mail aguardando confirmação: o novo (numa troca) ou o atual, se nunca confirmado. */
  readonly aConfirmar = computed(() => {
    const u = this.usuario();
    if (!u) {
      return null;
    }
    return u.email_pendente ?? (u.email_verificado_em ? null : u.email);
  });
  readonly senhaMinima = SENHA_MINIMA;
  readonly senhaMaxima = SENHA_MAXIMA;
  readonly confirmacaoMatcher = new ConfirmacaoErrorStateMatcher();

  readonly dados = new FormGroup({
    nome: new FormControl(this.usuario()?.nome ?? '', {
      nonNullable: true,
      validators: [Validators.required, Validators.minLength(2), Validators.maxLength(120)],
    }),
    email: new FormControl(this.usuario()?.email ?? '', {
      nonNullable: true,
      validators: [Validators.required, Validators.email],
    }),
    senhaAtual: new FormControl('', { nonNullable: true }),
  });
  readonly senha = new FormGroup(
    {
      atual: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
      nova: new FormControl('', {
        nonNullable: true,
        validators: [
          Validators.required,
          Validators.minLength(SENHA_MINIMA),
          Validators.maxLength(SENHA_MAXIMA),
        ],
      }),
      confirmacao: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
    },
    { validators: senhasIguais },
  );

  readonly emailMudou = signal(false);
  readonly visivel = signal(false);
  readonly salvandoDados = signal(false);
  readonly salvandoSenha = signal(false);
  readonly reenviando = signal(false);
  readonly retornoDados = signal<Retorno | null>(null);
  readonly retornoSenha = signal<Retorno | null>(null);
  readonly retornoReenvio = signal<Retorno | null>(null);

  constructor() {
    // A senha atual só é pedida (e exigida) quando o e-mail muda.
    this.dados.controls.email.valueChanges.pipe(takeUntilDestroyed()).subscribe((email) => {
      const mudou = normalizar(email) !== normalizar(this.usuario()?.email ?? '');
      this.emailMudou.set(mudou);
      const senhaAtual = this.dados.controls.senhaAtual;
      senhaAtual.setValidators(mudou ? [Validators.required] : []);
      senhaAtual.updateValueAndValidity({ emitEvent: false });
    });
  }

  /** `form` zera também o estado de enviado, para os campos limpos não aparecerem em erro. */
  salvarDados(form?: FormGroupDirective): void {
    const { nome, email, senhaAtual } = this.dados.controls;
    nome.setValue(nome.value.trim());
    email.setValue(email.value.trim());
    this.dados.markAllAsTouched();
    const atual = this.usuario();
    if (this.dados.invalid || this.salvandoDados() || !atual) {
      return;
    }
    const alteracao: AlteracaoPerfil = {};
    if (nome.value !== atual.nome) {
      alteracao.nome = nome.value;
    }
    if (this.emailMudou()) {
      alteracao.email = email.value;
      alteracao.senha_atual = senhaAtual.value;
    }
    if (!alteracao.nome && !alteracao.email) {
      this.retornoDados.set({
        tipo: 'sucesso',
        texto: 'Nada para salvar: os dados são os mesmos.',
      });
      return;
    }
    this.salvandoDados.set(true);
    this.retornoDados.set(null);
    this.perfil.atualizar(alteracao).subscribe({
      next: (usuario) => {
        this.salvandoDados.set(false);
        // O e-mail só muda depois de confirmado: o campo volta ao atual.
        const valores = { nome: usuario.nome, email: usuario.email, senhaAtual: '' };
        if (form) {
          form.resetForm(valores);
        } else {
          this.dados.reset(valores);
        }
        this.retornoDados.set({
          tipo: 'sucesso',
          texto: usuario.email_pendente
            ? `Dados salvos. Enviamos um link para ${usuario.email_pendente}; o e-mail muda quando você confirmar.`
            : 'Dados salvos.',
        });
      },
      error: (erro: ErroApi) => {
        this.salvandoDados.set(false);
        this.retornoDados.set({ tipo: 'erro', texto: erro.message });
      },
    });
  }

  trocarSenha(form?: FormGroupDirective): void {
    this.senha.markAllAsTouched();
    if (this.senha.invalid || this.salvandoSenha()) {
      return;
    }
    this.salvandoSenha.set(true);
    this.retornoSenha.set(null);
    const { atual, nova } = this.senha.getRawValue();
    this.perfil.trocarSenha(atual, nova).subscribe({
      next: () => {
        this.salvandoSenha.set(false);
        if (form) {
          form.resetForm();
        } else {
          this.senha.reset();
        }
        this.retornoSenha.set({
          tipo: 'sucesso',
          texto: 'Senha alterada. Por segurança, você saiu dos outros aparelhos.',
        });
      },
      error: (erro: ErroApi) => {
        this.salvandoSenha.set(false);
        this.retornoSenha.set({ tipo: 'erro', texto: erro.message });
      },
    });
  }

  reenviar(): void {
    if (this.reenviando()) {
      return;
    }
    this.reenviando.set(true);
    this.retornoReenvio.set(null);
    this.perfil.reenviarConfirmacao().subscribe({
      next: () => {
        this.reenviando.set(false);
        this.retornoReenvio.set({
          tipo: 'sucesso',
          texto: `Enviamos um novo link para ${this.aConfirmar()}. Confira também a caixa de spam.`,
        });
      },
      error: (erro: ErroApi) => {
        this.reenviando.set(false);
        this.retornoReenvio.set({ tipo: 'erro', texto: erro.message });
      },
    });
  }
}
