# Navegação

A barra, o Agora, o Mais, o alto das telas e o Voltar. As medidas estão em `measures.md`, nesta pasta.

## Navegação

- Barra de baixo: **Agora** primeiro (onde o app abre, ícone do relógio; nunca Início), **Buscar** em 2º quando houver (no
  OdisseIA, **Mídias**),
  **Adicionar** no meio, só o ícone (o nome no `aria-label`; no EconomIA, a ação principal dele), **Mais** por último
  (três pontos). O CorrerIA não tem barra: abre na Conversa e os três pontos levam ao Mais.
- Celular primeiro: 390 px de referência e nada passa da largura em 320 px. Com 1000 px ou mais (fora da Tela cheia), a
  barra lateral da família no lugar da de baixo e as janelas no meio. Tema claro e escuro. Confira também com 1000 px: a
  barra lateral já está lá, e sobra menos lugar para a tela do que num tablet.
- **O número do Agora**: o número em vermelho ao lado do Agora, na barra lateral e na de baixo, é quanto do Agora espera uma
  ação da pessoa hoje: a soma do que os cartões mostram, uma linha = 1. Não conta o que já está encaminhado (o item que já
  está na lista de compras), o que é para depois, o que é só informação, o cartão escondido na Ordem dos cartões nem o
  recurso desligado. Sem nada a fazer, sem número; o que sai do cartão sai do número na mesma hora. O desenho é o
  `.side-badge` do ResolvIA (20 px de altura, 22 de largura no mínimo, 13 px, peso 600, o vermelho do atrasado, «99+» no
  máximo), e o nome lido é «Agora: 3 itens precisam de atenção». No CorrerIA, que não tem Agora, o mesmo número fica na
  **Conversa** (as respostas que a pessoa não leu) e nos **Roteiros** (os atrasados).
- **Tela grande** (1000 px ou mais): cada seção continua um cartão; a barra lateral tem também
  as telas mais usadas do Mais (os Gráficos e o Relatório; no CorrerIA, as Rondas: a escolha da ronda); os cartões que se
  repetem numa tela (os do Agora e os gráficos) ficam em duas colunas, na ordem de sempre, em mosaico: cada cartão entra na coluna mais curta, sem buraco embaixo de um cartão baixo, e no
  fim o último de cada coluna estica até o mais comprido, com o conteúdo ancorado em cima: só a borda cresce; um
  fechado fica só com o título; um cartão sozinho (a busca que deixou um) usa a largura toda. As rondas, os **Gráficos** do
  GerencIA e os cartões de cada aba das **Configurações** ficam em linhas de dois, na ordem de
  sempre: os dois de uma linha começam e
  terminam juntos, com a altura do maior; um fechado fica só com o título; um cartão sozinho usa a largura toda. Quando só uma coluna tem cartões (nas férias, só os remédios), ela usa a largura toda,
  e a lista dela vai em duas colunas. Os itens de uma lista em duas colunas têm a linha fina em pé entre as colunas.
- **Recolher a barra do lado**: o botão `.side-dobra` (40 px, `panel-left-close` e `panel-left-open`), ao lado do nome do app, recolhe a barra
  para 72 px, e a tela ganha a largura. Ficam o ícone do app e os das telas, cada um com o nome na dica (`title`), e o
  número vermelho no canto do ícone; as listas, o Procurar e a versão voltam com a barra aberta (no CorrerIA, fica também
  o Nova conversa). O aparelho lembra. O botão fica fora do Tab, como as setas.
- **A largura toda**: no computador, as telas usam a largura da janela, sem um limite
  no meio que deixa sobrar os lados; o que cresce são as colunas (os cartões em mosaico, as listas em duas colunas). A
  Conversa continua com a largura dela; as janelas, como diz **Janelas largas**.
