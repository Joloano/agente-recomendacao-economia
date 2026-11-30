import {
  AbstractControl,
  FormControl,
  FormGroupDirective,
  NgForm,
  ValidationErrors,
} from '@angular/forms';
import { ErrorStateMatcher } from '@angular/material/core';

/** Limites da senha nova; o máximo é o mesmo do backend. */
export const SENHA_MINIMA = 10;
export const SENHA_MAXIMA = 128;

/** Validador de grupo: `senha` (ou `nova`) e `confirmacao` precisam ser iguais. */
export function senhasIguais(grupo: AbstractControl): ValidationErrors | null {
  const valor = grupo.value as { senha?: string; nova?: string; confirmacao: string };
  const senha = valor.senha ?? valor.nova;
  return senha && valor.confirmacao && senha !== valor.confirmacao ? { diferentes: true } : null;
}

/** O campo de confirmação fica em erro também quando as senhas são diferentes (erro do grupo). */
export class ConfirmacaoErrorStateMatcher implements ErrorStateMatcher {
  isErrorState(controle: FormControl | null, form: FormGroupDirective | NgForm | null): boolean {
    const tocado = !!controle && (controle.touched || !!form?.submitted);
    return tocado && (!!controle?.invalid || !!controle?.parent?.hasError('diferentes'));
  }
}
