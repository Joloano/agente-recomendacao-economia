# ADR 0008 — Home Assistant e Amazon Alexa como primeiras integrações de casa inteligente

- **Situação:** aceita
- **Data:** 2026-12-13
- **Issues:** #67, #69, #72, #85

## Contexto

Na evolução v2.0 (Casa inteligente), o agente passará a receber leituras reais de consumo e responder por voz e automações, mas há múltiplos ecossistemas no mercado (Home Assistant, Alexa, Google Home, Apple Siri/HomeKit).

## Decisão

Priorizar **Home Assistant** como primeiro hub local de dispositivos e leituras de energia/água e **Amazon Alexa** como primeira integração de assistente de voz (Custom Skill + Account Linking OAuth2), mantendo adaptadores desacoplados da camada de domínio para adicionar Google Home e Siri/Atalhos em seguida.

## Alternativas consideradas

- **Integrar diretamente APIs proprietárias de cada fabricante:** alta fragmentação e custo de manutenção.
- **Começar por Google Home ou HomeKit:** maior atrito de certificação e ecossistema fechado para prototipação e testes locais.

## Consequências

- ✅ Home Assistant cobre centenas de sensores locais com protocolo aberto e Alexa oferece SDK maduro para skills em português no Brasil.
- ⚠️ Requer camada de vinculação de contas OAuth2 e permissões granulares por residência antes da ativação em produção.
