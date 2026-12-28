# ResolvIA: a estrutura

O que há em cada arquivo. O mapa com as funções de cada um é o `python3 tools/code_map.py resolvia`, na raiz (`python3 tools/code_map.py`). Os caminhos são a partir de `apps/resolvia/`. Entre parênteses, a versão em que a regra nasceu.

- `config.yaml`: versão (o único lugar onde ela é escrita) e opções do app
- `CHANGELOG.md`: o que mudou em cada versão (o HA mostra ao atualizar)
- `DOCS.md`: manual do usuário (aba Documentação no HA)
- `rootfs/app/server.js`: servidor (Node 24, o do Alpine; sem dependências: só módulos do Node)
- `rootfs/app/shared/banco.js`: o banco SQLite: os documentos, as tabelas e as visões, a primeira abertura (os arquivos de antes), a cópia do dia; o mesmo nos apps em Node
- `rootfs/app/data/tabelas.js`: o que deste app vai para o banco: os documentos, o que vira tabela e as visões
- `rootfs/app/lib/`: regras: store.js (dados por tarefa), ai.js, recurring.js, inventario.js, data.js/restore.js, correria.js (chave e arquivo do CorrerIA) e ferramentas.js (as ferramentas do CorrerIA)...; version.js é gerado pelo build a partir do config.yaml (não editar)
- `rootfs/app/www/`: interface já gerada (não editar à mão)
- `frontend/src/`: código da interface (Lit): resolvia-panel.js e os mixins salvar.js (tudo o que grava), fila.js (o que espera a conexão), rooms.js, suggest.js, points.js...
- `preview/resolvia-preview.html`: prévia gerada pelo build, abre sem servidor
- `dev/fake-ha.mjs`: Home Assistant simulado para desenvolver e testar
- `tests/`: testes (ver tests/README.md): tests/run.sh (unitários e integração), tests/e2e/run.sh (visuais)
- `tools/prints_readme.py`: refaz as telas do README (docs/*.png), com uma casa inventada

Os dados de cada tarefa (pontos, cômodo, equipamento) ficam no app, pela chave `taskKey` (nome sem acentos, minúsculo, espaços únicos), não no HA.
