# MemorIA: a estrutura

O que há em cada arquivo. O mapa com as funções de cada um é o `python3 tools/code_map.py memoria`, na raiz (`python3 tools/code_map.py`). Os caminhos são a partir de `apps/memoria/`. Entre parênteses, a versão em que a regra nasceu.

- `config.yaml`: versão e opções do app
- `CHANGELOG.md`: o que mudou em cada versão (o HA mostra ao atualizar)
- `DOCS.md`: manual do usuário (aba Documentação no HA)
- `rootfs/app/server.js`: servidor (Node 24, o do Alpine; sem dependências: só módulos do Node)
- `rootfs/app/lib/`: regras: store.js (dados), schedule.js (períodos, horários e o Agora), writing.js, report.js e pdf.js (Relatório), ferramentas.js e correria.js (CorrerIA), integracao.js (CronologIA)...
- `rootfs/app/shared/banco.js`: o banco SQLite: os documentos, as tabelas e as visões, a primeira abertura (os arquivos de antes), a cópia do dia; o mesmo nos apps em Node
- `rootfs/app/data/tabelas.js`: o que deste app vai para o banco: os documentos, as listas que viram tabelas e as visões
- `rootfs/app/www/`: interface já gerada (não editar à mão)
- `frontend/src/`: código da interface (Lit): memoria-app.js, salvar.js (escrever e salvar as folhas), folhas.js (a tela Folhas), styles.js e os arquivos iguais aos dos outros apps
- `preview/memoria-preview.html`: prévia gerada pelo build, abre sem servidor
- `dev/fake-ha.mjs`: Home Assistant simulado para desenvolver e testar
- `tests/`: testes (ver tests/README.md)
- `tools/prints_readme.py`: refaz as capturas do README (docs/*.png) pela prévia

Como rodar no computador: README.md, em **Desenvolvimento**.
