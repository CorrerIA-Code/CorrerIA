// A Agora, Configurações, os títulos com ícone e o que muda na tela estreita ou larga.
import { css } from "../../vendor/lit-all.min.js";

export const detailsStyles = css`
  .hint-card.arch-card {
    border-color: var(--rv-line);
  }
  .day-row {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    padding: 12px 0;
    text-align: left;
    border-top: 1px solid var(--rv-line);
  }
  .panel > .overline + .day-row {
    border-top: 0;
  }
  /* O Seu dia como os grupos de Blocos; a primeira linha sem a linha fina (a do título já separa) */
  .shelf-grp.your-day > .day-lines {
    margin: -16px 0 -6px;
  }
  .shelf-grp.your-day > .day-lines > .day-row:first-child {
    border-top: 0;
  }
  /* O horário que já passou hoje, apagado, com o ✓ verde (o verde do feito da CronologIA); A linha de baixo do nome já é cinza, e mais apagada não
     dava para ler */
  .day-row.over > b,
  .day-row.over > .dot,
  .day-row.over .label {
    opacity: 0.7;
  }
  .day-row.over .label {
    text-decoration: line-through;
    text-decoration-color: var(--rv-faint);
  }
  .day-row .completed {
    display: grid;
    place-items: center;
    flex: none;
    width: 24px;
    height: 24px;
    border-radius: 50%;
    background: var(--rv-ok);
    color: #fff;
  }
  :host([dark]) .day-row .completed {
    color: #10251a;
  }
  .day-row .completed .i {
    width: 15px;
    height: 15px;
    stroke-width: 3;
  }
  .day-row > b {
    font-family: var(--rv-display);
    font-size: 19px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    width: 48px;
  }
  .day-row .dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--c);
    flex: none;
  }
  .day-row .grow {
    flex: 1;
    min-width: 0;
  }
  .day-row .label {
    display: block;
    font-weight: 600;
  }
  .day-row .hint {
    display: block;
    font-size: 13px;
    color: var(--rv-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .day-row > .i {
    color: var(--rv-faint);
    width: 18px;
    height: 18px;
  }
  .now-tag {
    font-size: 12px;
    font-weight: 600;
    padding: 3px 8px;
    border-radius: 8px;
    background: var(--cs);
    color: var(--ci);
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
  /* the boxes open the sheet of select-sheet.js, never the window of the phone */
  select:not([multiple]) {
    pointer-events: none;
    text-overflow: ellipsis;
  }
  /* a time (Períodos do dia): the same box, as wide as the time */
  .select.time-select {
    width: auto;
    flex: none;
    font-variant-numeric: tabular-nums;
  }
  /* Verificar de novo (IA, Falar): the width of the card on the phone, like the buttons of Dados */
  .ai-actions .btn {
    flex: 1 1 100%;
    width: 100%;
    min-height: 50px;
  }
  /* No computador, o botão numa linha embaixo do texto, à direita, com 280 px */
  @media (min-width: 1000px) {    .ai-actions .btn {
      flex: none;
      width: 280px;
      max-width: 100%;
    }
  }
  /* No fim do cartão, o mesmo vão dos lados */
  .panel > .new-end:last-child {
    margin-bottom: 12px;
  }
  /* solto na tela (depois das capas ou dos grupos), o mesmo vão até o cartão seguinte */
  .page > .new-end {
    margin-bottom: 18px;
  }
  .title-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  .title-row > .page-title {
    min-width: 0;
  }
  .btn.sm {
    flex: none;
    min-height: 40px;
    font-size: 14px;
    padding: 0 14px;
    border-radius: var(--rv-r-ctl);
    gap: 6px;
    text-decoration: none;
    color: var(--rv-text);
  }
  .btn.danger.sm {
    color: var(--rv-late);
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
  /* Versões desta folha: o texto de cada uma, inteiro, que rola dentro do quadro (a meia linha do fim mostra que há mais) */
  .version-txt {
    max-height: 241px;
    overflow-y: auto;
    padding: 12px 14px;
    margin-bottom: 18px;
    border: 1px solid var(--rv-line);
    border-radius: 12px;
    background: var(--rv-bg);
    font-size: 15px;
    line-height: 1.45;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
  .version .data-item {
    border-top: 0;
  }
  /* ---------- one height, the same in every app of the family (50 px): buttons, fields, boxes of choice and the
     choices in buttons (the tabs of Configurações, Tema, the periods and the times of now). Out of it: the buttons with
     only an icon, the tiles of the AI, the rows of the lists, the switches and the colors. */
  .btn,
  .btn.sm,
  .select,
  .field input[type="text"],
  .field input[type="password"],
  .field input.num,
  .search-box,
  .tchip,
  .new-strip button {
    min-height: 50px;
  }
  .new-strip button {
    padding-top: 0;
    padding-bottom: 0;
  }
  .seg button {
    padding-top: 0;
    padding-bottom: 0;
  }
  .pick,
  .chip-row.grid .pick {
    min-height: 50px;
  }
  .chip-row.grid .pick,
  .chip-track .pick {
    padding-top: 6px;
    padding-bottom: 6px;
  }
  .shortcut .steps b {
    color: var(--rv-text);
    font-weight: 600;
  }
  .shortcut .field {
    margin-bottom: 0;
  }
  .copy-row input[type="text"] {
    min-width: 0;
    font-family: ui-monospace, monospace;
    font-size: 14px;
  }
  /* 1.23.0 (the family): the tabs that don't fit show an arrow at the end where there are more */
  .tabs-wrap {
    position: sticky;
    top: 0;
    z-index: 4;
    margin: 0 0 18px;
  }
  .tabs-end .i {
    width: 18px;
    height: 18px;
    display: block !important;
  }
  /* every row with a title has its icon before it; no line between the options of a section (the icon marks where
     each one starts); the lists of data (with the square of the icon) keep the line */
  .label:has(> .lbl-ic),
  .flabel:has(> .lbl-ic) {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .lbl-ic {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-accent-ink, var(--rv-accent));
  }
  .panel > .row:not(:has(> .tile)):not(:has(> .emoji-icon)),
  #periodos > .row {
    border-top: 0;
  }
  #periodos > .row {
    padding-top: 9px;
    padding-bottom: 9px;
  }
  .sub-box {
    padding: 12px 14px 14px;
    border: 1px solid var(--rv-line);
    border-radius: 14px;
    background: var(--rv-surface-2);
  }
  .sub-box > .ai-state {
    padding: 0;
    margin: 0;
    background: none;
  }
  @media (max-width: 360px) {    .sub-box {
      padding: 10px;
    }
  }
  .page-title > .page-ic .i {
    width: 23px;
    height: 23px;
  }
  .sh-ic {
    flex: none;
    width: 32px;
    height: 32px;
    padding: 7px;
    border-radius: 9px;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink, var(--rv-accent));
  }
  .text-btn:has(> .i) {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .text-btn > .i {
    width: 16px;
    height: 16px;
    flex: none;
  }
  .text-btn.inline:has(> .i) {
    vertical-align: middle;
  }
  .toast button,
  .cam-done {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .toast button .i,
  .cam-done .i {
    width: 18px;
    height: 18px;
  }
  /* Sensores no Home Assistant: the entities, one per line, in the box under Criar sensores (like the ResolvIA) */
  .sensor-list {
    display: grid;
    gap: 2px;
  }
  .sensor-row code {
    font-size: 13px;
    padding: 1px 6px;
    border-radius: 6px;
    background: var(--rv-bg);
    color: var(--rv-text);
    overflow-wrap: anywhere;
  }
  /* Three buttons (Colar, Como está, Organizar): the two first side by side and the main one under them, all of the same height, as in the other
     apps */
  .sheet-actions.tri {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
  }
  .sheet-actions.tri > .btn {
    min-width: 0;
    white-space: nowrap;
  }
  .sheet-actions.tri > .btn.primary {
    grid-column: 1 / -1;
  }

  /* O contorno só com o teclado (o data-focus="teclado" que o keyboard-keys.js põe no host), na cor do app, 2 px, com os cantos do próprio elemento; nas
     linhas de lista, por dentro. Com o mouse e o dedo, e no foco que o app põe de volta depois de desenhar a tela, nada (o campo de texto fica com a
     borda). */
  .more-row:focus-visible,
  .cat-row:focus-visible,
  .side-link:focus-visible,
  .side-list:focus-visible,
  .row:focus-visible,
  .menu-row:focus-visible,
  .day-row:focus-visible,
  .grp-h:focus-visible {
    outline-offset: -2px;
  }

  /* A tela do Relatório, como a do InventarIA: as escolhas e o Baixar PDF lado a lado, e o relatório embaixo (o <rel-corpo>) */
  /* As escolhas num cartão (.panel.rep-tools), na largura toda dele, sem o limite de 280 px de cada uma */
  /* As escolhas no Filtros de Blocos, cada uma com o título; o Baixar PDF na linha delas, do mesmo tamanho (no celular, embaixo), e com o Filtros
     fechado, na linha toda */
  /* O cartão do Filtros e, embaixo, o Baixar PDF: a largura toda no celular, 280 px à direita no computador */
  .rep-tools {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 18px;
  }
  .rep-tools .filters {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 18px;
  }
  .rep-tools .filters > .field {
    margin: 0;
  }
  @media (min-width: 1000px) {
    .rep-tools > .btn {
      justify-self: end;
      width: 280px;
    }
  }
  .rep-tools .btn[aria-disabled="true"] {
    opacity: 0.6;
    pointer-events: none;
  }

  /* No computador, o Conversar, o Falar e os outros botões redondos do alto com 50 px, a altura do Adicionar; sem o nome, o círculo também com 50. O
     nome de todos com a mesma letra (14 px, peso 600) e, no Adicionar, o texto branco no laranja (o .btn.sm, que vem depois do .btn.new-button, deixava o
     texto escuro) */
  @media (min-width: 1000px) {
    .top-acts .mic-top {
      height: 50px;
      min-width: 50px;
      font-size: 14px;
      font-weight: 600;
      line-height: 1;
    }
  }
  .btn.new-button.sm {
    color: #fff;
  }

  /* Embaixo do título (e do nome do bloco), a linha de 6 px, com os cantos redondos, no cinza dos campos, na largura toda. Na Tela cheia, não. */
  :host(:not([full])) .page > .detail-head::after {
    margin: 14px 8px 0 12px;
  }
  :host(:not([full])) .page > .detail-head {
    margin-bottom: 18px;
  }
  :host(:not([full])) .page > .brand-head::after,
  :host(:not([full])) .page > .detail-head::after {
    content: "";
    display: block;
    grid-column: 1 / -1;
    height: 6px;
    margin-top: 14px;
    border-radius: 3px;
    background: var(--rv-surface-2);
  }
  /* No computador, o nome do bloco na linha dos botões do alto, como o título das outras telas (a grade do .brand-head) */
  @media (min-width: 1000px) {
    :host(:not([full])) .page > .detail-head {
      display: grid;
      grid-template-columns: minmax(0, max-content) minmax(284px, 1fr);
      column-gap: 20px;
      align-items: start;
      margin: 2px 2px 18px;
    }
    :host(:not([full])) .page > .detail-head::after {
      margin: 14px 0 0;
    }
    :host(:not([full])) .detail-head > .dh-brand {
      display: contents;
    }
    :host(:not([full])) .detail-head > .dh-title-row,
    :host(:not([full])) .detail-head > .dh-brand > .eyebrow {
      grid-column: 1;
    }
    :host(:not([full])) .detail-head > .dh-title-row {
      margin-left: -12px;
    }
    :host(:not([full])) .detail-head > .dh-brand > .top-acts {
      grid-column: 2;
      grid-row: 1 / span 4;
      justify-self: stretch;
    }
  }
  :host {
    accent-color: var(--rv-accent, #B99BFF);
  }
  p, .lead, .hint { text-wrap: pretty; }
  @supports (container-type: scroll-state) {    @container sticky-bar scroll-state(stuck: top) {
      .more-tabs { box-shadow: 0 6px 18px color-mix(in srgb, #000 20%, transparent); }
    }
  }
  @media (forced-colors: active) {
    :focus-visible { outline: 2px solid Highlight !important; outline-offset: 2px; }
    .btn, .panel, .chip, .tab { border: 1px solid ButtonBorder; }
    .tab.on, .chip.on, .btn.pri { border: 2px solid Highlight; }
  }
  
  /* 40 px para o dedo (o tests/screen_ruler.py confere): a área do toque cresce em volta do que é pequeno, sem mudar o desenho */
  @media (max-width: 999.98px), (pointer: coarse) {
    :where(.brand.brand-mark, .pick, .chat-ed-open, .usage-last > summary, .usage-where > summary, .round-last > summary, .text-btn) { position: relative; }
    :where(.brand.brand-mark, .pick, .chat-ed-open, .usage-last > summary, .usage-where > summary, .round-last > summary, .text-btn)::before { content: ""; position: absolute; left: 50%; top: 50%; width: max(100%, 40px); height: max(100%, 40px); transform: translate(-50%, -50%); }
  }
`;
