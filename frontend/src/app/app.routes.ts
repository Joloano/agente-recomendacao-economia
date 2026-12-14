import { Routes } from '@angular/router';

import { adminGuard, apenasVisitanteGuard, autenticadoGuard } from './core/guards';
import { Shell } from './layout/shell';

export const routes: Routes = [
  // Páginas abertas (sem login): entrar, cadastro e as abertas pelos links enviados por e-mail.
  // Cada uma tem o próprio caminho com o layout público; um grupo sem caminho capturaria a raiz.
  ...(
    [
      ['entrar', 'Entrar', () => import('./paginas/conta/entrar').then((m) => m.Entrar)],
      ['cadastro', 'Criar conta', () => import('./paginas/conta/cadastro').then((m) => m.Cadastro)],
      [
        'verificar-email',
        'Confirmar e-mail',
        () => import('./paginas/conta/verificar-email').then((m) => m.VerificarEmail),
      ],
      [
        'esqueci-senha',
        'Esqueci a senha',
        () => import('./paginas/conta/esqueci-senha').then((m) => m.EsqueciSenha),
      ],
      [
        'redefinir-senha',
        'Nova senha',
        () => import('./paginas/conta/redefinir-senha').then((m) => m.RedefinirSenha),
      ],
      [
        'reverter-email',
        'Desfazer troca de e-mail',
        () => import('./paginas/conta/reverter-email').then((m) => m.ReverterEmail),
      ],
    ] as const
  ).map(([path, titulo, loadComponent]) => ({
    path,
    // Quem já entrou não precisa ver login nem cadastro.
    canActivate: ['entrar', 'cadastro'].includes(path) ? [apenasVisitanteGuard] : [],
    // Sob demanda: o layout público (e o MatCard) fica fora do bundle inicial.
    loadComponent: () => import('./layout/publico').then((m) => m.Publico),
    children: [{ path: '', title: `${titulo} · Agente de Economia`, loadComponent }],
  })),
  {
    path: '',
    component: Shell,
    canActivate: [autenticadoGuard],
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'inicio' },
      {
        path: 'inicio',
        title: 'Início · Agente de Economia',
        loadComponent: () => import('./paginas/inicio').then((m) => m.Inicio),
      },
      {
        path: 'perfil',
        title: 'Meu perfil · Agente de Economia',
        loadComponent: () => import('./paginas/perfil').then((m) => m.Perfil),
      },
      {
        path: 'residencias',
        title: 'Minhas residências · Agente de Economia',
        loadComponent: () => import('./paginas/residencias/residencias').then((m) => m.Residencias),
      },
      {
        path: 'residencias/:id',
        title: 'Equipamentos e prioridades · Agente de Economia',
        loadComponent: () =>
          import('./paginas/residencias/residencia-detalhe').then((m) => m.ResidenciaDetalhe),
      },
      {
        path: 'recomendacoes',
        title: 'Recomendações · Agente de Economia',
        loadComponent: () =>
          import('./paginas/recomendacoes/recomendacoes').then((m) => m.Recomendacoes),
      },
      {
        path: 'admin',
        title: 'Painel de administração · Agente de Economia',
        canActivate: [adminGuard],
        loadComponent: () => import('./paginas/admin/admin-painel').then((m) => m.AdminPainel),
      },
      {
        path: 'admin/usuarios',
        title: 'Usuários · Agente de Economia',
        canActivate: [adminGuard],
        loadComponent: () => import('./paginas/admin/admin-usuarios').then((m) => m.AdminUsuarios),
      },
      {
        path: 'admin/categorias',
        title: 'Categorias · Agente de Economia',
        canActivate: [adminGuard],
        loadComponent: () =>
          import('./paginas/admin/admin-categorias').then((m) => m.AdminCategorias),
      },
      {
        path: 'admin/simulacoes',
        title: 'Simulações · Agente de Economia',
        canActivate: [adminGuard],
        loadComponent: () =>
          import('./paginas/admin/admin-simulacoes').then((m) => m.AdminSimulacoes),
      },
      {
        path: '**',
        title: 'Página não encontrada · Agente de Economia',
        loadComponent: () => import('./paginas/nao-encontrada').then((m) => m.NaoEncontrada),
      },
    ],
  },
];
