import { Injectable, inject } from '@angular/core';
import { Observable, tap } from 'rxjs';

import { ApiService } from './api.service';
import { SessaoService, Token, UsuarioSessao } from './sessao.service';

export interface AlteracaoPerfil {
  nome?: string;
  email?: string;
  senha_atual?: string;
}

/** Perfil do próprio usuário: dados, troca de senha e reenvio da confirmação de e-mail. */
@Injectable({ providedIn: 'root' })
export class PerfilService {
  private readonly api = inject(ApiService);
  private readonly sessao = inject(SessaoService);

  /**
   * Trocar o e-mail exige a senha atual (401 se errada); o novo e-mail fica pendente.
   * Sem senha no corpo, um 401 só pode ser sessão expirada.
   */
  atualizar(dados: AlteracaoPerfil): Observable<UsuarioSessao> {
    return this.api
      .patch<UsuarioSessao>('usuarios/eu', dados, { manter401: dados.senha_atual !== undefined })
      .pipe(tap((usuario) => this.sessao.iniciar(usuario)));
  }

  /** A API derruba as outras sessões e devolve um token novo para esta. */
  trocarSenha(senhaAtual: string, novaSenha: string): Observable<Token> {
    return this.api
      .post<Token>(
        'usuarios/eu/senha',
        { senha_atual: senhaAtual, nova_senha: novaSenha },
        { manter401: true },
      )
      .pipe(tap((token) => this.sessao.guardarToken(token)));
  }

  reenviarConfirmacao(): Observable<void> {
    return this.api.post<void>('auth/verificacao/solicitar', {});
  }
}
