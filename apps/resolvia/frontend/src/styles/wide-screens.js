// As telas largas: as colunas e as janelas ao lado.
import { css } from "../../vendor/lit-all.min.js";

export const wideScreensStyles = css`
  @media (min-width: 1000px) {    :host([lado-curto]) .side-link kbd {
      display: none;
    }
  }
  @media (min-width: 1000px) {    /* the sheets become a window in the middle of the screen */
    .sheet {
      left: var(--rv-side-w);
      top: 0;
      bottom: 0;
      height: fit-content;
      max-height: min(86%, calc(100% - 120px)); /* Numa tela baixa, 60 px livres embaixo: o aviso de duas linhas não cobre os botões */
      margin: auto;
      border-radius: 24px;
      --pe-baixo: 22px;
      animation-name: rv-pop;
    }
    /* A pergunta «Salvar as mudanças?» (unsaved-changes.js) no mesmo meio das outras, ao lado da barra; a página que é só a janela não tem barra (as caixas
       de escolha, que abrem fora do app: www/index.html) */
    .root:not(.janela) .sair-fundo {
      padding-left: calc(var(--rv-side-w) + 20px);
    }
    /* As janelas de adicionar e de editar com o dobro da largura (até 1280 px), 24 px de folga de cada lado */
    .sheet.larga {
      max-width: min(1280px, calc(100vw - var(--rv-side-w) - 48px));
    }
  }
  /*
   * Computador, like the InventarIA: wider, sections on the page instead of cards (a big title with
   * its icon and lines between the rows), the notebook with the numbers beside it, two groups side by side
   * and the actions at the top right.
   */
  @media (min-width: 1000px) {
    /* Os cards do Agora lado a lado, na ordem escolhida. Só os da tela (o div); a lista da janela Ordem dos cartões (o ol) fica uma linha por
       cartão, para arrastar */
    div.now-cards {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 18px;
      /* Os dois de uma linha com a altura do maior; um fechado fica só com o título */
      align-items: stretch;
      margin-bottom: 18px;
    }
    .now-cards > .panel {
      margin: 0;
    }
    .now-cards > .panel.fechada {
      align-self: start;
    }
    .now-cards > .panel:only-of-type {
      grid-column: 1 / -1;
    }
    /* No Buscar, cada grupo na largura toda, com os itens dele em duas colunas. Também na tela de uma lista (os grupos, os concluídos), no Comece
       por aqui e nos outros cards do Agora quando estão sozinhos na linha, e nas listas de Minhas listas */
    .grp-cols > .panel.search-list,
    .page > .panel.items,
    .now-cards > .panel.items:only-of-type,
    .panel.grp {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      column-gap: 28px;
      align-content: start;
    }
    .grp-cols > .panel.search-list > :not(.item),
    .page > .panel.items > :not(.item),
    .now-cards > .panel.items:only-of-type > :not(.item),
    .panel.grp > :not(.list-card) {
      grid-column: 1 / -1;
    }
    /* a primeira linha igual nas duas colunas: sem a linha em cima, ou com ela embaixo do título do grupo */
    .page > .panel.items:not(.search-list) > .item:nth-child(-n + 2 of .item),
    .now-cards > .panel.items:only-of-type > .item:nth-child(-n + 2 of .item) {
      border-top: 0;
    }
    /* A linha embaixo do título do grupo aberto é dele, na largura toda; os dois primeiros itens ficam sem a linha em cima */
    .panel.search-list > .grp-h[aria-expanded="true"] {
      border-bottom: 1px solid var(--rv-line);
    }
    .panel.search-list > .item:nth-child(-n + 2 of .item) {
      border-top: 0;
    }
    .panel.grp > .list-card {
      border-top: 1px solid var(--rv-line);
      border-bottom: 0;
    }
    .panel.grp > .list-card:nth-child(-n + 2 of .list-card) {
      border-top: 0;
    }
    /* A linha fina em pé entre as duas colunas, com metade do vão de cada lado */
    .grp-cols > .panel.search-list,
    .page > .panel.items,
    .now-cards > .panel.items:only-of-type,
    .panel.grp {
      column-gap: 0;
    }
    /* A linha vai no da esquerda, e o último sozinho na linha também a tem (antes ia no da direita, e a última linha com um só ficava sem); um item
       sozinho na lista, não */
    .grp-cols > .panel.search-list > .item:nth-child(odd of .item),
    .page > .panel.items > .item:nth-child(odd of .item),
    .now-cards > .panel.items:only-of-type > .item:nth-child(odd of .item),
    .panel.grp > .list-card:nth-child(odd of .list-card) {
      padding-right: 14px;
      box-shadow: inset -1px 0 0 var(--rv-line);
    }
    .grp-cols > .panel.search-list > .item:nth-child(1 of .item):nth-last-child(1 of .item),
    .page > .panel.items > .item:nth-child(1 of .item):nth-last-child(1 of .item),
    .now-cards > .panel.items:only-of-type > .item:nth-child(1 of .item):nth-last-child(1 of .item),
    .panel.grp > .list-card:nth-child(1 of .list-card):nth-last-child(1 of .list-card) {
      box-shadow: none;
    }
    .grp-cols > .panel.search-list > .item:nth-child(even of .item),
    .page > .panel.items > .item:nth-child(even of .item),
    .now-cards > .panel.items:only-of-type > .item:nth-child(even of .item),
    .panel.grp > .list-card:nth-child(even of .list-card) {
      padding-left: 14px;
    }
    /* no Selecionar, o fundo da linha marcada para antes da linha em pé */
    .item.selecting:nth-child(odd of .item) {
      --sel-d: 3px;
    }
    .item.selecting:nth-child(even of .item) {
      --sel-e: 3px;
    }
    /* O último item sozinho na linha, a linha de cima vai também por cima da coluna vazia */
    .grp-cols > .panel.search-list > .item:nth-child(odd of .item):nth-last-child(1 of .item):not(:nth-child(1 of .item))::after,
    .page > .panel.items > .item:nth-child(odd of .item):nth-last-child(1 of .item):not(:nth-child(1 of .item))::after,
    .now-cards > .panel.items:only-of-type > .item:nth-child(odd of .item):nth-last-child(1 of .item):not(:nth-child(1 of .item))::after,
    .panel.grp > .list-card:nth-child(odd of .list-card):nth-last-child(1 of .list-card):not(:nth-child(1 of .list-card))::after {
      content: "";
      position: absolute;
      top: -1px;
      left: 100%;
      width: 100%;
      border-top: 1px solid var(--rv-line);
      pointer-events: none;
    }
    /* As listas em duas colunas com as linhas, como os itens (a deitada entre uma linha e outra, a em pé entre as colunas e, na última sozinha, a de
       cima até o fim); a 2.121.0 tinha tirado */
    .panel.grp > .list-card {
      position: relative;
    }
    /* Como o alto do CorrerIA, o Olá e o título numa coluna, do tamanho deles, e os botões no resto, à direita, da altura dos dois. Sem lugar para
       os nomes (a tela estreita, o zoom), os botões ficam só com o ícone; sem lugar nem assim, vão para a linha de baixo. Nunca por cima do título. */
    .brand-head {
      display: grid;
      /* os botões ficam com o lugar deles só com o ícone (256 px): um título comprido quebra a linha */
      grid-template-columns: minmax(0, max-content) minmax(256px, 1fr);
      column-gap: 20px;
      align-items: start;
    }
    @container (max-width: 380px) {
      .head-row > .top-acts .mic-top .top-lbl {
        display: none;
      }
      .head-row > .top-acts .mic-top {
        width: 44px;
        padding: 0;
        justify-content: center;
        border-radius: 50%;
      }
    }
    .top-acts {
      display: flex;
      align-items: center;
      gap: 8px;
      flex: none;
    }
    .top-acts .btn {
      min-height: 40px;
      border-radius: var(--rv-r-ctl);
      padding: 0 16px;
    }
    /* O Conversar e o Falar com o nome */
    .top-acts .mic-top {
      display: inline-flex;
      align-items: center;
      margin: 0;
      height: 44px;
      width: auto;
      padding: 0 16px 0 12px;
      border-radius: var(--rv-r-ctl);
      gap: 8px;
      font: 600 14px/1 var(--rv-font, inherit);
      color: var(--rv-accent-ink, var(--rv-accent));
    }
    .grp-head,
    .grp-head.desk-only {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 10px 0 12px; 
      border-bottom: 1px solid var(--rv-line);
    }
    .panel.grp.fechada > .grp-head {
      padding-bottom: 10px;
    }
    .grp-head .sec-ic {
      display: grid;
    }
    .grp-head h2 {
      flex: 1;
      min-width: 0;
      font-family: var(--rv-display);
      font-size: 20px;
      font-weight: 600;
      line-height: 1.2;
      letter-spacing: 0;
      text-transform: none;
      color: var(--rv-text);
    }
    .grp-head small {
      display: block;
      color: var(--rv-muted);
      font-size: 14px;
    }
    .sec-ic {
      place-items: center;
      flex: none;
      width: 38px;
      height: 38px;
      border-radius: 11px;
      background: var(--rv-accent-soft);
      color: var(--rv-accent-ink);
    }
    .sec-ic .i {
      width: 21px;
      height: 21px;
    }
    .list-card {
      padding: 13px 8px 14px;
      border-top: 0;
      border-bottom: 1px solid var(--rv-line);
      border-radius: 0;
      transition: background 0.15s;
    }
    .lc-title {
      font-size: 17px;
      font-weight: 500;
    }
    /* Os grupos um embaixo do outro, cada um com as listas em duas colunas (como os grupos do Buscar) */
    .groups.two {
      display: grid;
      gap: 18px;
    }
    .groups.two > .panel {
      margin: 0;
    }
    /* the notebook and, beside it, the numbers. No Agora, o resumo numa coluna só, uma linha por fato. O Procurar e o Abrir/Fechar tudo numa linha
       inteira no alto; embaixo, a folha e o Resumo nas colunas dos cartões, os dois com a mesma altura */
    .home-top {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 18px;
      margin: 0 0 18px;
    }
    .page .home-top > .agora-linha,
    .page .home-top > .home-search {
      order: -1;
      grid-column: 1 / -1;
      margin: 0;
    }
    /* a folha inclinada não passa da coluna: os anéis no alto do Resumo, o canto de baixo no fim dele */
    .home-top > .hero {
      display: grid;
      margin: 20px 4px 6px;
    }
    .home-top > .hero > .hero-card {
      display: grid;
      align-content: center;
    }
    /* o número da folha cresce com ela, como no InventarIA */
    .home-top .hero-big {
      --alto: clamp(76px, 8vw, 104px);
    }
    /* O resumo no cartão Resumo, sem a linha de cima (o título separa) nem a do fim */
    .home-top > .panel.home-resumo {
      display: block;
      margin: 0;
    }
    .home-top > .panel.home-resumo.fechada {
      align-self: start;
    }
    .home-resumo > .facts {
      margin: 0;
      border-top: 0;
    }
    .home-resumo .fact-row:last-child {
      border-bottom: 0;
    }
    .facts {
      display: grid;
      border-top: 1px solid var(--rv-line);
      container-type: inline-size;
    }
    .fact-row .sec-ic {
      display: grid;
      width: 32px;
      height: 32px;
      border-radius: 9px;
    }
    .fact-row .sec-ic .i {
      width: 18px;
      height: 18px;
    }
    .fact-row .sec-ic.late {
      background: var(--rv-late-soft);
      color: var(--rv-late);
    }
    .fact-row .sec-ic.today {
      background: var(--rv-today-soft);
      color: var(--rv-today);
    }
    .fact-row .fact-value {
      margin: 0;
      min-width: 0;
      overflow-wrap: break-word;
      font-weight: 500;
    }
    .fact-row .fv {
      font-family: var(--rv-display);
      font-size: 19px;
      font-weight: 600;
      text-align: right;
      white-space: nowrap;
    }
    .page .home-search {
      margin-top: 22px;
      margin-bottom: 40px;
    }
    .panel.alto-lista + .groups {
      margin-top: 8px;
    }
    /* Com a barra lateral à vista, os Gráficos e o Relatório só nela */
    .more-menu li.na-lateral {
      display: none;
    }
    /* E o ‹ Mais dos Gráficos e do Relatório (abertos pela barra lateral, não pelo Mais) */
    .uplink.na-lateral {
      display: none;
    }
  }
`;
