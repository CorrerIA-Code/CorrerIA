# MemorIA: a estrutura

O que há em cada arquivo. O mapa com as funções de cada um é o `python3 tools/code_map.py memoria`, na raiz (`python3 tools/code_map.py`). Os caminhos são a partir de `apps/memoria/`. Entre parênteses, a versão em que a regra nasceu.

- `config.yaml`: versão e opções do app
- `CHANGELOG.md`: o que mudou em cada versão (o HA mostra ao atualizar)
- `DOCS.md`: manual do usuário (aba Documentação no HA)
- `rootfs/app/server.js`: servidor (Node 24, o do Alpine; sem dependências: só módulos do Node): só liga as peças, na ordem, e abre a porta
- `rootfs/app/services/context.js`: cada peça aberta uma vez só (os dados, o Home Assistant, a IA); não importa quem depende dele. As que se falam entre si ficam no `services/wiring.js`
- `rootfs/app/routes/`: o que a tela e os outros apps pedem. Um pedido do WebSocket é um método com o nome dele (`"memoria/versions/list"(id, type, msg)`, com a sessão no `this`), reunidos no `ROTAS` do `session.js`; os endereços HTTP estão no `daTela` do `http.js`
- `rootfs/app/services/`: as regras: schedule.js (períodos, horários e o Agora), cardapio.js, graficos.js, people.js (o que cada pessoa vê), settings.js
- `rootfs/app/data/` (store.js, gravacoes.js, historico.js), `integrations/` (integracao.js, o CronologIA, inventario.js, notebook.js), `ai/` (ai.js, chat.js e ferramentas.js, as ferramentas do CorrerIA), `reports/` (report.js) e `helpers/` (writing.js e format.js, também usados pela tela)
- `rootfs/app/shared/banco.js`: o banco SQLite: os documentos, as tabelas e as visões, a primeira abertura (os arquivos de antes), a cópia do dia; o mesmo nos apps em Node
- `rootfs/app/data/tabelas.js`: o que deste app vai para o banco: os documentos, as listas que viram tabelas e as visões
- `rootfs/app/www/`: interface já gerada (não editar à mão)
- `frontend/src/`: código da interface (Lit): `core/memoria-app.js` é o componente, e cada tela ou assunto é um mixin (`export const TodayScreen = (Base) => class extends Base { … }`) em `screens/` ou `components/`; `core/` tem as abas, o Voltar e as chaves guardadas, `api/` a ligação com o servidor, `helpers/` as contas, `styles/` o CSS por assunto, na ordem do `styles/index.js`; `core/salvar.js` escreve e salva as folhas
- `rootfs/app/shared/` e `frontend/src/shared/`: cópias do `shared/` da raiz, feitas pelo `tools/sync_shared.py` (não editar aqui). O que o `shared/lit` precisa saber do app está no `core/app.js` e no `core/server-calls.js`
- `preview/memoria-preview.html`: prévia gerada pelo build, abre sem servidor
- `dev/fake-ha.mjs`: Home Assistant simulado para desenvolver e testar
- `tests/`: testes (ver tests/README.md)
- `tools/prints_readme.py`: refaz as capturas do README (docs/*.png) pela prévia

Como rodar no computador: README.md, em **Desenvolvimento**.
