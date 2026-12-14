# Diagramas

## Diagrama ER (PostgreSQL)

Implementado em `backend/app/modelos/` e na migração inicial. Todas as tabelas (exceto
`feedback`, que é imutável) têm `criado_em` e `atualizado_em` com fuso horário.

```mermaid
erDiagram
    USUARIO ||--o{ RESIDENCIA : "possui (CASCADE)"
    RESIDENCIA ||--o| PREFERENCIA : define
    RESIDENCIA ||--o{ EQUIPAMENTO : contem
    CATEGORIA ||--o{ EQUIPAMENTO : "classifica (mesmo recurso)"
    RESIDENCIA ||--o{ SIMULACAO : executa
    SIMULACAO ||--o{ RECOMENDACAO : gera
    EQUIPAMENTO ||--o{ RECOMENDACAO : "origina (sem exclusão física)"
    RECOMENDACAO ||--o| FEEDBACK : recebe
    USUARIO |o--o{ FEEDBACK : "registra (SET NULL)"
    USUARIO ||--o{ TOKEN_CONTA : "recebe (CASCADE)"

    USUARIO {
        uuid id PK
        string nome
        string email UK "sempre minúsculo"
        string senha_hash
        enum papel "admin | cliente (padrão)"
        boolean ativo "padrão true"
        timestamp email_verificado_em "nulo até confirmar"
        string email_pendente "troca pedida, à espera de confirmação"
        int versao_credenciais "sobe na troca de senha/e-mail; derruba tokens antigos"
    }
    TOKEN_CONTA {
        uuid id PK
        uuid usuario_id FK
        enum finalidade "verificacao_email | recuperacao_senha | reversao_email"
        string token_hash UK "SHA-256; o token nunca é gravado"
        string email_alvo "endereço para o qual o link foi enviado"
        timestamp expira_em
        timestamp usado_em "uso único"
    }
    RESIDENCIA {
        uuid id PK
        uuid usuario_id FK
        string nome
        int numero_moradores "> 0"
        decimal meta_energia_kwh_dia
        decimal meta_agua_litros_dia
        decimal tarifa_energia_rs_kwh "> 0"
        decimal tarifa_agua_rs_m3 "> 0"
        string perfil_morador "opcional"
    }
    PREFERENCIA {
        uuid id PK
        uuid residencia_id FK,UK
        decimal peso_economia "0 a 1"
        decimal peso_conforto "0 a 1"
        decimal peso_flexibilidade "0 a 1"
        decimal peso_baixo_esforco "0 a 1 (soma 1 no domínio)"
    }
    CATEGORIA {
        uuid id PK
        string nome "UK com recurso"
        enum recurso "energia | agua"
        string descricao_acao
        timestamp arquivada_em "nulo enquanto ativa"
    }
    EQUIPAMENTO {
        uuid id PK
        uuid residencia_id FK
        uuid categoria_id FK "FK composta com recurso"
        string nome
        enum recurso "energia | agua"
        decimal potencia_kw "obrigatória se energia"
        decimal vazao_litros_min "obrigatória se agua"
        decimal horas_uso_diario "0 a 24"
        decimal consumo_diario_estimado
        boolean reducao_uso
        enum essencialidade "essencial | importante | nao_essencial"
        int impacto_conforto_1a5
        int flexibilidade_1a5
        int esforco_1a5
        decimal economia_potencial
        timestamp removido_em "soft delete"
    }
    SIMULACAO {
        uuid id PK
        uuid residencia_id FK "uma ativa por residência"
        enum recurso "energia | agua | ambos"
        decimal consumo_inicial_energia "conforme recurso"
        decimal consumo_estimado_energia
        decimal consumo_inicial_agua "conforme recurso"
        decimal consumo_estimado_agua
        enum status "ativa | encerrada"
        timestamp encerrada_em "só se encerrada"
    }
    RECOMENDACAO {
        uuid id PK
        uuid residencia_id "amarra simulação e equipamento"
        uuid simulacao_id FK "UK com equipamento e com posição"
        uuid equipamento_id FK
        decimal nota_economia
        decimal nota_conforto
        decimal nota_flexibilidade
        decimal nota_baixo_esforco
        decimal utilidade
        int posicao "> 0"
        enum status "pendente | aceita | rejeitada"
    }
    FEEDBACK {
        uuid id PK
        uuid recomendacao_id FK,UK
        uuid usuario_id FK "anulável"
        enum resposta "aceitar | rejeitar"
        decimal consumo_antes ">= 0"
        decimal consumo_depois ">= 0"
        timestamp registrado_em
    }
```

