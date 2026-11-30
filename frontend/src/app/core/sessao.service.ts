import { Injectable, OnDestroy, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';

import { urlDeEntrar } from './url-de-entrar';

export type Papel = 'admin' | 'cliente';

export interface UsuarioSessao {
  id: string;
  nome: string;
  email: string;
  papel: Papel;
  email_verificado_em?: string | null;
  email_pendente?: string | null;
}

/** Token devolvido por `auth/login` e pela troca de senha. */
export interface Token {
  access_token: string;
  expira_em: string;
}

const CHAVE = 'agente.sessao';
// setTimeout não aceita atrasos maiores que ~24,8 dias (2^31 - 1 ms).
const ATRASO_MAXIMO = 2 ** 31 - 1;

/**
 * Estado da sessão: o JWT (guardado no sessionStorage, que some ao fechar a aba) e o usuário.
 * A sessão termina sozinha quando o token expira (`expira_em`).
 */
@Injectable({ providedIn: 'root' })
export class SessaoService implements OnDestroy {
  private readonly router = inject(Router);
  private readonly usuarioAtual = signal<UsuarioSessao | null>(null);
  private tokenAtual: Token | null = lerGuardado();
  private timer: ReturnType<typeof setTimeout> | undefined;

  readonly usuario = this.usuarioAtual.asReadonly();
  readonly autenticado = computed(() => this.usuarioAtual() !== null);
  readonly ehAdmin = computed(() => this.usuarioAtual()?.papel === 'admin');

  constructor() {
    if (this.tokenAtual && !this.valido(this.tokenAtual)) {
      this.encerrar();
    }
    this.agendarExpiracao();
  }

  /** Token válido (não expirado) ou `null`. */
  token(): string | null {
    if (this.tokenAtual && this.valido(this.tokenAtual)) {
      return this.tokenAtual.access_token;
    }
    return null;
  }

  /** Guarda um token novo (login ou troca de senha), substituindo o anterior. */
  guardarToken(token: Token): void {
    this.tokenAtual = token;
    try {
      sessionStorage.setItem(CHAVE, JSON.stringify(token));
    } catch {
      // Armazenamento bloqueado (ex.: navegação privada): a sessão vale só nesta página.
    }
    this.agendarExpiracao();
  }

  iniciar(usuario: UsuarioSessao): void {
    this.usuarioAtual.set(usuario);
  }

  encerrar(): void {
    clearTimeout(this.timer);
    this.tokenAtual = null;
    this.usuarioAtual.set(null);
    try {
      sessionStorage.removeItem(CHAVE);
    } catch {
      // Nada a limpar.
    }
  }

  /** Sessão vencida: quem estava logado volta ao login, lembrando onde estava. */
  encerrarEVoltarAoLogin(): void {
    if (!this.autenticado()) {
      this.encerrar();
      return;
    }
    const destino = this.router.url;
    this.encerrar();
    void this.router.navigateByUrl(urlDeEntrar(this.router, destino));
  }

  private expirar(): void {
    this.encerrarEVoltarAoLogin();
  }

  ngOnDestroy(): void {
    clearTimeout(this.timer);
  }

  private valido(token: Token): boolean {
    return Date.parse(token.expira_em) > Date.now();
  }

  private agendarExpiracao(): void {
    clearTimeout(this.timer);
    if (!this.tokenAtual) {
      return;
    }
    const restante = Date.parse(this.tokenAtual.expira_em) - Date.now();
    this.timer = setTimeout(() => this.expirar(), Math.min(Math.max(restante, 0), ATRASO_MAXIMO));
  }
}

function lerGuardado(): Token | null {
  try {
    const bruto = sessionStorage.getItem(CHAVE);
    const token = bruto ? (JSON.parse(bruto) as Partial<Token>) : null;
    return typeof token?.access_token === 'string' && typeof token.expira_em === 'string'
      ? (token as Token)
      : null;
  } catch {
    return null;
  }
}
