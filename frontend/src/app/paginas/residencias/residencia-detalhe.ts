import { DecimalPipe } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import {
  FormControl,
  FormGroup,
  FormsModule,
  ReactiveFormsModule,
  Validators,
} from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatCardModule } from '@angular/material/card';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatSliderModule } from '@angular/material/slider';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { forkJoin } from 'rxjs';

import { ConfirmarExclusao } from '../../compartilhado/confirmar-exclusao';
import { ErroApi } from '../../core/api.service';
import {
  Categoria,
  Equipamento,
  EquipamentoEntrada,
  Essencialidade,
  Recurso,
  Residencia,
  ResidenciasService,
} from '../../core/residencias.service';

export type ChavePeso = 'economia' | 'conforto' | 'flexibilidade' | 'baixo_esforco';
export type PesosPercentuais = Record<ChavePeso, number>;

const CHAVES_PESOS: readonly ChavePeso[] = [
  'economia',
  'conforto',
  'flexibilidade',
  'baixo_esforco',
];

/**
 * Ajusta o peso alterado (0 a 100) e redistribui a diferença nos outros três critérios
 * para que a soma inteira permaneça sempre em exatos 100%.
 */
export function reequilibrarPesos(
  atuais: PesosPercentuais,
  alterado: ChavePeso,
  novoValor: number,
): PesosPercentuais {
  const alvo = Math.max(0, Math.min(100, Math.round(novoValor)));
  const restante = 100 - alvo;
  const outros = CHAVES_PESOS.filter((c) => c !== alterado);
  const somaOutros = outros.reduce((acc, c) => acc + atuais[c], 0);

  const novo: PesosPercentuais = { ...atuais, [alterado]: alvo };
  if (somaOutros === 0) {
    const base = Math.floor(restante / outros.length);
    outros.forEach((c, idx) => {
      novo[c] = base + (idx < restante - base * outros.length ? 1 : 0);
    });
    return novo;
  }

  let distribuido = 0;
  outros.forEach((c, idx) => {
    if (idx === outros.length - 1) {
      novo[c] = Math.max(0, restante - distribuido);
    } else {
      const fatia = Math.round((atuais[c] / somaOutros) * restante);
      novo[c] = fatia;
      distribuido += fatia;
    }
  });
  return novo;
}

interface Retorno {
  tipo: 'sucesso' | 'erro';
  texto: string;
}

@Component({
  selector: 'app-residencia-detalhe',
  imports: [
    DecimalPipe,
    FormsModule,
    ReactiveFormsModule,
    RouterLink,
    MatCardModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatCheckboxModule,
    MatSliderModule,
    MatButtonModule,
    MatButtonToggleModule,
    MatIconModule,
    MatDialogModule,
  ],
  templateUrl: './residencia-detalhe.html',
  styleUrl: './residencia-detalhe.scss',
})
export class ResidenciaDetalhe implements OnInit {
  private readonly rota = inject(ActivatedRoute);
  private readonly servico = inject(ResidenciasService);
  private readonly dialog = inject(MatDialog);

  readonly residencia = signal<Residencia | null>(null);
  readonly categorias = signal<Categoria[]>([]);
  readonly equipamentos = signal<Equipamento[]>([]);
  readonly carregando = signal(true);

  readonly pesos = signal<PesosPercentuais>({
    economia: 25,
    conforto: 25,
    flexibilidade: 25,
    baixo_esforco: 25,
  });
  readonly somaPesos = computed(() => {
    const p = this.pesos();
    return p.economia + p.conforto + p.flexibilidade + p.baixo_esforco;
  });
  readonly salvandoPesos = signal(false);
  readonly retornoPesos = signal<Retorno | null>(null);

  readonly filtroRecurso = signal<'todos' | Recurso>('todos');
  readonly equipamentosFiltrados = computed(() => {
    const filtro = this.filtroRecurso();
    const lista = this.equipamentos();
    return filtro === 'todos' ? lista : lista.filter((e) => e.recurso === filtro);
  });

  readonly recursoFormulario = signal<Recurso>('energia');
  readonly categoriasDoRecurso = computed(() =>
    this.categorias().filter((c) => c.recurso === this.recursoFormulario()),
  );

  readonly formularioAberto = signal(false);
  readonly editandoEquipamentoId = signal<string | null>(null);
  readonly salvandoEquipamento = signal(false);
  readonly retornoEquipamentos = signal<Retorno | null>(null);

  readonly criterios: readonly { chave: ChavePeso; rotulo: string }[] = [
    { chave: 'economia', rotulo: 'Economia na conta' },
    { chave: 'conforto', rotulo: 'Manter o conforto' },
    { chave: 'flexibilidade', rotulo: 'Flexibilidade de horário' },
    { chave: 'baixo_esforco', rotulo: 'Baixo esforço no dia a dia' },
  ];

