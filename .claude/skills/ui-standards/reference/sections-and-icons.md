# Seções e ícones

O cartão, o cabeçalho, os espaços, os ícones, as abas e os números do resumo. As medidas estão em `measures.md`, nesta pasta.

## Seções e ícones

- **Os mesmos cantos e a mesma chave nos 8 apps**: o cartão tem 20 px de canto; o botão, a escolha
  e o campo, 12 px; a chave de ligar tem 50×30, com a bolinha branca de 24 px, no claro e no escuro. Cada app tem as duas
  medidas numa variável (`--r-card` e `--r-ctl`; no InventarIA, `--r-card` e `--r`; no ResolvIA, CronologIA e MemorIA,
  `--rv-r-card` e `--rv-r-ctl`): nunca um número novo.
- Cada seção principal é um cartão (fundo, borda, cantos arredondados), sem linha no fim. Entre as linhas de opções não
  há linha; nas listas de dados, a linha fina entre as entradas, sem a do fim. Os rótulos com o valor de uma ficha
  («Cômodo · Sala», «Origem · Cadastro manual», «Última compra · 28/10») também ficam sem a linha entre eles: a linha fina
  fica só entre um assunto e outro.
- **Espaçamentos**: entre
  dois blocos de uma tela, um vão só, 18 px: do título da tela para o primeiro bloco, da busca para o cartão do Filtros e do
  Agrupar por, das abas e de um cartão ou grupo para o seguinte, no celular e no computador. A linha sem cartão (a da
  contagem com o **Selecionar**, a do **Abrir tudo** sozinha, a do mês) tem 40 px e fica com 8 px em cima e embaixo: os
  botões dela já têm o respiro. Dentro de um cartão: 18 px
  dos lados; o respiro de cima até o que se vê é igual ao de baixo (20 px nos cartões com cabeçalho), também com o cartão
  fechado; fechado, todo cartão com título tem a mesma altura nos 8 apps: 78 px por dentro (20 + o quadrado de 38 + 20), com o título no meio, também com a linha de baixo do
  título; o título de cada campo ou grupo fica a 7–8 px do que vem embaixo; 18 px entre um campo e outro e antes do botão de baixo. Nenhum vão
  avulso: o vão vem da classe do papel, nunca de um `style="margin…px"` na marcação.
- Toda seção começa com o cabeçalho: o ícone num quadrado de 38 px e o título em 23 px, condensado, peso 700. O título de cada tela, grupo e janela (e a lista de uma caixa de
  seleção) também tem o ícone; toda linha com título dentro de uma seção (uma chave, uma escolha, um campo, um
  recolhido) tem um ícone pequeno antes; todo botão com texto tem ícone.
- **O mesmo ícone para a mesma coisa** (a revisão da primeira versão: o Relatório tinha três desenhos nos 8 apps e o Ver
  backups, quatro): quem usa um app reconhece o outro pelo desenho. O nome entre crases é o do Lucide; o traço pode ser o do
  app, o desenho é este, no Mais, na barra lateral, no título da tela, no cartão e no botão:

  | O que é | O ícone |
  |---|---|
  | Relatório · Gráficos | a prancheta com linhas (`clipboard-list`) · as colunas com os dois eixos (`chart-column`) |
  | Outro (o número ou o período que a pessoa escreve) | o lápis (`pencil`) |
  | Configurações · Sobre | as duas réguas com as bolinhas (`settings-2`) · o «i» no círculo (`info`) |
  | Filtros, Ordem dos cartões, Personalizar · Agrupar por | as três réguas (`sliders-horizontal`) · as camadas (`layers`) |
  | Selecionar, Todos · Mostrar itens | a lista com marcas (`list-checks`) · a lista (`list`) |
  | Integrações · Aparência, Cor do app · Tema · Opções | os blocos (`blocks`) · a paleta (`palette`) · o círculo meio cheio (`contrast`) · a chave (`toggle-right`) |
  | Dados, Criar backup, Backup na pasta share · Onde ficam os dados | a caixa (`archive`) · o cilindro (`database`) |
  | Ver backups, Versões anteriores, Ver versões, Restaurar | a caixa com a seta (`archive-restore`) |
  | Exportar, Baixar · Importar, Escolher arquivo | a seta que desce na bandeja (`download`) · a que sobe (`upload`) |
  | IA, Usar IA, Memória da IA, Pesquisas da IA, Perguntas prontas | os brilhos (`sparkles`) |
  | Conversa · Falar | o balão (`message-circle`) · o microfone (`mic`) |
  | Testar no meu celular · Atalho no celular | o avião de papel (`send`) · o celular (`smartphone`) |
  | Sensores no Home Assistant · Cotas das integrações | a linha do batimento (`activity`) · o mostrador (`gauge`) |
  | Categorias · Apagar, Começar do zero · Procurar | a etiqueta (`tag`; no InventarIA, os quadrados: a etiqueta lá é o À venda) · a lixeira (`trash`) · a lupa (`search`) |
