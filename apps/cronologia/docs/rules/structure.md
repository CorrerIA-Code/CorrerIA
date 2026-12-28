# CronologIA: a estrutura

O que há em cada arquivo. O mapa com as funções de cada um é o `python3 tools/code_map.py cronologia`, na raiz (`python3 tools/code_map.py`). Os caminhos são a partir de `apps/cronologia/`. Entre parênteses, a versão em que a regra nasceu.

- `config.yaml`: versão e opções do app
- `CHANGELOG.md`: o que mudou em cada versão (o HA mostra ao atualizar)
- `DOCS.md`: manual do usuário (aba Documentação no HA)
- `rootfs/app/server.js`: servidor (Node 24, o do Alpine; sem dependências: só módulos do Node): só liga as peças, na ordem, e abre a porta
- `rootfs/app/services/context.js`: cada peça aberta uma vez só (os dados, o Home Assistant, a IA); não importa quem depende dele. As que se falam entre si ficam no `services/wiring.js`
- `rootfs/app/routes/`: o que a tela e os outros apps pedem. Um pedido do WebSocket é um método com o nome dele (`"cronologia/versions/list"(id, type, msg)`, com a sessão no `this`), reunidos no `ROTAS` do `session.js`; os endereços HTTP estão no `daTela` do `http.js`
- `rootfs/app/shared/banco.js`: o banco SQLite: os documentos, as tabelas e as visões, a primeira abertura (os arquivos de antes), a cópia do dia; o mesmo nos apps em Node
- `rootfs/app/data/tabelas.js`: o que deste app vai para o banco: os documentos, o que vira tabela e as visões
- `rootfs/app/services/`: as regras: home.js e kinds.js (os modelos e o que há para fazer hoje), calendars.js (os calendários e os eventos), swap-data.js (importar, restaurar, começar do zero), carros.js, preparos.js, sair.js…
- `rootfs/app/data/` (store.js, arquivos.js, os Anexos, historico.js, series.js e voltar.js, os eventos do app nos dados), `integrations/` (mirror.js, todos.js, memoria.js, gerencia.js, voos.js, presence.js), `ai/` (ai.js, chat.js e ferramentas.js, as ferramentas do CorrerIA), `reports/` e `helpers/` (repeticao.js, a RRULE em dias)
- `rootfs/app/www/`: interface já gerada (não editar à mão)
- `frontend/src/`: código da interface (Lit): `core/cronologia-app.js` é o componente, e cada tela ou assunto é um mixin (`export const TodayScreen = (Base) => class extends Base { … }`) em `screens/` ou `components/`; `core/` tem as abas, o Voltar e as chaves guardadas, `api/` a ligação com o servidor, `helpers/` as contas, `styles/` o CSS por assunto, na ordem do `styles/index.js`; `screens/now/painel.js` é a Tela cheia da Agora como o painel da casa, `components/whenpick.js`, o horário e a data no visual do app, e `components/offfold.js`, a seção dos inativos no fim, recolhida
- `rootfs/app/shared/` e `frontend/src/shared/`: cópias do `shared/` da raiz, feitas pelo `tools/sync_shared.py` (não editar aqui). O que o `shared/lit` precisa saber do app está no `core/app.js` e no `core/server-calls.js`
- `preview/cronologia-preview.html`: prévia gerada pelo build, abre sem servidor
- `dev/fake-ha.mjs`: Home Assistant simulado para desenvolver e testar
- `tests/`: testes (ver tests/README.md)

No `config.yaml`, `url` aponta para o repositório e `panel_admin: false` fica como está: a agenda é da casa toda (remédios, rotinas, contas, placar), então o painel aparece também para quem não é administrador do Home Assistant. Quem abre é conferido aqui, a cada pedido da tela e na ligação `/ws`, e nasce para a casa toda. Uma rota nova da tela entra no `daTela`, depois da barreira (`acesso.entrar`). O que é de administrador (adicionar calendários, integrações do HA) a própria tela leva ao HA, que pede a permissão.
