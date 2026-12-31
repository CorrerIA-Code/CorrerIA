# <img src="../docs/icons/clipboard-check.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;Testes do MemorIA

- `npm test` ou `tests/run.sh` (na raiz): o servidor (`rootfs/app`: dados, categorias, de quem é e arquivados, o Agora e o sensor, relatório e PDF, exportação, as ferramentas do CorrerIA em `tests/tools.test.mjs`; as caixas de marcar e o texto delas no PDF em `tests/checkboxes.test.mjs`; o Agora de agora em diante, o Fica no Agora, as marcas do Agora e os trechos para o CronologIA em `tests/now.test.mjs`; duas pessoas na mesma folha em `tests/merge.test.mjs`; o que se escreve, sem conexão ou com a folha apagada no meio, em `tests/save.test.mjs`; procurar por palavras em `tests/search-apps.test.mjs`; o Filtros e as telas sem folha dos Gráficos e do Relatório em `tests/charts-report.test.mjs`; a folha comprida, contando o que a tela desenha, mede e copia, em `tests/long-page.test.mjs`; os avisos em `tests/screen-notices.test.mjs`; quem administra o Home Assistant em `tests/admin-only.test.mjs`) e, em `tests/server.test.mjs`, o servidor de verdade com o Home Assistant simulado (também a rota `/api/integracao/ferramentas`, o arquivo `share/memoria/correria.json`, a rota `/api/integracao/agora` com o `share/memoria/integracao.json` e as pessoas da casa, Ana e Beto, com a pessoa de cada login) e em `tests/admin-server.test.mjs` (Ana administra e Beto não: importar, restaurar e apagar tudo; os dados que não abriram no Relatório; o Home Assistant que não responde, com o `FAKE_HA_FAIL` do `dev/fake-ha.mjs`), com `node:test`, sem instalar nada. Nunca dependem do relógio real.
- `tests/version.test.mjs`: a versão só no `config.yaml`; o build a escreve no `helpers/version.js` e na prévia.
- `tests/database.test.mjs`: o banco SQLite (`shared/database.js`; o mesmo nos apps em Node): a primeira abertura, gravar, ler, o banco estragado, o que sumiu, a cópia do dia e o programa morto em cada passo. `tests/memoria-database.test.mjs`: as tabelas e as visões daqui e o Baixar banco de dados.
- `tests/new-page-window.test.mjs`: a janela Nova folha (Escrever, Colar, Falar, o que a IA leu, o Continuar). `tests/local-data.test.mjs`: o que a aba Dados tem só aqui (importar, trazer de volta, restaurar, as versões de uma folha).
- As telas de verdade sem navegador, com o caderno do servidor do outro lado (`tests/_notebook.mjs`): `block-window`, `block-place` e `time-choice` (a janela do bloco), `categories-screen`, `page-options` (o ⋯ da folha), `now-screen` (o Agora), `page-turn` e `open-notebook` (virar a folha e o caderno em duas páginas), `writing-bar` (escrever), `back-button` (as abas e o Voltar) e `server-events` (o que muda em outro aparelho).
- `tests/usage.test.mjs`: o Uso da IA (`shared/usage.js`, o mesmo do ResolvIA).
- Conferências visuais na prévia (`preview/memoria-preview.html`, sem servidor), em Python + Playwright
  (`pip install playwright && playwright install chromium`). Gere a prévia antes (`cd frontend && npm run build`):

