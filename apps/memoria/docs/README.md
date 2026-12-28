# MemorIA: para quem mexe no código

Comece pelo [AGENTS.md](../AGENTS.md) e pelas [regras de cada assunto](rules/). O mapa dos arquivos: `python3 tools/code_map.py memoria`, na raiz. O que o app faz, para quem usa, está no [manual](../DOCS.md), montado a partir de [docs/topics](../../../docs/README.md). As imagens desta pasta são as do [README](../README.md).

## Desenvolvimento

```bash
cd frontend && npm install && npm run build      # gera rootfs/app/www/memoria.js
node dev/fake-ha.mjs                             # HA falso em :8123 (token "dev")
MEMORIA_DEV=1 HA_WS_URL=ws://127.0.0.1:8123/api/websocket HA_REST_URL=http://127.0.0.1:8123/api \
  HA_TOKEN=dev DATA_DIR=./.data MEDIA_DIR=./.data/media SHARE_DIR=./.data/share node rootfs/app/server.js
                                                 # abre em http://127.0.0.1:8099
```

Testes: `tests/run.sh` (o servidor, com `node:test`; `--cobertura` mede a cobertura) e `tests/e2e/run.sh` (as conferências visuais na prévia, com Playwright), descritos em [tests/README.md](../tests/README.md). O GitHub roda todos a cada push. A versão fica só no `config.yaml`: o build a leva para o servidor e para a prévia.

Arquivos iguais aos dos outros apps da família (ao mudar um, mude nos outros): `frontend/src/selectsheet.js`, `about.js`, `look.js`, `swipe.js`, `voice.js` e `chat.js` (os do ResolvIA e do CronologIA) e `rootfs/app/lib/ws.js`, `ha.js` e `voice.js` (os de `lib/` do ResolvIA). O `lib/pdf.js` é o do ResolvIA, com o nome do app como opção.

O HA falso simula duas IAs (`ai_task.google_ai_task`, que lê fotos, e `ai_task.ollama_ai_task`, só texto) e recebe o `sensor.memoria_agora`; use `FAKE_MEDIA_DIR` igual a `MEDIA_DIR` para testar a leitura de fotos, ou `FAKE_HA_NO_AI=1` para testar sem IA. A prévia (`preview/memoria-preview.html`) abre direto no navegador, sem servidor.

## Como os apps conversam

- **CorrerIA → MemorIA** (o contrato é o mesmo para todos os apps da família; ver o AGENTS.md do `correria-ha`): com **Mais › Configurações › Integrações › CorrerIA** ligado (desligado por padrão, sem depender do Usar IA), o app grava `share/memoria/correria.json` (`app: "memoria"`, `nome`, `assunto`, `url`, `ip_url`, `chave`, `versao`, `ferramentas`, `gravado_em`; permissão 600, gravado de uma vez; chave própria em `/data/correria.key`; `MEMORIA_URL_INTERNA` troca o `url`) e responde, com `Authorization: Bearer <chave>`, em `GET /api/integracao/ferramentas` → `{instrucoes, ferramentas: [{nome, titulo, descricao, entrada (JSON Schema), grava, apaga}]}` e `POST` `{nome, argumentos, pessoa, cliente}` → `{texto}` (400 `{erro}` dizendo o que vale; 404 ferramenta desconhecida; 401 desligado ou chave errada). As ferramentas (`rootfs/app/lib/ferramentas.js`): `resumo`, `buscar`, `ler_bloco`, `ler_folha`, `nova_folha`, `acrescentar`, `editar_folha`, `adicionar_link`, `apagar_folha`, `novo_bloco`, `editar_bloco` (também `de` e `arquivado`) e `nova_categoria`; os blocos arquivados ficam fora do `resumo` e do `buscar` sem `arquivados: true`, e as folhas deles não mudam; o `agora` do `resumo` é o da `pessoa` (os blocos dela e os de todos); gravam pelas mesmas funções da tela (`lib/store.js` e as regras de `lib/writing.js`, usadas também pela interface) e avisam todas as telas pelo WebSocket. Desligado, o arquivo some. O último uso (`cliente` e quando) fica em `/data/correria-uso.json` e aparece no cartão.
