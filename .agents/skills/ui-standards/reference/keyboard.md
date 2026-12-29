# Teclado e foco

As regras do teclado no computador e no celular.

## Teclado

- **No celular, nada abre o teclado sozinho**: ali, o teclado só abre quando a pessoa toca no campo. Abrir uma aba, uma janela, a Conversa ou um
  formulário não põe o foco num campo; o foco que o app põe só vale se a pessoa já estava escrevendo (o `tecladoCalmo`
  segura isso em todos os apps; `data-escrever` marca uma área onde o toque é para escrever, como a folha do MemorIA).
- **No computador, o cursor já no campo**, para sair digitando (o `accessibility.js`, igual em todos): na janela que abre, o primeiro campo de texto que se
  vê sem rolar; na tela que chega (uma aba, um botão, o Voltar, o módulo que abre), o **Procurar** dela. Numa tela sem ele em que se escreve (a
  Conversa), ponha `data-main-field` no campo; numa de números, nada. Num campo já escrito, o cursor vai para o fim. O campo que o app escolhe numa
  janela fica, e quem já escreve ou já tocou noutra coisa também. O cursor não rola a página nem abre a lista de sugestões, que espera a pessoa
  escrever (`accessibility.placing`). Para deixar um campo de fora, `data-no-cursor` nele ou em volta (o Procurar da Tela cheia; a legenda da foto aberta,
  em que as setas passam as fotos). O que se atualiza
  sozinho só espera pelo campo **com** texto. O `screen_reader.py` confere em cada tela e janela da régua e do pé.
- **Teclado no computador** (o `keyboard-keys.js`, igual em todos):
  com uma janela aberta, o Tab fica dentro dela (da última para a primeira e o contrário) e o foco vai para o primeiro campo dela ao
  abrir (sem campo, para a janela); o Tab para uma vez em cada campo de escolhas (no escolhido, ou no primeiro) e vai para o que vem depois dele,
  também nas cores, nos rádios (a Duração estimada) e fora de uma janela; as setas andam entre as
  opções e o Enter ou o Espaço escolhe (num rádio, a seta já escolhe): para o lado, a opção do lado; para cima e para baixo, a da linha de cima ou de baixo, na
  mesma coluna, e sem linha ali, o campo
  de antes ou o seguinte; os títulos que fecham e abrem (seções, campos, grupos, Filtros, Agrupar por) ficam fora do
  Tab; também ficam fora o **Abrir tudo** e o **Fechar tudo**, o X que fecha a janela, a alça de arrastar e
  a lixeira sozinha de uma linha, o ‹ Voltar do alto de uma janela (o Esc faz o mesmo), o
  **Ver mais** de uma lista, os links das
  fontes de uma pesquisa e os rótulos de uma ficha que levam a outra tela: `tabindex="-1"` neles (o Voltar e o Ver mais, o `keyboard-keys.js` põe sozinho); o mouse e o dedo continuam iguais, e o Esc fecha a janela; numa busca com a lista de resultados embaixo, a seta para
  baixo vai do campo ao primeiro resultado, as setas andam entre eles (para cima no primeiro, volta ao campo) e o Tab pula
  a lista. Com os resultados em vários cartões, a seta passa de um cartão para o outro. Numa linha com mais de um botão (o
  círculo, o lápis, a chave), as setas para cima e para baixo param no que abre o item, e as do lado andam entre os botões da
  linha. **A linha que se arrasta ou se apaga vale também pelo teclado** (o `accessibility.js`, ligado pelo `keyboard-keys.js`): com o foco em qualquer
  coisa dela, o Alt com as setas para cima e para baixo a leva de lugar, com o foco junto e o lugar novo dito ao leitor de tela, e o Alt+Delete
  toca na lixeira. A alça é o `.grip`, com «Arrastar <nome>» no `aria-label`, e quem arrasta ouve também o `row-move` nela; a lixeira, um botão que
  começa com Apagar, Tirar, Remover ou Excluir, na mesma linha (`li`, `tr` ou `data-row`). Sem outro botão nem campo na linha, a lista ganha **uma** parada do Tab, na
  primeira lixeira ou alça, e as setas andam entre as linhas. Numa tela sem o campo de busca, a lista é comum e o Tab passa por ela. O app marca cada cartão da lista com
  `data-resultados`, cada linha com `data-resultado` (não precisa em `li`, `tr` e `role="option"`) e, na linha em que o
  primeiro botão não é o que abre, esse botão com `data-abre`. Depois de a tela ser desenhada de novo, o foco volta para o mesmo botão. Atalhos: o **F2** é o Adicionar do meio (o + da barra); o **F4** toca no botão
  verde da janela aberta (o Salvar, o Adicionar) ou, sem janela, no do cartão onde está o foco. O **F1** põe o foco no
  **Procurar** da janela aberta ou, sem janela, no da tela; o **F3** abre a Conversa
  e, com ela aberta, fecha; o
  **Ctrl+>** é o **Abrir tudo**, o **Ctrl+<** é o **Fechar tudo** e o **F6** faz o que o botão diz. Passando o mouse, o botão diz a
  tecla («Salvar (F4)»).
- **O contorno do foco só com o teclado**: o
  `:focus-visible` desenha o contorno só quando a pessoa anda pelo teclado; nunca no clique do mouse nem no toque, também
  quando o app põe o foco de volta depois de desenhar a tela (o mesmo botão, a linha). O `keyboard-keys.js` marca o jeito da
  última mexida no `data-foco` do `<html>` e do host do app: «teclado» com o Tab e as setas, «ponteiro» com o mouse e o
  dedo; o CSS só desenha com `data-foco="teclado"`. O contorno tem 2 px, na cor do app, com os cantos do próprio elemento
  (o `border-radius` dele); nas linhas de uma lista, por dentro (`outline-offset: -2px`), para não passar da borda do
  cartão. O campo de texto com o foco continua com a borda na cor do app.
- **O leitor de tela**: a janela tem o título (`h2` ou `h3`), que vira o nome dela, e recebe o foco ao abrir (no computador, o primeiro campo dela), também no celular (o teclado não abre);
  fechada, o foco volta para quem a abriu. O botão só com ícone tem `aria-label`, que contém o que está escrito nele. A opção escolhida é o `on`
  (o `accessibility.js` põe o `aria-pressed`) ou diz sozinha; o dia de hoje e a hora de agora, o `aria-current`. O desenho com letras é
  `role="img"` com os números no `aria-label`. Um aviso sem lugar na tela: `accessibility.say("…")`. O `screen_reader.py` confere (a skill `testing`).
- Com o foco num campo, ou quando o teclado muda a altura da tela, as páginas em volta do app (a do Home Assistant)
  voltam para o começo (`tecladoCalmo`).
- **A tecla / leva ao Procurar**: no
  computador, a tecla **/** põe o cursor no **Procurar** da tela; numa tela sem ele, abre a busca do app. Não vale com uma
  janela aberta, com o Ctrl, o Alt ou o Cmd apertado nem enquanto se escreve. O campo mostra a dica «/» no fim, só com
  1000 px ou mais e mouse, enquanto está vazio e sem o cursor.
