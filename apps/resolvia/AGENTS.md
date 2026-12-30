# ResolvIA

As listas de tarefas da casa (as `todo.*` do Home Assistant ou as do site), com prazos, pontos, repetição, cômodos e equipamentos,
sugestões e leitura por IA.

> Os caminhos são a partir de `apps/resolvia/`; `shared/`, `site/`, `android/`, `tools/build.py`, `tools/test.py` e
> `tools/check.py` ficam na raiz. O que vale para os 8 apps (publicar, testar, a tela, os textos, os segredos) está no `AGENTS.md` da raiz e nas
> skills: aqui, só o que é deste. O que há em cada arquivo: `python3 tools/code_map.py resolvia`, na raiz.

## Como é feito

- **O servidor** é Node, só com os módulos dele: `rootfs/app/server.js` só liga as peças; as rotas estão em `rootfs/app/routes/` e as regras em `rootfs/app/services/` (o WebSocket é o `shared/node/ws.js`).
- **A tela** é Lit, em `frontend/src/`. O `rootfs/app/www/` e o `preview/` são gerados pelo `tools/build.py resolvia`: não se editam.
- **O que é de cada tarefa** (pontos, cômodo, equipamento) fica no app, pela chave `taskKey(...)`; o resto está na lista do Home Assistant.
- **Os dados** ficam no banco `/data/resolvia.db`, só pelo `shared/node/database.js`.
- **Quem abre**: a casa toda (`panel_admin: false`), porque cada pessoa vê as suas tarefas, conclui e ganha pontos. É conferido a cada
  pedido da tela e na ligação `/ws` (`shared/node/access.js`; na tela, `shared/lit/access.js`). **Uma rota nova da tela entra no `fromScreen`, depois da barreira**
  (`acesso.entrar`). O caminho para outro app, e o que só aparece aqui de lá, vai só para quem abre esse app (`abre`).
- **Só quem administra** cria lista no Home Assistant, importa, restaura e apaga tudo: o servidor recusa os outros (`ADMINS_ONLY`, com
  o `shared/node/admin-only.js`), e a tela esconde (`_administra()`).

## Rodar no computador

```
node dev/fake-ha.mjs     # o Home Assistant de mentira, na porta 8123
RESOLVIA_DEV=1 HA_WS_URL=ws://127.0.0.1:8123/api/websocket HA_REST_URL=http://127.0.0.1:8123/api HA_TOKEN=dev \
  DATA_DIR=/tmp/r/data SHARE_DIR=/tmp/r/share MEDIA_DIR=/tmp/r/media PORT=8099 node rootfs/app/server.js
```

Sem servidor: a prévia que o build faz em `preview/`. As capturas do README: `tools/readme_shots.py`.

## O que mais escapa aqui

- **Salvar espera o sim do servidor**: toda gravação passa pelo `frontend/src/core/save.js`. Sem conexão, a tarefa nova e a marca vão para a fila
  (`offline-queue.js`) e entram uma vez só.
- **Apagada a tarefa, sai tudo** o que o app guardava dela (`forgetTask…`), e o apagado fica em **Apagados** (`data/deleted.js`).
- **O que a cópia guarda é o que o Restaurar devolve**: uma coisa nova por tarefa ou por casa entra no `data/data.js`, no `data/restore.js` e no
  Começar do zero.
- **Nenhuma mensagem crua na tela**: o erro do servidor passa pelo `toScreen` (`integrations/error-phrase.js`).
- **Um nome para cada coisa**: é **tarefa**; **item**, só na lista de compras (o `shopping` da lista, no `core/lists.js`). A frase sai do `taskOrItem` e do `countOf` (`helpers/util.js`), que
  com listas dos dois tipos usam uma que serve para as duas.
- Os formatos com o CronologIA (`share/resolvia/integracao.json`, os eventos, os recados) mudam nos dois apps juntos.
- Um unitário nunca depende do relógio de verdade: passe a data ou use `mock.timers`.

## Vai mexer em quê → leia isto

| Em | Leia |
|---|---|
| Uma tela, uma janela, os Gráficos, o Relatório, o Agora | `docs/rules/ui.md` |
| Prazo, repetição, pontos, passos, consertos, Dividir, Quando chegar em | `docs/rules/tasks.md` |
| CronologIA, InventarIA, MemorIA, GerencIA, CorrerIA, endereços que abrem uma janela | `docs/rules/integrations.md` |
| O banco, o Exportar, o Restaurar, a fila sem conexão | `docs/rules/data.md` |
| Onde fica cada coisa | `docs/technical/structure.md`, na raiz, e o `python3 tools/code_map.py resolvia [palavra]` |
| Os testes | `tests/README.md` e a skill `testing` |
