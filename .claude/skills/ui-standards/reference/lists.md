# O alto das listas

A busca, os Filtros, o Agrupar por, o Selecionar, a ordem e o que abre e fecha. As medidas estão em `measures.md`, nesta pasta.

## O alto das listas

**O alto das listas** (o Buscar e toda tela com uma lista)

- Embaixo da busca, um embaixo do outro e sem vão entre eles, o **Filtros** e o **Agrupar por**, dentro de um cartão: o fundo, a borda e os cantos dos cartões do app, com o respiro de dentro deles; um cartão só para
  os dois (ou para o que houver), e o que eles mostram abertos (os botões dos filtros e as escolhas) fica dentro dele.
  O **Ver como** (Capas ou Lista), onde houver, vem embaixo do **Agrupar por**, na linha dele, também no computador.
  Cada um é uma linha que fecha e abre num toque, com o ícone pequeno (18 px) na cor do app, o nome em 15 px, peso 500,
  na cor do texto e, no fim, a seta. Fechado, «· o escolhido» ao lado do nome, em cinza, numa linha só: o que não cabe
  termina em «…». Aberto, o conteúdo logo abaixo, e 8 px até a linha seguinte. Na primeira vez, os dois fechados no celular e
  abertos no computador; depois, o aparelho lembra. Dentro do Filtros,
  cada grupo (o Período, a Categoria, o Cômodo, De quem) tem o título de um grupo dentro do cartão (o ícone e o nome) e
  os botões de escolha com o ícone de cada opção ou o pontinho da cor; o mesmo assunto tem o mesmo ícone no campo da janela, no filtro e no Agrupar por.
- **Agrupar por**: fora dos Filtros; as escolhas numa barra só, do mesmo tamanho (com o ícone; sem ele onde não cabe); de
  início, a escolha que mais ajuda naquela tela (um **Nenhum**, onde houver, fica por último). Só aparece com duas
  escolhas ou mais: com uma só, os grupos dela ficam, sem o
  bloco. Com qualquer número de itens, mesmo um.
- **Nova coisa no fim da lista**: o
  **Adicionar** do meio sabe onde está ("o sistema precisa ser inteligente"): numa tela que lista o que se cria no app
  (listas, rondas, categorias, blocos), ele cria uma dessas; numa lista de tarefas, uma tarefa nela. Onde o + da barra já
  cria aquilo, a lista não tem o **Nova <coisa>** no fim (para todos: "Sim"); ele aparece só com a lista vazia, também com duas listas na tela: aí a
  janela do + pergunta de qual (o **Tipo**). Onde o + faz outra coisa (a Nova oportunidade
  do GerencIA, o Novo remédio do CronologIA), o botão fica no fim, com o +, na largura do cartão. O CorrerIA não tem a
  barra: o **Adicionar** do alto é o principal: nas Rondas, ele cria a Nova ronda;
  nos Quadros, o Novo quadro; o botão do fim aparece só com a lista vazia. O modelo é a **Nova lista** do ResolvIA: um botão cheio em laranja (veja **Nova e Adicionar em laranja**), dentro do cartão da lista; nunca uma linha
  da lista.
- A linha da contagem, logo antes da lista: à esquerda a contagem (e a soma, onde há valor), em 15 px, cinza; à direita o
  **Selecionar**, na cor do app, com o ícone.
- Cada grupo é um cartão, com o título dentro: o ícone num quadrado de 36 px (na cor da lista ou da categoria; senão, na do app), o nome em 20 px
  condensado, quantos (14 px, cinza) e a seta, à direita; fecha num toque no nome. O toque não pinta faixa nenhuma (no
  Android, `-webkit-tap-highlight-color: transparent`).
- A lista inteira de uma vez: nada de **Mostrar mais**. A exceção é a lista que vem de uma página da internet (as listas
  do TMDB no OdisseIA): ela é paginada, e o **Mostrar mais** traz a página seguinte. Outra exceção é a escolha do **Equipamento** numa janela: ela mostra os 10 primeiros e o **Ver mais (N)**
  traz o resto; a busca começa de novo nos 10.
- **Busca rápida**: uma lista longa sem o Buscar do app (as listas, as rondas, as etapas, as conversas, as frases da
  Memória da IA) e as **Configurações** têm o campo de busca no alto da lista, sempre à vista, com a lupa dentro. Na
  barra lateral do computador, a lista do app (as listas, os blocos, os cômodos, as conversas) tem o **Procurar** em
  cima dela, à vista também com um item só. Ele filtra
  enquanto se escreve, sem acento nem maiúscula, e diz quando nada casa. Nas Configurações, procura nos cartões de todas as
  abas. O X limpa o campo, e a lista volta inteira.
- **O X no fim de toda busca**: todo campo de busca, de qualquer tela ou janela, tem o X no fim. Ele aparece assim que há algo escrito,
  também com o teclado fechado, e some com o campo vazio; um toque limpa o campo e a lista volta inteira. Onde o app não
  desenha um X próprio, é o do próprio campo (`input type="search"`), pintado igual em todos os apps: o X cinza, com 36 px
  de toque.
