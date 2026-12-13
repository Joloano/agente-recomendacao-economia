import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { ApiService } from './api.service';

export type Recurso = 'energia' | 'agua';
export type Essencialidade = 'essencial' | 'importante' | 'nao_essencial';

export interface Pagina<T> {
  itens: T[];
  total: number;
  pagina: number;
  tamanho: number;
  paginas: number;
}

export interface Preferencia {
  peso_economia: string;
  peso_conforto: string;
  peso_flexibilidade: string;
  peso_baixo_esforco: string;
  atualizado_em?: string;
}

export interface Residencia {
  id: string;
  usuario_id: string;
  nome: string;
  numero_moradores: number;
  meta_energia_kwh_dia: string;
  meta_agua_litros_dia: string;
  tarifa_energia_rs_kwh: string;
  tarifa_agua_rs_m3: string;
  perfil_morador: string | null;
  preferencia: Preferencia | null;
  criado_em: string;
  atualizado_em: string;
}

export interface ResidenciaEntrada {
  nome: string;
  numero_moradores: number;
  meta_energia_kwh_dia: string;
  meta_agua_litros_dia: string;
  tarifa_energia_rs_kwh: string;
  tarifa_agua_rs_m3: string;
  perfil_morador?: string | null;
  usuario_id?: string;
}

export interface Categoria {
  id: string;
  nome: string;
  recurso: Recurso;
  descricao_acao: string;
  arquivada_em?: string | null;
  criado_em: string;
  atualizado_em: string;
}

export interface Equipamento {
  id: string;
  residencia_id: string;
  categoria_id: string;
  nome: string;
  recurso: Recurso;
  potencia_kw: string | null;
  vazao_litros_min: string | null;
  horas_uso_diario: string;
  consumo_diario_estimado: string;
  reducao_uso: boolean;
  essencialidade: Essencialidade;
  impacto_conforto_1a5: number;
  flexibilidade_1a5: number;
  esforco_1a5: number;
  economia_potencial: string;
  criado_em: string;
  atualizado_em: string;
}

export interface EquipamentoEntrada {
  nome: string;
  categoria_id: string;
  recurso: Recurso;
  potencia_kw?: string | null;
  vazao_litros_min?: string | null;
  horas_uso_diario: string;
  reducao_uso: boolean;
  essencialidade: Essencialidade;
  impacto_conforto_1a5: number;
  flexibilidade_1a5: number;
  esforco_1a5: number;
  economia_potencial: string;
}

@Injectable({ providedIn: 'root' })
export class ResidenciasService {
  private readonly api = inject(ApiService);

  listar(pagina = 1, tamanho = 100, usuarioId?: string): Observable<Pagina<Residencia>> {
    const params: Record<string, string | number> = { pagina, tamanho };
    if (usuarioId) {
      params['usuario_id'] = usuarioId;
    }
    return this.api.get<Pagina<Residencia>>('residencias', params);
  }

  obter(id: string): Observable<Residencia> {
    return this.api.get<Residencia>(`residencias/${id}`);
  }

  criar(dados: ResidenciaEntrada): Observable<Residencia> {
    return this.api.post<Residencia>('residencias', dados);
  }

  atualizar(id: string, dados: Partial<ResidenciaEntrada>): Observable<Residencia> {
    return this.api.patch<Residencia>(`residencias/${id}`, dados);
  }

  excluir(id: string): Observable<void> {
    return this.api.delete<void>(`residencias/${id}`);
  }

  salvarPreferencias(residenciaId: string, pesos: Preferencia): Observable<Residencia> {
    return this.api.put<Residencia>(`residencias/${residenciaId}/preferencias`, pesos);
  }

  listarCategorias(recurso?: Recurso): Observable<Pagina<Categoria>> {
    const params: Record<string, string | number> = { pagina: 1, tamanho: 100 };
    if (recurso) {
      params['recurso'] = recurso;
    }
    return this.api.get<Pagina<Categoria>>('categorias', params);
  }

  listarEquipamentos(
    residenciaId: string,
    pagina = 1,
    tamanho = 100,
  ): Observable<Pagina<Equipamento>> {
    return this.api.get<Pagina<Equipamento>>(`residencias/${residenciaId}/equipamentos`, {
      pagina,
      tamanho,
    });
  }

  criarEquipamento(residenciaId: string, dados: EquipamentoEntrada): Observable<Equipamento> {
    return this.api.post<Equipamento>(`residencias/${residenciaId}/equipamentos`, dados);
  }

  atualizarEquipamento(
    residenciaId: string,
    equipamentoId: string,
    dados: Partial<EquipamentoEntrada>,
  ): Observable<Equipamento> {
    return this.api.patch<Equipamento>(
      `residencias/${residenciaId}/equipamentos/${equipamentoId}`,
      dados,
    );
  }

  excluirEquipamento(residenciaId: string, equipamentoId: string): Observable<void> {
    return this.api.delete<void>(`residencias/${residenciaId}/equipamentos/${equipamentoId}`);
  }
}
