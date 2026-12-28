# Janelas

As janelas que criam e editam: os campos, as Opções, o Salvar e o que falta. As medidas estão em `measures.md`, nesta pasta.

## Janelas

- **Janelas largas**: com 1000 px ou mais,
  as janelas de adicionar e de editar (as que têm campos) vão até 1280 px, sem passar da tela ao lado da barra lateral
  (`min(1280px, 100vw - a barra - 48px)`). As confirmações, as escolhas curtas, a Conversa e a câmera ficam com a largura
  delas. No celular, nada muda.
- Numa janela, o botão do pé (o Salvar, o Adicionar) fica na largura da janela, também no computador. O pé não tem o **Cancelar**: o X, o toque fora e o
  Voltar fecham. O Cancelar fica só nas confirmações e no que para uma coisa em andamento (a leitura da IA, um envio).
  O verde diz **Adicionar** quando a janela cria uma coisa nova (também a cópia de um Duplicar e o que a IA leu) e
  **Salvar** quando muda uma que já existe; nunca «Criar …», «Cadastrar» nem «Salvar …» numa janela que cria.
- **Adicionar e abrir outro**: numa janela que cria uma coisa nova (a tarefa, o evento, o item, o bloco, o investimento, o quadro,
  a ronda), o pé tem também o **Adicionar e abrir outro**, com contorno, à esquerda do **Adicionar** verde, os dois do mesmo
  tamanho. Ele adiciona e deixa a janela aberta, limpa, com o que costuma se repetir de um para o outro (a lista, o cômodo,
  o calendário, o dia, o tipo, o banco), e avisa «Adicionado. Pode adicionar o próximo.». A janela não fecha: nenhuma entrada
  nova no histórico, e o Voltar continua certo. Não aparece ao editar nem no Duplicar. Na janela que outro app abre (o
  Adicionar do CorrerIA) ele também aparece:
  avisa `adicionado` à página em volta, e a janela fica aberta, limpa; o **Adicionar** fecha como sempre. Vale em toda
  janela que cria (também a nova categoria, o novo cômodo, a nova pessoa). Onde já se adiciona um atrás do outro sem janela (a busca do
  OdisseIA, com o Quero ver e o Já vi em cada capa), não precisa. No lançamento do GerencIA, ele se chama **Adicionar e lançar outro**.
- Nas janelas, cada campo fecha pelo título (o aparelho lembra); fechado, o escolhido ou escrito aparece ao lado do
  título («Onde · Casa», «Prazo · Sem prazo»), numa linha só, com «…» no fim; sem nada escolhido nem escrito, «Nenhum»
  («Nenhuma», «Ninguém», «Sem categoria»). O nome principal nunca fecha e é o primeiro campo da janela, antes das fotos (o
  dono, com o O que foi do CronologIA: "os nomes principais de algo nunca podem ser recolhidos, pois eles são o minimo
  básico, revisar em todos os APPS"; com o Novo item do InventarIA: "deixar o nome por primeiro"): o Nome, o Título, o
  Item, a Tarefa, o O que foi, a Descrição de um lançamento, também quando se edita. Nas listas é igual: o nome de cada
  linha, cartão ou grupo (o item, o cômodo, a pessoa, o banco, a tarefa) sai inteiro e passa para a linha de baixo; «…»
  só no texto de apoio (a data, um trecho, o nome de um arquivo). O que vem logo abaixo
  de um campo e é dele (um aviso, os botões dele, o que muda com a escolha) fica dentro dele e fecha junto; fechado,
  o campo diz o escolhido e o que ele dá («Total · até 11/12»). O título de cada campo da janela é igual em todos os
  apps: 14 px, peso 500, na cor secundária, em frase normal, com o ícone de 18 px na cor
  do app, a 7–8 px do que vem embaixo (veja **O título de um grupo dentro do cartão**); as escolhas em botões também em
  14 px, peso 500 (600 na marcada).
- **As chaves de uma janela ficam em Opções**: na janela que cria ou edita, as
  chaves de sim ou não que não são de um campo ficam juntas no campo **Opções** (`toggle-right`), o último antes dos botões
  do pé, que fecha pelo título como os outros; fechado, «·» e o nome das ligadas («Opções · Pular feriados») ou «Nenhuma». A
  chave que muda um campo (o Dia todo, dentro do Quando) continua dentro dele.
- **Campo obrigatório**: o campo que o Salvar recusa vazio (o nome, o título, o item, a descrição, o valor)
  tem `aria-required="true"` e a borda na cor do app, misturada com a cor de sempre da borda, com a mesma espessura. Salvar
  com ele vazio: o aviso de sempre e a borda vermelha, o vermelho do Apagar (`aria-invalid="true"`, que sai assim que a
  pessoa escreve); no computador (`(hover: hover) and (pointer: fine)`), o foco vai para ele, já à vista; no celular,
  nunca o foco (abriria o teclado): só a borda vermelha e, se ele está fora da tela, a rolagem até ele.
- **O Salvar sempre à vista**: o pé da janela, com o **Salvar**, o **Adicionar** e
  a lixeira, fica preso no fim dela, com o fundo da janela, e o que rola passa por trás. O vão até o último campo continua
  18 px, e a linha em cima do pé só aparece enquanto há mais para baixo. O pé é o último da janela: nada embaixo dele, e o
  aviso de baixo nunca cobre os botões. Com a tela mais baixa que 420 px (o teclado aberto), ele rola com o resto. O
  `tests/pe.py`, igual nos 8, abre cada janela em 390, 320 e 1280 px e mede isso.
- **Mudanças sem salvar**: numa janela com **Salvar**, mudou algo e tocou no X, fora da janela ou no Voltar: a pergunta «Salvar as mudanças?», com **Descartar** (vermelho) e **Salvar**. Tocar fora da pergunta continua
  editando; o Voltar de novo, com a pergunta aberta, fecha a janela sem salvar;
  sem mudança, fecha direto. No Voltar, o app volta para a entrada da janela com o `history.forward()`, que não cria
  entrada nova.