- **O título de um grupo dentro do cartão**: todo título de um grupo de botões ou de um campo dentro de um cartão (o
  «Período do caixa», o «Vários de uma vez», o título de um campo da janela) é o ícone de 18 px na cor do app e o nome em
  14 px, peso 500, na cor secundária, em frase normal (só a primeira letra maiúscula), com 8 px entre os dois. Nunca em
  maiúsculas, com letras espaçadas, pequeno e cinza: maiúsculas só no «· OLÁ, NOME» do alto e nas marcas do relatório e do
  Sobre.
- **As medidas de cada papel**: cada coisa da tela tem um papel, e o papel tem uma medida só, igual nos 8 apps: título da tela 34 px (700,
  condensado); título do cartão 23 px (700, condensado) com o ícone num quadrado de 38 px; título de uma janela 22 px e nome
  do app no alto 21 px (600, condensado); título de grupo de uma lista 20 px (600, condensado); nome ou valor em destaque
  de uma linha com figura e nome do app no fim do Mais 19 px (600, condensado); nome de uma linha do Mais 17 px (600, a
  letra comum); texto dentro de um campo 16 px; botão de ação, linha que dobra, nome de uma opção e linha de lista
  15 px; título de campo e botão de escolha 14 px; a frase embaixo de uma chave 13,5 px; a dica de um campo 13 px; nada
  com menos de 12 px, que no celular não se lê (só as marcas do Sobre e do Relatório e o número dentro de um anel). Nenhum
  outro tamanho (nada de meio pixel, `em` ou `rem` num texto comum), e um papel nunca aparece com dois tamanhos na mesma
  tela. A tabela inteira, com a altura, as bordas e os vãos, está no `SKILL.md` da `ui-standards`; um elemento novo usa a classe
  que o app já tem para aquele papel.
- Toda seção fecha e abre num toque no cabeçalho, com a seta no canto; o aparelho lembra as que ficaram fechadas.
  Fechada, a seção (e o grupo de uma lista) fica só com o cabeçalho, com o mesmo respiro em cima e embaixo dele.
- O que só vale com uma chave ligada (o Horário e o A cada, o Quem recebe e o Testar, uma lista como Apps detectados)
  fica num quadro recuado logo abaixo dela.
- **O estado em cima do campo**: num cartão de integração com um token ou uma chave
  de acesso, a linha do estado (pronta, salva, o erro) fica logo abaixo do texto de cima, antes do primeiro campo, como no
  CorrerIA; nunca solta no fim do cartão nem em amarelo.
