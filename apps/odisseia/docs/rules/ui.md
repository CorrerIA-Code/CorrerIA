# OdisseIA: a tela

Como cada padrão é feito aqui. As regras de todos estão na skill `ui-standards`. Os caminhos são a partir de `apps/odisseia/`.

- Tudo em português do Brasil, sem palavras em inglês na tela. **Menos é mais**: textos curtos, sem avisos repetidos.
- Celular primeiro (390 px; nada passa da largura em 320 px); com 1000 px ou mais, a barra lateral (`#sidebar`) no lugar da de
  baixo e as janelas no meio. Tema claro e escuro.
- **Os botões de uma janela** vão no `pe` da folha, nunca no fim do `corpo`: o `renderDialogWindow` deixa o pé preso no fim dela.
  Janela nova com botões entra na lista `dialogs()` do `tests/test_screen_window_footer.py`.
- A barra de baixo: **Agora**, **Mídias** (a rota é `/buscar`), o **+** (Adicionar, só o ícone), **Concluídos** e **Mais**; sem guardar o que foi concluído, os **Gráficos** no lugar do Concluídos (e fora do Mais).
- **Caixas de seleção no visual do app** (`select-sheet.js`): a temporada e o episódio são `<select class="inp select">`.
- Ícones: `hdr()` e `card()` (o cabeçalho com o ícone), `lbl()` (o ícone pequeno antes do título de cada campo) e `SCREEN_ICON`; o `default_value()` do `tests/test_screen.py` confere os cartões e os botões.
- Contrair e expandir: o `hdr()` com `data-fold` e `odisseia-fechadas` no localStorage.
- O cartão **Novidades para ler** do **Agora** (`newsToRead`: uma linha por jogo acompanhado com novidade nova; a novidade conta como lida quando a lista dela aparece na tela, `lookNews` e `markNewsSeen`, não ao abrir a ficha) e o número vermelho ao lado do **Agora** (`numberNow`): quantas linhas o cartão tem, e nada mais do OdisseIA conta; escondido ou desligado, sem número. As por ler (`news_unread`) vão no `novas` do estado e do `/api/rev`, sem mudar a `rev`, e na ferramenta `agora`.
- O **ingresso** que abre o **Agora** (`ingresso`): o número é o do `sensor.odisseia_sai_hoje` e as contas de baixo são o Na lista e o Em andamento do Relatório; mudou uma, mude a outra. No celular ele vem logo embaixo do título; no computador é o primeiro do `.g-mosaic`, com um cartão ao lado (o `mosaicGrid` o põe na largura toda quando, sozinho na coluna, ele ficaria comprido demais). Não fecha nem entra na Ordem dos cartões.
- As **Categorias** na barra lateral (`categoriesSide`, só no computador): o número da linha é o da lista que o toque abre (`categoryOnly`), todas as situações; a letra é uma só na lista inteira, a maior em que todo nome cabe numa linha (`sideFont`, de 16 a 13 px).
- Categorias são por tipo; com **Categorias únicas** ligado todos os tipos têm a mesma lista (as de mesmo nome viram uma ao ligar), e o filtro de categoria da aba **Mídias** só vale com um tipo ou com as únicas.
- Em **Mais › Categorias**, o **+** cria a categoria; o botão **Nova categoria** só aparece com a lista vazia; na nova, **Adicionar** e **Adicionar outra**. O Nome é o primeiro campo da janela e nunca fecha (`FIELD_NAME`).
- O **+** abre o Adicionar já no tipo da aba (o de **Mídias** ou o de **Concluídos**); o Falar do alto abre o Adicionar ouvindo e o nome falado vai para a busca.
- Numa casa nova, **Marcar quem vê** começa desligado; os testes começam como casa que já usava.
- **Gráficos**: cada gráfico dos Gráficos traz `frase` e `sinal` (`ruim`, `bom`, `neutro`) e leva a uma ação; contagem parada não entra. Os de `rel: true` (`REPORT_ONLY`: gêneros, plataformas, categorias) só no Relatório. O que está parado usa o log do andamento (`progress_record` no `save_titles`, nunca segura a gravação) e, antes dele, o `atualizado`. A ferramenta `indicadores` (`report_odisseia.indicators`, os ids no DOCS) sai das mesmas funções da tela; com `graficos: true`, menos de 6 KB.
- No **Concluídos**, **Agrupar por Nenhum** é um grupo só ("Títulos") e o Abrir/Fechar tudo dos grupos aparece mesmo assim.
- **«Como faço para…?»**: a pergunta de como usar o app (`how`, no `manual.py`) leva ao pedido da Conversa os trechos do
  `DOCS.md`; os caminhos em negrito (`**Mais › Configurações › Opções › O que sai**`) viram o Abrir (`open-path.js`). Por isso, todo
  caminho do manual vai por inteiro, com os nomes da tela: o `test_how_to_use.py` abre um por um.
- **O site do CorrerIA**: o cartão ou a frase que só existe com o Home Assistant pergunta ao `appsDoSite.casa()` (`ha`, `aparelhos`) antes de
  aparecer. O resto: a skill `self-hosted`.
- **Ordenar por**: `filtered()` não ordena; quem ordena é o `sortBy`, dentro de cada grupo. De início, Mídias vai pelo `criado` e Concluídos pelo `visto_em`, os mais novos primeiro; o toque no escolhido inverte, e o título sem o dado fica no fim. **Capas** no computador é a parede (`posterTit`, a peça do Adicionar); no celular, a linha com a capa.
- Categorias com cor (uma das 12 da paleta); sem cor, `title_rules.free_color`; escolher a categoria no título fecha a janela da escolha.
