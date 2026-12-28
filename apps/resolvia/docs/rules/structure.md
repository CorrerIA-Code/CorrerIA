# ResolvIA: a estrutura

O que há em cada arquivo. O mapa com as funções de cada um é o `python3 tools/code_map.py resolvia`, na raiz (`python3 tools/code_map.py`). Os caminhos são a partir de `apps/resolvia/`. Entre parênteses, a versão em que a regra nasceu.

- `config.yaml`: versão (o único lugar onde ela é escrita) e opções do app
- `CHANGELOG.md`: o que mudou em cada versão (o HA mostra ao atualizar)
- `DOCS.md`: manual do usuário (aba Documentação no HA)
- `rootfs/app/server.js`: servidor (Node 24, o do Alpine; sem dependências: só módulos do Node): só liga as peças, na ordem, e abre a porta
- `rootfs/app/services/context.js`: cada peça aberta uma vez só (os dados, o Home Assistant, a IA); não importa quem depende dele. As que se falam entre si ficam no `services/wiring.js`
- `rootfs/app/routes/`: o que a tela e os outros apps pedem. Um pedido do WebSocket é um método com o nome dele (`"resolvia/versions/list"(id, type, msg)`, com a sessão no `this`), reunidos no `ROTAS` do `session.js`; os endereços HTTP estão no `daTela` do `http.js`
- `rootfs/app/shared/banco.js`: o banco SQLite: os documentos, as tabelas e as visões, a primeira abertura (os arquivos de antes), a cópia do dia; o mesmo nos apps em Node
- `rootfs/app/data/tabelas.js`: o que deste app vai para o banco: os documentos, o que vira tabela e as visões
- `rootfs/app/services/`: as regras: lists.js (as listas e o que o app põe por cima), recurring.js, house.js, points.js, alerts.js, snapshots.js (o retrato para os gráficos), copies.js (backups e fotos)
- `rootfs/app/data/` (store.js, data.js, restore.js, historico.js), `integrations/` (inventario.js, gerencia.js, placar.js, presence.js, o arquivo na pasta share), `ai/` (ai.js, chat.js e ferramentas.js, as ferramentas do CorrerIA), `reports/` e `helpers/`; o `helpers/version.js` é gerado pelo build a partir do config.yaml (não editar)
- `rootfs/app/www/`: interface já gerada (não editar à mão)
- `frontend/src/`: código da interface (Lit): `core/resolvia-panel.js` é o componente, e cada tela ou assunto é um mixin (`export const TodayScreen = (Base) => class extends Base { … }`) em `screens/` ou `components/`; `core/` tem as abas, o Voltar e as chaves guardadas, `api/` a ligação com o servidor, `helpers/` as contas, `styles/` o CSS por assunto, na ordem do `styles/index.js`; `core/salvar.js` é tudo o que grava, e `core/fila.js`, o que espera a conexão
- `rootfs/app/shared/` e `frontend/src/shared/`: cópias do `shared/` da raiz, feitas pelo `tools/sync_shared.py` (não editar aqui). O que o `shared/lit` precisa saber do app está no `core/app.js` e no `core/server-calls.js`
- `preview/resolvia-preview.html`: prévia gerada pelo build, abre sem servidor
- `dev/fake-ha.mjs`: Home Assistant simulado para desenvolver e testar
- `tests/`: testes (ver tests/README.md): tests/run.sh (unitários e integração), tests/e2e/run.sh (visuais)
- `tools/prints_readme.py`: refaz as telas do README (docs/*.png), com uma casa inventada

Os dados de cada tarefa (pontos, cômodo, equipamento) ficam no app, pela chave `taskKey` (nome sem acentos, minúsculo, espaços únicos), não no HA.
