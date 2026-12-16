# Changelog

Todas as mudanças relevantes deste projeto são registradas aqui.
O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o projeto usa [SemVer](https://semver.org/lang/pt-BR/).

## [Não lançado]

### Alterado
- Categorias em uso passam a ser arquivadas (`arquivada_em`, migração Alembic) ao serem excluídas via `DELETE /api/v1/admin/categorias/{id}`, somem da listagem padrão e não podem ser usadas em novos equipamentos; o admin pode listar arquivadas (`incluir_arquivadas=true`) e desarquivar (`POST /api/v1/admin/categorias/{id}/desarquivar`) pela API e pelo painel Angular.
- Tarifas da residência passam a exigir valor maior que zero (CHECK `tarifas_positivas`, migração Alembic).
- Repositório reorganizado em monorepo: `backend/`, `frontend/`, `docs/` e `legado/` (agente de terminal original, agora executável de qualquer pasta).

### Adicionado
- Explicabilidade nas recomendações (`#101`): cada item em `GET /api/v1/simulacoes/{id}/recomendacoes` inclui `contribuicoes` por critério (`peso × nota`) e texto em linguagem simples (`explicacao`), além da rota `GET /api/v1/simulacoes/{id}/nao-recomendados` com o motivo de inelegibilidade; a tela Angular exibe o texto explicativo, o gráfico de barras das contribuições e os equipamentos fora das recomendações.
- Link de reversão de troca de e-mail válido por 7 dias (`POST /api/v1/auth/email/reverter` e tela `/reverter-email`): ao confirmar um novo e-mail, o endereço anterior recebe um link de uso único que restaura o e-mail original, derruba sessões abertas e define uma nova senha.
- Documentação do roadmap público (`MVP`, `v1.1` e `v2.0`) no `README.md` e das regras de triagem e revisão quinzenal do quadro Kanban em `CONTRIBUTING.md`.
- Registros de Decisão de Arquitetura (ADRs) em `docs/adr/`: modelo (`0000`), índice (`README.md`) e decisões `0002` a `0008` (FastAPI/SQLAlchemy, PostgreSQL, Angular, JWT/Argon2id, licença proprietária, estratégia por recurso e integrações Home Assistant/Alexa).
- Revogação de token no logout (`POST /api/v1/auth/sair`): tabela `token_revogado` (migração Alembic) que invalida o `jti` do JWT atual até a expiração e limpa registros vencidos; o botão Sair do Angular chama a rota antes de limpar a sessão local.
- Painel de administração no Angular (`/admin`, `/admin/usuarios`, `/admin/categorias`, `/admin/simulacoes`): indicadores globais (usuários, residências, equipamentos e economia aceita), gestão de usuários (com atalho para residências do cliente), gestão de categorias e consulta de simulações e feedbacks.
- API do painel de administração (parte da #39): `GET /api/v1/admin/dashboard` (usuários, residências, equipamentos por recurso, simulações, recomendações aceitas/rejeitadas e economia aceita em kWh/dia e L/dia) e `GET /api/v1/admin/simulacoes` (simulações de todos os clientes, paginadas, com filtros por residência e status), só para admin.
- Tela de recomendações e simulação no Angular (`/recomendacoes`): seleção de residência e recurso (`energia`, `agua` ou `ambos`), progresso visual até a meta diária por recurso, cartões ordenados por utilidade com notas 1–5, economia em kWh/L e R$ e ação recomendada, botões *Aceitar* e *Rejeitar* com atualização reativa sem recarregar, encerramento manual com resumo mensal e histórico de simulações da residência.
- Telas de residências e equipamentos do cliente no Angular (`/residencias` e `/residencias/:id`): listagem, criação e edição com metas e tarifas de energia e água; editor de preferências com 4 sliders que se reequilibram automaticamente mantendo soma 100%; gestão de equipamentos com filtro por recurso, formulário adaptado entre potência (kW) e vazão (L/min) e diálogo de confirmação antes de excluir.
- Seed idempotente do banco (`python -m app.seed`): cria o administrador inicial (`ADMIN_NOME`, `ADMIN_EMAIL`, `ADMIN_SENHA`), as categorias de energia e água com suas descrições de ação e as 10 residências (`R01`–`R10`) com preferências e equipamentos importados de `dados/dataset_consumo_energia.csv` e do novo `dados/dataset_consumo_agua.csv` (60 equipamentos de água em litros/dia).
- API de simulações, recomendações e feedback: `POST`/`GET /api/v1/residencias/{id}/simulacoes` (recursos `energia`, `agua` e `ambos`, histórico paginado e trava de uma simulação ativa por residência com 409), `GET /api/v1/simulacoes/{id}`, `GET /api/v1/simulacoes/{id}/recomendacoes` (ordenadas por utilidade, com notas, ação da categoria e economia em kWh/L e R$), `POST /api/v1/recomendacoes/{id}/feedback` (409 em resposta repetida ou simulação encerrada, com trava contra corrida e encerramento automático ao zerar pendentes) e `POST /api/v1/simulacoes/{id}/encerrar` com resumo diário e mensal.
- Recomendações de economia de água no núcleo do agente: `EstrategiaAgua` registrada em `FABRICA_PADRAO` com ações por categoria (`banho`, `banheiro`, `cozinha`, `lavanderia`, `jardim`) e conversão da economia para reais (`valor_economia_rs`, litros ÷ 1000 × tarifa em R$/m³), mantendo a nota de economia normalizada por recurso em simulações isoladas ou combinadas (`ambos`).
- API de equipamentos (`/api/v1/residencias/{id}/equipamentos`): CRUD com acesso pela residência (alheias respondem 404, admin gerencia todos), `recurso` energia (exige `potencia_kw`) ou água (exige `vazao_litros_min`, recusando o campo do outro recurso), categoria do mesmo recurso, escalas 1–5, essencialidade e consumo diário estimado calculado no backend; exclusão lógica (`removido_em`) que preserva o histórico de recomendações. Categorias de ação em `/api/v1/admin/categorias` (só admin; leitura em `/api/v1/categorias`), com 409 para nome repetido no recurso e para categoria em uso.
- API de residências (`/api/v1/residencias`): CRUD com metas de energia (kWh/dia) e água (litros/dia) e tarifas (R$/kWh, R$/m³) em `Decimal`; cliente só vê e altera as suas (alheias respondem 404), admin vê todas com filtro por dono e paginação; `PUT /residencias/{id}/preferencias` com os 4 pesos (0 a 1, soma 1 com tolerância 0,001, 422 com mensagem clara); exclusão apaga em cascata equipamentos, simulações e histórico.
- Login, cadastro e perfil no Angular: sessão JWT no `sessionStorage` (restaurada via `/auth/eu` e encerrada ao expirar), interceptor que envia o token e volta ao login com `returnUrl` em 401, guards `autenticado` e `admin`, troca de nome/e-mail (com e-mail pendente e reenvio da confirmação) e de senha (que substitui o token), e botão Sair no layout.
- Verificação de e-mail, troca de e-mail pendente até a confirmação (com aviso ao endereço atual) e recuperação de senha com tokens de uso único presos ao endereço (só o hash no banco, link com `#token`), processada em segundo plano; versão das credenciais que derruba as sessões ao trocar senha ou e-mail; avisos por e-mail e limites de pedidos.
- Telas abertas de conta no Angular: confirmar e-mail, esqueci a senha e criar nova senha, com o token lido do fragmento do link e removido da barra de endereço e do histórico.
- Limite de tentativas: login (5 por e-mail+IP, 30 por e-mail e 50 por IP a cada 15 min; o acerto zera o e-mail) e cadastro (10 por IP por hora), com 429 e `Retry-After`. Reserva antes do argon2 (rajadas simultâneas não passam), e-mail normalizado (variantes Unicode e punycode somam juntas), IPv6 agrupado por /64, relógio do banco, contagem no PostgreSQL com HMAC no lugar do e-mail e do IP, e limpeza em lote sem disputa de locks. No máximo 4 hashes argon2 simultâneos por processo, com 503 rápido quando a fila enche.
- Gestão de usuários pelo admin (`/admin/usuarios`): lista paginada com busca e filtros, criação (inclusive de admins), edição parcial, promoção, ativação e exclusão, sempre mantendo ao menos um admin ativo (com trava contra corrida). Perfil próprio (`/usuarios/eu`): editar nome e e-mail e trocar a senha. Paginação padrão `Pagina[T]` para todas as listas.
- Serviço de e-mail transacional (padrão Adapter): SMTP (inclusive relay de SES, Brevo e Resend) e envio em memória para testes; modelos HTML e texto em português (boas-vindas, verificação, recuperação de senha, alertas) com Jinja2 e escape automático; guia de SPF, DKIM e DMARC em `docs/email.md`.
- Autenticação: cadastro de cliente, login OAuth2 com JWT, `/auth/eu`, senhas argon2id com política mínima, dependências `usuario_atual`/`exigir_admin` e `garantir_acesso` (cliente só vê o que é seu, com 404; admin vê tudo).
- Imagem Docker da interface: build do Angular em Node 24 e nginx sem root, com proxy de `/api` (DNS dinâmico, `X-Forwarded-*` à prova de falsificação), fallback da SPA, cabeçalhos de segurança (CSP só com `self`), gzip e cache imutável só para arquivos com hash.
- `docker-compose.yml` com banco, migração única, API e web endurecidos (sem privilégios extras, só leitura, logs com rotação) e `docker-compose.override.yml` de desenvolvimento com hot reload da API, Mailpit e pgAdmin opcional.
- Frontend Angular 22 com Angular Material 3: layout responsivo (barra superior, menu lateral que esconde itens de admin, atalho para o conteúdo), tema energia/água, `pt-BR`, `ApiService` que traduz erros RFC 7807, sessão com sinais, proxy de desenvolvimento, ESLint, Prettier e Vitest.
- Imagem Docker da API: multi-stage, base fixada por digest, dependências com hashes (`requirements-lock.txt`), usuário sem privilégios e código só leitura, `HEALTHCHECK` de liveness e entrypoint que migra (com advisory lock entre réplicas) e sobe o Uvicorn.
- Rota `/api/v1/health/live` (liveness sem banco) e Dependabot para a imagem base, dependências Python e Actions (sem versões maiores do Postgres e do TypeScript, que exigem migração planejada).
- Banco PostgreSQL: modelos SQLAlchemy 2 (usuário, residência, preferência, categoria, equipamento, simulação, recomendação e feedback) com CHECKs de escalas, medida conforme o recurso e chaves estrangeiras indexadas; Alembic com migração inicial e testes de integração (upgrade, downgrade, sincronia modelo × migração e constraints).
- Núcleo do agente em Python puro (`app/agente/`) com Facade, Strategy, Template Method, Factory Method e Chain of Responsibility; valores em `Decimal`, explicação do motivo de inelegibilidade e contribuição de cada critério; testes de regressão que reproduzem o agente original em R01–R10.
- Documentação de padrões de projeto, ADR 0001 (arquitetura em camadas) e diagrama de classes do núcleo.
- Pipeline de CI no GitHub Actions: pre-commit, backend (ruff, mypy, pytest com Postgres e cobertura), frontend (lint, testes e build) e build das imagens Docker, com filtro por pasta e job agregador `CI concluído`.
- Backend FastAPI: rota `/api/v1/health` com verificação do banco (timeout de conexão), Swagger em `/docs`, CORS restrito e erros no formato RFC 7807 preservando cabeçalhos.
- Configuração 12-factor validada na subida: perfis `dev`, `teste`, `staging` e `producao`; em staging/produção exige variáveis explícitas, senhas fortes e CORS sem localhost ou curinga.
- `.env.example` com todas as variáveis de ambiente.
- Processo de contribuição: `CONTRIBUTING.md`, Definição de Pronto, templates de issue e PR, `CODEOWNERS`.
- `pre-commit` com ruff, gitleaks, mypy, prettier, eslint e validação de Conventional Commits; validação do título do PR no CI; merge somente por squash.
- `.gitattributes` e `.editorconfig` padronizando fim de linha e formatação.
- Licença proprietária.
- `AGENTS.md`, README do produto e diagramas ER e de classes.

## [0.1.0] - 2026-11-15

### Adicionado
- Agente de terminal (`agente_energia.py`) do Trabalho 2 da disciplina UFSM01280: percepção, elegibilidade, utilidade ponderada, recomendações ordenadas e feedback.

[Não lançado]: https://github.com/Joloano/agente-recomendacao-economia/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Joloano/agente-recomendacao-economia/releases/tag/v0.1.0