| Arquivo | O que confere |
|---|---|
| `tests/scroll_check.py` | Opções › Modo de ver: Caderno ou Rolar (as folhas uma embaixo da outra, a tela rola, o toque abre a folha ali, a Nova folha, o Agora) |
| `tests/days_check.py` | Os prazos da casa: Parado depois de e Receitas do que vence em, no Ajustes do bloco, e Parar sozinha depois de, no Gravar conversa |
| `tests/record_check.py` | Gravar conversa com um microfone de mentira: a chave no Falar, a janela, a faixa em todas as telas, a rede que cai, os cartões do Agora e O que fazer com a janela de outro app (inventada) |
| `tests/recipe_check.py` | a Receita da internet: a chave em Opções, o passo da Nova folha, o erro no campo, a Revisar folha com a foto ao lado e a folha com a foto embaixo do nome |
| `tests/photo_check.py` | a foto dentro da folha (pôr, abrir, Tirar com o Desfazer, a que falta) e o Procurar nas fotos: a chave, o Ler as de antes, a descrição embaixo da foto, o Corrigir e a busca |
| `tests/wifi_check.py` | o Wi-Fi da visita (a linha no ⋯, a janela, o QR Code lido de volta da foto da tela, a senha escondida, Tirar e apagar com Desfazer, o caderno aberto, o Rolar e a Tela cheia) e o Ligar e o WhatsApp ao lado do telefone, na folha e na Conversa (precisa do `node`) |
| `tests/database_check.py` | Dados › Exportar › Banco de dados (SQLite), só para quem administra, e o cartão de quando os dados não passaram para o banco |
| `tests/more_check.py` | Mais em menu, Configurações em abas, Voltar, ‹ Mais e arrastar; tema Sistema e Cor do dia |
| `tests/now_check.py` | Agora: folha com horário de quem é dono, Nada com horário (sem bloco qualquer) e de quem são os blocos com horário; os botões das escolhas do mesmo tamanho; o nome do bloco com a largura toda, sem quebrar palavra |
| `tests/find_check.py` | Folhas: as folhas da mais nova para a mais antiga, o Procurar em qualquer ordem (também pelo nome do bloco), De quem é, Categoria, Incluir arquivados, as muitas folhas que entram ao rolar e o Voltar no mesmo lugar; em Blocos, em Lista: Selecionar (e segurar o dedo), Todos e Nenhum, Alterar a categoria e de quem é de dois blocos com Manter de início, Desfazer, o Voltar sai; Nova com Novo bloco |
| `tests/weather_check.py` | Fica no Agora (1 h no ⋯ da folha: até quando no alto, depois Nada agora com os próximos para espiar, e não a janta até a manhã) e as caixas marcadas no Agora só para aquela vez (a folha não muda, em Blocos aparece como está, no dia seguinte começa limpa) |
| `tests/order_check.py` | A fileira do alto do Agora: o horário de agora primeiro e os dois próximos (depois da meia-noite também), com o relógio da página acertado pelo teste; espiar não muda a ordem; o dia inteiro em Blocos › Seu dia |
| `tests/archive_check.py` | Arquivar bloco: fora da estante, do Agora, da Nova e do Buscar (Incluir arquivados, e então depois dos outros), Arquivados no fim de Blocos, Desfazer e Desarquivar |
| `tests/owner_check.py` | De quem é: Todos ou uma pessoa da casa (ou o nome escrito, sem as pessoas), o Agora e o Seu dia de quem usa, "de Beto" na estante; o filtro De quem em Blocos e no Buscar |
| `tests/options_check.py` | Mais › Configurações › Opções › Blocos: Usar categorias e Controle por pessoa (ligados de início), o que some com cada um desligado e volta ao ligar |
| `tests/view_check.py` | Blocos em blocos ou em lista: a escolha rápida no alto, a lista, o filtro de categoria nela e a escolha guardada |
| `tests/categories_check.py` | Mais › Categorias, a categoria no bloco (com Nova ali mesmo) e o filtro em Blocos |
| `tests/correria_check.py` | Mais › Configurações › Integrações › CorrerIA: desligado por padrão, sem depender do Usar IA, e quem usou por último |
| `tests/conversation_check.py` | Falar (com um microfone simulado) e Conversar com a IA, a chave Usar IA e o microfone sem https |
| `tests/boxes_check.py` | Caixa de marcar e Pronto no alto da folha (sem os Emojis, 1.21.0): a linha vira item e deixa de ser, Enter faz o próximo item e acaba a lista; escrevendo, o Pronto no lugar do número e um toque sai da escrita; fora da escrita, um toque marca como feito (riscado) e desmarca, salvo; 390 e 320 px, claro e escuro |
| `tests/fields_check.py` | os campos de texto que aumentam e guardam o tamanho no aparelho (`text-areas.js`, igual em todos os apps; a folha do caderno e a Conversa ficam de fora) e o Verificar de novo na largura do cartão no celular (250 px no computador) |
| `tests/links_check.py` | links nas folhas: etiquetas, abrir fora, tocar no texto para escrever, Adicionar link e Buscar |
| `tests/report_check.py` | Mais › Relatório pelo servidor (sobe o `dev/fake-ha.mjs` e o servidor com a casa inventada de `tests/fixtures/home.mjs`): cabeçalho, os números e os gráficos dos Gráficos, o Filtros com a Categoria e o Bloco, escolhas guardadas, Baixar PDF, Voltar e a casa sem folhas |
| `tests/notebook_check.py` | Mandar ao Gemini Notebook (1.106.0) nas Opções do Ajustes do bloco, com um estado do CorrerIA inventado pela página: escondido sem o CorrerIA ou sem conexão (e no Novo bloco), o botão, os status (na fila, enviado, erro em vermelho, já estava igual), a chave «Mandar de novo quando mudar» desligada de início e salva no bloco, e some ao desconectar; 390 px claro e escuro e 1280 px |
| `tests/charts_check.py` | Mais › Gráficos (1.104.0), com blocos velhos inventados postos pela página: o Filtros igual ao de Folhas, os 3 números (o ruim em vermelho; nenhuma palavra partida, nenhum vão), as telas sem folha, a ordem dos gráficos, Abrir e Arquivar num bloco parado, Mudar e Tirar o horário (com Desfazer), o calendário do hábito, o item velho que abre a folha, o diário parado e o Quem escreve juntando dados; 390 e 320 px, claro e escuro, e 1280 px |
| `tests/about_check.py` | Mais › Sobre (o mesmo dos outros apps) e a versão igual em todos os lugares |
| `tests/sections_check.py` | o padrão da família (1.23.0): ícone em cada título de tela, janela, opção, campo e botão; sem linha entre as opções; a IA e o CorrerIA num quadro embaixo da chave; a seta nas abas que não cabem; cada seção contrai e expande, guardado no aparelho; 390 e 320 px, claro e escuro |
| `tests/selects_check.py` | as caixas de seleção no visual do app (`frontend/src/shared/select-sheet.js`) |
| `tests/times_check.py` | os horários no visual do app, sem o relógio do celular nem AM/PM: Períodos do dia numa caixa igual às outras (de meia em meia hora), Horário exato e Escolher horário (a hora e depois os minutos), o X e o Voltar; nenhum campo nativo de hora ou data nem `<datalist>` nas telas; 390 e 320 px, claro e escuro |
| `tests/group_by_check.py` | Blocos › Agrupar (Categoria, De quem é, Horário, Nenhum; Capas ou Lista), os grupos que fecham, o Filtros e o Procurar de Blocos, as duas colunas no computador |
| `tests/heights_check.py` | uma altura só, 50 px: botões, campos, caixas de seleção e escolhas em botões, nas Configurações e no Adicionar, no celular e no computador |
| `tests/shortcut_check.py` | Mais › Configurações › Opções › Atalho no celular: o caminho do painel com Copiar e os passos do app do Home Assistant |
| `tests/block_check.py` | a tela do bloco não rola (a folha ocupa o que sobra), também no computador, em várias alturas de janela; os campos do Novo bloco e do Ajustes do bloco que fecham pelo título, com o escolhido ao lado |
| `tests/full_screen_check.py` | a Tela cheia: o botão só no Agora (1.74.2), a folha só para ler, a barra de baixo escondida com o Sair, o Esc, as setas que passam as folhas e o Agora da casa |
| `tests/two_screens_check.py` | nada do que se escreve se perde (1.119.0): duas telas no servidor de verdade (sobe o `dev/fake-ha.mjs` e o servidor), as caixas e o texto ao mesmo tempo, a folha e o bloco apagados no outro aparelho, o Desfazer, a conexão que cai com o app aberto e fechado, e um texto maior que uma folha |
| `tests/filters_check.py` | a busca e os filtros de Blocos e de Folhas (1.119.0): a casa sem nenhum bloco, os títulos do Filtros, a categoria inativa, os filtros que não deixam nada, o Seu dia com a busca e os filtros, as palavras separadas e nenhuma tela com o nome de uma categoria com o Usar categorias desligado |
| `tests/pages_check.py` | o caderno aberto numa tela larga: a folha nas duas páginas, escrever nas duas, as setas e o Backspace atravessando a espiral |
| `tests/formatting_check.py` | a barra de escrever: Caixa de marcar, Negrito, Cor, Emoji e Pronto; o negrito e a cor numa parte do texto; a folha que volta ao tamanho depois do teclado |
| `tests/window_check.py` | o Adicionar pelo CorrerIA (1.74.0): o `?novo=<tipo>&janela=1` num quadro da mesma origem, só a janela de cadastro, os avisos pronto, salvo e fechou, e a ordem fechar |
| `tests/pencil_check.py` | o lápis (Editar bloco) em cada caderno e em cada linha da Lista e do Buscar: abre o Ajustes do bloco sem abrir o bloco |
| `tests/sidebar_check.py` | a barra lateral do computador (1000 px ou mais): o Adicionar, as telas, os blocos com o Procurar e a versão; sem ela na Tela cheia e abaixo de 1000 px |
| `tests/measures_check.py` | as medidas da 1.119.0: as capas do mesmo tamanho com o nome inteiro, nenhuma linha de escolhas com vão (o botão que sobra ocupa a linha), os alvos do dedo, os 18 px entre os cartões do Agora, o papel do Rolar e os códigos do negrito e da cor só com o cursor neles |
| `tests/new_page_check.py` | a Nova folha não perde o texto (1.119.0): a pergunta ao fechar com algo colado ou corrigido, a mensagem grande demais para a IA, a maior que uma folha, e os vãos do Revisar folha |
| `tests/ha_theme_check.py` | o fundo e os cartões do tema do Home Assistant (`ha-theme.js`, igual em todos os apps), no claro e no escuro, também mudando com o app aberto; o Começar do zero só para quem administra |
| `tests/access_check.py` | Opções › Quem abre este módulo: Todos da casa e Só alguns, o cadeado de quem administra, o Desfazer, só para quem administra, e o `/bloco/<id>` que não existe mais (as regras em `tests/access.test.mjs` e `tests/access-screen.test.mjs`, iguais nos três apps em Node; o servidor em `tests/who-can-open.test.mjs`) |
| `tests/how_to_use_check.py` | «Como faço para…?»: a tela da resposta com o Abrir, que leva ao cartão certo, e todo caminho escrito no manual aberto um por um. A busca no manual está em `tests/manual.test.mjs`, o Abrir em `tests/open-path.test.mjs` (iguais nos três apps em Node) e a Conversa em `tests/how-to-use.test.mjs` |
| `tests/site-apps.test.mjs` | 1.143.0, igual nos três apps em Node; a lista de apps do site do CorrerIA, com a página do site em volta e sem ela. |

