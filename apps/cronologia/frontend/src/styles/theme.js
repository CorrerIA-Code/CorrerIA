// As cores, os cantos e o que toda tela usa.
import { css, unsafeCSS } from "../../vendor/lit-all.min.js";
import { FONT_BODY, FONT_DISPLAY } from "../core/fonts.js";

export const themeStyles = css`
  :host {
    --rv-body: ${unsafeCSS(FONT_BODY)};
    --rv-display: ${unsafeCSS(FONT_DISPLAY)};
    /* Os mesmos cantos nos 8 apps: o cartão, e o botão, a escolha e o campo */
    --rv-r-card: 20px;
    --rv-r-ctl: 12px;
    /* the background and the cards are the ones of the Home Assistant theme (ha-theme.js, the same in all the apps); the
       grays come from them and the text, so every app of the family has the same background */
    --rv-bg: var(--ha-bg-light, #fafafa);
    --rv-surface: var(--ha-card-light, #ffffff);
    --rv-surface-2: color-mix(in srgb, var(--rv-surface) 95%, var(--rv-text));
    --rv-line: color-mix(in srgb, var(--rv-surface) 91%, var(--rv-text));
    --rv-line-strong: color-mix(in srgb, var(--rv-surface) 81%, var(--rv-text));
    --rv-field-line: color-mix(in srgb, var(--rv-surface) 51%, var(--rv-text)); /* a borda de um campo: 3 de contraste com o cartão e com o fundo */
    --rv-text: #142026;
    --rv-text-2: #374850;
    --rv-muted: #52666f;
    --rv-faint: #9aadb4;
    --rv-nav: var(--rv-surface);
    --rv-scrim: rgba(10, 26, 32, 0.42);
    --rv-shadow: 0 18px 50px rgba(15, 60, 75, 0.18);
    --rv-on-accent: #0c1a1f;
    --rv-late: #b42318; /* a auditoria UX de 9/12: 4,5:1 também sobre o --rv-late-soft (o #d92d20 dava 4,1) */
    --rv-on-late: #fff;
    --rv-late-ink: #b42318;
    --rv-late-soft: rgba(217, 45, 32, 0.1);
    --rv-today: #b45309;
    --rv-today-soft: rgba(245, 158, 11, 0.14);
    --rv-skeleton: color-mix(in srgb, var(--rv-surface) 92%, var(--rv-text));
    --rv-header-bg: var(--app-header-background-color, var(--rv-bg));
    --rv-header-fg: var(--app-header-text-color, #142026);
    --rv-nav-h: 68px;
    --rv-side-w: 272px;
    color-scheme: light;
    display: block;
    height: 100%;
    position: relative;
    font-family: var(--rv-body);
    color: var(--rv-text);
    -webkit-tap-highlight-color: transparent;
    font-size: 16px;
    line-height: 1.5;
  }
  :host([dark]) {
    --rv-bg: var(--ha-bg-dark, #111111);
    --rv-surface: var(--ha-card-dark, #1c1c1c);
    --rv-field-line: color-mix(in srgb, var(--rv-surface) 63%, var(--rv-text));
    --rv-text: #eef5f6;
    --rv-text-2: #cfdde0;
    --rv-muted: #8fa5ab;
    --rv-faint: #5d7378;
    --rv-scrim: rgba(0, 0, 0, 0.6);
    --rv-shadow: 0 18px 50px rgba(0, 0, 0, 0.55);
    --rv-late: #ff6b5e;
    --rv-on-late: #1a0806; /* branco sobre o coral claro dá 2,8:1 */
    --rv-late-ink: #ff6b5e;
    --rv-late-soft: rgba(255, 107, 94, 0.14);
    --rv-today: #ffb547;
    --rv-today-soft: rgba(255, 181, 71, 0.14);
    --rv-header-fg: var(--app-header-text-color, #eef5f6);
    color-scheme: dark;
  }

  /* ---------- cards / panels ---------- */
  .sec-head {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    margin: 0 2px 12px;
  }
  .sec-head h2 {
    font-size: 25px;
    font-weight: 600;
    line-height: 1.1;
  }
  /* 1.130.3 (PADROES.md, «Seções e ícones»: o título de cada seção em 23 px, condensado, peso 700): no celular também, não
     mais a linha pequena em maiúsculas (era só no computador) */
  .page .sec-head .overline,
  .page .meds-head .overline,
  .page .bills-head .overline {
    font-family: var(--rv-display);
    font-size: 23px;
    font-weight: 700;
    line-height: 1.15;
    letter-spacing: 0.005em;
    text-transform: none;
    color: var(--rv-text);
  }
  /* os grupos (Agrupar por, as seções de Mais › Rotinas): 20 px */
  .page .cat-sec > .sec-head .overline {
    font-size: 20px;
  }
  .ha-events {
    display: grid;
    gap: 4px;
    padding: 6px 0 0;
  }
  .ha-events > b {
    font-size: 15px;
    font-weight: 600;
  }
  .ha-ev-lead {
    font-size: 13.5px;
    line-height: 1.45;
    color: var(--rv-muted);
  }
  .sensor-row span code {
    font-size: 13px;
    padding: 0 4px;
  }
  /* computer only: the actions at the top right */
  .top-acts {
    display: none;
  }
  /* Mais: the menu, like the InventarIA (a row per screen, Configurações last) */
  .menu-list {
    list-style: none;
    margin: 0 0 18px;
  }
  .menu-row {
    display: flex;
    align-items: center;
    gap: 14px;
    width: 100%;
    min-height: 76px;
    padding: 12px 0;
    text-align: left;
    border-top: 1px solid var(--rv-line);
  }
  .menu-list > li:first-child > .menu-row {
    border-top: 0;
  }
  .menu-row .mb {
    flex: 1;
    min-width: 0;
    display: grid;
    gap: 2px;
  }
  .menu-row b {
    font-size: 17px;
    font-weight: 600;
    line-height: 1.25;
  }
  .menu-row .mb span {
    color: var(--rv-muted);
    font-size: 14px;
    line-height: 1.35;
  }
  .menu-row > .i {
    flex: none;
    width: 20px;
    height: 20px;
    color: var(--rv-faint);
  }
  /* the screens of Mais: "‹ Mais" above the title, back to the menu */
  .uplink {
    display: inline-flex;
    align-items: center;
    gap: 2px;
    min-height: 40px;
    margin: 12px 0 0 -6px;
    padding: 6px 10px 6px 2px;
    border-radius: 10px;
    color: var(--rv-text-2);
    font-weight: 500;
    font-size: 15px;
  }
  .uplink .i {
    width: 20px;
    height: 20px;
  }
  /* Novo › Rotina, Remédio, Manutenção › Repete: a grid of two lines, the choice filled like the chips */
  .seg.seg-grid {
    display: grid;
  }
  .seg.seg-grid button {
    padding: 0 6px;
    min-height: 50px;
    font-size: 14px;
    line-height: 1.2;
    text-align: center;
    text-wrap: balance;
    min-width: 0;
  }
  .seg.seg-grid button.on,
  :host([dark]) .seg.seg-grid button.on {
    background: var(--rv-accent);
    color: var(--rv-on-accent);
  }
  /* Numa linha só (o .sc-linha do no-clipping.js), a última opção sem o span de duas colunas da grade de duas linhas, que a jogava para baixo */
  .seg.seg-grid.sc-linha > button {
    grid-column: auto !important;
  }
  /* 1.201.0 (PADROES.md, «Todo botão com texto tem o ícone»): com o ícone, as sete do Repete da rotina não cabem em quatro
     colunas no celular (o Dia sim, dia não ia a quatro linhas); ali, três colunas: 3 + 3 + 1, a última na linha toda */
  @media (max-width: 560px) {
    .seg.seg-grid[data-n="7"] {
      grid-template-columns: repeat(3, 1fr) !important;
    }
    .seg.seg-grid[data-n="7"] > button:last-child {
      grid-column: 1 / -1 !important;
    }
  }
  /* O Repete do evento. No celular, em duas linhas; Com o Outro, seis: Não, Todo dia e Toda semana em cima; Todo mês, Todo ano e Outro embaixo. A
     grade da rotina e do remédio (.seg-grid, 50 px): o «Toda semana» quebra dentro do botão; no computador, uma linha (no-clipping.js) */
  .seg.rep-seg {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  /* As quatro do O placar fecha e as seis do Mostrar na tela inicial da manutenção: numa linha no computador; no celular, em duas */
  .seg.quatro {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
  .seg.quatro > button {
    min-height: 50px;
  }
  /* e as cinco do A cada da manutenção: no celular, três e duas */
  .chip-row.cinco {
    grid-template-columns: repeat(5, minmax(0, 1fr));
  }
  @media (max-width: 560px) {
    .chip-row.cinco {
      grid-template-columns: repeat(6, minmax(0, 1fr));
    }
    .chip-row.cinco > .pick {
      grid-column: span 2;
    }
    .chip-row.cinco > .pick:nth-child(n + 4) {
      grid-column: span 3;
    }
  }
  .seg.seg-grid.seis {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }
  @media (max-width: 560px) {
    .seg.quatro {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .seg.seg-grid.seis {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
  }
  .seg.week-seg {
    display: grid;
    grid-template-columns: 1fr 1fr;
    margin: 2px 0 18px;
  }
  .tile .i {
    width: 21px;
    height: 21px;
  }
  .lc-title {
    font-size: 16px;
    font-weight: 600;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .bar {
    height: 5px;
    border-radius: 3px;
    background: var(--rv-surface-2);
    overflow: hidden;
    margin-top: 4px;
  }
  .tag .i {
    width: 13px;
    height: 13px;
  }
  .tag.late {
    border-color: transparent;
    background: var(--rv-late-soft);
    color: var(--rv-late-ink, var(--rv-late));
  }
  .tag.today {
    border-color: transparent;
    background: var(--rv-today-soft);
    color: var(--rv-today);
  }
  .field-hint .i {
    width: 17px;
    height: 17px;
    margin-top: 1px;
    color: var(--rv-accent-ink);
  }
  .offline {
    flex: none;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    padding: 9px 16px;
    font-size: 15px;
    font-weight: 500;
    background: var(--rv-late-soft);
    color: var(--rv-late);
  }
  .offline .i {
    width: 17px;
    height: 17px;
  }
  .tag.list {
    border-color: transparent;
    background: var(--cs);
    color: var(--ci);
  }
  .progress .bar {
    flex: 1;
    margin: 0;
    height: 6px;
  }

  .quick {
    position: sticky;
    top: 0;
    z-index: 3;
    margin: 0 -18px 14px;
    padding: 6px 18px 10px;
    background: linear-gradient(var(--rv-bg) 78%, transparent);
  }
  .quick form {
    display: flex;
    align-items: center;
    gap: 8px;
    background: var(--rv-surface);
    border: 1.5px solid var(--rv-line-strong);
    border-radius: 18px;
    padding: 6px 6px 6px 16px;
    transition: border-color 0.15s;
  }
  .item {
    position: relative;
    display: flex;
    align-items: flex-start;
    gap: 12px;
    padding: 13px 0;
    border-top: 1px solid var(--rv-line);
  }
  .item.dragging {
    z-index: 2;
    background: var(--rv-surface);
    border-radius: 14px;
    box-shadow: var(--rv-shadow), 0 0 0 10px var(--rv-surface);
    border-top-color: transparent;
    transition: none !important;
  }
  .check {
    width: 24px;
    height: 24px;
    margin-top: -1px;
    border-radius: 9px;
    border: 2.2px solid var(--rv-line-strong);
    display: grid;
    place-items: center;
    flex: none;
    color: transparent;
    position: relative;
    transition: background 0.18s, border-color 0.18s, transform 0.12s;
  }
  .check .i {
    width: 16px;
    height: 16px;
    stroke-width: 3.2;
  }
  .check.on {
    background: var(--c, var(--rv-accent));
    border-color: var(--c, var(--rv-accent));
    color: var(--rv-on-accent);
    animation: rv-pop 0.32s cubic-bezier(0.2, 1.8, 0.4, 1);
  }
  /* the rooms and the equipments of a maintenance or a task, like the ResolvIA */
  .tag.room {
    background: color-mix(in srgb, var(--rv-muted) 14%, transparent);
    color: var(--rv-text-2);
  }
  /* a grid of tags of the same width: side by side and aligned; a long name ends in "…" (7em, so two still fit beside the pencil of Mais › Rotinas
     on a phone) */
  .place-tags {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 7em), 1fr));
    gap: 6px;
    margin: 6px 0 2px;
    font-size: 12px;
  }
  .place-tags .tag {
    min-width: 0;
  }
  /* one tag alone (Vários equipamentos, Todos os cômodos, a long name): the whole line, its own width */
  .place-tags .tag:only-child {
    grid-column: 1 / -1;
    justify-self: start;
    max-width: 100%;
  }
  .place-tags .tag .i {
    flex: none;
  }
  .place-tags .tt {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  /* O bloco que carrega é o desenho de dentro; a barra de 18 px é só da linha solta */
  .skeleton[aria-busy="true"] {
    height: auto;
    margin: 0;
    background: none;
    animation: none;
  }
  .pick .i {
    width: 16px;
    height: 16px;
  }
  .pick.list .dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--c);
    flex: none;
  }
  /* A lista de outra pessoa (Nova tarefa) leva o ícone dela no lugar do pontinho, na cor da lista */
  .pick.list .i.dot-ic {
    color: var(--c);
  }
  /* choices: buttons of the same width, in columns, like the EconomIA */
  .chip-row {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 9.5em), 1fr));
    gap: 8px;
  }
  .chip-row > .pick {
    justify-content: center;
    min-height: 44px;
    padding: 8px 10px;
    text-align: center;
    white-space: normal;
    line-height: 1.2;
    min-width: 0;
  }
  .chip-row > .pick > span {
    overflow: visible;
    text-overflow: clip;
  }
  /* short labels (dates, durations, points): three or four in a row */
  .chip-row.c3 {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .chip-row.c4 {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
  /* Os pontos, 3 por linha no celular, e o «Sem pontos» numa linha só. A classe é pts-row; com a pts, o campo pegava o fundo dourado e a letra da
     etiqueta dos pontos */
  @media (max-width: 430px) {
    .chip-row.c4.pts-row {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
  }
  .chip-row.pts-row > .pick span {
    white-space: nowrap;
  }
  .chip-row.c3 > .pick,
  .chip-row.c4 > .pick {
    padding-left: 6px;
    padding-right: 6px;
  }
  /* a number or a time typed in the same row: as wide as a button */
  .chip-row > .num-input,
  .chip-row > .inline-time {
    width: 100% !important;
    min-height: 50px;
  }
  .chip-row > .pickf.inline-time {
    border-radius: 12px;
    padding: 0 10px 0 12px;
  }
  /* ideas to tap (Deméritos): they keep flowing like tags */
  .chip-row.dm-ideas {
    display: flex;
    flex-wrap: wrap;
  }
  .chip-row.dm-ideas > .pick {
    min-height: 0;
  }
  .panel > .overline + .row,
  .panel > .row:first-child {
    border-top: 0;
  }
  .row .hint {
    font-size: 14px;
    color: var(--rv-muted);
    margin-top: 2px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  /* No celular, o botão encolhe com a fileira (min-width: 0); sem isso, em 320 px o O placar fecha passava da borda do cartão, e o no-clipping.js não
     via o nome cortado (o botão crescia em vez de cortar). Só no celular; no computador, cada um com a largura do nome, que cabe (o A cada da
     Manutenção perdia os ícones à toa) */
  @media (max-width: 999px) {
    .seg button {
      min-width: 0;
    }
  }
  /* Agrupar por, no padrão da família (o dos Consumíveis do InventarIA): o título pequeno que fecha o bloco (fechado, o escolhido ao lado), as
     escolhas numa barra só, do mesmo tamanho */
  /* 1.117.0 (PADROES.md, "O alto das listas"): a linha do Agrupar por igual nos apps: 40 px, o ícone de 18 px na cor do app,
     o nome em 15 px, peso 500, na cor do texto; fechado, o escolhido em cinza; a seta no fim */
  .agrupar {
    display: grid;
    gap: 4px;
    margin: -4px 0 8px;
  }
  .agrupar.fechado {
    gap: 0;
    margin-bottom: 0;
  }
  .agrupar-l {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    min-height: 40px;
    padding: 0 2px;
    border: 0;
    background: none;
    color: var(--rv-text);
    font: inherit;
    font-size: 15px;
    font-weight: 500;
    text-align: left;
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
  }
`;
