// O painel na TV e nas telas largas.
import { css, unsafeCSS } from "../../vendor/lit-all.min.js";

/** O alto do painel com n botões ou mais (a temperatura ao lado do relógio ocupa o lugar de um), só com os ícones; o nome fica no title. */
const onlyIcons = (n) => {
  const has = (k) => `:has(${Array(k).fill(".full-btn").join(" ~ ")})`;
  const head = unsafeCSS(`.painel > .brand-head:has(.pn-pedir):is(${has(n)}, :has(.full-temp)${has(n - 1)})`);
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
  .painel {
    --pn-chuva: #1d6aa8;
  }
  :host([dark]) .painel {
    --pn-chuva: #4a9fe0;
  }
  .pn-tp-agora {
    display: flex;
    align-items: center;
    gap: 14px;
    margin-top: 6px;
  }
  .pn-tp-ic {
    flex: none;
    color: var(--rv-accent-ink, var(--rv-accent));
  }
  .pn-tp-ic .i {
    width: 54px;
    height: 54px;
    stroke-width: 1.6;
  }
  .pn-tp-num {
    flex: 1;
    min-width: 0;
    display: grid;
  }
  .pn-tp-num b {
    font: 700 46px/0.95 var(--rv-display, inherit);
    font-variant-numeric: tabular-nums;
  }
  .pn-tp-num b small {
    font-size: 20px;
    vertical-align: top;
    color: var(--rv-muted);
  }
  .pn-tp-num > span {
    color: var(--rv-muted);
    font-size: 15px;
    margin-top: 2px;
  }
  .pn-tp-hoje {
    flex: none;
    display: grid;
    gap: 3px;
    justify-items: end;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
  }
  .pn-tp-hoje > span,
  .pn-tp-dias .ch {
    display: inline-flex;
    align-items: center;
    gap: 2px;
  }
  .pn-tp-hoje .i {
    width: 15px;
    height: 15px;
  }
  .pn-tp-hoje .mn,
  .pn-tp-dias .mn {
    color: var(--rv-muted);
  }
  .pn-tp-hoje .ch,
  .pn-tp-dias .ch {
    color: var(--pn-chuva);
  }
  .pn-tp-air {
    display: flex;
    gap: 6px;
    margin: 8px 0 0;
    font-size: 14px;
    color: var(--rv-muted);
  }
  .pn-tp-air .i {
    flex: none;
    width: 17px;
    height: 17px;
  }
  .pn-tp-air small {
    display: block;
    font-size: 14px;
    color: var(--rv-ink);
  }
  .pn-tp-air.bad b,
  .pn-tp-air.bad .i {
    color: var(--rv-late);
  }
  .pn-tp-dias {
    list-style: none;
    margin: 12px 0 0;
    padding: 10px 0 0;
    border-top: 1px solid var(--rv-line);
    display: grid;
    grid-template-columns: repeat(var(--n, 5), minmax(0, 1fr));
    gap: 2px;
  }
  .pn-tp-dias li {
    display: grid;
    justify-items: center;
    gap: 2px;
    padding: 4px 0;
    border-radius: 12px;
    font-variant-numeric: tabular-nums;
  }
  .pn-tp-dias li:first-child {
    background: color-mix(in srgb, var(--rv-accent) 12%, transparent);
  }
  .pn-tp-dias .d {
    font-size: 13px;
    font-weight: 600;
    color: var(--rv-muted);
  }
  .pn-tp-dias .i {
    width: 24px;
    height: 24px;
    color: var(--rv-accent-ink, var(--rv-accent));
  }
  .pn-tp-dias li.chove .i {
    color: var(--pn-chuva);
  }
  .pn-tp-dias .ch {
    font-size: 12px;
    min-height: 15px;
  }
  .pn-tp-dias .ch .i {
    width: 11px;
    height: 11px;
    color: inherit;
  }
  /* The search of Tarefas do dia, the found ones (a tap opens the sheet); The field always in sight */
  /* 1.146.0 («Toda busca igual»): o fundo cinza, a borda e os cantos do Procurar das Configurações */
  /* No alto do painel, ao lado do Pedir algo (a mesma altura), e os achados embaixo dele, por cima do painel */
  .pn-busca {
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
  .pn-busca:focus-within {
    border-color: var(--rv-accent);
  }
  .pn-busca > .i {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-muted);
  }
  .pn-busca input {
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
  .pn-busca input::-webkit-search-cancel-button {
    display: none;
    -webkit-appearance: none;
  }
  .pn-busca-x {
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
  .pn-busca-x .i {
    width: 18px;
    height: 18px;
  }
  /* sempre logo depois do relógio (a mesma ordem 4 do Pedir algo, antes dele no HTML) */
  .painel > .brand-head .pn-busca {
    order: 4;
    flex: 0 1 320px;
    min-width: 200px;
  }
  /* O Procurar fica do mesmo tamanho ao escrever (antes crescia para 400 px) */
  .pn-achados {
    position: absolute;
    top: calc(100% + 8px);
    left: var(--achados-x, -1px); 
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
  .pn-ach-grp {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 10px 10px 4px;
    font-size: 14px;
    font-weight: 700;
    color: var(--rv-muted);
  }
  .pn-ach-grp:not(:first-child) {
    margin-top: 4px;
    border-top: 1px solid var(--rv-line);
    padding-top: 12px;
  }
  .pn-ach-grp .i {
    width: 16px;
    height: 16px;
  }
  .pn-ach-grp small {
    margin-left: auto;
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0;
  }
  .pn-ach {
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
  .pn-ach > .pn-ic {
    width: 36px;
    height: 36px;
  }
  .pn-ach-tx {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }
  .pn-ach-tx b,
  .pn-ach-tx small {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .pn-ach-tx b {
    font-size: 16px;
    font-weight: 600;
    line-height: 1.25;
  }
  .pn-ach-tx small {
    font-size: 13px;
    color: var(--rv-muted);
  }
  /* o quando de cada um, à direita */
  .pn-ach-q {
    flex: none;
    padding: 4px 10px;
    border-radius: 999px;
    background: var(--rv-surface-2);
    font-size: 13px;
    font-weight: 600;
    white-space: nowrap;
  }
  .pn-ach.agora .pn-ach-q {
    background: var(--cs);
    color: var(--ci);
  }
  .pn-ach.late .pn-ach-q {
    background: var(--rv-late-soft);
    color: var(--rv-late-ink);
  }
  .pn-achados > .busca-nada {
    margin: 6px 10px 10px;
  }
  .pn-ach-dica,
  .pn-ach-mais {
    margin: 6px 10px 8px;
    font-size: 14px;
    color: var(--rv-muted);
  }
  .pn-ach-mais {
    margin-top: 2px;
    font-size: 13px;
  }
  .pn-tasks .pn-line > .i:last-child {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-muted);
  }
  .pn-cols > .pn-col {
    container: pn-col / inline-size;
  }
  @media (min-width: 1100px) {
    /* each column goes down on its own; the sheet fits the screen */
    /* With the sheet, the column of A seguir narrower (30% less than in 1.94.0) and the sheet 20% wider */
    /* Between the columns, the dividers (the widths the person chose: --pn-c1…3) */
    .full-page > .pn-cols.three {
      grid-template-columns: minmax(0, var(--pn-c1, 0.86fr)) 24px minmax(0, var(--pn-c2, 1fr)) 24px minmax(0, var(--pn-c3, 1.2fr));
      gap: 0;
    }
    .full-page > .pn-cols.two {
      grid-template-columns: minmax(0, var(--pn-c1, 1.15fr)) 28px minmax(0, var(--pn-c2, 1fr));
      gap: 0;
    }
    /* Sem o limite de 1880 px, a largura toda */
    :host([full]) .page.painel {
      max-width: none;
      padding-top: 12px;
    }
    /* A seguir and the placar always in view: the lists (Depois, Tarefas do dia) go down inside their cards */
    .pn-cols > .pn-col {
      min-height: 0;
      overflow: hidden;
    }
    .pn-col > * {
      flex: none;
    }
    /* (over the flat sections of the computer, .page:not(.cal-page) .panel) */
    .painel .pn-col > .panel {
      margin: 0 0 20px;
    }
    .painel .pn-col > .panel.pn-later,
    .painel .pn-col > .panel.pn-tasks {
      flex: 0 1 auto;
      min-height: 120px;
      overflow-y: auto;
      overscroll-behavior: contain;
      padding-right: 6px;
    }
    /* the Quadro always at the bottom of its column, whole (Depois gives the room) */
    .painel .pn-col > .panel.pn-quadro,
    .painel .pn-col.pn-time > #placar-agora:not(.pn-split-h + *) {
      margin-top: auto;
      flex: none; /* Whole, also in the middle column (the Tarefas do dia give the room) */
    }
    /* 1.221.0 (time-column.js): a coluna medida: o Acontecendo agora, o A seguir com vários na mesma hora e o Depois com a altura das linhas que
       cabem inteiras; o resto rola na lista de cada um (o título fica), e o placar fica sempre à vista. O respiro de baixo é o do cartão, e não o da
       lista: nele apareceria um pedaço da próxima */
    .painel .pn-col[data-medida] > .pn-now,
    .painel .pn-col[data-medida] > .hero-ev.many,
    .painel .pn-col[data-medida] > .panel.pn-later {
      flex: none;
      min-height: 0;
      max-height: var(--pn-max, none);
      overflow: hidden;
    }
    .painel .pn-col[data-medida] > .panel.pn-later:not(.fechada) {
      display: flex;
      flex-direction: column;
      padding-bottom: 12px;
    }
    .painel .pn-col[data-medida] > .hero-ev.many {
      padding-bottom: 8px;
    }
    .painel .pn-col[data-medida] > .hero-ev.many > :not(.tk-list),
    .painel .pn-col[data-medida] > .pn-later > :not(.pn-tl) {
      flex: none;
    }
    .painel .pn-col[data-medida] > .pn-now > .pn-now-body,
    .painel .pn-col[data-medida] > .hero-ev.many > .tk-list,
    .painel .pn-col[data-medida] > .pn-later > .pn-tl {
      overflow-y: auto;
      overscroll-behavior: contain;
    }
    .painel .pn-col[data-medida] > .hero-ev.many > .tk-list,
    .painel .pn-col[data-medida] > .pn-later > .pn-tl {
      flex: 0 1 auto;
      min-height: 0;
      align-self: stretch;
      padding-bottom: 0;
    }
    /* (cada linha inteira: quem encolhe é a lista, não as linhas) */
    .painel .pn-col[data-medida] > .hero-ev.many > .tk-list > * {
      flex: none;
    }
    .painel .pn-col > .panel:last-child,
    .painel .pn-col > .hero-ev:last-child,
    .painel .pn-col > .pn-now:last-child {
      margin-bottom: 0;
    }
    /* In the nine blocks, a list of the CorrerIA stays where its block is (the divider takes the one at the bottom down); the sheet of the MemorIA
       and the Conversa fill what is left of their column */
    .painel .pn-col.nove > .panel.pn-quadro {
      margin-top: 0;
    }
    .painel .pn-col.nove > .panel.pn-fotos {
      flex: 1 1 0;
      min-height: 220px;
      aspect-ratio: auto;
    }
    .painel .pn-col.nove > .full-memo,
    .painel .pn-col.nove > .pn-chat-slot {
      flex: 1 1 0;
      min-height: 220px;
      margin-bottom: 20px;
    }
    .painel .pn-col.nove > .full-memo:last-child,
    .painel .pn-col.nove > .pn-chat-slot:last-child {
      margin-bottom: 0;
    }
  }

  /* Numa coluna estreita (a da esquerda a 1280 px, com a folha, e a do celular), as linhas do Depois põem quem fez e os pontos embaixo, numa linha
     só, na largura toda */
  @container pn-col (max-width: 380px) {
    .pn-tl .pn-line {
      flex-wrap: wrap;
      row-gap: 0;
    }
    .pn-tl .pn-main {
      display: contents;
    }
    .pn-tl .pn-tx {
      flex-basis: 110px;
    }
    .pn-tl .pn-act {
      flex: 1 0 100%;
    }
    /* O Como se faz à direita, como eles, sem ficar por cima da linha das horas */
    .pn-tl .como-linha {
      justify-content: flex-end;
      padding-top: 6px;
    }
    /* os pontos junto de quem fez, à direita */
    .pn-act .qwho {
      margin-left: 0;
    }
  }
  /* (num celular de 320 px o nome desce para a largura toda: sem a linha das horas por cima dele) */
  @container pn-col (max-width: 290px) {
    .pn-tl::before {
      display: none;
    }
  }
  /* mais estreita, o Acontecendo agora fica sem o desenho grande (cada linha tem o ícone dela), e o «1 de 3» sai de cima do
     título (as setas ficam) */
  @container pn-col (max-width: 360px) {
    .pn-now {
      padding-left: 10px;
    }
    .pn-now-badge,
    .pn-nav small {
      display: none;
    }
    .tk-list .pn-line.big .pn-main {
      row-gap: 4px;
    }
    .tk-list .pn-line.big .pn-tx b {
      font-size: 23px;
    }
    .tk-list .pn-line.big .pn-tx small {
      font-size: 14px;
    }
    /* sem o × no meio, «6 tarefas · 1 demérito» cabe numa linha */
    .painel #placar-agora[data-apertado] .duel {
      grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
      gap: 12px;
    }
    .painel #placar-agora[data-apertado] .duel-x {
      display: none;
    }
  }
  /* Numa tela baixa (um computador de 900 px), a coluna do tempo mais junta, para caber mais do Depois; mais baixa ainda (um tablet de 820 px, uma
     TV de 768 px), o placar fica sem a linha de baixo, que repete os números */
  @media (min-width: 1100px) and (max-height: 960px) {
    .painel .pn-time > .pn-now,
    .painel .pn-time > .hero-ev {
      margin-bottom: 12px;
    }
    .pn-time > .pn-now {
      padding-top: 8px;
      padding-bottom: 4px;
    }
    .pn-time > .pn-now .pn-now-head {
      padding-top: 0;
      padding-bottom: 0;
    }
    .pn-time > .hero-ev .tk-main {
      padding-top: 12px;
      padding-bottom: 10px;
    }
    .pn-time > .hero-ev .tk-clock,
    .pn-time > .hero-ev .tk-clock svg {
      width: 64px;
      height: 64px;
    }
    .pn-time > .hero-ev .pn-big b {
      font-size: 34px;
    }
    .painel .pn-time > .pn-later:not(.fechada) > .chores-head.sec-head,
    .painel .pn-time > .pn-quadro:not(.fechada) > .chores-head.sec-head,
    .painel .pn-time > #placar-agora[data-apertado]:not(.fechada) > .chores-head.sec-head {
      margin-bottom: 4px;
      padding-top: 8px;
      padding-bottom: 4px;
    }
    .pn-time > .pn-later .pn-line {
      min-height: 50px;
      padding-top: 3px;
      padding-bottom: 3px;
    }
    .painel .pn-time[data-medida] > .panel.pn-later:not(.fechada) {
      padding-top: 4px;
      padding-bottom: 8px;
    }
  }
  @media (min-width: 1100px) and (max-height: 840px) {
    .painel .pn-time > .pn-later:not(.fechada) > .chores-head.sec-head {
      margin-bottom: 0;
      padding-bottom: 2px;
    }
    .pn-time > .hero-ev .tk-main {
      padding-top: 8px;
      padding-bottom: 6px;
    }
    .painel #placar-agora[data-apertado] {
      padding-bottom: 14px;
    }
    .painel #placar-agora[data-apertado] .board-foot {
      display: none;
    }
  }

  /* The dividers, only with the columns side by side; the line in the middle turns the color of the app under the mouse and while dragging */
  .pn-split {
    display: none;
  }
  @media (min-width: 1100px) {
    .pn-split {
      display: flex;
      align-items: center;
      justify-content: center;
      touch-action: none;
      user-select: none;
      -webkit-tap-highlight-color: transparent;
      outline: none;
    }
    .pn-split > span {
      border-radius: 99px;
      background: var(--rv-line);
      transition: background 0.15s;
    }
    .pn-split.on > span,
    .pn-split:focus-visible > span {
      background: var(--rv-accent);
    }
    .pn-split-v {
      align-self: stretch;
      cursor: col-resize;
    }
    .pn-split-v > span {
      width: 4px;
      height: 56px;
    }
    .pn-split-h {
      flex: none;
      height: 20px;
      margin-top: auto;
      cursor: row-resize;
    }
    .pn-split-h > span {
      width: 56px;
      height: 4px;
    }
    .painel .pn-col > .panel:has(+ .pn-split-h) {
      margin-bottom: 0;
    }
    /* O placar (o #placar-agora) depois da divisória segue estas regras; a dele, com o id, passava por cima e deixava a divisória no meio do vão,
       sem mudar a altura */
    .painel .pn-col > .pn-split-h + .panel {
      margin-top: 0;
    }
    .painel .pn-col.alto > .pn-split-h + .panel {
      flex: 0 0 var(--pn-alto);
      min-height: 100px;
      max-height: calc(100% - 140px);
      overflow-y: auto;
      overscroll-behavior: contain;
    }
    /* Fechado, o bloco de baixo fica só com o título, embaixo; sem a divisória, a lista de cima fica com o espaço. Antes ele guardava a altura da
       divisória e parecia um cartão vazio. */
    .painel .pn-col > .pn-split-h:has(+ .panel.fechada) {
      display: none;
    }
    .painel .pn-col > .pn-split-h + .panel.fechada {
      margin-top: auto;
    }
    .painel .pn-col.alto > .pn-split-h + .panel.fechada {
      flex: none;
      min-height: 0;
      overflow: visible;
    }
  }
  /* O relógio e os botões juntos na direita; os botões com o nome, como o Conversar e o Falar do computador */
  .painel > .brand-head .full-clock {
    margin-left: auto;
  }
  .painel > .brand-head .full-btn {
    width: auto;
    height: 44px;
    padding: 0 16px 0 12px;
    border-radius: 10px;
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 14px;
    font-weight: 600;
    line-height: 1;
    white-space: nowrap;
  }
  .painel > .brand-head .full-btn + .full-btn {
    margin-left: -6px;
  }
  .painel > .brand-head .full-btn .top-lbl {
    display: inline;
  }
  .painel > .brand-head .full-btn.conv {
    width: auto;
    height: 44px;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .painel > .brand-head .full-btn.conv.on {
    background: var(--rv-accent);
    color: var(--rv-on-accent);
    box-shadow: none;
  }
  /* O Adicionar do CorrerIA, como o dele; em laranja, o #c83c0a do Nova e do Adicionar, com o texto branco (a 1.174.1 o pôs na cor do app) */
  .painel > .brand-head .full-btn.add {
    background: var(--nova, #c83c0a);
    color: #fff;
  }
  /* As Anotações do MemorIA, como o Conversar (aberta: cheio na cor do app) */
  .painel > .brand-head .full-btn.memo-btn {
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .painel > .brand-head .full-btn.memo-btn.on {
    background: var(--rv-accent);
    color: var(--rv-on-accent);
  }
  /* O YouTube do CorrerIA como as Anotações e o Conversar: fechado, o fundo claro da cor do app; aberto, cheio */
  .painel > .brand-head .full-btn.visita-btn,
  .painel > .brand-head .full-btn.spotify-btn,
  .painel > .brand-head .full-btn.yt-btn {
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .painel > .brand-head .full-btn.visita-btn.on,
  .painel > .brand-head .full-btn.spotify-btn.on,
  .painel > .brand-head .full-btn.yt-btn.on {
    background: var(--rv-accent);
    color: var(--rv-on-accent);
  }
  /* Os botões do alto com o nome só acima de 1280 px (antes, a partir de 1100 px); até lá, só o ícone, com o nome no title */
  @media (max-width: 1280px) {
    .painel > .brand-head .full-btn,
    .painel > .brand-head .full-btn.conv {
      width: 44px;
      padding: 0;
      justify-content: center;
    }
    .painel > .brand-head .full-btn .top-lbl {
      display: none;
    }
    /* sem o nome, o número das não lidas no canto do botão */
    .painel > .brand-head .full-btn.conv > .side-badge {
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
    .painel > .brand-head:has(.pn-pedir) .full-btn {
      width: 44px;
      padding: 0;
      justify-content: center;
    }
    .painel > .brand-head:has(.pn-pedir) .full-btn .top-lbl {
      display: none;
    }
    .painel > .brand-head:has(.pn-pedir) .full-btn.conv > .side-badge {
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
    .painel > .brand-head:has(.pn-pedir) .pn-busca,
    .painel > .brand-head .pn-pedir {
      min-width: 240px;
    }
  }
  /* abaixo de 1100 px (só dentro do CorrerIA), os dois campos numa segunda linha, metade cada um */
  @media (max-width: 1099px) {
    .painel > .brand-head:has(.pn-busca) {
      flex-wrap: wrap;
      row-gap: 10px;
    }
    .painel > .brand-head:has(.pn-busca)::after {
      content: "";
      order: 6;
      flex-basis: 100%;
      height: 0;
    }
    .painel > .brand-head .pn-busca,
    .painel > .brand-head .pn-pedir {
      order: 7;
      flex: 1 1 0;
      min-width: 0;
    }
  }
`;
