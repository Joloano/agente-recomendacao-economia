# ADR 0002 — Backend em FastAPI, Pydantic v2, SQLAlchemy 2 e Alembic

- **Situação:** aceita
- **Data:** 2026-12-13
- **Issues:** #85

## Contexto

O sistema precisa expor o agente recomendador e o cadastro de residências, equipamentos e usuários por meio de uma API REST tipada, com documentação OpenAPI automática, validação rigorosa de entrada e migrações de banco versionadas em Python 3.12+.

## Decisão

Adotar **FastAPI** com **Pydantic v2** (`extra="forbid"`, esquemas separados de entrada e saída) e **SQLAlchemy 2** (`Mapped`, `DeclarativeBase` com convenção explícita de nomes para índices e constraints) com migrações gerenciadas exclusivamente via **Alembic** (nunca `create_all` em produção).

## Alternativas consideradas

- **Django + Django REST Framework:** mais pesado e opinativo para um domínio puro já desacoplado em `app/agente/`.
- **Flask:** exige montar validação, serialização, injeção de dependências e geração de OpenAPI manualmente.

## Consequências

- ✅ Documentação OpenAPI/Swagger nativa, tipagem ponta a ponta com `mypy --strict` e migrações reprodutíveis.
- ⚠️ Exige disciplina para manter regras de negócio nos serviços e no domínio, fora das rotas.
