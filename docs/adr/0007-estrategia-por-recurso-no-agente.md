# ADR 0007 — Estratégia por recurso no núcleo do agente

- **Situação:** aceita
- **Data:** 2026-12-13
- **Issues:** #27, #32, #85

## Contexto

O agente precisa recomendar ações para energia elétrica (`kWh/dia`, `R$/kWh`) e água (`litros/dia`, `R$/m³`), isoladamente ou na mesma simulação (`ambos`), sem misturar grandezas físicas incompatíveis.

## Decisão

Modelar cada recurso como uma `EstrategiaRecurso` imutável registrada em `FABRICA_PADRAO` (Strategy + Template Method). As regras de elegibilidade e os pesos dos critérios são compartilhados, mas a nota de economia (`1 + 4 × economia / maior_economia_elegivel`) é normalizada **dentro de cada recurso**, e a conversão financeira (`valor_economia_rs`) respeita a unidade da tarifa de cada estratégia (`kWh` vs `m³ = 1000 L`).

## Alternativas consideradas

- **Normalizar economia somando unidades brutas:** fisicamente incorreto, pois litros dominariam kWh.
- **Normalizar apenas pelo valor em R$ na nota do agente:** quebra a paridade com o algoritmo original de energia quando há apenas um recurso e mistura tarifa com potencial físico.

## Consequências

- ✅ Paridade exata com o agente original de energia, comparação justa entre recursos em escala 1–5 e extensão simples para novos recursos.
- ⚠️ Exige normalização agrupada por recurso antes da ordenação global.
