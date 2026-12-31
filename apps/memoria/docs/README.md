# <img src="icons/code.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;MemorIA: para quem mexe no código

Comece pelo [AGENTS.md](../AGENTS.md) e pelas [regras de cada assunto](rules/). O mapa dos arquivos: `python3 tools/code_map.py memoria`, na raiz. O que o app faz, para quem usa, está no [manual](../DOCS.md), montado a partir de [docs/topics](../../../docs/README.md). As imagens desta pasta são as do [README](../README.md).

## <img src="icons/code.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Desenvolvimento

```bash
python3 ../../tools/build.py memoria             # monta a tela e a prévia
node dev/fake-ha.mjs                             # HA falso em :8123 (token "dev")
MEMORIA_DEV=1 HA_WS_URL=ws://127.0.0.1:8123/api/websocket HA_REST_URL=http://127.0.0.1:8123/api \
  HA_TOKEN=dev DATA_DIR=./.data MEDIA_DIR=./.data/media SHARE_DIR=./.data/share node rootfs/app/server.js
                                                 # abre em http://127.0.0.1:8099
```

Testes: `tests/run.sh` (o servidor, com `node:test`; `--cobertura` mede a cobertura) e `tests/e2e/run.sh` (as conferências visuais na prévia, com Playwright), descritos em [tests/README.md](../tests/README.md). O GitHub roda todos a cada push. A versão fica só no `config.yaml`: o build a leva para o servidor e para a prévia.

Os arquivos iguais aos dos outros apps ficam no `shared/` da raiz do repositório e são copiados para `frontend/src/shared/` e `rootfs/app/shared/` pelo `tools/sync_shared.py`.

O HA falso simula duas IAs (`ai_task.google_ai_task`, que lê fotos, e `ai_task.ollama_ai_task`, só texto) e recebe o `sensor.memoria_agora`; use `FAKE_MEDIA_DIR` igual a `MEDIA_DIR` para testar a leitura de fotos, ou `FAKE_HA_NO_AI=1` para testar sem IA. A prévia (o `.html` que o build põe em `preview/`) abre direto no navegador, sem servidor.

## <img src="icons/handshake.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Como os apps conversam

- **CorrerIA → MemorIA** (o contrato é o mesmo para todos os apps da família; `contract.md`, na skill `ai-standards`): com **Mais › Configurações › Integrações › CorrerIA** ligado (desligado por padrão, sem depender do Usar IA), o app grava `share/memoria/correria.json` (`app: "memoria"`, `nome`, `assunto`, `url`, `ip_url`, `chave`, `versao`, `ferramentas`, `gravado_em`; permissão 600, gravado de uma vez; chave própria em `/data/correria.key`; `MEMORIA_URL_INTERNA` troca o `url`) e responde, com `Authorization: Bearer <chave>`, em `GET /api/integracao/ferramentas` → `{instrucoes, ferramentas: [{nome, titulo, descricao, entrada (JSON Schema), grava, apaga}]}` e `POST` `{nome, argumentos, pessoa, cliente}` → `{texto}` (400 `{erro}` dizendo o que vale; 404 ferramenta desconhecida; 401 desligado ou chave errada). As ferramentas (`rootfs/app/ai/tools.js`): `resumo`, `buscar`, `ler_bloco`, `ler_folha`, `nova_folha`, `acrescentar`, `editar_folha`, `adicionar_link`, `apagar_folha`, `novo_bloco`, `editar_bloco` (também `de` e `arquivado`) e `nova_categoria`; os blocos arquivados ficam fora do `resumo` e do `buscar` sem `arquivados: true`, e as folhas deles não mudam; o `agora` do `resumo` é o da `pessoa` (os blocos dela e os de todos); gravam pelas mesmas funções da tela (`data/store.js` e as regras de `helpers/writing.js`, usadas também pela interface) e avisam todas as telas pelo WebSocket. Desligado, o arquivo some. O último uso (`cliente` e quando) fica em `/data/correria-uso.json` e aparece no cartão.
