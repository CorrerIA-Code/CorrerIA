# CronologIA: a estrutura

O que há em cada arquivo. O mapa com as funções de cada um é o `python3 tools/code_map.py cronologia`, na raiz (`python3 tools/code_map.py`). Os caminhos são a partir de `apps/cronologia/`. Entre parênteses, a versão em que a regra nasceu.

- `config.yaml`: versão e opções do app
- `CHANGELOG.md`: o que mudou em cada versão (o HA mostra ao atualizar)
- `DOCS.md`: manual do usuário (aba Documentação no HA)
- `rootfs/app/server.js`: servidor (Node 24, o do Alpine; sem dependências: só módulos do Node)
- `rootfs/app/shared/banco.js`: o banco SQLite: os documentos, as tabelas e as visões, a primeira abertura (os arquivos de antes), a cópia do dia; o mesmo nos apps em Node
- `rootfs/app/data/tabelas.js`: o que deste app vai para o banco: os documentos, o que vira tabela e as visões
- `rootfs/app/lib/`: regras: kinds.js (modelos e a tela Agora), home.js, store.js, mirror.js, todos.js, ferramentas.js e correria.js (CorrerIA), arquivos.js (os Anexos), historico.js (o histórico dos gráficos), repeticao.js (a RRULE em dias), series.js e voltar.js (os eventos do app nos dados), longe.js (a manutenção de anos)...
- `rootfs/app/www/`: interface já gerada (não editar à mão)
- `frontend/src/`: código da interface (Lit, sem framework além disso); painel.js: a Tela cheia da Agora como o painel da casa (A seguir, Depois, Tarefas do dia, o placar, a folha do MemorIA); whenpick.js: horário e data no visual do app; offfold.js: a seção dos inativos no fim, recolhida; outro.js: o Outro de toda escolha de tempo (o número e a unidade, ou o De e o Até); mudou.js: duas pessoas no mesmo evento; coluna-tempo.js: a coluna do tempo da Tela cheia em linhas inteiras
- `preview/cronologia-preview.html`: prévia gerada pelo build, abre sem servidor
- `dev/fake-ha.mjs`: Home Assistant simulado para desenvolver e testar
- `tests/`: testes (ver tests/README.md)

No `config.yaml`, `url` aponta para o repositório e `panel_admin: false` fica como está: a agenda é da casa toda (remédios, rotinas, contas, placar), então o painel aparece também para quem não é administrador do Home Assistant. Quem abre é conferido aqui, a cada pedido da tela e na ligação `/ws`, e nasce para a casa toda. Uma rota nova da tela entra no `daTela`, depois da barreira (`acesso.entrar`). O que é de administrador (adicionar calendários, integrações do HA) a própria tela leva ao HA, que pede a permissão.