- **O alto das telas**: à esquerda, o ícone do app,
  o nome com o IA na cor (21 px, condensado) e «· OLÁ, NOME» (12 px, em maiúsculas, cinza); à direita, o **Conversar**
  (o balão redondo, `message-circle`) e o **Falar** (o microfone): círculos de 44 px, o fundo na cor do app clarinha, o
  ícone de 22 px na cor do app, 8 px entre os dois; o Conversar só com o Usar IA ligado e o Falar só com uma fala para
  texto. O Falar abre o «adicionar falando» do app (o nome: «Falar: adicionar … falando»), não a Conversa. Embaixo, o
  título da tela (34 px, condensado, peso 700) com o ícone num quadrado. O ícone e o nome do app (no alto e na barra
  lateral) são um botão que leva à tela inicial (o Agora; no CorrerIA, a Conversa ou, sem a IA, os Gráficos). No computador, os dois vão com as ações
  da tela, à direita, com o nome ao lado do ícone, e o
  **Adicionar** vai junto, depois deles, à direita; a barra lateral fica só com as telas. No
  computador, todos os botões do alto têm a mesma altura, 50 px, como os outros botões, e o nome com a mesma letra (14 px,
  peso 600); sem lugar para o nome, o botão fica redondo, também com 50 px. O
  CorrerIA, que abre na Conversa, tem o mesmo alto, com os botões dele no lugar dos dois. Embaixo do título, nenhuma linha
  de status («47 pendentes em 3 listas», «Ao vivo»): só o aviso de que a conexão caiu ou de um erro, enquanto ele vale.
  **A linha embaixo do título**: 6 px, com os cantos redondos, no cinza dos campos,
  na largura toda, 14 px abaixo do título e 18 px antes do primeiro bloco. Na tela de uma lista do ResolvIA, ela é a barra
  do que já foi resolvido, sem o texto («0 de 4 resolvidos»). Na Tela cheia, não.
- **O Adicionar sabe onde está**: todo Adicionar (o + da barra de baixo, o Adicionar do alto no
  computador, o F2, o Falar e o Ler com IA) abre já com o que a tela diz: dentro de uma lista, a lista; num cômodo, o
  cômodo; numa categoria, num grupo ou num filtro, o que está escolhido nele; num bloco, o bloco. A pessoa ainda pode
  trocar. Fora de uma tela assim, abre como sempre. O texto da tela vazia diz o botão que está à vista (no computador
  não há o + embaixo).
- **O Adicionar do alto se chama Adicionar**: o texto à vista é sempre **Adicionar**, em toda tela; o que ele cria
  muda com a tela (a regra de cima), e só o nome para o leitor de tela diz o quê («Adicionar: nova lista»; o `title`, «Nova
  lista»). Abrindo o menu de tipos, os dois dizem «Adicionar». Os botões dentro da tela (o **Nova <coisa>** do fim da
  lista, o da tela vazia, o de uma seção da ficha) continuam com o nome do que criam. O modelo é o `botaoAdicionar` do
  CorrerIA.
- **Mais** é um menu: as funções do app (cada uma com a sua tela), depois **Configurações** (o ícone de ajustes, não a
  engrenagem) e por último **Sobre**. É um cartão com uma linha por tela: o ícone num quadrado, o nome, uma linha do que é
  e a seta; embaixo do cartão, o nome do app, a versão e o que ele é (a linha dele no Sobre), nada técnico; no nome, o «IA» na cor do app, como na marca do alto; nas Configurações, nada embaixo. O relatório se chama só
  **Relatório**. No computador, com a barra lateral à vista, o Mais não repete as telas que já estão nela: os Gráficos, o Relatório ou as Rondas saem do Mais e ficam só na barra; no celular, o Mais tem tudo.
- **Sobre**, o mesmo em todos (o `about.js`): o cartão CorrerIA Code (o raio no quadrado inclinado, Correr**IA** Code,
  DESENVOLVIMENTO DE SOFTWARES e «Feito na correria, rodado pela IA.»), **Por que CorrerIA?**, **Os apps** (os 8, cada um
  com o ícone, o nome, o que é e o link; o deste com «Este app · vX») e o GitHub, com as letras do mesmo tamanho. Os três
  cartões, o **Novidades da versão**, o **Por que CorrerIA?** e o **Os apps**, fecham pelo título, com a seta, e o **Abrir
  tudo** fica no alto, como nas outras telas.
- **Novidades da versão**: no
  **Sobre**, logo abaixo do cartão CorrerIA Code, o cartão com o megafone (`megaphone`) mostra o que o `CHANGELOG.md` diz
  da versão que está rodando, com «Versão X» em cima. As cinco de antes ficam no fim do cartão, em **Versões anteriores**, uma
  linha que dobra, fechada. O texto vem do `CHANGELOG.md` que vai na imagem (o `shared/node/release-notes.js` e o
  `shared/python/release_notes.py`), nunca de uma cópia escrita na tela. Sem o arquivo, o cartão não aparece.