- **Toda busca igual**: todo
  campo de busca, de qualquer tela, da barra lateral e das janelas, tem o visual do **Procurar** das Configurações: o
  fundo cinza dos campos do app, a borda e os cantos deles, a lupa dentro à esquerda e o X no fim. Dentro do campo, só
  «Procurar»; o nome para o leitor de tela (`aria-label`) pode dizer o quê («Procurar nos blocos»). Ela acha as palavras em
  qualquer ordem, sem acento nem maiúscula: «chave casa» acha «Chave da casa».
- **Abrir tudo e Fechar tudo** (nos Gráficos também; no CorrerIA, "quadros,
  rondas, gráficos, editar rondas, editar quadros"): na cor do app, sem caixa, com o ícone: **Fechar tudo** com algum
  cartão ou grupo aberto, **Abrir tudo** com todos fechados; aparece sempre que a tela ou a janela tem um cartão, grupo ou
  campo que fecha, também um só; sem nenhum, não
  aparece. Com o Agrupar por **Nenhum**, a lista fica num cartão só, com o nome do que ela tem (Itens, Títulos, Blocos),
  que fecha como um grupo, e o botão aparece. Onde fica: com um campo de
  busca na tela, na linha dele, à direita do campo (o campo diz só «Procurar», para caber),
  também numa lista com a linha da contagem e o **Selecionar**; sem busca, numa lista com a linha da contagem, nela, logo à
  esquerda do **Selecionar**; sem as duas, no fim de uma linha fina, à direita, nunca solto, e essa linha vem antes do cartão do **Filtros**, quando a tela tem um; quando ele fecha
  só o que está dentro de um cartão, no título do cartão, à direita. Numa janela com um campo que fecha ou mais (o modelo é o Novo quadro do CorrerIA), no cabeçalho dela, à direita do título e logo
  antes do X, sem uma linha a mais embaixo do cabeçalho; numa tela estreita, só o ícone. Nas Configurações, vale para os cartões de todas as abas. O `dobrartudo.js`, igual em todos os apps, toca em cada título, e o aparelho lembra como sempre.
- **Setas** de tudo o que fecha e abre (seções, campos, grupos, Filtros, Agrupar por): a mesma seta (chevron), cinza;
  aberto, aponta para baixo; fechado, para o lado (direita); nunca para cima.
- **Abrir e fechar sem a tela subir**: o título que fecha e abre, a escolha do Agrupar por e de um filtro ficam no mesmo lugar da tela depois
  do toque. O app redesenha e devolve a rolagem pela diferença do topo do elemento tocado (o `semPular` do CorrerIA), e
  o fim da página não puxa a tela para cima quando o cartão fecha.

## Selecionar e ordem

- **Mudar a ordem é arrastar e soltar**: toda lista que a pessoa
  ordena (os itens de uma lista, os cards do Agora, os cômodos, as fotos, as etapas de uma ronda, os quadros e o que vai
  neles) tem a alça (`grip-vertical`) na linha; segurar a alça e arrastar leva a linha, os outros abrem espaço (o da altura
  da linha levada), e soltar grava a ordem nova. Perto da borda, a tela ou a janela rola sozinha (o fim da janela é em cima dos
  botões presos), para a última linha chegar ao alto num gesto só. O que não aparece agora (sem dado, outro filtro) guarda o
  lugar. Vale no dedo e no mouse (pelo ponteiro). Nunca botões de subir, descer ou levar para o alto. O modelo é o dos itens de
  uma lista do ResolvIA (o `_dragStart`) e, numa janela, o `_cardDragStart`.
- **Ordem dos cartões**: o Agora, os Gráficos e o Relatório têm o botão **Ordem dos cartões** no fim da aba, nunca nas Configurações. No
  Relatório ele muda os cartões de baixo do cabeçalho, e o PDF sai na mesma ordem e sem os escondidos. Ele abre a janela com uma linha por cartão: o ícone, o nome, a alça
  para arrastar e a chave **Mostrar**. Desligado, o cartão sai da aba e fica na janela, apagado. No fim da janela, sempre à
  vista, **Voltar à ordem de sempre**: volta só a ordem e, na ordem de sempre, fica apagado. Cada tela guarda a ordem dela,
  para todos da casa. O modelo é o do ResolvIA (o `_renderOrderSheet`).
- **Agrupar por**: um bloco dele, fora dos Filtros (veja **O alto das listas**).
- **Selecionar** (o modelo é o do OdisseIA): na linha do resumo da lista; segurar o dedo numa linha também começa; uma
  seleção é de um tipo só; em cima, o X, quantos e o Todos; embaixo, o **Alterar** (cada campo começa em Manter) e, onde
  o app apaga, o **Apagar**, com o Desfazer depois; a seleção ocupa uma entrada no histórico e acaba ao sair da tela.
  A marca de cada linha (a que se marca no Selecionar) fica sempre na ponta esquerda da linha, antes do ícone e do nome,
  em todas as listas de todos os apps: o
  círculo de 26 px. A linha marcada ganha o fundo clarinho na cor do app, com os cantos redondos, e a barra do Alterar tem
  fundo e fica encostada na barra de baixo.