- **Faixa de alerta e alerta retrátil** (do EconomIA: "eu gostei dessa forma de alerta
  ali do ainda sem preço, fica legal para avisos… se encaixaria em tudo onde tem infos soltas"): avisos soltos, pendências
  curtas e listas de atenção usam uma faixa arredondada (`12 px`), com fundo âmbar suave (`--warn-soft` ou `12%` da cor de
  aviso sobre o cartão), borda fina (`32%` da cor de aviso), ícone de atenção (`18 px`) à esquerda e título em `14 px`
  (peso `650`). Quando há itens ou detalhes, a faixa é retrátil (`<details>`): fechada mostra o título e a contagem numa
  pílula arredondada à direita com seta que gira ao abrir; aberta lista os itens um por linha e as ações no rodapé. Erros
  usam o mesmo desenho em vermelho suave; andamento ativo usa o ícone girando.
- **Itens dentro de um campo**: numa janela, o campo que junta
  várias opções (as Opções do Personalizar, por exemplo) mostra os itens no mesmo quadro recuado: um tom acima do cartão,
  a borda fina, os cantos arredondados, recuado até depois do ícone do título, e a linha fina entre um item e outro.
- **De início, o básico**: o que vai além do básico do app (a Tela cheia, as Rondas, os sensores, os avisos, uma integração)
  começa desligado e liga por uma chave nas Opções; uma casa que já usava fica como estava na atualização.
- **Vamos começar**: a casa nova abre com
  um cartão só, igual nos 8 apps, no Agora (no CorrerIA, na Conversa): a bandeira, o título **Vamos começar**, uma frase, o
  passo certo primeiro e até três opções de contorno; a última é o **Importar backup**, só para quem administra. O passo
  certo é laranja quando cria (Nova, Adicionar) e verde quando conecta ou salva, um só por cartão. Os botões têm a mesma
  altura: um por linha no celular, na largura toda, e lado a lado no computador, quando cabem. O cartão não dobra e some
  quando entra o primeiro item; quem já usa o app não o vê num dia vazio. Os Gráficos e as listas vazias dizem o que falta
  numa frase, com o botão que resolve, como no InventarIA. No ResolvIA, no CronologIA e no MemorIA, é o `comeco.js`.
- **Opção desligada some de tudo**: o que depende de uma opção desligada (Controlar prazos, Usar cômodos, Usar bens…) some também dos filtros,
  do Agrupar por, dos grupos, das etiquetas, dos campos das janelas, do Alterar e dos relatórios; ligada de novo, volta.
- **Abas** (as das Configurações e as de outras telas): uma barra só, como no CorrerIA: o fundo cinza, a borda fina e os cantos arredondados; as abas sem borda e
  a escolhida um tom acima, com a letra mais forte, sem a cor do app. Abas não são escolhas em botões: uma tela que mostra
  uma parte ou outra (os Amados e os Odiados) usa as abas. As que não cabem na
  largura: a ponta de onde há mais some aos poucos, com uma seta. As quatro das Configurações cabem inteiras em 390 px: até
  600 px de largura, elas ficam só com o texto, em 13 px (é a única fileira que perde o ícone pelo CSS).
- **Inativos no fim, recolhidos**: o que está inativo, cancelado, arquivado ou ignorado de propósito fica numa seção no
  fim da lista, fechada, com o nome e a contagem (**Arquivados (3)**); abre num toque.
- **Os números do resumo**: cada número do alto dos Gráficos e do Relatório é um cartão só dele: em
  cima, o ícone num quadrado de 30 px na cor do app (em vermelho no que está atrasado) e o nome; embaixo, o número grande;
  por último, a linha pequena em cinza, quando há. No PDF, o mesmo: cada número, cada gráfico e cada seção com o ícone da tela num
  quadrado, na cor do app (o atrasado em vermelho), pelo `pdf.py` ou pelo `shared/pdf.js`, iguais em cada grupo.
- **Quantos de quantos**: onde
  um cartão conta quantos de um total (os remédios e as rotinas de hoje, a etapa da ronda, as concluídas, os itens com
  foto, as rondas em dia), ele mostra o anel dos **Remédios de hoje** do CronologIA: um círculo de 44 px, o traço de
  fundo na cor das linhas e o feito na cor do app, «feitos/total» no meio (13 px, peso 700; 10 px com mais de 5 letras)
  e «N de M» para o leitor de tela; verde com tudo feito, vermelho com algo atrasado. Num cartão de número, o anel fica
  à direita do número, na mesma linha, e o nome e a linha de baixo usam a largura toda.
