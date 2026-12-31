---
name: ai-standards
description: Use antes de mexer na IA de um app CorrerIA (Usar IA, Conversa, Falar, Memória da IA, Uso da IA, perguntas prontas, «Como faço para…?»), nas ferramentas do CorrerIA e do MCP, no WhatsApp, nas Rondas, na Central das chaves, no integracao.json ou correria.json, no que um app manda para outro, nos avisos no celular e nos sensores do Home Assistant. São os padrões de IA e o contrato dos apps com o CorrerIA.
---

# Padrões de IA e dos apps juntos

Duas regras valem para tudo daqui:

1. **O que a tela faz, uma ferramenta faz**, com as mesmas funções e as mesmas regras. Toda novidade é pensada para a tela, para a
   IA do app e para o CorrerIA. O que fica só na tela, de propósito, está escrito nas regras do app.
2. **Mudar um formato exige mudar os dois lados na mesma versão.** O outro app pode ser o de antes, pode estar fechado ou
   pode não existir: teste os três casos.

## Qual arquivo ler

Todos em `reference/`. Ache o item pelo nome (`grep -n -F "**Conversa**" .agents/skills/ai-standards/reference/*.md`) e leia só ele.

| Vai mexer em | Leia |
|---|---|
| Usar IA, a IA de cada uso, a guarda, Conversa, Falar, Memória da IA, Uso da IA, «Como faço para…?», Todos ou os que faltam | `ai.md` |
| O outro app fechado e a fila, o começo do `integracao.json`, avisos no celular, sensores | `between-apps.md` |
| O `correria.json`, as ferramentas, os nomes dos argumentos, arquivo numa ferramenta, Adicionar pelo CorrerIA, o painel, `recursos`, `indicadores` | `contract.md` |
| WhatsApp, a conversa da tela, o conector MCP, a casa, a pesquisa na internet, a Meta, as cores das pessoas, a voz do Home Assistant, as telas dentro do Claude | `contract-conversation.md` |
| Gemini Notebook, listas em planilha, e-mails do governo | `contract-google.md` |
| As Rondas | `contract-rounds.md` |
| O item vendido, a nota no e-mail, a resposta do `como_usar` | `contract-requests.md` |
| Um app usar o Claude, o Gemini ou o ChatGPT pelo CorrerIA (`central.json`, `/api/central/…`) | `contract-central.md` |
| O que um app grava e lê dos outros | `apps/<app>/docs/rules/integrations.md`, dos dois apps |

## Ferramenta nova, na ordem

1. Procure uma parecida no mesmo app: talvez falte só um argumento. Os nomes `de`, `ate`, `quem` são os mesmos em todos.
2. Escreva, em Python, em `assistant/` ou, onde ele não existe, em `ai/tools_<app>.py`; em Node, em `ai/tools.js` (no ResolvIA e no CronologIA, a definição no `ai/definitions.js` e o que ela faz no arquivo do assunto, como o `ai/score-tools.js`), chamando a função que a tela já usa. Diga se ela **grava** e se **apaga**.
3. O que está desligado no app some da ferramenta também. O que é de uma pessoa só não sai para outra.
4. Quem cria responde com o `id`; quem apaga tem o Desfazer.
5. A `agora` e as outras que o CorrerIA lê sozinho a cada minuto não contam como uso.
6. Um teste com a ferramenta e um com a opção desligada. Mudou o que um app lê do outro: os testes dos dois (a skill `testing`).

As regras curtas carregam sozinhas (`.agents/rules/ai.md`). Chaves, senhas e rotas: a skill `security`. O que se guarda: `data`.
Tela: `ui-standards`. Ao terminar: `testing` e `release`.
