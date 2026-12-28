# Escolhas, caixas de seleção e chaves

Os botões de escolha, o Outro, a chave e a caixa de seleção. As medidas estão em `measures.md`, nesta pasta.

## Escolhas

- Escolhas curtas (categoria, cômodo, quem, onde, a cor) são botões direto na tela, não uma caixa de seleção.
- **Escolhas em botões** (à pergunta, "Em todo lugar"): toda escolha em botões (as dos
  campos, o Tema, o Agrupar por, uma barra de duas ou três opções) é feita de botões com a borda, do mesmo tamanho, lado
  a lado; a marcada fica cheia na cor do app. Nunca a barra cinza com a escolhida em branco (essa é só das **Abas**). A grade estica até a borda do
  campo, sem vão no fim da linha: a última escolha, quando sobra sozinha numa linha, ocupa a linha
  toda (o `semcorte.js` faz isso em toda grade de escolhas, com qualquer número de colunas). As pessoas (Quem participa, Quem faz, Quem recebe) ficam duas por linha, na largura do campo; no computador, numa linha só quando cabem (veja
  **Numa linha quando cabem**).
- **Num filtro, tudo à vista** ("nao deveria ser assim a lsita, deveria
  aparecer todas na tela, conforme padrão"): cada opção de um filtro é um botão na tela, com a cor ou o ícone dela, e o
  **Todas** na frente. Nunca uma caixa fechada para abrir e procurar.
- **O Outro em toda escolha de tempo** (e com o período dos Gráficos: "filtros por data também precisam de um Outro"): toda escolha de
  frequência, de prazo, de duração ou de período com as opções prontas termina no botão **Outro**, com o lápis. Marcado, ele
  abre logo abaixo, no mesmo campo, o número e a unidade («A cada [10] dias», «[45] minutos depois»); quando mais de uma
  unidade faz sentido (minutos e horas; dias, semanas e meses), elas são botões ao lado do número. No período, ele abre o
  **De** e o **Até**. O campo fechado e os avisos dizem o escolhido («A cada 10 dias», «1 a 15 de dez»), nunca só «Outro».
  O que foi guardado e não é uma das prontas abre com o Outro marcado. O servidor aceita o número livre, e fora da faixa a
  tela diz qual é («De 1 a 365 dias.»). A caixa de seleção com poucas opções de tempo vira botões, com o Outro no fim.
- **Sim ou não é a chave**: toda escolha de sim ou não (Preencher também,
  Guardar esta foto, Criar este desconto) é a chave das Configurações, no fim da linha, com o nome à esquerda. Marcar itens
  de uma lista (os achados, as fotos, os itens de uma nota) é o círculo da marca do **Selecionar**, na ponta esquerda da
  linha. Nunca a caixinha quadrada do navegador.
- **Caixas de seleção no visual do app**, nunca a janela do celular: toda caixa abre pelo `selectsheet.js`; as sugestões
  de texto (no lugar do `<datalist>`) e os horários (sem AM/PM) também; nunca `<input type="time">`, `type="date"` nem
  `list=`. A caixa fechada é igual aos outros campos (altura, cantos, seta), no claro e no escuro. Com 8 opções ou mais,
  a janela da caixa tem o **Procurar** no alto, como toda busca: filtra enquanto se escreve, sem
  acento nem maiúscula, e diz quando nada casa; a janela não muda de altura. O teclado do celular só abre com o toque no
  campo; no computador, escrever com a janela aberta já procura, e o Enter escolhe a primeira opção que sobrou.
- **Linha que abre e tem chave** (como no Android): o toque no nome abre a tela ou a janela dela, a chave só liga e desliga, e entre os dois fica a linha fina em
  pé (1 px, 32 px de altura, na cor das linhas).
