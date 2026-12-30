# Campos e botões

A altura, a cor, o texto dos botões, os campos, as fotos e as cores das categorias. As escolhas estão em `choices.md`; as janelas, em `dialogs.md`. As medidas estão em `measures.md`, nesta pasta.

## Campos e botões

- Uma altura só, 50 px: botões, campos, caixas de seleção e escolhas em botões (ficam de fora os botões só com ícone, as
  linhas das listas, as chaves e as cores).
- **A cor só no que importa**: em cada cartão ou janela, um botão
  só cheio, o da ação principal (o **Criar backup**, o **Salvar**, o **Adicionar**); os outros com contorno, o texto na
  cor do texto. O cheio é verde, `#1a7f37` com o texto branco, o mesmo em todos os apps e fora da paleta: a escolha marcada fica na
  cor do app, e as duas não se confundem.
- **Nova e Adicionar em laranja**: o botão das telas que começa uma coisa nova (**Nova lista**, **Novo
  cômodo**, **Nova categoria**, **Adicionar item**, **Adicionar na memória**, o Adicionar do alto no computador e, no
  CorrerIA, que não tem a barra, também no celular) é cheio,
  em `#c83c0a` com o texto branco, o mesmo em todos os apps (um laranja queimado, longe do Laranja e do Coral da
  paleta). O + da barra de baixo fica na cor do app; numa janela, o botão que grava (o Salvar, o Adicionar do pé) é o
  verde. O adicionar de dentro de um cartão ou de uma ficha (o **Novo app** das Novidades, o **Adicionar foto**) é de
  contorno, na cor normal.
- **Passar o mouse não pinta nada**: nos
  botões, nas linhas, nos campos, nos cartões, nas caixas de seleção e nos dias do calendário, nem borda, nem contorno,
  nem fundo, nem sombra, nem outra cor ao passar o mouse; o cursor de mão basta, e o sublinhado de um link fica. Fica só
  o fundo claro das linhas da barra lateral. Um teste em cada app confere no CSS que nenhum `:hover` pinta.
- **Rolagem fina**: no computador, toda rolagem
  é fina, sem as setas, a barra na cor do texto bem clara e o fundo transparente, no claro e no escuro; no celular, a do
  aparelho. O que rola sem barra de propósito (as abas, a Tela cheia) continua sem ela.
- **O texto de um botão nunca é cortado**: com a letra maior do celular ou a tela estreita, o nome vai
  primeiro para a linha de baixo, entre as palavras; se ainda não cabe, a letra da fileira diminui, até 80% e nunca a menos
  de 12 px; só então os botões da fileira perdem o ícone, todos juntos, e a letra volta ao maior tamanho que cabe sem ele
  (só aqui, para não partir uma palavra, ela passa dos 12 px); por último, a palavra quebra. Nunca «…» nem a letra comida pela borda.
  Encostar também é cortar: entre o nome e a borda ficam pelo menos 6 px de cada lado.
  **Todo botão com texto tem o ícone**:
  nenhum CSS esconde o ícone de um botão por falta de lugar; só o `no-clipping.js` tira, e só no fim. O `no-clipping.js` (igual em todos) confere quando a tela muda e quando a largura muda.
  **Numa linha quando cabem**: com 1000 px ou mais, uma grade de 2 a 8 botões vai para
  uma linha só, todos do mesmo tamanho, quando nenhum nome corta e nenhum botão fica mais alto; senão, fica a grade de
  sempre. O `no-clipping.js` faz isso também (`data-choice-grid` deixa uma grade de fora).
- **Apagar sempre em vermelho**: todo botão que
  apaga (Apagar, Apagar tudo, Apagar lista…) tem o contorno e o texto vermelhos, com a lixeira. Na confirmação, o
  **Apagar** é o único vermelho; o **Cancelar** fica com contorno. Uma lista que se apaga item por item (as conversas)
  tem também o **Apagar todas** no fim, com a confirmação.
- **O botão que põe também tira**: o botão de uma linha ou de uma ficha que põe a coisa numa lista (a lista de compras, os favoritos, a
  venda) fica marcado quando ela já está lá (`aria-pressed`, o nome «Tirar da …») e o mesmo toque tira, com o
  **Desfazer**. Nunca um aviso de que «já está».
- **Embaixo de uma chave**, uma frase do que o recurso faz; nunca «Ligado» nem «Desligado».
- **O texto de cima diz para que serve** (o modelo é o ResolvIA): cada cartão e cada
  opção começa com uma frase do que a pessoa ganha («A IA mexe nas luzes… pelo Assist»), não do que o app é por dentro;
  num campo de escolhas, essa frase vai em cima, e embaixo dele nada (nenhuma dica que repete o campo).
