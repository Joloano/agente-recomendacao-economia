import { DecimalPipe } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { ActivatedRoute, RouterLink } from '@angular/router';

import { ConfirmarExclusao } from '../../compartilhado/confirmar-exclusao';
import { ErroApi } from '../../core/api.service';
import { Residencia, ResidenciaEntrada, ResidenciasService } from '../../core/residencias.service';
import { SessaoService } from '../../core/sessao.service';

interface Retorno {
  tipo: 'sucesso' | 'erro';
  texto: string;
}

@Component({
  selector: 'app-residencias',
  imports: [
    DecimalPipe,
    ReactiveFormsModule,
    RouterLink,
    MatCardModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
    MatDialogModule,
  ],
  templateUrl: './residencias.html',
  styleUrl: './residencias.scss',
})
export class Residencias implements OnInit {
  private readonly rota = inject(ActivatedRoute);
  private readonly servico = inject(ResidenciasService);
  private readonly sessao = inject(SessaoService);
  private readonly dialog = inject(MatDialog);

  readonly ehAdmin = this.sessao.ehAdmin;
  readonly filtroUsuarioId = signal<string | null>(null);
  readonly filtroUsuarioNome = signal<string | null>(null);
  readonly residencias = signal<Residencia[]>([]);
  readonly carregando = signal(true);
  readonly formularioAberto = signal(false);
  readonly editandoId = signal<string | null>(null);
  readonly salvando = signal(false);
  readonly retorno = signal<Retorno | null>(null);

  readonly form = new FormGroup({
    nome: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.minLength(2), Validators.maxLength(120)],
    }),
    numero_moradores: new FormControl(3, {
      nonNullable: true,
      validators: [Validators.required, Validators.min(1), Validators.max(50)],
    }),
    meta_energia_kwh_dia: new FormControl('8.50', {
      nonNullable: true,
      validators: [Validators.required, Validators.min(0)],
    }),
    meta_agua_litros_dia: new FormControl('380.00', {
      nonNullable: true,
      validators: [Validators.required, Validators.min(0)],
    }),
    tarifa_energia_rs_kwh: new FormControl('0.95', {
      nonNullable: true,
      validators: [Validators.required, Validators.min(0.0001)],
    }),
    tarifa_agua_rs_m3: new FormControl('7.50', {
      nonNullable: true,
      validators: [Validators.required, Validators.min(0.0001)],
    }),
    perfil_morador: new FormControl('', {
      nonNullable: true,
      validators: [Validators.maxLength(40)],
    }),
  });

  ngOnInit(): void {
    if (this.sessao.ehAdmin()) {
      this.filtroUsuarioId.set(this.rota.snapshot.queryParamMap.get('usuario'));
      this.filtroUsuarioNome.set(this.rota.snapshot.queryParamMap.get('nome'));
    }
    this.carregar();
  }

  limparFiltroUsuario(): void {
    this.filtroUsuarioId.set(null);
    this.filtroUsuarioNome.set(null);
    this.carregar();
  }

  carregar(): void {
    this.carregando.set(true);
    this.servico.listar(1, 100, this.filtroUsuarioId() ?? undefined).subscribe({
      next: (pagina) => {
        this.residencias.set(pagina.itens);
        this.carregando.set(false);
      },
      error: (erro: ErroApi) => {
        this.carregando.set(false);
        this.retorno.set({ tipo: 'erro', texto: erro.message });
      },
    });
  }

  abrirNova(): void {
    this.editandoId.set(null);
    this.form.reset({
      nome: '',
      numero_moradores: 3,
      meta_energia_kwh_dia: '8.50',
      meta_agua_litros_dia: '380.00',
      tarifa_energia_rs_kwh: '0.95',
      tarifa_agua_rs_m3: '7.50',
      perfil_morador: '',
    });
    this.formularioAberto.set(true);
    this.retorno.set(null);
  }

  abrirEdicao(casa: Residencia): void {
    this.editandoId.set(casa.id);
    this.form.reset({
      nome: casa.nome,
      numero_moradores: casa.numero_moradores,
      meta_energia_kwh_dia: String(Number(casa.meta_energia_kwh_dia)),
      meta_agua_litros_dia: String(Number(casa.meta_agua_litros_dia)),
      tarifa_energia_rs_kwh: String(Number(casa.tarifa_energia_rs_kwh)),
      tarifa_agua_rs_m3: String(Number(casa.tarifa_agua_rs_m3)),
      perfil_morador: casa.perfil_morador ?? '',
    });
    this.formularioAberto.set(true);
    this.retorno.set(null);
  }

  cancelar(): void {
    this.formularioAberto.set(false);
    this.editandoId.set(null);
  }

  salvar(): void {
    this.form.controls.nome.setValue(this.form.controls.nome.value.trim());
    this.form.markAllAsTouched();
    if (this.form.invalid || this.salvando()) {
      return;
    }
    const raw = this.form.getRawValue();
    const dados: ResidenciaEntrada = {
      nome: raw.nome,
      numero_moradores: Number(raw.numero_moradores),
      meta_energia_kwh_dia: String(raw.meta_energia_kwh_dia),
      meta_agua_litros_dia: String(raw.meta_agua_litros_dia),
      tarifa_energia_rs_kwh: String(raw.tarifa_energia_rs_kwh),
      tarifa_agua_rs_m3: String(raw.tarifa_agua_rs_m3),
      perfil_morador: raw.perfil_morador.trim() || null,
    };

    this.salvando.set(true);
    this.retorno.set(null);
    const id = this.editandoId();
    if (!id && this.filtroUsuarioId()) {
      dados.usuario_id = this.filtroUsuarioId()!;
    }
    const requisicao = id ? this.servico.atualizar(id, dados) : this.servico.criar(dados);
    requisicao.subscribe({
      next: (salva) => {
        this.salvando.set(false);
        this.formularioAberto.set(false);
        this.editandoId.set(null);
        if (id) {
          this.residencias.update((lista) => lista.map((r) => (r.id === salva.id ? salva : r)));
          this.retorno.set({ tipo: 'sucesso', texto: 'Residência atualizada.' });
        } else {
          this.residencias.update((lista) => [salva, ...lista]);
          this.retorno.set({ tipo: 'sucesso', texto: 'Residência cadastrada.' });
        }
      },
      error: (erro: ErroApi) => {
        this.salvando.set(false);
        this.retorno.set({ tipo: 'erro', texto: erro.message });
      },
    });
  }

  pedirExclusao(casa: Residencia): void {
    this.dialog
      .open(ConfirmarExclusao, {
        data: {
          titulo: `Excluir "${casa.nome}"?`,
          mensagem:
            'Esta ação remove definitivamente a residência, os equipamentos e todo o histórico de simulações.',
          rotuloConfirmar: 'Excluir residência',
        },
      })
      .afterClosed()
      .subscribe((confirmado: boolean) => {
        if (confirmado) {
          this.excluir(casa);
        }
      });
  }

  excluir(casa: Residencia): void {
    this.servico.excluir(casa.id).subscribe({
      next: () => {
        this.residencias.update((lista) => lista.filter((r) => r.id !== casa.id));
        this.retorno.set({ tipo: 'sucesso', texto: `Residência "${casa.nome}" excluída.` });
      },
      error: (erro: ErroApi) => {
        this.retorno.set({ tipo: 'erro', texto: erro.message });
      },
    });
  }
}
