# CronologIA

A agenda da família, com modelos (remédio, conta, rotina da casa, manutenção), o placar de recompensas, a Tela cheia da casa e a leitura
por IA.

> Os caminhos são a partir de `apps/cronologia/`; `shared/`, `site/`, `android/`, `tools/build.py`, `tools/test.py` e
> `tools/check.py` ficam na raiz. O que vale para os 8 apps (publicar, testar, a tela, os textos, os segredos) está no `AGENTS.md` da raiz e nas
> skills: aqui, só o que é deste. O que há em cada arquivo: `python3 tools/code_map.py cronologia`, na raiz.

## Como é feito

- **O servidor** é Node, só com os módulos dele: `rootfs/app/server.js` só liga as peças; as rotas estão em `rootfs/app/routes/` e as regras em `rootfs/app/services/` (o WebSocket é o `shared/node/ws.js`).
- **A tela** é Lit, em componentes e mixins de `frontend/src/`. O `rootfs/app/www/` e o `preview/` são gerados pelo
  `tools/build.py cronologia`: não se editam.
- **Os eventos** moram no calendário (do Home Assistant, do site ou do Google), com a marca do app na descrição (`parseKind`,
  `services/kinds.js`). O resto fica no banco `/data/cronologia.db`, só pelo `shared/node/database.js`.
- **Quem abre**: a casa toda (`panel_admin: false`), porque a agenda é de todos. É conferido a cada pedido da tela e na ligação `/ws`
  (`shared/node/access.js`; na tela, `shared/lit/access.js`). **Uma rota nova da tela entra no `daTela`, depois da barreira** (`acesso.entrar`).
- **O que é de administrador**: importar, restaurar, apagar tudo e a chave dos voos (`SO_QUEM_ADMINISTRA`, no `routes/session.js`). Para adicionar
  calendários e integrações do Home Assistant, a tela leva até ele, que pede a permissão.

## Rodar no computador

```
TZ=America/Sao_Paulo node dev/fake-ha.mjs     # o Home Assistant de mentira, na porta 8123 (as variações, FAKE_*, no começo do arquivo)
CRONOLOGIA_DEV=1 HA_WS_URL=ws://127.0.0.1:8123/api/websocket HA_REST_URL=http://127.0.0.1:8123/api HA_TOKEN=dev TZ=America/Sao_Paulo \
  DATA_DIR=/tmp/cr/data SHARE_DIR=/tmp/cr/share MEDIA_DIR=/tmp/cr/media PORT=8099 node rootfs/app/server.js
```

Sem servidor: a prévia que o build faz em `preview/`. As capturas do README: `tools/readme_shots.py`.

## O que mais escapa aqui

- **O uid não é para sempre**: no Google, toda mudança cria o evento novo e apaga o de antes. O que se guarda por evento precisa seguir a troca
  (`docs/rules/data.md`).
- **A pessoa, não o calendário nem o aparelho**: a tela pergunta **De quem**, e os avisos vão para os celulares ligados à pessoa.
- **Janela só fecha e só diz «salvo» depois de gravar**: `if ((await this._saveAppPrefs({…})) === false) return;`.
- **No servidor, nada de `toLocale…` nem de `Intl`**: o Node do app só tem o inglês.
- **O que é de outro app, só para quem o abre**: o índice do Agora é um só para a casa, e a tela tira o que a pessoa não pode ver.
- **Pets são pessoas sem celular**: só aparecem em remédios, e o aviso vai para quem cuida.
- O MemorIA, o ResolvIA, o EconomIA, o GerencIA, o InventarIA, o OdisseIA e o CorrerIA leem o `share/cronologia/integracao.json`: um campo muda
  aqui e lá na mesma versão.
- Nos visuais, a ordem das rotinas depende da hora: calcule o esperado a partir dela.

## Vai mexer em quê → leia isto

| Em | Leia |
|---|---|
| Uma tela, uma janela, os Gráficos, o Relatório, a cor da pessoa | `docs/rules/ui.md` |
| A Tela cheia (o painel da casa), aqui ou dentro do CorrerIA | `docs/rules/fullscreen.md` |
| Rotina, remédio, conta, vacina, medida, documento, alergia, mala, carro, placar, revezar | `docs/rules/routines-and-health.md` |
| O que um app manda ao outro, o CorrerIA, os recados, os endereços | `docs/rules/integrations.md` |
| O banco, os Anexos, o backup, os Apagados, o uid | `docs/rules/data.md` |
| Onde fica cada coisa | `docs/technical/structure.md`, na raiz, e o `python3 tools/code_map.py cronologia [palavra]` |
| Os testes | `tests/README.md` e a skill `testing` |