  readonly formEquipamento = new FormGroup({
    nome: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.minLength(2), Validators.maxLength(120)],
    }),
    recurso: new FormControl<Recurso>('energia', { nonNullable: true }),
    categoria_id: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
    medida: new FormControl('0.12', {
      nonNullable: true,
      validators: [Validators.required, Validators.min(0.0001)],
    }),
    horas_uso_diario: new FormControl('4', {
      nonNullable: true,
      validators: [Validators.required, Validators.min(0), Validators.max(24)],
    }),
    economia_potencial: new FormControl('0.10', {
      nonNullable: true,
      validators: [Validators.required, Validators.min(0)],
    }),
    reducao_uso: new FormControl(true, { nonNullable: true }),
    essencialidade: new FormControl<Essencialidade>('importante', { nonNullable: true }),
    impacto_conforto_1a5: new FormControl(2, {
      nonNullable: true,
      validators: [Validators.required, Validators.min(1), Validators.max(5)],
    }),
    flexibilidade_1a5: new FormControl(3, {
      nonNullable: true,
      validators: [Validators.required, Validators.min(1), Validators.max(5)],
    }),
    esforco_1a5: new FormControl(2, {
      nonNullable: true,
      validators: [Validators.required, Validators.min(1), Validators.max(5)],
    }),
  });

  ngOnInit(): void {
    const id = this.rota.snapshot.paramMap.get('id');
    if (id) {
      this.carregar(id);
    }
  }

  carregar(id: string): void {
    this.carregando.set(true);
    forkJoin({
      residencia: this.servico.obter(id),
      categorias: this.servico.listarCategorias(),
      equipamentos: this.servico.listarEquipamentos(id),
    }).subscribe({
      next: ({ residencia, categorias, equipamentos }) => {
        this.residencia.set(residencia);
        this.categorias.set(categorias.itens);
        this.equipamentos.set(equipamentos.itens);
        if (residencia.preferencia) {
          this.pesos.set({
            economia: Math.round(Number(residencia.preferencia.peso_economia) * 100),
            conforto: Math.round(Number(residencia.preferencia.peso_conforto) * 100),
            flexibilidade: Math.round(Number(residencia.preferencia.peso_flexibilidade) * 100),
            baixo_esforco: Math.round(Number(residencia.preferencia.peso_baixo_esforco) * 100),
          });
        }
        this.carregando.set(false);
      },
      error: (erro: ErroApi) => {
        this.carregando.set(false);
        this.retornoEquipamentos.set({ tipo: 'erro', texto: erro.message });
      },
    });
  }

  alterarPeso(chave: ChavePeso, valor: number): void {
    this.pesos.update((atual) => reequilibrarPesos(atual, chave, valor));
  }

  salvarPesos(): void {
    const casa = this.residencia();
    if (!casa || this.salvandoPesos()) {
      return;
    }
    const p = this.pesos();
    this.salvandoPesos.set(true);
    this.retornoPesos.set(null);
    this.servico
      .salvarPreferencias(casa.id, {
        peso_economia: (p.economia / 100).toFixed(2),
        peso_conforto: (p.conforto / 100).toFixed(2),
        peso_flexibilidade: (p.flexibilidade / 100).toFixed(2),
        peso_baixo_esforco: (p.baixo_esforco / 100).toFixed(2),
      })
      .subscribe({
        next: (atualizada) => {
          this.salvandoPesos.set(false);
          this.residencia.set(atualizada);
          this.retornoPesos.set({ tipo: 'sucesso', texto: 'Prioridades salvas.' });
        },
        error: (erro: ErroApi) => {
          this.salvandoPesos.set(false);
          this.retornoPesos.set({ tipo: 'erro', texto: erro.message });
        },
      });
  }

  aoTrocarRecursoFormulario(recurso: Recurso): void {
    this.recursoFormulario.set(recurso);
    this.formEquipamento.controls.recurso.setValue(recurso);
    const primeiraCategoria = this.categoriasDoRecurso()[0]?.id ?? '';
    this.formEquipamento.controls.categoria_id.setValue(primeiraCategoria);
    if (!this.editandoEquipamentoId()) {
      this.formEquipamento.controls.medida.setValue(recurso === 'energia' ? '0.12' : '9');
      this.formEquipamento.controls.horas_uso_diario.setValue(recurso === 'energia' ? '4' : '0.4');
      this.formEquipamento.controls.economia_potencial.setValue(
        recurso === 'energia' ? '0.12' : '40',
      );
    }
  }

  abrirNovoEquipamento(): void {
    const inicial: Recurso = this.filtroRecurso() === 'agua' ? 'agua' : 'energia';
    this.editandoEquipamentoId.set(null);
    this.recursoFormulario.set(inicial);
    const catId = this.categorias().find((c) => c.recurso === inicial)?.id ?? '';
    this.formEquipamento.reset({
      nome: '',
      recurso: inicial,
      categoria_id: catId,
      medida: inicial === 'energia' ? '0.12' : '9',
      horas_uso_diario: inicial === 'energia' ? '4' : '0.4',
      economia_potencial: inicial === 'energia' ? '0.12' : '40',
      reducao_uso: true,
      essencialidade: 'importante',
      impacto_conforto_1a5: 2,
      flexibilidade_1a5: 3,
      esforco_1a5: 2,
    });
    this.formularioAberto.set(true);
    this.retornoEquipamentos.set(null);
  }

  abrirEdicaoEquipamento(eq: Equipamento): void {
    this.editandoEquipamentoId.set(eq.id);
    this.recursoFormulario.set(eq.recurso);
    this.formEquipamento.reset({
      nome: eq.nome,
      recurso: eq.recurso,
      categoria_id: eq.categoria_id,
      medida: String(Number(eq.recurso === 'energia' ? eq.potencia_kw : eq.vazao_litros_min)),
      horas_uso_diario: String(Number(eq.horas_uso_diario)),
      economia_potencial: String(Number(eq.economia_potencial)),
      reducao_uso: eq.reducao_uso,
      essencialidade: eq.essencialidade,
      impacto_conforto_1a5: eq.impacto_conforto_1a5,
      flexibilidade_1a5: eq.flexibilidade_1a5,
      esforco_1a5: eq.esforco_1a5,
    });
    this.formularioAberto.set(true);
    this.retornoEquipamentos.set(null);
  }

  cancelarEquipamento(): void {
    this.formularioAberto.set(false);
    this.editandoEquipamentoId.set(null);
  }

  salvarEquipamento(): void {
    const casa = this.residencia();
    this.formEquipamento.controls.nome.setValue(this.formEquipamento.controls.nome.value.trim());
    this.formEquipamento.markAllAsTouched();
    if (!casa || this.formEquipamento.invalid || this.salvandoEquipamento()) {
      return;
    }
    const raw = this.formEquipamento.getRawValue();
    const corpo: EquipamentoEntrada = {
      nome: raw.nome,
      categoria_id: raw.categoria_id,
      recurso: raw.recurso,
      horas_uso_diario: String(raw.horas_uso_diario),
      reducao_uso: raw.reducao_uso,
      essencialidade: raw.essencialidade,
      impacto_conforto_1a5: Number(raw.impacto_conforto_1a5),
      flexibilidade_1a5: Number(raw.flexibilidade_1a5),
      esforco_1a5: Number(raw.esforco_1a5),
      economia_potencial: String(raw.economia_potencial),
    };
    if (raw.recurso === 'energia') {
      corpo.potencia_kw = String(raw.medida);
    } else {
      corpo.vazao_litros_min = String(raw.medida);
    }

    this.salvandoEquipamento.set(true);
    this.retornoEquipamentos.set(null);
    const editandoId = this.editandoEquipamentoId();
    const requisicao = editandoId
      ? this.servico.atualizarEquipamento(casa.id, editandoId, corpo)
      : this.servico.criarEquipamento(casa.id, corpo);

    requisicao.subscribe({
      next: (salvo) => {
        this.salvandoEquipamento.set(false);
        this.formularioAberto.set(false);
        this.editandoEquipamentoId.set(null);
        if (editandoId) {
          this.equipamentos.update((lista) => lista.map((e) => (e.id === salvo.id ? salvo : e)));
          this.retornoEquipamentos.set({ tipo: 'sucesso', texto: 'Equipamento atualizado.' });
        } else {
          this.equipamentos.update((lista) => [...lista, salvo]);
          this.retornoEquipamentos.set({ tipo: 'sucesso', texto: 'Equipamento cadastrado.' });
        }
      },
      error: (erro: ErroApi) => {
        this.salvandoEquipamento.set(false);
        const detalheCampo = erro.erros?.[0]?.mensagem;
        this.retornoEquipamentos.set({
          tipo: 'erro',
          texto: detalheCampo ? `${erro.message} ${detalheCampo}` : erro.message,
        });
      },
    });
  }

  pedirExclusaoEquipamento(eq: Equipamento): void {
    this.dialog
      .open(ConfirmarExclusao, {
        data: {
          titulo: `Remover "${eq.nome}"?`,
          mensagem:
            'O equipamento sairá da residência e de novas simulações, mantendo o histórico anterior.',
          rotuloConfirmar: 'Remover equipamento',
        },
      })
      .afterClosed()
      .subscribe((confirmado: boolean) => {
        if (confirmado) {
          this.excluirEquipamento(eq);
        }
      });
  }

  excluirEquipamento(eq: Equipamento): void {
    const casa = this.residencia();
    if (!casa) {
      return;
    }
    this.servico.excluirEquipamento(casa.id, eq.id).subscribe({
      next: () => {
        this.equipamentos.update((lista) => lista.filter((e) => e.id !== eq.id));
        this.retornoEquipamentos.set({ tipo: 'sucesso', texto: `"${eq.nome}" removido.` });
      },
      error: (erro: ErroApi) => {
        this.retornoEquipamentos.set({ tipo: 'erro', texto: erro.message });
      },
    });
  }

  nomeCategoria(categoriaId: string): string {
    return this.categorias().find((c) => c.id === categoriaId)?.nome ?? '—';
  }
}
