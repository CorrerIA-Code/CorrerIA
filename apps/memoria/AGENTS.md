# MemorIA

Blocos de anotações em forma de caderno: blocos que abrem sozinhos num período do dia ou num horário, folhas com horário próprio (trechos),
categorias, de quem é cada bloco, arquivar, Relatório em PDF, leitura por IA, Falar e Conversar.

> Os caminhos são a partir de `apps/memoria/`; `shared/`, `site/`, `android/`, `tools/build.py`, `tools/test.py` e
> `tools/check.py` ficam na raiz. O que vale para os 8 apps (publicar, testar, a tela, os textos, os segredos) está no `AGENTS.md` da raiz e nas
> skills: aqui, só o que é deste. O que há em cada arquivo: `python3 tools/code_map.py memoria`, na raiz.

## Como é feito

- **O servidor** é Node, só com os módulos dele: `rootfs/app/server.js` só liga as peças; as rotas estão em `rootfs/app/routes/` e as regras em `rootfs/app/services/`.
- **A tela** é Lit, em `frontend/src/`. O `rootfs/app/www/` e o `preview/` são gerados pelo `tools/build.py memoria`: não se editam.
- **A prévia usa a mesma tela**, com o servidor imitado em `frontend/preview/mock-api.js`: se a mudança depende do servidor, imite lá também, porque
  os testes da tela rodam nela.
- **Os dados** ficam no banco `/data/memoria.db`, só pelo `shared/node/database.js`.
- **Quem abre**: a casa toda (`panel_admin: false`), conferido a cada pedido da tela e na ligação `/ws` (`shared/node/access.js`; na tela, `shared/lit/access.js`).
  **Uma rota nova da tela entra no `daTela`, depois da barreira** (`acesso.entrar`); o caminho para outro app vai pelo `daPessoa`.
- **Só quem administra** importa, restaura e apaga tudo (`soQuemAdministra`; na tela, `_administra`).

## Rodar no computador

```
node dev/fake-ha.mjs     # o Home Assistant de mentira, na porta 8123
MEMORIA_DEV=1 HA_WS_URL=ws://127.0.0.1:8123/api/websocket HA_REST_URL=http://127.0.0.1:8123/api HA_TOKEN=dev \
  DATA_DIR=/tmp/m/data SHARE_DIR=/tmp/m/share PORT=8099 node rootfs/app/server.js
```

Sem servidor: a prévia que o build faz em `preview/`. As capturas do README: `tools/readme_shots.py`.

## O que mais escapa aqui

- **O que se escreve numa folha nunca se perde**: tudo passa pelo `frontend/src/core/save.js` (`SalvarMixin`).
- **Só eu vejo**: o bloco com `so` só existe para aquele login. O que a tela pede usa `vistos(store.data, uid)`; uma lista, busca, ferramenta ou
  relatório novo também.
- **A senha do Wi-Fi é segredo da casa**: fica no `data.wifi`, e quem mostra ou manda o texto de uma folha para fora tira a marca dela e a das fotos.
- **Apagar** passa sempre pelo `store.deletePage` e pelo `store.deleteBlock`, que guardam a cópia.
- **Uma folha comprida não trava a tela**: o editor escondido atrás dela não quebra linha.
- **Chave nova que liga uma parte do app** entra nas três listas que a escondem do CorrerIA e da Conversa (`docs/rules/integrations.md`).
- Todo endereço que vem de fora abre pelo `integrations/web-page.js`.
- Aqui não há aviso no celular: o Quem recebe e o Testar no meu celular não existem.

## Vai mexer em quê → leia isto

| Em | Leia |
|---|---|
| Uma tela, uma janela, o Agora, a Tela cheia, os Gráficos, o Relatório | `docs/rules/ui.md` |
| O que entra numa folha: foto, Wi-Fi, telefone, receita, gravação, Só eu vejo, categorias | `docs/rules/notes.md` |
| CronologIA, ResolvIA, EconomIA (compras), CorrerIA, Gemini Notebook, ferramentas | `docs/rules/integrations.md` |
| O banco, o que se grava ao escrever, os Apagados | `docs/rules/data.md` |
| Onde fica cada coisa | `docs/technical/structure.md`, na raiz, e o `python3 tools/code_map.py memoria [palavra]` |
| Os testes | `tests/README.md` e a skill `testing` |