Cada uma aceita a pasta das capturas: `python3 tests/more_check.py /tmp/capturas`. Todas: `tests/e2e/run.sh` (ou só algumas:
`tests/e2e/run.sh arquivar mais`; as capturas em `$MEMORIA_SHOTS`) ou `tests/looks.sh [pasta]`, que servem a prévia por http
numa porta livre (`MEMORIA_PREVIEW_URL`): aberta como arquivo (file://), o Chromium mais novo nem sempre guarda a escolha
da tela (localStorage) depois de recarregar.

Um clique ou uma leitura que não acha o que procura desiste em 8 s (o `set_default_timeout(8000)` de cada página ou contexto; o padrão do Playwright é 30 s). No GitHub, as conferências rodam em 3 máquinas ao mesmo tempo: `E2E_PARTE=k E2E_PARTES=n tests/e2e/run.sh` roda uma a cada n, a partir da k-ésima.

## <img src="../docs/icons/circle-check.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Cobertura

`npm run test:coverage` (o GitHub roda a cada push) ou `tests/run.sh --cobertura`: a cobertura de linhas, caminhos (ramos) e
funções do servidor (`rootfs/app`) e dos arquivos da tela que os testes carregam (`frontend/src`), pela do próprio
Node (`--experimental-test-coverage`, sem instalar nada), com o mínimo de 95% em cada uma (o PADROES.md, «Toda mudança»):
abaixo disso, o GitHub reprova. No Linux, o servidor de verdade do `server.test.mjs` entra junto (ele sai pelo SIGTERM e grava
a cobertura dele); no Windows, o kill mata sem gravar e o `server.js` fica fora da conta. Em 2/12/2026, no Linux: 99,1% das
linhas, 96,0% dos caminhos e 98,5% das funções (sem o servidor, 99,8 · 97,5 · 98,9). `ha.test.mjs`, `ws.test.mjs` e
`voice.test.mjs` são os do ResolvIA (os arquivos são iguais; ao mudar lá, copie). O `memoria-app.js` e o `styles.js` não
entram (nenhum teste de Node os carrega): as conferências visuais acima passam por todas as telas.

Toda mudança ou correção vem com o teste dela. Dados de exemplo sempre inventados (Ana, Beto).

O que a tela tem igual nos três apps em Lit é testado uma vez, em `shared/testing/node/` (a cópia vem para `tests/`): a câmera e as fotos (`camera`), o Falar (`falar`), os cartões da IA (`ia-cartoes`), a aba Dados (`dados-tela`), a moldura (`moldura`), o Voltar do celular (`navegacao`), os cartões e os campos que fecham (`dobras`), a ligação com o servidor (`ligacao`), a mudança de repositório (`mudanca`), os backups e as Versões anteriores (`arquivos-de-copia`) e o nome colado na borda do botão (`semcorte-borda`). Os que montam a tela usam o `tests/_screen.mjs`: `with_(Mixin)` dá uma tela com o servidor respondendo pelo nome do pedido, e `pedidos` diz o que foi mandado a ele.

Um teste que lê o código como texto importa o `readFileSync` (e o `readdirSync`) do `tests/_source.mjs`, e não do `node:fs`: ele junta, pela lista do `tests/_source.json`, os arquivos de uma tela ou de um servidor dividido por assunto. Ao dividir um arquivo ou levar uma parte para o `shared/`, atualize essa lista.