- O Voltar do celular fecha o que abriu por último (a janela, a Conversa, o menu do clipe, a seleção, uma confirmação,
  o outro horário espiado) e nunca sai do app sem querer: cada coisa aberta ocupa uma entrada no histórico. Gravando
  (o Falar, o microfone da Conversa), o Voltar só para de gravar; com o menu do clipe aberto, fecha só o menu. A entrada de cada
  coisa aberta é posta no toque que a abriu, nunca depois de um Voltar: o Chrome pula a entrada posta sem um toque, e o
  Voltar seguinte sairia do app. Uma janela
  aberta de dentro de outra volta para ela no Voltar, no X e no toque fora. O ‹ Mais e arrastar para a direita voltam ao
  menu. O Relatório é uma tela do app como as outras: o Voltar volta para a tela de onde saiu.
- **A abertura**: até a tela ficar pronta, só a logo do módulo, animada, no meio, com 96 px, no fundo do app. O que é igual nos 8 (o lugar, o
  tamanho, o ritmo de 2,4 s, os 150 ms de espera, o reduced-motion, o «Abrindo…» de quem ouve a tela) está em `shared/opening/opening.html`; o desenho e
  o movimento de cada um, no `opening.html` do app: só SVG e CSS, nas cores do `icon.png`, e parado ele é a logo inteira. Quem tira é o `opening(false)`,
  quando a tela abre ou diz o que faltou; o toque no **Tentar de novo** põe de volta com `opening(true)`.
- **Ir para o começo**: depois de rolar a tela, aparece
  embaixo, à direita, o botão redondo com a seta para cima (44 px, «Ir para o começo» no `aria-label`, a cor do cartão,
  sem transparência), bem no fim da tela: 16 px da borda (24 no computador) ou, com a barra de baixo do app, 12 px acima
  dela. O toque leva ao começo e põe o foco no título da tela. Ele some com uma janela, a Conversa ou uma
  confirmação aberta. Com o **Selecionar** aberto, fica acima da barra da seleção, sem tapar os botões dela. No alto, uma barra fina mostra quanto a tela já rolou. O `keyboard-keys.js` (igual em todos) faz os dois.
  Na Conversa com a IA, ao contrário: o **Ir para o fim**, com a seta para baixo, aparece quando a pessoa sobe e leva à última mensagem;
  fica logo acima da caixa de escrever.
- Os links `/app/<slug>/<caminho>` (dos avisos e das rondas do CorrerIA) chegam pelo painel do Home Assistant
  (`home-assistant/properties`) e abrem a tela do caminho, também com o app já aberto.
- **Aba nova pela barra lateral**: no computador, o botão do meio do mouse (ou Ctrl + clique) numa linha da barra lateral abre aquela tela
  numa aba nova, dentro do Home Assistant, no mesmo painel em que o app está: `/<slug>/<caminho>` (o app aberto pela
  barra lateral do Home Assistant, o jeito de sempre) ou `/app/<slug>/<caminho>` (os links); o clique comum continua no
  app. Cada linha diz o caminho dela (`data-caminho`), o `new-tab.js` (igual em todos) abre a aba e o app abre a tela
  pelo caminho.
- **Sem o Home Assistant**:
  no site do CorrerIA, a casa pode não ter o Home Assistant, ou ter só os aparelhos dele. Cartão, passo ou frase que só existe
  com ele pergunta antes ao `appsDoSite.casa()` (`ha`, `aparelhos`) e some quando não há; uma frase que serve nos dois casos
  não cita o Home Assistant.
- **A lista de apps no site do CorrerIA**: os 8 abrem também num
  site só, fora do Home Assistant (`site/`, na raiz), cada um em `/correria/<app>` e o CorrerIA em `/correria`. Lá, o
  `<apps-do-site>` fica no pé da barra lateral, com os apps que a pessoa abre e a conta dela; com a barra recolhida, um
  botão; no celular, o nome do app no alto da tela abre a lista. O `site-apps.js` (igual em todos) faz tudo e só aparece com
  a página do site em volta (`window.correriaSite`): dentro do Home Assistant nada muda. Os endereços da barra lateral
  (`new-tab.js`) também seguem o do site.
