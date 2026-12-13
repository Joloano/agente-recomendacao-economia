# ADR 0003 — Banco de dados relacional em PostgreSQL 16

- **Situação:** aceita
- **Data:** 2026-12-13
- **Issues:** #85

## Contexto

A plataforma persiste usuários, residências, preferências, equipamentos (energia e água), simulações, recomendações e feedbacks, exigindo precisão decimal, integridade referencial forte e consistência sob requisições concorrentes.

## Decisão

Adotar **PostgreSQL 16** com colunas `Numeric` (`Decimal`) para quantidades, pesos e tarifas, `DateTime(timezone=True)`, `CheckConstraint` declarativas, chaves estrangeiras compostas (garantindo o mesmo recurso entre equipamento e categoria, e a mesma residência entre recomendação, equipamento e simulação) e travas transacionais contra condições de corrida.

## Alternativas consideradas

- **SQLite:** não oferece tipos numéricos, constraints e controle de concorrência equivalentes para produção.
- **Bancos NoSQL:** perdem integridade referencial composta entre simulações, equipamentos e feedbacks.

## Consequências

- ✅ Invariantes garantidas pelo próprio SGBD mesmo sob concorrência e ausência de erros de ponto flutuante.
- ⚠️ Testes de integração exigem uma instância real do PostgreSQL.
