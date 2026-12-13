# ADR 0004 — Frontend em Angular 22 (standalone, signals e Material 3)

- **Situação:** aceita
- **Data:** 2026-12-13
- **Issues:** #85

## Contexto

O produto precisa de uma interface web responsiva e acessível para clientes (residências, equipamentos, simulações) e administradores (painel, usuários, categorias, simulações), mantendo toda a lógica de negócio no backend.

## Decisão

Adotar **Angular 22** com componentes *standalone*, reatividade baseada em *signals*, formulários reativos tipados, **Angular Material 3**, testes unitários e de componentes com **Vitest** e entrega estática via nginx sem root com cabeçalhos de segurança e CSP estrita (`self`).

## Alternativas consideradas

- **React + Vite:** ecossistema mais fragmentado para formulários, roteamento, guards e injeção de dependência.
- **Templates server-side (Jinja2):** menor interatividade nos sliders de pesos e no feedback reativo, além de acoplar a interface web a futuros clientes móveis ou de voz.

## Consequências

- ✅ Arquitetura padronizada com guards, interceptors, serviços HTTP tipados e componentes acessíveis.
- ⚠️ Bundle inicial maior que micro-frameworks, mitigado com *lazy loading* por rota.
