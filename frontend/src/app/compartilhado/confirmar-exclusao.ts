import { Component, inject } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule } from '@angular/material/dialog';

export interface DadosConfirmacao {
  titulo: string;
  mensagem: string;
  rotuloConfirmar?: string;
}

@Component({
  selector: 'app-confirmar-exclusao',
  imports: [MatDialogModule, MatButtonModule],
  template: `
    <h2 mat-dialog-title>{{ dados.titulo }}</h2>
    <mat-dialog-content>
      <p>{{ dados.mensagem }}</p>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button type="button" [mat-dialog-close]="false">Cancelar</button>
      <button
        mat-flat-button
        type="button"
        class="perigo"
        [mat-dialog-close]="true"
        data-testid="confirmar-exclusao"
      >
        {{ dados.rotuloConfirmar ?? 'Excluir' }}
      </button>
    </mat-dialog-actions>
  `,
  styles: `
    .perigo {
      background-color: var(--mat-sys-error);
      color: var(--mat-sys-on-error);
    }
  `,
})
export class ConfirmarExclusao {
  readonly dados = inject<DadosConfirmacao>(MAT_DIALOG_DATA);
}
