// Configurações, a aba Dados, as escolhas e o mês pequeno da lateral.
import { css } from "../../vendor/lit-all.min.js";

export const settingsStyles = css`
  /* ---------- page results ---------- */
  .result {
    display: flex;
    gap: 12px;
    align-items: flex-start;
    width: 100%;
    padding: 13px 0;
    text-align: left;
    border-top: 1px solid var(--rv-line);
  }
  .panel > .overline + .result,
  .panel > .result:first-child {
    border-top: 0;
  }
  .result .dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--c);
    margin-top: 6px;
    flex: none;
  }
  .time-chip button {
    width: 26px;
    height: 26px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    color: inherit;
  }
  .time-chip .i {
    width: 15px;
    height: 15px;
  }
  /* Mais › Configurações › Integrações: Usar a integração, then how it is going */
  .integ-switch + .ai-state {
    margin-top: 8px;
  }
  .ai-state {
    display: flex;
    gap: 12px;
    align-items: flex-start;
    padding: 12px 14px;
    border-radius: 14px;
    background: var(--rv-surface-2);
  }
  .ai-state .dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    margin-top: 6px;
    flex: none;
    background: var(--rv-faint);
  }
  .ai-state.warn .dot {
    background: #e8a317;
    box-shadow: 0 0 0 3px rgba(232, 163, 23, 0.2);
  }
  .ai-state.bad .dot {
    background: var(--rv-late);
    box-shadow: 0 0 0 3px var(--rv-late-soft);
  }
  .ai-state span {
    display: block;
    font-size: 14px;
    color: var(--rv-muted);
    line-height: 1.45;
  }
  /* a long choice ends in "…" before the arrow, never cut */
  .select {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  /* Horário e data (when-picker.js): a field like the others, the value and a small icon; it opens the app's window */
  .pickf {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
    min-height: 50px;
    padding: 0 12px 0 14px;
    border: 1.5px solid var(--rv-field-line);
    border-radius: var(--rv-r-ctl);
    background: var(--rv-bg);
    color: var(--rv-text);
    font-size: 16px;
    line-height: 1.2;
    text-align: left;
    white-space: nowrap;
  }
  .pickf:focus-visible {
    outline: 0;
    border-color: var(--rv-accent);
  }
  .pickf .pf-v {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    font-weight: 600;
  }
  .pickf.t .pf-v {
    font-family: var(--rv-display);
    font-size: 19px;
    font-variant-numeric: tabular-nums;
  }
  .pickf > .i {
    width: 18px;
    height: 18px;
    color: var(--rv-muted);
  }
  .pickf.sm {
    min-height: 36px;
    gap: 6px;
    padding: 0 8px 0 10px;
    border-radius: 10px;
    background: var(--rv-bg);
    font-size: 15px;
  }
  .pickf.sm.t .pf-v {
    font-size: 17px;
  }
  .pickf.sm > .i {
    width: 15px;
    height: 15px;
  }
  /* Verificar de novo (IA, Falar): the width of the card on the phone, like the buttons of Dados */
  .ai-actions .btn {
    flex: 1 1 100%;
    width: 100%;
    min-height: 50px;
  }
  /* No computador, 280 px, à direita */
  @media (min-width: 1000px) {    .ai-actions .btn {
      flex: none;
      width: 280px;
      max-width: 100%;
    }
  }
  /* Dois botões no fim do cartão (o Testar e o Apagar dos Voos), lado a lado e do mesmo tamanho; no cartão de meia largura do computador, os dois
     dividem a linha */
  .ai-actions.two {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
    margin-top: 8px;
  }
  .ai-actions.two .btn {
    width: auto;
    min-width: 0;
  }
  @media (min-width: 1000px) {
    .ai-actions.two {
      grid-template-columns: repeat(2, minmax(0, 280px));
      justify-content: end;
    }
  }
  .panel > .overline + .data-row {
    border-top: 0;
    padding-top: 4px;
  }
  .btn.sm {
    flex: none;
    min-height: 40px;
    font-size: 14px;
    padding: 0 14px;
    border-radius: 12px;
    gap: 6px;
    text-decoration: none;
    color: var(--rv-text);
  }
  .btn.danger.sm {
    color: var(--rv-late);
  }
  .opts .ot span {
    display: block;
    margin-top: 2px;
    font-size: 14px;
    line-height: 1.4;
    color: var(--rv-muted);
  }
  /* Dados: the buttons of the family (the GerencIA is the model): the width of the card on the phone (250 px from
     1000 px on), the same height, the icon beside the text; Criar backup full, the others with a border, Apagar tudo red */
  .opts .btn,
  #dados .opts .btn,
  #dados .sec-actions .btn {
    flex: 1 1 100%;
    width: 100%;
    min-height: 50px;
    font-size: 15px;
    padding: 0 18px;
    justify-content: center;
    white-space: nowrap;
  }
  @media (min-width: 1000px) {
    .opts .btn,
    #dados .opts .btn,
    #dados .sec-actions .btn {
      flex: none;
      width: 280px;
    }
  }
  /* Nas linhas de dois das Configurações o cartão tem meia largura; os dois botões dividem a linha até 280 px cada, sem sair do cartão, e o Baixar
     de cada formato fica à direita da linha */
  @media (min-width: 1000px) {    /* O último cartão, sozinho na linha, usa a largura toda (como no MemorIA) */
    .cfg-pairs:not(.config-everything) > #dados > .panel:nth-last-child(1 of .panel):nth-child(odd of .panel:not(.data-notice)) {
      grid-column: 1 / -1;
    }
  }
  .data-item b {
    display: block;
    font-weight: 600;
    font-size: 15px;
    font-variant-numeric: tabular-nums;
  }
  .data-item span {
    display: block;
    font-size: 13px;
    color: var(--rv-muted);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  /* O porquê inteiro, em quantas linhas precisar (o que não voltou de um backup) */
  .data-item p {
    margin: 2px 0 0;
    font-size: 13.5px;
    line-height: 1.4;
    color: var(--rv-muted);
  }
  .sheet .confirm-text + .data-list {
    margin-top: -14px;
  }
  .side-brand {
    font-family: var(--rv-display);
    font-size: 23px;
    font-weight: 700;
    line-height: 1;
    padding: 4px 10px 18px;
    color: var(--rv-text);
  }
  .side-brand span {
    color: var(--rv-accent-ink);
  }
  .side-nav {
    display: grid;
    gap: 2px;
  }
  .side-link {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    min-height: 40px;
    padding: 8px 10px;
    border-radius: 10px;
    text-align: left;
    color: var(--rv-text);
    font-weight: 500;
  }
  .side-link .i {
    width: 20px;
    height: 20px;
    flex: none;
    color: var(--rv-muted);
  }
  .side-link:hover {
    background: var(--rv-surface-2);
  }
  .side-link[aria-current="page"] {
    background: var(--rv-surface);
    box-shadow: inset 3px 0 0 var(--rv-accent);
    font-weight: 600;
  }
  .side-link[aria-current="page"] .i {
    color: var(--rv-accent-ink);
  }
  .side-fold .i {
    width: 20px;
    height: 20px;
  }
  @media (min-width: 1000px) {    /* the sheets become a window in the middle of the screen */
    .sheet {
      left: var(--rv-side-w);
      top: 0;
      bottom: 0;
      height: fit-content;
      max-height: 86%;
      margin: auto;
      border-radius: 24px;
      --footer-bottom: 22px; /* no meio da tela, longe da borda do aparelho (o tablet deitado) */
      animation-name: rv-pop;
    }
    /* As janelas de adicionar e de editar com o dobro da largura (até 1280 px), 24 px de folga de cada lado */
    .sheet.is-wide {
      max-width: min(1280px, calc(100vw - var(--rv-side-w) - 48px));
    }
    /* a wide sheet: the import tiles stop being squares */
    .imp-tile {
      aspect-ratio: auto;
      min-height: 96px;
    }
  }
  /* Dentro do CorrerIA, com a Conversa aberta ao lado (fixada ou não), a janela no meio do lugar livre à esquerda dela e da folha das Anotações
     embaixo dela, nunca embaixo (o _chatLado do wall-panel.js põe o chat-lado e o --chat-free); a janela larga com a largura desse lugar. Sem a
     Conversa, como sempre. */
  :host([chat-lado]) .sheet {
    left: 0;
    right: var(--chat-free, 0px);
  }
  :host([chat-lado]) .sheet.is-wide {
    max-width: min(1280px, calc(100vw - var(--chat-free, 0px) - 48px));
  }

  /* CronologIA on the computer: the small month and the calendars of the sidebar */
  .side-month {
    margin: 18px 0 0;
    padding: 0 4px;
  }
  .sm-head {
    display: flex;
    align-items: center;
    gap: 2px;
    padding: 0 0 4px 6px;
  }
  .sm-head b {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    font-family: var(--rv-display);
    font-size: 17px;
    font-weight: 600;
  }
  /* O Hoje do mês da barra (só longe de hoje), na cor do app, sem caixa */
  .sm-today {
    flex: none;
    display: inline-flex;
    align-items: center;
    gap: 4px;
    height: 30px;
    padding: 0 6px;
    border: 0;
    border-radius: 8px;
    background: none;
    color: var(--rv-accent-ink);
    font: inherit;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
  }
  .sm-today .i {
    width: 15px;
    height: 15px;
  }
  .sm-grid {
    display: grid;
    grid-template-columns: repeat(7, 1fr);
    gap: 1px;
    text-align: center;
  }
  .sm-wd {
    font-size: 12px;
    font-weight: 600;
    color: var(--rv-muted);
    padding: 4px 0;
  }
  .sm-day {
    height: 32px;
    border-radius: 50%;
    font-size: 13px;
    font-variant-numeric: tabular-nums;
    color: var(--rv-text);
  }
  .sm-day.out {
    color: var(--rv-muted);
  }
  .sm-day.today {
    color: var(--rv-accent-ink);
    font-weight: 700;
  }
  .sm-day.sel {
    background: var(--rv-accent);
    color: var(--rv-on-accent);
    font-weight: 700;
  }
  /* O número num círculo (verde com tudo feito, vermelho com algo para trás), as cores do dia embaixo e a faixa das férias; no computador, o mês
     grande do Calendário some */
  .sm-day {
    height: 38px;
    border-radius: 10px;
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 2px;
  }
  .sm-day .num {
    width: 24px;
    height: 24px;
    line-height: 24px;
    border-radius: 50%;
  }
  .sm-day .dots {
    display: flex;
    gap: 2px;
    height: 4px;
  }
  .sm-day .dots i {
    width: 4px;
    height: 4px;
    border-radius: 50%;
  }
  .sm-day.out .dots {
    opacity: 0.45;
  }
  .sm-day.all-done:not(.sel) .num {
    color: var(--rv-ok-ink);
    background: var(--rv-ok-soft);
  }
  .sm-day.left:not(.sel) .num {
    color: var(--rv-late-ink);
    background: var(--rv-late-soft);
  }
  .sm-day.out.all-done:not(.sel) .num,
  .sm-day.out.left:not(.sel) .num {
    background: none;
  }
  .sm-day.sel .dots i {
    box-shadow: 0 0 0 1px var(--rv-on-accent);
  }
  .sm-day.away::after {
    content: "";
    position: absolute;
    left: 18%;
    right: 18%;
    bottom: 0;
    height: 2px;
    border-radius: 2px;
    background: var(--rv-accent);
    opacity: 0.45;
  }
  @media (min-width: 1000px) {
    .cal-page .month {
      display: none;
    }
  }
  @media (min-width: 1000px) {
    .page.cal-page {
      max-width: none;
    }
  }
  /*
   * Computador, like the InventarIA: wider, the actions at the top right, sections on the page instead
   * of cards (a big title with its icon, lines between the rows) and Agora in two columns.
   * The calendar keeps its cards (the grid needs them).
   */
  @media (min-width: 1000px) {    /* Como o alto do CorrerIA, o Olá e o título numa coluna, do tamanho deles, e os botões no resto, à direita, da altura dos dois. Sem lugar para os
   nomes (a tela estreita, o zoom), os botões ficam só com o ícone; sem lugar nem assim, vão para a linha de baixo. Nunca por cima do título. No
   Calendário, o Olá e os botões na mesma linha. */
    .brand-head {
      display: grid;
      /* os botões ficam com o lugar deles só com o ícone (224 px): um título comprido quebra a linha */
      grid-template-columns: minmax(0, max-content) minmax(224px, 1fr);
      column-gap: 20px;
      align-items: start;
    }
    .cal-page > .head-row > .eyebrow {
      flex: none;
    }
    .cal-page > .head-row > .top-acts {
      flex: 1 1 0;
      flex-wrap: wrap;
      justify-content: flex-end;
      min-width: 0;
      container-type: inline-size;
    }
    @container (max-width: 470px) {
      .head-row > .top-acts:has(.full-top) .mic-top .top-lbl {
        display: none;
      }
      .head-row > .top-acts:has(.full-top) .mic-top {
        width: 44px;
        padding: 0;
        justify-content: center;
        border-radius: 50%;
      }
    }
    @container (max-width: 360px) {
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
      width: auto;
      height: 44px;
      padding: 0 16px 0 12px;
      border-radius: 10px;
      gap: 8px;
      font-size: 14px;
      font-weight: 600;
      line-height: 1;
    }
    /* No computador também, cada seção é um cartão (antes, as seções ficavam soltas na página) */
    /* Calendário: the top line goes across the page, so the actions sit at the top right, above the arrows */
    .cal-month-box {
      flex: 1;
    }
    /* Os cartões do Agora numa grade de duas colunas, em mosaico (o _mosaico põe a .mosaic e o --mosaic de cada um: as linhas de 2 px que ele ocupa);
       a Rotina da casa na largura toda */
    .now-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 0 18px;
      align-items: start;
    }
    .now-grid > * {
      min-width: 0;
    }
    /* O dense põe no vão antes de um cartão na largura toda o primeiro dos seguintes que cabe nele */
    .now-grid.mosaic {
      grid-auto-rows: 2px;
      grid-auto-flow: row dense;
      row-gap: 0;
      align-items: stretch;
    }
    .now-grid.mosaic > * {
      margin: 0 0 18px;
      grid-row-end: span var(--mosaic, 1);
    }
    .now-grid.mosaic.measuring > *,
    .now-grid.mosaic > .folded {
      align-self: start;
    }
    /* Os fechados com a altura do mais alto deles (o --folded-h do _mosaico), com o título no meio */
    .now-grid.mosaic:not(.measuring) > .folded {
      min-height: var(--folded-h, 0);
      display: flex;
      flex-direction: column;
      justify-content: center;
    }
    /* Os cartões do Relatório no mesmo mosaico do Agora (o _mosaicoDe) */
    .rep-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 0 18px;
      align-items: start;
    }
    .rep-grid > * {
      min-width: 0;
    }
    .rep-grid > .g-full {
      grid-column: 1 / -1;
    }
    .rep-grid.mosaic {
      grid-auto-rows: 2px;
      grid-auto-flow: row dense;
      row-gap: 0;
      align-items: stretch;
    }
    .rep-grid.mosaic > * {
      margin: 0 0 18px;
      grid-row-end: span var(--mosaic, 1);
    }
    .rep-grid.mosaic.measuring > *,
    .rep-grid.mosaic > .folded {
      align-self: start;
    }
    .rep-grid.mosaic:not(.measuring) > .folded {
      min-height: var(--folded-h, 0);
      display: flex;
      flex-direction: column;
      justify-content: center;
    }
    .now-grid > .panel.chores {
      grid-column: 1 / -1;
    }
    /* as rotinas e as manutenções em duas colunas, com a linha fina em pé entre elas; o título, a escolha de quem e o
       Concluídas na largura do cartão */
    .now-grid .panel.chores {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      column-gap: 0;
      align-content: start;
    }
    .now-grid .panel.chores > :not(.chore):not(.maint) {
      grid-column: 1 / -1;
    }
    .now-grid .panel.chores > .chore:nth-child(odd of .chore:not(.done)),
    .now-grid .panel.chores > .chore.done:nth-child(odd of .chore.done),
    .now-grid .panel.chores > .maint:nth-child(odd of .maint) {
      box-shadow: inset -1px 0 0 var(--rv-line);
      margin-right: 0;
    }
    /* Um cartão só (ou sozinho entre dois largos), na largura toda; os Remédios de hoje com as doses em duas colunas; o nome de cada pessoa, o aviso
       dos atrasados e o resto na largura do cartão */
    .now-grid.solo > :not(.calendar-leaf):not(.home-summary),
    .now-grid > .is-wide {
      grid-column: 1 / -1;
    }
    .now-grid.solo .panel.meds,
    .now-grid > .panel.meds.is-wide {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      column-gap: 12px;
      align-items: start;
    }
    .now-grid.solo .panel.meds > :not(.dose),
    .now-grid > .panel.meds.is-wide > :not(.dose) {
      grid-column: 1 / -1;
    }
    /* O Procurar numa linha só dele, com o mesmo vão dos cartões embaixo */
    .now-page > .now-search {
      margin-bottom: 18px;
    }
    /* Os Avisos do GerencIA também, o título na largura do cartão; sempre no computador, como a Rotina da casa, os Avisos e as Tarefas na largura
       toda, as linhas em duas colunas e a linha fina em pé entre elas (as sem prazo, .sem, depois do título delas, começam de novo na esquerda) */
    .now-grid > .panel.gerencia-notices,
    .now-grid > .panel.everyone {
      grid-column: 1 / -1;
    }
    .now-grid .panel.gerencia-notices,
    .now-grid .panel.everyone {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      column-gap: 0;
      align-content: start;
    }
    .now-grid .panel.gerencia-notices > :not(.bill),
    .now-grid .panel.everyone > :not(.chore) {
      grid-column: 1 / -1;
    }
    /* A linha em pé dos avisos era o box-shadow do aviso, que tem os cantos redondos e a margem: saía em pedaços curvos. Agora é um traço reto, do
       lado de fora do aviso da esquerda, que cobre também a margem de cima e de baixo: uma linha só, de cima até o fim */
    .now-grid .panel.gerencia-notices > .bill {
      position: relative;
    }
    .now-grid .panel.gerencia-notices > .bill:nth-child(odd of .bill) {
      margin-right: 0;
      padding-right: 20px;
    }
    .now-grid .panel.gerencia-notices > .bill:nth-child(odd of .bill)::after {
      content: "";
      position: absolute;
      top: -2px;
      bottom: -2px;
      right: 0;
      width: 1px;
      background: var(--rv-line);
    }
    .now-grid .panel.everyone > .chore:not(.sem):nth-child(odd of .chore:not(.sem)),
    .now-grid .panel.everyone > .chore.sem:nth-child(odd of .chore.sem) {
      box-shadow: inset -1px 0 0 var(--rv-line);
    }
    /* A linha deitada entre uma linha e outra (a de cima de cada tarefa, menos as duas primeiras de cada parte) */
    .now-grid .panel.everyone > .chore {
      border-top: 1px solid var(--rv-line);
      padding-top: 6px;
      padding-bottom: 6px;
    }
    .now-grid .panel.everyone > .chore:not(.sem):nth-child(-n + 2 of .chore:not(.sem)),
    .now-grid .panel.everyone > .chore.sem:nth-child(-n + 2 of .chore.sem) {
      border-top: 0;
    }
  }
`;
