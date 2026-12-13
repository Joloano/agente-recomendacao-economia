# Registros de Decisão de Arquitetura (ADRs)

Esta pasta reúne os **Architecture Decision Records (ADRs)** do projeto.

> **Regra obrigatória:** toda decisão arquitetural difícil de reverter deve ganhar um ADR no mesmo Pull Request que a introduz, usando [0000-modelo.md](0000-modelo.md).

## Ciclo de vida

- **proposta**: em discussão, ainda não adotada.
- **aceita**: decisão vigente no projeto.
- **substituída por ADR NNNN**: decisão superada por outra posterior (o histórico é preservado).

## Índice

| ADR | Título | Situação |
|---|---|---|
| [0000](0000-modelo.md) | Modelo de ADR | modelo |
| [0001](0001-arquitetura-em-camadas.md) | Arquitetura em camadas com domínio puro | aceita |
| [0002](0002-backend-fastapi-sqlalchemy.md) | Backend em FastAPI, Pydantic v2, SQLAlchemy 2 e Alembic | aceita |
| [0003](0003-banco-postgresql.md) | Banco de dados relacional em PostgreSQL 16 | aceita |
| [0004](0004-frontend-angular.md) | Frontend em Angular 22 (standalone, signals e Material 3) | aceita |
| [0005](0005-autenticacao-jwt-argon2.md) | Autenticação stateless com JWT (PyJWT) e senhas em Argon2id | aceita |
| [0006](0006-licenca-proprietaria.md) | Licença proprietária do software | aceita |
| [0007](0007-estrategia-por-recurso-no-agente.md) | Estratégia por recurso no núcleo do agente | aceita |
| [0008](0008-integracoes-casa-inteligente.md) | Home Assistant e Amazon Alexa como primeiras integrações de casa inteligente | aceita |
