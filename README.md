# Agente Recomendador de Energia e Água

[![CI](https://github.com/Joloano/agente-recomendacao-economia/actions/workflows/ci.yml/badge.svg)](https://github.com/Joloano/agente-recomendacao-economia/actions/workflows/ci.yml)

Plataforma web com um **agente inteligente** que recomenda ações personalizadas para reduzir o
consumo de **energia elétrica** e de **água** em residências. Nasceu como o Trabalho 2 da disciplina
UFSM01280 – Agentes Inteligentes para Sistemas Web (UFSM, 2026/2) e está evoluindo para um produto completo.

> 🚧 Em desenvolvimento. O planejamento está nas [issues](../../issues) e no [AGENTS.md](AGENTS.md).
> A versão original de terminal continua disponível em `legado/agente_energia.py`.

## Funcionalidades

- Cadastro e login de usuários (JWT), com papéis **admin** e **cliente**
- Cadastro de residências, preferências (pesos) e equipamentos de energia e de água
- Recomendações ordenadas por **utilidade ponderada** às prioridades dos moradores
- Feedback (aceitar/rejeitar) que atualiza o consumo estimado e o histórico
- Painel de administração para gerenciar usuários, equipamentos, categorias e simulações
- API REST documentada (OpenAPI/Swagger)

## Arquitetura

```mermaid
flowchart LR
    U[Navegador] --> W[Angular<br/>nginx :4200]
    W -->|REST /api/v1| A[FastAPI<br/>:8000]
    A --> G[Agente recomendador<br/>energia + água]
    A --> D[(PostgreSQL<br/>:5432)]
```

| Camada | Tecnologia |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy, Alembic |
| Banco | PostgreSQL 16 |
| Frontend | Angular + Angular Material |
| Infra | Docker e docker compose |

Diagramas ER e de classes: [docs/diagramas.md](docs/diagramas.md).
Decisões de arquitetura (ADRs): [docs/adr/README.md](docs/adr/README.md).

## Ciclo do agente

```mermaid
flowchart LR
    A[Perceber residência] --> B[Filtrar elegíveis<br/>energia e água]
    B --> C[Calcular notas e utilidade]
    C --> D[Ordenar e apresentar]
    D --> E{Usuário}
    E -- aceita --> F[Reduz consumo estimado]
    E -- rejeita --> G[Mantém consumo]
    F --> H[Atualiza estado]
    G --> H
    H --> D
```

### Regras

**Elegibilidade**: `reducao_uso = True`, `economia_potencial > 0`, `essencialidade ≠ essencial`, `impacto_conforto ≤ 3`.

| Critério | Nota (1 a 5) |
|---|---|
| Economia | `1 + 4 × (economia / maior economia elegível)` |
| Conforto | `6 − impacto_conforto` |
| Flexibilidade | `flexibilidade_reducao_uso` |
| Baixo esforço | `6 − esforço` |

`utilidade = Σ peso × nota` — energia em kWh/dia, água em litros/dia.

## Como executar (Docker)

```bash
cp .env.example .env
docker compose up --build
```

| Endereço | O quê |
|---|---|
| http://localhost:4200 | Interface (e a API em `/api`, pelo nginx) |
| http://localhost:8000/docs | Swagger da API (só em desenvolvimento) |
| http://localhost:8025 | Mailpit: e-mails enviados em desenvolvimento |
| http://localhost:5050 | pgAdmin (opcional: `docker compose --profile dev up`) |

- As migrações rodam no serviço `migrar` antes da API subir.
- O `docker-compose.override.yml` é carregado automaticamente em desenvolvimento. Ele liga o hot
  reload da API e publica as portas da API e do banco.
- Em produção, use só o arquivo principal: `docker compose -f docker-compose.yml up -d`.
- Para o hot reload do frontend, rode `npm start` em `frontend/`.
- Dados iniciais (seed idempotente): `docker compose run --rm api python -m app.seed`.
- O admin inicial é criado a partir das variáveis `ADMIN_EMAIL` e `ADMIN_SENHA` do `.env`.

## Versão original (terminal)

```bash
python legado/agente_energia.py
```

Requer Python 3.10+, sem dependências. A residência é escolhida pela constante `RESIDENCIA_SELECIONADA` (R01 a R10).

## Roadmap

Acompanhe o andamento pelo [quadro público do projeto (Kanban)](https://github.com/users/Joloano/projects/2) e pelos [milestones](https://github.com/Joloano/agente-recomendacao-economia/milestones).

| Marco | Foco |
|---|---|
| **MVP** | Produto mínimo utilizável em produção: autenticação JWT/Argon2id, gestão de residências, preferências e equipamentos, agente recomendador de energia e água com feedback, painel administrativo em Angular, Docker, deploy em VPS, conformidade essencial com LGPD e testes unitários e de integração. |
| **v1.1 – Qualidade e operação** | Maturidade operacional e de experiência: CI/CD completo, usabilidade e acessibilidade (Nielsen, Krug e WCAG), tarifas realistas (bandeiras, tarifa branca e faixas progressivas de água), explicabilidade e aprendizado do agente a partir do feedback, segurança avançada (2FA/TOTP, reversão de e-mail, auditoria) e observabilidade. |
| **v2.0 – Casa inteligente** | Conectividade residencial: integração com Home Assistant, Amazon Alexa, Google Home e Apple Siri/Atalhos, ingestão de leituras reais como série temporal (TimescaleDB), alertas proativos e automações autorizadas pelo morador. |

## Contribuindo

Leia o [AGENTS.md](AGENTS.md): stack, estrutura, regras do agente e convenções de branch, commit e PR.
Ao contribuir, você concorda que a contribuição poderá ser incorporada ao software nos termos da licença.

## Licença

**Software proprietário — © 2026 Joloano Korzekwa Pereira. Todos os direitos reservados.**

| Você pode | Você não pode (sem autorização por escrito) |
|---|---|
| Ver o código, se tiver acesso ao repositório | Copiar, redistribuir ou publicar o código |
| Executar o sistema para a finalidade autorizada (ex.: avaliação acadêmica, colaboração) | Usar comercialmente ou oferecer como serviço (SaaS) |
| Sugerir melhorias por issues e PRs | Criar produtos derivados ou fazer engenharia reversa |

- Bibliotecas de terceiros mantêm suas próprias licenças.
- O dataset `dados/dataset_consumo_energia.csv` foi fornecido pela disciplina UFSM01280 e pertence a seus autores.
- As recomendações são estimativas, fornecidas sem garantia.

Para licenciamento comercial ou autorização de uso, fale com [@Joloano](https://github.com/Joloano).
Texto completo em [LICENSE](LICENSE).