**Tabela auxiliar** (sem relacionamentos): `tentativa_acesso (id, acao, chave, momento)` guarda,
por no máximo a janela do limite, um HMAC do e-mail ou do IP de cada tentativa de login ou cadastro
(#137). Nunca guarda o valor em claro. `token_revogado (id, jti, expira_em, revogado_em)` guarda os
identificadores de JWTs encerrados em `POST /api/v1/auth/sair` até a expiração (#149).

**Integridade garantida pelo banco**

- `equipamento (categoria_id, recurso) → categoria (id, recurso)`: a categoria é do mesmo recurso.
- `recomendacao (simulacao_id, residencia_id)` e `(equipamento_id, residencia_id)`: a simulação e
  o equipamento pertencem à mesma residência.
- Equipamento com recomendações não pode ser apagado; use `removido_em`. A FK é adiável, então a
  cascata que apaga a residência inteira funciona e a recusa acontece ao confirmar a transação.
- Tarifas de energia (R$/kWh) e de água (R$/m³) são estritamente positivas; metas são ≥ 0.
- `DELETE /api/v1/residencias/{id}` é exclusão definitiva: o banco apaga em cascata a preferência,
  os equipamentos (inclusive os com `removido_em`), as simulações, as recomendações e os feedbacks
  da residência. Não há soft delete de residência: o histórico só faz sentido junto da casa.
- Excluir o usuário dono apaga as residências e todo o histórico delas (direito de eliminação). Se a
  conta de quem respondeu um feedback for excluída, o feedback fica com `usuario_id` nulo.
- A posição é única por simulação; a constraint é adiável, para a reordenação trocar posições na
  mesma transação.

**Regras da API de equipamentos e categorias (#31)**

- `DELETE /api/v1/residencias/{id}/equipamentos/{eq}` é sempre **exclusão lógica**: grava
  `removido_em` e o equipamento some da listagem e da leitura (404), mas recomendações e simulações
  antigas continuam apontando para ele. O acesso é o da residência (cliente só as suas; admin todas).
- `consumo_diario_estimado` é calculado no backend (`app/agente/consumo.py`): energia
  `potencia_kw × horas` (kWh/dia); água `vazao_litros_min × 60 × horas` (litros/dia). A economia
  potencial não pode passar do consumo. Ao trocar de recurso no PATCH, a medida antiga é limpa e a `categoria_id` do novo recurso é obrigatória.
- Categoria (`/api/v1/admin/categorias`, só admin; leitura em `/api/v1/categorias`) usada por
  qualquer equipamento, mesmo removido, não pode ser excluída nem trocar de recurso (409).

**Regras da API de simulações, recomendações e feedback (#34)**

- `POST /api/v1/residencias/{id}/simulacoes` inicia uma simulação (`energia`, `agua` ou `ambos`)
  usando os equipamentos ativos da residência e os pesos de preferência (ou `0,25` equilibrados se
  não definidos). O índice parcial garante no máximo uma simulação ativa por residência (409). Se
  não houver recomendações elegíveis, a simulação já nasce `encerrada`.
- `GET /api/v1/simulacoes/{id}` e `GET /api/v1/simulacoes/{id}/recomendacoes` devolvem o placar
  (aceitas, rejeitadas, pendentes), as notas 1–5, a utilidade e a economia diária e mensal (30 dias)
  na unidade do recurso e em R$. `GET /api/v1/residencias/{id}/simulacoes` lista o histórico paginado.
- `POST /api/v1/recomendacoes/{id}/feedback` trava a simulação e a recomendação (`SELECT … FOR UPDATE`),
  recusa feedback repetido ou simulação encerrada com 409, atualiza o consumo estimado pelo núcleo
  do agente, persiste `Feedback` e encerra automaticamente quando não restam pendentes.
- `POST /api/v1/simulacoes/{id}/encerrar` encerra a simulação ativa com o resumo diário e mensal (409 se já encerrada).

## Diagrama de classes (backend Python)

```mermaid
classDiagram
    direction LR

    class Usuario {
        +UUID id
        +str nome
        +str email
        +str senha_hash
        +Papel papel
        +bool ativo
    }
    class Residencia {
        +UUID id
        +int numero_moradores
        +Decimal meta_energia_kwh_dia
        +Decimal meta_agua_litros_dia
        +Decimal tarifa_energia
        +Decimal tarifa_agua
    }
    class Preferencia {
        +Decimal peso_economia
        +Decimal peso_conforto
        +Decimal peso_flexibilidade
        +Decimal peso_baixo_esforco
        +validar_soma() bool
    }
    class Equipamento {
        +UUID id
        +str nome
        +Recurso recurso
        +Decimal consumo_diario_estimado
        +Decimal economia_potencial
        +eh_elegivel() bool
    }
    class Simulacao {
        +UUID id
        +Recurso recurso
        +Decimal consumo_estimado_energia
        +Decimal consumo_estimado_agua
        +StatusSimulacao status
        +aplicar_feedback(Recomendacao, Resposta)
    }
    class Recomendacao {
        +Notas notas
        +Decimal utilidade
        +StatusRecomendacao status
    }
    class Feedback {
        +Resposta resposta
        +Decimal consumo_antes
        +Decimal consumo_depois
    }

    class AgenteRecomendador {
        -EstrategiaRecurso[] estrategias
        +perceber(Residencia) Percepcao
        +recomendar(Simulacao) Recomendacao[]
        +registrar_feedback(Recomendacao, Resposta) Simulacao
    }
    class EstrategiaRecurso {
        <<abstract>>
        +recurso Recurso
        +elegiveis(Equipamento[]) Equipamento[]
        +calcular_notas(Equipamento, Decimal) Notas
        +descricao_acao(Equipamento) str
    }
    class EstrategiaEnergia
    class EstrategiaAgua
    class CalculadoraUtilidade {
        +calcular(Notas, Preferencia) Decimal
        +ordenar(Recomendacao[]) Recomendacao[]
    }

    class UsuarioService
    class ServicoEquipamentos {
        +criar(Usuario, residencia_id, dados) Equipamento
        +excluir(Usuario, residencia_id, id) soft_delete
    }
    class ServicoCategorias
    class ServicoSimulacoes
    class AuthService {
        +autenticar(email, senha) Token
        +exigir_admin(Usuario)
    }

    Usuario "1" --> "*" Residencia
    Residencia "1" *-- "1" Preferencia
    Residencia "1" *-- "*" Equipamento
    Residencia "1" --> "*" Simulacao
    Simulacao "1" *-- "*" Recomendacao
    Recomendacao "*" --> "1" Equipamento
    Recomendacao "1" --> "0..1" Feedback

    EstrategiaRecurso <|-- EstrategiaEnergia
    EstrategiaRecurso <|-- EstrategiaAgua
    AgenteRecomendador o-- EstrategiaRecurso
    AgenteRecomendador --> CalculadoraUtilidade
    ServicoSimulacoes --> AgenteRecomendador
    UsuarioService --> AuthService
    ServicoEquipamentos --> Equipamento
    ServicoEquipamentos --> Categoria
    ServicoCategorias --> Categoria
```

## Núcleo do agente (`app/agente/`, implementado)

Padrões em [padroes-de-projeto.md](padroes-de-projeto.md).

```mermaid
classDiagram
    direction LR

    class AgenteRecomendador {
        <<Facade>>
        +perceber(oportunidades) EstadoSimulacao
        +recomendar(oportunidades, pesos, estado) Recomendacao[]
        +responder(estado, oportunidade, resposta) RegistroFeedback
        +explicar_inelegibilidade(oportunidade) str
    }
    class FabricaEstrategia {
        <<Registry imutável>>
        +recursos frozenset~Recurso~
        +com(estrategias) FabricaEstrategia
        +para(recurso, calculadora) EstrategiaRecurso
    }
    class EstrategiaRecurso {
        <<abstract · Strategy / Template Method>>
        +recurso Recurso
        +recomendar(oportunidades, pesos, pendentes) Recomendacao[]
        +elegiveis(oportunidades) Oportunidade[]
        +motivo_inelegivel(oportunidade) str
        +descricao_acao(oportunidade)* str
    }
    class EstrategiaEnergia
    class EstrategiaAgua
    class RegraElegibilidade {
        <<abstract · Chain of Responsibility>>
        +encadear(proxima) RegraElegibilidade
        +avaliar(oportunidade) str
        #_reprovar(oportunidade)* str
    }
    class RegraReducaoUso
    class RegraEconomiaPositiva
    class RegraNaoEssencial
    class RegraConfortoMaximo
    class CalculadoraUtilidade {
        +notas(oportunidade, maior_economia) Notas
        +contribuicoes(notas, pesos) dict
        +utilidade(contribuicoes) Decimal
        +ordenar(recomendacoes) Recomendacao[]
    }
    class EstadoSimulacao {
        +consumo_inicial dict~Recurso, Decimal~
        +consumo_estimado dict~Recurso, Decimal~
        +pendentes set
        +registrar(oportunidade, resposta) RegistroFeedback
    }
    class Oportunidade {
        <<value object>>
    }
    class Pesos {
        <<value object>>
    }
    class Recomendacao {
        <<value object>>
    }

    AgenteRecomendador --> FabricaEstrategia
    AgenteRecomendador o-- EstrategiaRecurso
    AgenteRecomendador --> EstadoSimulacao
    AgenteRecomendador --> CalculadoraUtilidade
    FabricaEstrategia ..> EstrategiaRecurso : cria
    EstrategiaRecurso <|-- EstrategiaEnergia
    EstrategiaRecurso <|-- EstrategiaAgua
    EstrategiaRecurso --> RegraElegibilidade
    EstrategiaRecurso --> CalculadoraUtilidade
    RegraElegibilidade <|-- RegraReducaoUso
    RegraElegibilidade <|-- RegraEconomiaPositiva
    RegraElegibilidade <|-- RegraNaoEssencial
    RegraElegibilidade <|-- RegraConfortoMaximo
    RegraElegibilidade --> RegraElegibilidade : próxima
    EstrategiaRecurso ..> Recomendacao : produz
    Recomendacao --> Oportunidade
    CalculadoraUtilidade ..> Pesos
```
