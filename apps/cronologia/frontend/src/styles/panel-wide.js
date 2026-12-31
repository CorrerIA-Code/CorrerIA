// O painel na TV e nas telas largas.
import { css, unsafeCSS } from "../../vendor/lit-all.min.js";

/** O alto do painel com n botões ou mais (a temperatura ao lado do relógio ocupa o lugar de um), só com os ícones; o nome fica no title. */
const onlyIcons = (n) => {
  const has = (k) => `:has(${Array(k).fill(".full-btn").join(" ~ ")})`;
  const head = unsafeCSS(`.wall-panel > .brand-head:has(.wall-ask):is(${has(n)}, :has(.full-temp)${has(n - 1)})`);
  return css`
    ${head} .full-btn {
      width: 44px;
      padding: 0;
      justify-content: center;
    }
    ${head} .full-btn .top-lbl {
      display: none;
    }
    ${head} .full-btn.conv > .side-badge {
      position: absolute;
      top: -6px;
      right: -6px;
      margin: 0;
      box-shadow: 0 0 0 2px var(--rv-bg);
    }
  `;
};

export const panelWideStyles = css`
  /* The Tempo of the CorrerIA as a forecast; O azul da chuva mais escuro no claro (dava 2,8 de contraste) */
  .wall-panel {
    --wall-rain: #1d6aa8;
  }
  :host([dark]) .wall-panel {
    --wall-rain: #4a9fe0;
  }
  .wall-tp-now {
    display: flex;
    align-items: center;
    gap: 14px;
    margin-top: 6px;
  }
  .wall-tp-ic {
    flex: none;
    color: var(--rv-accent-ink, var(--rv-accent));
  }
  .wall-tp-ic .i {
    width: 54px;
    height: 54px;
    stroke-width: 1.6;
  }
  .wall-tp-num {
    flex: 1;
    min-width: 0;
    display: grid;
  }
  .wall-tp-num b {
    font: 700 46px/0.95 var(--rv-display, inherit);
    font-variant-numeric: tabular-nums;
  }
  .wall-tp-num b small {
    font-size: 20px;
    vertical-align: top;
    color: var(--rv-muted);
  }
  .wall-tp-num > span {
    color: var(--rv-muted);
    font-size: 15px;
    margin-top: 2px;
  }
  .wall-tp-today {
    flex: none;
    display: grid;
    gap: 3px;
    justify-items: end;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
  }
  .wall-tp-today > span,
  .wall-tp-days .ch {
    display: inline-flex;
    align-items: center;
    gap: 2px;
  }
  .wall-tp-today .i {
    width: 15px;
    height: 15px;
  }
  .wall-tp-today .mn,
  .wall-tp-days .mn {
    color: var(--rv-muted);
  }
  .wall-tp-today .ch,
  .wall-tp-days .ch {
    color: var(--wall-rain);
  }
  .wall-tp-air {
    display: flex;
    gap: 6px;
    margin: 8px 0 0;
    font-size: 14px;
    color: var(--rv-muted);
  }
  .wall-tp-air .i {
    flex: none;
    width: 17px;
    height: 17px;
  }
  .wall-tp-air small {
    display: block;
    font-size: 14px;
    color: var(--rv-text);
  }
  .wall-tp-air.bad b,
  .wall-tp-air.bad .i {
    color: var(--rv-late);
  }
  .wall-tp-days {
    list-style: none;
    margin: 12px 0 0;
    padding: 10px 0 0;
    border-top: 1px solid var(--rv-line);
    display: grid;
    grid-template-columns: repeat(var(--n, 5), minmax(0, 1fr));
    gap: 2px;
  }
  .wall-tp-days li {
    display: grid;
    justify-items: center;
    gap: 2px;
    padding: 4px 0;
    border-radius: 12px;
    font-variant-numeric: tabular-nums;
  }
  .wall-tp-days li:first-child {
    background: color-mix(in srgb, var(--rv-accent) 12%, transparent);
  }
  .wall-tp-days .d {
    font-size: 13px;
    font-weight: 600;
    color: var(--rv-muted);
  }
  .wall-tp-days .i {
    width: 24px;
    height: 24px;
    color: var(--rv-accent-ink, var(--rv-accent));
  }
  .wall-tp-days li.raining .i {
    color: var(--wall-rain);
  }
  .wall-tp-days .ch {
    font-size: 12px;
    min-height: 15px;
  }
  .wall-tp-days .ch .i {
    width: 11px;
    height: 11px;
    color: inherit;
  }
  /* The search of Tarefas do dia, the found ones (a tap opens the sheet); The field always in sight */
  /* 1.146.0 («Toda busca igual»): o fundo cinza, a borda e os cantos do Procurar das Configurações */
  /* No alto do painel, ao lado do Pedir algo (a mesma altura), e os achados embaixo dele, por cima do painel */
  .wall-search {
    position: relative;
    display: flex;
    align-items: center;
    gap: 10px;
    box-sizing: border-box;
    height: 46px;
    margin: 0;
    padding: 0 4px 0 14px;
    border: 1px solid var(--rv-field-line);
    border-radius: 12px;
    background: var(--rv-surface-2);
  }
  .wall-search:focus-within {
    border-color: var(--rv-accent);
  }
  .wall-search > .i {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-muted);
  }
  .wall-search input {
    flex: 1;
    min-width: 0;
    height: 100%;
    border: 0;
    outline: 0;
    background: transparent;
    color: var(--rv-text);
    font: inherit;
    font-size: 16px;
  }
  /* Só o X daqui */
  .wall-search input::-webkit-search-cancel-button {
    display: none;
    -webkit-appearance: none;
  }
  .wall-search-x {
    flex: none;
    width: 38px;
    height: 38px;
    display: grid;
    place-items: center;
    border: 0;
    border-radius: 50%;
    background: transparent;
    color: var(--rv-muted);
    cursor: pointer;
  }
  .wall-search-x .i {
    width: 18px;
    height: 18px;
  }
  /* sempre logo depois do relógio (a mesma ordem 4 do Pedir algo, antes dele no HTML) */
  .wall-panel > .brand-head .wall-search {
    order: 4;
    flex: 0 1 320px;
    min-width: 200px;
  }
  /* O Procurar fica do mesmo tamanho ao escrever (antes crescia para 400 px) */
  .wall-findings {
    position: absolute;
    top: calc(100% + 8px);
    left: var(--findings-x, -1px); 
    z-index: 20;
    box-sizing: border-box;
    width: max(calc(100% + 2px), 520px);
    max-width: calc(100vw - 32px);
    max-height: calc(100vh - 96px);
    overflow-y: auto;
    overscroll-behavior: contain;
    padding: 6px;
    border: 1px solid var(--rv-line);
    border-radius: 16px;
    background: var(--rv-surface);
    box-shadow: 0 12px 32px rgb(0 0 0 / 0.18);
  }
  .wall-finding-grp {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 10px 10px 4px;
    font-size: 14px;
    font-weight: 700;
    color: var(--rv-muted);
  }
  .wall-finding-grp:not(:first-child) {
    margin-top: 4px;
    border-top: 1px solid var(--rv-line);
    padding-top: 12px;
  }
  .wall-finding-grp .i {
    width: 16px;
    height: 16px;
  }
  .wall-finding-grp small {
    margin-left: auto;
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0;
  }
  .wall-finding {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    box-sizing: border-box;
    padding: 7px 8px;
    border: 0;
    border-radius: 12px;
    background: transparent;
    color: var(--rv-text);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  .wall-finding > .wall-ic {
    width: 36px;
    height: 36px;
  }
  .wall-finding-tx {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }
  .wall-finding-tx b,
  .wall-finding-tx small {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .wall-finding-tx b {
    font-size: 16px;
    font-weight: 600;
    line-height: 1.25;
  }
  .wall-finding-tx small {
    font-size: 13px;
    color: var(--rv-muted);
  }
  /* o quando de cada um, à direita */
  .wall-finding-q {
    flex: none;
    padding: 4px 10px;
    border-radius: 999px;
    background: var(--rv-surface-2);
    font-size: 13px;
    font-weight: 600;
    white-space: nowrap;
  }
  .wall-finding.agora .wall-finding-q {
    background: var(--cs);
    color: var(--ci);
  }
  .wall-finding.late .wall-finding-q {
    background: var(--rv-late-soft);
    color: var(--rv-late-ink);
  }
  .wall-findings > .search-nothing {
    margin: 6px 10px 10px;
  }
  .wall-finding-tip,
  .wall-finding-more {
    margin: 6px 10px 8px;
    font-size: 14px;
    color: var(--rv-muted);
  }
  .wall-finding-more {
    margin-top: 2px;
    font-size: 13px;
  }
  .wall-tasks .wall-line > .i:last-child {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-muted);
  }
  .wall-cols > .wall-col {
    container: pn-col / inline-size;
  }
  @media (min-width: 1100px) {
    /* each column goes down on its own; the sheet fits the screen */
    /* With the sheet, the column of A seguir narrower (30% less than in 1.94.0) and the sheet 20% wider */
    /* Between the columns, the dividers (the widths the person chose: --wall-c1…3) */
    .full-page > .wall-cols.three {
      grid-template-columns: minmax(0, var(--wall-c1, 0.86fr)) 24px minmax(0, var(--wall-c2, 1fr)) 24px minmax(0, var(--wall-c3, 1.2fr));
      gap: 0;
    }
    .full-page > .wall-cols.two {
      grid-template-columns: minmax(0, var(--wall-c1, 1.15fr)) 28px minmax(0, var(--wall-c2, 1fr));
      gap: 0;
    }
    /* Sem o limite de 1880 px, a largura toda */
    :host([full]) .page.wall-panel {
      max-width: none;
      padding-top: 12px;
    }
    /* A seguir and the placar always in view: the lists (Depois, Tarefas do dia) go down inside their cards */
    .wall-cols > .wall-col {
      min-height: 0;
      overflow: hidden;
    }
    .wall-col > * {
      flex: none;
    }
    /* (over the flat sections of the computer, .page:not(.cal-page) .panel) */
    .wall-panel .wall-col > .panel {
      margin: 0 0 20px;
    }
    .wall-panel .wall-col > .panel.wall-later,
    .wall-panel .wall-col > .panel.wall-tasks {
      flex: 0 1 auto;
      min-height: 120px;
      overflow-y: auto;
      overscroll-behavior: contain;
      padding-right: 6px;
    }
    /* the Quadro always at the bottom of its column, whole (Depois gives the room) */
    .wall-panel .wall-col > .panel.wall-board,
    .wall-panel .wall-col.wall-time > #placar-agora:not(.wall-split-h + *) {
      margin-top: auto;
      flex: none; /* Whole, also in the middle column (the Tarefas do dia give the room) */
    }
    /* 1.221.0 (time-column.js): a coluna medida: o Acontecendo agora, o A seguir com vários na mesma hora e o Depois com a altura das linhas que
       cabem inteiras; o resto rola na lista de cada um (o título fica), e o placar fica sempre à vista. O respiro de baixo é o do cartão, e não o da
       lista: nele apareceria um pedaço da próxima */
    .wall-panel .wall-col[data-measure] > .wall-now,
    .wall-panel .wall-col[data-measure] > .hero-ev.many,
    .wall-panel .wall-col[data-measure] > .panel.wall-later {
      flex: none;
      min-height: 0;
      max-height: var(--wall-max, none);
      overflow: hidden;
    }
    .wall-panel .wall-col[data-measure] > .panel.wall-later:not(.folded) {
      display: flex;
      flex-direction: column;
      padding-bottom: 12px;
    }
    .wall-panel .wall-col[data-measure] > .hero-ev.many {
      padding-bottom: 8px;
    }
    .wall-panel .wall-col[data-measure] > .hero-ev.many > :not(.tk-list),
    .wall-panel .wall-col[data-measure] > .wall-later > :not(.wall-tl) {
      flex: none;
    }
    .wall-panel .wall-col[data-measure] > .wall-now > .wall-now-body,
    .wall-panel .wall-col[data-measure] > .hero-ev.many > .tk-list,
    .wall-panel .wall-col[data-measure] > .wall-later > .wall-tl {
      overflow-y: auto;
      overscroll-behavior: contain;
    }
    .wall-panel .wall-col[data-measure] > .hero-ev.many > .tk-list,
    .wall-panel .wall-col[data-measure] > .wall-later > .wall-tl {
      flex: 0 1 auto;
      min-height: 0;
      align-self: stretch;
      padding-bottom: 0;
    }
    /* (cada linha inteira: quem encolhe é a lista, não as linhas) */
    .wall-panel .wall-col[data-measure] > .hero-ev.many > .tk-list > * {
      flex: none;
    }
    .wall-panel .wall-col > .panel:last-child,
    .wall-panel .wall-col > .hero-ev:last-child,
    .wall-panel .wall-col > .wall-now:last-child {
      margin-bottom: 0;
    }
    /* In the nine blocks, a list of the CorrerIA stays where its block is (the divider takes the one at the bottom down); the sheet of the MemorIA
       and the Conversa fill what is left of their column */
    .wall-panel .wall-col.nine-cols > .panel.wall-board {
      margin-top: 0;
    }
    .wall-panel .wall-col.nine-cols > .panel.wall-photos {
      flex: 1 1 0;
      min-height: 220px;
      aspect-ratio: auto;
    }
    .wall-panel .wall-col.nine-cols > .full-memo,
    .wall-panel .wall-col.nine-cols > .wall-chat-slot {
      flex: 1 1 0;
      min-height: 220px;
      margin-bottom: 20px;
    }
    .wall-panel .wall-col.nine-cols > .full-memo:last-child,
    .wall-panel .wall-col.nine-cols > .wall-chat-slot:last-child {
      margin-bottom: 0;
    }
  }

  /* Numa coluna estreita (a da esquerda a 1280 px, com a folha, e a do celular), as linhas do Depois põem quem fez e os pontos embaixo, numa linha
     só, na largura toda */
  @container pn-col (max-width: 380px) {
    .wall-tl .wall-line {
      flex-wrap: wrap;
      row-gap: 0;
    }
    .wall-tl .wall-main {
      display: contents;
    }
    .wall-tl .wall-tx {
      flex-basis: 110px;
    }
    .wall-tl .wall-act {
      flex: 1 0 100%;
    }
    /* O Como se faz à direita, como eles, sem ficar por cima da linha das horas */
    .wall-tl .how-to-line {
      justify-content: flex-end;
      padding-top: 6px;
    }
    /* os pontos junto de quem fez, à direita */
    .wall-act .qwho {
      margin-left: 0;
    }
  }
  /* (num celular de 320 px o nome desce para a largura toda: sem a linha das horas por cima dele) */
  @container pn-col (max-width: 290px) {
    .wall-tl::before {
      display: none;
    }
  }
  /* mais estreita, o Acontecendo agora fica sem o desenho grande (cada linha tem o ícone dela), e o «1 de 3» sai de cima do
     título (as setas ficam) */
  @container pn-col (max-width: 360px) {
    .wall-now {
      padding-left: 10px;
    }
    .wall-now-badge,
    .wall-nav small {
      display: none;
    }
    .tk-list .wall-line.big .wall-main {
      row-gap: 4px;
    }
    .tk-list .wall-line.big .wall-tx b {
      font-size: 23px;
    }
    .tk-list .wall-line.big .wall-tx small {
      font-size: 14px;
    }
    /* sem o × no meio, «6 tarefas · 1 demérito» cabe numa linha */
    .wall-panel #placar-agora[data-tight] .duel {
      grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
      gap: 12px;
    }
    .wall-panel #placar-agora[data-tight] .duel-x {
      display: none;
    }
  }
  /* Numa tela baixa (um computador de 900 px), a coluna do tempo mais junta, para caber mais do Depois; mais baixa ainda (um tablet de 820 px, uma
     TV de 768 px), o placar fica sem a linha de baixo, que repete os números */
  @media (min-width: 1100px) and (max-height: 960px) {
    .wall-panel .wall-time > .wall-now,
    .wall-panel .wall-time > .hero-ev {
      margin-bottom: 12px;
    }
    .wall-time > .wall-now {
      padding-top: 8px;
      padding-bottom: 4px;
    }
    .wall-time > .wall-now .wall-now-head {
      padding-top: 0;
      padding-bottom: 0;
    }
    .wall-time > .hero-ev .tk-main {
      padding-top: 12px;
      padding-bottom: 10px;
    }
    .wall-time > .hero-ev .tk-clock,
    .wall-time > .hero-ev .tk-clock svg {
      width: 64px;
      height: 64px;
    }
    .wall-time > .hero-ev .wall-big b {
      font-size: 34px;
    }
    .wall-panel .wall-time > .wall-later:not(.folded) > .chores-head.sec-head,
    .wall-panel .wall-time > .wall-board:not(.folded) > .chores-head.sec-head,
    .wall-panel .wall-time > #placar-agora[data-tight]:not(.folded) > .chores-head.sec-head {
      margin-bottom: 4px;
      padding-top: 8px;
      padding-bottom: 4px;
    }
    .wall-time > .wall-later .wall-line {
      min-height: 50px;
      padding-top: 3px;
      padding-bottom: 3px;
    }
    .wall-panel .wall-time[data-measure] > .panel.wall-later:not(.folded) {
      padding-top: 4px;
      padding-bottom: 8px;
    }
  }
  @media (min-width: 1100px) and (max-height: 840px) {
    .wall-panel .wall-time > .wall-later:not(.folded) > .chores-head.sec-head {
      margin-bottom: 0;
      padding-bottom: 2px;
    }
    .wall-time > .hero-ev .tk-main {
      padding-top: 8px;
      padding-bottom: 6px;
    }
    .wall-panel #placar-agora[data-tight] {
      padding-bottom: 14px;
    }
    .wall-panel #placar-agora[data-tight] .board-foot {
      display: none;
    }
  }

  /* The dividers, only with the columns side by side; the line in the middle turns the color of the app under the mouse and while dragging */
  .wall-split {
    display: none;
  }
  @media (min-width: 1100px) {
    .wall-split {
      display: flex;
      align-items: center;
      justify-content: center;
      touch-action: none;
      user-select: none;
      -webkit-tap-highlight-color: transparent;
      outline: none;
    }
    .wall-split > span {
      border-radius: 99px;
      background: var(--rv-line);
      transition: background 0.15s;
    }
    .wall-split.on > span,
    .wall-split:focus-visible > span {
      background: var(--rv-accent);
    }
    .wall-split-v {
      align-self: stretch;
      cursor: col-resize;
    }
    .wall-split-v > span {
      width: 4px;
      height: 56px;
    }
    .wall-split-h {
      flex: none;
      height: 20px;
      margin-top: auto;
      cursor: row-resize;
    }
    .wall-split-h > span {
      width: 56px;
      height: 4px;
    }
    .wall-panel .wall-col > .panel:has(+ .wall-split-h) {
      margin-bottom: 0;
    }
    /* O placar (o #placar-agora) depois da divisória segue estas regras; a dele, com o id, passava por cima e deixava a divisória no meio do vão,
       sem mudar a altura */
    .wall-panel .wall-col > .wall-split-h + .panel {
      margin-top: 0;
    }
    .wall-panel .wall-col.upper > .wall-split-h + .panel {
      flex: 0 0 var(--wall-upper);
      min-height: 100px;
      max-height: calc(100% - 140px);
      overflow-y: auto;
      overscroll-behavior: contain;
    }
    /* Fechado, o bloco de baixo fica só com o título, embaixo; sem a divisória, a lista de cima fica com o espaço. Antes ele guardava a altura da
       divisória e parecia um cartão vazio. */
    .wall-panel .wall-col > .wall-split-h:has(+ .panel.folded) {
      display: none;
    }
    .wall-panel .wall-col > .wall-split-h + .panel.folded {
      margin-top: auto;
    }
    .wall-panel .wall-col.upper > .wall-split-h + .panel.folded {
      flex: none;
      min-height: 0;
      overflow: visible;
    }
  }
  /* O relógio e os botões juntos na direita; os botões com o nome, como o Conversar e o Falar do computador */
  .wall-panel > .brand-head .full-clock {
    margin-left: auto;
  }
  .wall-panel > .brand-head .full-btn {
    width: auto;
    height: 44px;
    padding: 0 16px 0 12px;
    border-radius: var(--rv-r-ctl);
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 14px;
    font-weight: 600;
    line-height: 1;
    white-space: nowrap;
  }
  .wall-panel > .brand-head .full-btn + .full-btn {
    margin-left: -6px;
  }
  .wall-panel > .brand-head .full-btn .top-lbl {
    display: inline;
  }
  .wall-panel > .brand-head .full-btn.conv {
    width: auto;
    height: 44px;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .wall-panel > .brand-head .full-btn.conv.on {
    background: var(--rv-accent);
    color: var(--rv-on-accent);
    box-shadow: none;
  }
  /* O Adicionar do CorrerIA, como o dele; em laranja, o #c83c0a do Nova e do Adicionar, com o texto branco (a 1.174.1 o pôs na cor do app) */
  .wall-panel > .brand-head .full-btn.add {
    background: var(--new, #c83c0a);
    color: #fff;
  }
  /* As Anotações do MemorIA, como o Conversar (aberta: cheio na cor do app) */
  .wall-panel > .brand-head .full-btn.memo-btn {
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .wall-panel > .brand-head .full-btn.memo-btn.on {
    background: var(--rv-accent);
    color: var(--rv-on-accent);
  }
  /* O YouTube do CorrerIA como as Anotações e o Conversar: fechado, o fundo claro da cor do app; aberto, cheio */
  .wall-panel > .brand-head .full-btn.visit-btn,
  .wall-panel > .brand-head .full-btn.spotify-btn,
  .wall-panel > .brand-head .full-btn.yt-btn {
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .wall-panel > .brand-head .full-btn.visit-btn.on,
  .wall-panel > .brand-head .full-btn.spotify-btn.on,
  .wall-panel > .brand-head .full-btn.yt-btn.on {
    background: var(--rv-accent);
    color: var(--rv-on-accent);
  }
  /* Os botões do alto com o nome só acima de 1280 px (antes, a partir de 1100 px); até lá, só o ícone, com o nome no title */
  @media (max-width: 1280px) {
    .wall-panel > .brand-head .full-btn,
    .wall-panel > .brand-head .full-btn.conv {
      width: 44px;
      padding: 0;
      justify-content: center;
    }
    .wall-panel > .brand-head .full-btn .top-lbl {
      display: none;
    }
    /* sem o nome, o número das não lidas no canto do botão */
    .wall-panel > .brand-head .full-btn.conv > .side-badge {
      position: absolute;
      top: -6px;
      right: -6px;
      margin: 0;
      box-shadow: 0 0 0 2px var(--rv-bg);
    }
  }
  /* com o Procurar e o Pedir algo lado a lado, o nome a partir de 1400 px: com o nome, abaixo disso, os dois campos ficavam
     com menos de 240 px; a partir dele, os dois com 240 px ou mais */
  @media (min-width: 1281px) and (max-width: 1399px) {
    .wall-panel > .brand-head:has(.wall-ask) .full-btn {
      width: 44px;
      padding: 0;
      justify-content: center;
    }
    .wall-panel > .brand-head:has(.wall-ask) .full-btn .top-lbl {
      display: none;
    }
    .wall-panel > .brand-head:has(.wall-ask) .full-btn.conv > .side-badge {
      position: absolute;
      top: -6px;
      right: -6px;
      margin: 0;
      box-shadow: 0 0 0 2px var(--rv-bg);
    }
  }
  /* o YouTube, o Spotify, a Visita e a temperatura pedem uns 120 px cada um: com o nome antes disso, o Adicionar saía da tela */
  @media (max-width: 1539px) {
    ${onlyIcons(5)}
  }
  @media (max-width: 1659px) {
    ${onlyIcons(6)}
  }
  @media (max-width: 1779px) {
    ${onlyIcons(7)}
  }
  @media (min-width: 1400px) {
    .wall-panel > .brand-head:has(.wall-ask) .wall-search,
    .wall-panel > .brand-head .wall-ask {
      min-width: 240px;
    }
  }
  /* abaixo de 1100 px (só dentro do CorrerIA), os dois campos numa segunda linha, metade cada um */
  @media (max-width: 1099px) {
    .wall-panel > .brand-head:has(.wall-search) {
      flex-wrap: wrap;
      row-gap: 10px;
    }
    .wall-panel > .brand-head:has(.wall-search)::after {
      content: "";
      order: 6;
      flex-basis: 100%;
      height: 0;
    }
    .wall-panel > .brand-head .wall-search,
    .wall-panel > .brand-head .wall-ask {
      order: 7;
      flex: 1 1 0;
      min-width: 0;
    }
  }
`;
