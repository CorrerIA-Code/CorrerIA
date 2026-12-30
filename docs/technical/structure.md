# <img src="../../apps/correria/docs/icons/folder.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;As pastas de um app

O que é cada pasta, igual em todos os apps. O que há em cada arquivo e onde está cada função, na raiz:

```
python3 tools/code_map.py                     as pastas, com o tamanho de cada app
python3 tools/code_map.py <app>               os arquivos, com o que cada um faz
python3 tools/code_map.py <app> <palavra>     só o que tem a palavra no nome ou na frase, com a linha
python3 tools/code_map.py shared              a parte comum e quem usa cada arquivo
```

## <img src="../../apps/correria/docs/icons/folder.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Na pasta do app

| Caminho | O que é |
|---|---|
| `config.yaml` | a versão, as opções e as portas que o Home Assistant lê |
| `Dockerfile`, `apparmor.txt` | a imagem e o que ela pode abrir |
| `CHANGELOG.md`, `DOCS.md` | o que mudou e o manual (montado de `docs/topics/`) |
| `AGENTS.md`, `docs/rules/` | as regras só deste app |
| `dev/` | roda o app no computador, com o que é de fora de mentira |
| `tools/` | as capturas do README, a cobertura, as listas geradas |
| `tests/`, `tests/e2e/` | os do servidor e da tela, e os visuais; o `tests/README.md` diz o que cada um cobre |

## <img src="../../apps/correria/docs/icons/server.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O servidor

Em Python (CorrerIA, GerencIA, InventarIA, EconomIA, OdisseIA), em `app/`; em Node (ResolvIA, CronologIA, MemorIA), em `rootfs/app/`.

| Pasta | O que mora ali |
|---|---|
| `server.py`, `server.js` | abre a porta e liga as peças; onde não há `routes`, também recebe os pedidos |
| `routes` | recebe o pedido, confere quem pode e chama a regra |
| `services` | as regras do negócio, um assunto por arquivo |
| `data` | o que se guarda: os documentos do banco, o Exportar, o Importar, o backup e as Versões |
| `integrations` | o Home Assistant, os outros apps, os avisos, os sensores e os sites de fora |
| `ai` | os pedidos à IA, a Conversa, a guarda, o uso e as ferramentas |
| `assistant` | as ferramentas do CorrerIA por assunto: a lista em `definitions.py` e o que cada uma faz |
| `reports` | o Relatório, os gráficos dele e o PDF |
| `helpers` | contas de texto, data e número, sem saber do app |
| `shared` | cópias de `shared/python` ou `shared/node`: não se editam |
| `tables` | cópias de `shared/tables`, as tabelas que mudam por decisão de fora (do governo ou dos bancos); a original e o robô que cuida delas: `tools/tables/robot/README.md` |
| `www`, `web` | a tela já montada: só o `index.html`, os ícones e as letras são daqui |

Em Python, o `settings.py` tem as constantes e as variáveis de ambiente. As peças abertas uma vez só ficam no `context.py` (CorrerIA), no `state.py`
(EconomIA) e no `services/context.js` (Node), que não importa quem depende dele; as que se falam entre si, no `services/wiring.js`.

Só de um app: `board` (CorrerIA: os quadros), `flyers`, `matching`, `search` e `stores` (EconomIA: os folhetos, o casamento do item com o produto, a
busca e as lojas) e `chrome/`, ao lado do `app/` (CorrerIA: o Chrome virtual, com o `Dockerfile.amd64`).

Uma classe grande do servidor em Node é montada de partes, um assunto por arquivo, como uma tela (`export const ScoreTools = (Base) => class extends Base { … }`):
as ferramentas do CorrerIA no ResolvIA e no CronologIA (`ai/tools.js`, com a lista em `ai/definitions.js`) e a casa do CronologIA (`services/home.js`).

Nos apps em Node, um pedido do WebSocket é um método com o nome dele (`"resolvia/versions/list"(id, type, msg)`, com a sessão no `this`), reunidos no
`ROUTE_LIST` do `routes/session.js`; os endereços HTTP da tela estão no `fromScreen` do `routes/http.js`, depois da barreira de quem abre. O que vai para o
banco está no `data/tables.js`.

## <img src="../../apps/correria/docs/icons/monitor.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A tela

Em Lit nos oito: em `web/` nos cinco apps em Python (o [screens-lit.md](screens-lit.md)) e em `frontend/src/` nos três em Node.

| Pasta | O que mora ali |
|---|---|
| `core` | o começo, o estado, o desenhar, os cliques, as abas, o Voltar e o que grava |
| `api` | os pedidos ao servidor e o servidor imitado da prévia |
| `screens` | uma tela ou um assunto por arquivo |
| `components` | o que se repete em mais de uma tela |
| `helpers` | formatar, somar, comparar |
| `styles` | o CSS por assunto |
| `markup` | os pedaços do HTML (só o EconomIA) |
| `shared` | cópias de `shared/web`, `shared/web/parts`, `shared/lit` ou `shared/browser` (o que é igual nas oito telas): não se editam |

Em Lit, o componente do app está em `core/`, e cada tela é um mixin (`export const TodayScreen = (Base) => class extends Base { … }`). O que o
`shared/lit` precisa saber do app está no `core/app.js` e no `core/server-calls.js`; a ordem do CSS, no `styles/index.js`.

A página é o `page.html` (em `web/` ou em `frontend/`). No lugar do `{{opening}}` entra a logo do módulo, animada, que fica no meio da tela até ele
abrir: o que é igual em todos mora em `shared/opening`, e o desenho e o movimento de cada um, no `opening.html` ao lado da página.

O que o `tools/build.py` monta (a página, a tela junta, as prévias em `preview/`, a página do EconomIA em `page/`) não vai para o git. A fonte da prévia é o
`frontend/preview/` (Lit), o `preview/preview.js` (InventarIA) e o `tools/build_preview.py` (GerencIA).
