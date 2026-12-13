import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { ApiService } from './api.service';
import { Categoria, Pagina, Recurso } from './residencias.service';
import { Papel } from './sessao.service';
import { Simulacao, StatusSimulacao } from './simulacoes.service';

export interface DashboardAdmin {
  usuarios: { total: number; ativos: number; admins: number };
  residencias: number;
  equipamentos: { energia: number; agua: number; total: number };
  simulacoes: {
    total: number;
    ativas: number;
    recomendacoes_aceitas: number;
    recomendacoes_rejeitadas: number;
  };
  economia_aceita: { energia_kwh_dia: string; agua_litros_dia: string };
}

export interface UsuarioAdmin {
  id: string;
  nome: string;
  email: string;
  papel: Papel;
  ativo: boolean;
  email_verificado_em: string | null;
  email_pendente: string | null;
  criado_em: string;
}

export interface FiltroUsuarios {
  busca?: string;
  papel?: Papel;
  ativo?: boolean;
  pagina?: number;
  tamanho?: number;
}

export interface UsuarioNovo {
  nome: string;
  email: string;
  senha: string;
  papel: Papel;
}

export type UsuarioAlteracao = Partial<Pick<UsuarioAdmin, 'nome' | 'email' | 'papel' | 'ativo'>>;

export interface CategoriaEntrada {
  nome: string;
  recurso: Recurso;
  descricao_acao: string;
}

/** Acesso HTTP às rotas exclusivas do admin; a autorização é sempre decidida pela API. */
@Injectable({ providedIn: 'root' })
export class AdminService {
  private readonly api = inject(ApiService);

  dashboard(): Observable<DashboardAdmin> {
    return this.api.get<DashboardAdmin>('admin/dashboard');
  }

  listarUsuarios(filtro: FiltroUsuarios = {}): Observable<Pagina<UsuarioAdmin>> {
    const params: Record<string, string | number | boolean> = {
      pagina: filtro.pagina ?? 1,
      tamanho: filtro.tamanho ?? 20,
    };
    if (filtro.busca) {
      params['busca'] = filtro.busca;
    }
    if (filtro.papel) {
      params['papel'] = filtro.papel;
    }
    if (filtro.ativo !== undefined) {
      params['ativo'] = filtro.ativo;
    }
    return this.api.get<Pagina<UsuarioAdmin>>('admin/usuarios', params);
  }

  criarUsuario(dados: UsuarioNovo): Observable<UsuarioAdmin> {
    return this.api.post<UsuarioAdmin>('admin/usuarios', dados);
  }

  atualizarUsuario(id: string, dados: UsuarioAlteracao): Observable<UsuarioAdmin> {
    return this.api.patch<UsuarioAdmin>(`admin/usuarios/${id}`, dados);
  }

  listarCategorias(incluirArquivadas = false): Observable<Pagina<Categoria>> {
    return this.api.get<Pagina<Categoria>>('admin/categorias', {
      pagina: 1,
      tamanho: 100,
      incluir_arquivadas: incluirArquivadas,
    });
  }

  criarCategoria(dados: CategoriaEntrada): Observable<Categoria> {
    return this.api.post<Categoria>('admin/categorias', dados);
  }

  atualizarCategoria(id: string, dados: Partial<CategoriaEntrada>): Observable<Categoria> {
    return this.api.patch<Categoria>(`admin/categorias/${id}`, dados);
  }

  excluirCategoria(id: string): Observable<void> {
    return this.api.delete<void>(`admin/categorias/${id}`);
  }

  desarquivarCategoria(id: string): Observable<Categoria> {
    return this.api.post<Categoria>(`admin/categorias/${id}/desarquivar`, {});
  }

  listarSimulacoes(
    status?: StatusSimulacao,
    pagina = 1,
    tamanho = 20,
  ): Observable<Pagina<Simulacao>> {
    const params: Record<string, string | number> = { pagina, tamanho };
    if (status) {
      params['status'] = status;
    }
    return this.api.get<Pagina<Simulacao>>('admin/simulacoes', params);
  }
}