- Botões de ação na largura do cartão no celular (dois lado a lado dividem a linha); no computador, numa linha embaixo do
  texto, à direita, com 280 px cada (os do quadro recuado também, alinhados
  pela direita com os do cartão) (o modelo é o **Adicionar na memória** do CorrerIA). O botão de uma linha de opção (o **Baixar CSV**) fica à direita da linha, também com 280 px; o
  **Nova <coisa>** fica na largura do cartão. Botões lado a lado com o mesmo tamanho e alinhados; nada torto nem cortado.
- **O ícone ao lado do texto**: em todo botão, o ícone fica ao lado do texto, nunca
  em cima, e todos os botões de uma fileira têm a mesma letra, o mesmo ícone (17 a 18 px) e a mesma altura. Botão de
  escolha: 50 px, borda de 1,5 px, cantos de 12 px, 14 px peso 500, ícone de 17 px e 6 px entre o ícone e o texto. Quando
  não cabem, é o **O texto de um botão nunca é cortado** que resolve (quebra entre as palavras, a letra da fileira desce até
  80% ou 12 px, a fileira toda perde os ícones e a letra volta ao que cabe), nunca um CSS que vira o botão em coluna.
- **Números sem as setas do navegador**: um campo de número (parcelas, dias, anos, pontos, pessoas) é o campo de texto do
  app com `inputmode="numeric"`, do mesmo tamanho dos outros (50 px, 16 px); o que não é número sai ao digitar, e o limite é
  conferido ao salvar. Nunca `<input type="number">`, que traz as setas do navegador.
- Texto livre que pode ficar longo (o que foi, títulos, descrições, nomes) é uma caixa de texto que mostra tudo: cresce com
  o texto (`field-sizing: content`, até 40vh), sem rolagem dentro dela, e aumenta puxando o canto, com o tamanho guardado
  no aparelho (`text-areas.js`). O Enter salva quando o campo é de uma linha só. O `data-size="off"` é só para o campo que
  cresce sozinho (a caixa da Conversa, as perguntas prontas).
- **Fotos**: o **Tirar foto** é a câmera do próprio app (`getUserMedia`, a do Digitalizar com IA), porque o app do Home
  Assistant no Android ignora o `capture` e abre a galeria; o seletor de arquivos é feito na hora no documento (fora do
  Shadow DOM) e, no app do Android, sem `multiple` (escolhendo várias, ele não entrega nenhuma: uma de cada vez lá).
- **Categorias com cor** (o modelo é o do OdisseIA): toda categoria, em todo
  app, tem a sua cor, e ela aparece onde a categoria aparece: na escolha (o pontinho na cor), na etiqueta da linha, no
  grupo do Agrupar por e nos gráficos. A lista com o ícone na cor de cada uma; a janela com o Nome e a Cor, da paleta de
  12 (a mesma da Aparência); a nova vem com a cor menos usada; uma cor de antes, fora da paleta, aparece marcada na mais
  próxima. Toda escolha de cor (a categoria, a lista, o cômodo, a pessoa, a capa) é igual à da Aparência: as etiquetas com
  o nome da cor embaixo, quatro por linha no celular e seis ou doze quando cabem, nunca bolinhas sem nome.
- **Cômodos, pessoas e pets com cor**: como a categoria, com a paleta de 12 (o id da
  cor, o mesmo em todos os apps). A cor do cômodo mora no InventarIA (o cadastro de cômodos, com o Nome, o Código e a Cor;
  o sem cor ganha a livre pela ordem) e viaja no `comodos` da integração; a da pessoa e do pet mora no CronologIA (Mais ›
  Família; sem cor escolhida, a que ele já dava pelo calendário) e viaja no `pessoas` do integracao.json dele. Os outros
  apps acham pelo nome (sem acento; senão, pelo primeiro nome, se for um só); sem achar, o botão fica neutro. A cor aparece
  no botão, na etiqueta (o cômodo ao lado da lista, na tarefa) e no grupo, pela regra de baixo.
- **O tema prevalece (a cor só no botão)** (e com o De quem do CronologIA: "só deve mudar o botão, as telas devem mandar a cor do
  tema"): a tela e a janela ficam sempre na cor do app (os ícones, os títulos, o botão marcado sem cor própria, o Abrir tudo).
  A cor de uma lista, categoria, agenda, banco, cômodo ou pessoa aparece só no botão dela (o pontinho de 10 px; marcado, o
  fundo com 18% da cor e a borda na cor) e onde ela é informação (a etiqueta na linha, o grupo, o gráfico). Onde a coisa tem
  cor, o botão usa a cor dela, não a do app.
