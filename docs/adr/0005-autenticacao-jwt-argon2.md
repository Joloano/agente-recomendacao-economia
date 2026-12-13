# ADR 0005 — Autenticação stateless com JWT (PyJWT) e senhas em Argon2id

- **Situação:** aceita
- **Data:** 2026-12-13
- **Issues:** #85, #137, #149

## Contexto

A API precisa autenticar a SPA e futuros clientes de forma stateless, protegendo contra força bruta, reuso de tokens após troca de credenciais e uso de tokens após logout explícito.

## Decisão

Adotar **OAuth2 Password Flow** emitindo **JWT** assinado via **PyJWT** com `jti`, expiração curta e `versao_credenciais`; armazenar senhas com **argon2id** protegido por semáforo de concorrência e limite de tentativas por e-mail e IP; invalidar sessões antigas globalmente na troca de senha/e-mail via `versao_credenciais` e revogar o token atual no logout via tabela `token_revogado`. No frontend, o token é mantido em `sessionStorage`.

## Alternativas consideradas

- **Sessões opacas em cookie/Redis desde o MVP:** adiciona dependência operacional de Redis antes da hora e exige proteção CSRF em todas as rotas.
- **JWT puro sem `versao_credenciais` nem revogação:** impede derrubar tokens ativos após logout ou troca de senha.

## Consequências

- ✅ Verificação rápida, revogação pontual no logout e invalidação imediata ao alterar credenciais sem depender de Redis no MVP.
- ⚠️ Exige consulta leve ao usuário e à tabela de revogação a cada requisição autenticada.
