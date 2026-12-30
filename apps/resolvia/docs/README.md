# <img src="icons/code.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;ResolvIA: para quem mexe no código

Comece pelo [AGENTS.md](../AGENTS.md) e pelas [regras de cada assunto](rules/). O mapa dos arquivos: `python3 tools/code_map.py resolvia`, na raiz. O que o app faz, para quem usa, está no [manual](../DOCS.md), montado a partir de [docs/topics](../../../docs/README.md). As imagens desta pasta são as do [README](../README.md).

## <img src="icons/code.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Desenvolvimento

Como trabalhar no projeto (checklist de cada mudança, a versão, escrita só em `config.yaml`, testes, arquivos em comum com os outros apps e como eles conversam): [AGENTS.md](../AGENTS.md). Os testes: [tests/README.md](../tests/README.md).

```bash
python3 ../../tools/build.py resolvia            # monta a tela e a prévia
node dev/fake-ha.mjs                             # HA falso em :8123 (token "dev")
RESOLVIA_DEV=1 HA_WS_URL=ws://127.0.0.1:8123/api/websocket HA_TOKEN=dev DATA_DIR=./.data \
  node rootfs/app/server.js             # abre em http://127.0.0.1:8099
```

Com `RESOLVIA_DAY_MS=4000` (só em modo dev) um "dia" de repetição dura 4 segundos, para testar. O HA falso também simula duas IAs (`ai_task.google_ai_task`, que lê fotos, e `ai_task.ollama_ai_task`, só texto); use `MEDIA_DIR` igual a `FAKE_MEDIA_DIR` para testar a leitura de fotos, ou `FAKE_HA_NO_AI=1` para testar sem IA.

As telas do README (`docs/*.png`) saem de `python3 tools/readme_shots.py` (Python com Playwright), que sobe o HA falso, um InventarIA de mentira e o app em portas livres, com uma casa inventada.
