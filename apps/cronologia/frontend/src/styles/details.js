// O Quem fez, as escolhas, as abas e o que muda na tela estreita ou larga.
import { css } from "../../vendor/lit-all.min.js";

export const detailsStyles = css`
  /* Mais › Placar › Deméritos: the card has no padding of its own (the rows go edge to edge),
     so the heading and the text get the same 16 px as the rows */
  .panel.demerits-set > .more-head,
  .panel.demerits-set > .panel-lead,
  .panel.demerits-set > .search-quick,
  .panel.demerits-set > .search-nothing,
  .panel.demerits-set > .cat-new {
    padding-left: 16px;
    padding-right: 16px;
  }

  /* Agora › Tarefas: quick "who did it" buttons on tasks worth points */
  .qwho {
    flex: none;
    display: flex;
    gap: 6px;
    margin-left: auto;
  }
  .qw-btn {
    width: 38px;
    height: 38px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--cs, var(--rv-surface-2));
    color: color-mix(in srgb, var(--ci, var(--rv-text)) 75%, var(--rv-text)); /* A letra da pessoa se lê também na linha atrasada (com 85%, 4,45 no escuro) */
    font-family: var(--rv-display);
    font-weight: 700;
    font-size: 17px;
    transition: transform 0.12s;
  }
  .qw-btn:active {
    transform: scale(0.92);
  }
  .pts-inline {
    font-weight: 700;
    color: #8a6100;
    font-variant-numeric: tabular-nums;
  }
  :host([dark]) .pts-inline {
    color: #f2c14e;
  }
  /* Os pontos de um demérito, na linha de baixo, no vermelho dos deméritos */
  .pts-inline.neg,
  :host([dark]) .pts-inline.neg {
    color: var(--rv-late);
  }

  /* Mais › Configurações › Integrações › Levar para o ResolvIA */
  .sub-lead {
    margin: 4px 0 8px;
    font-size: 13.5px;
    line-height: 1.45;
    color: var(--rv-muted);
  }
  .sub-lead .i {
    width: 15px;
    height: 15px;
    vertical-align: -2px;
    color: var(--rv-ok);
  }
  .sub-lead.with-icon {
    display: flex;
    gap: 8px;
    align-items: flex-start;
    margin-top: 10px;
  }
  .sub-lead.with-icon .i {
    flex: none;
    margin-top: 2px;
  }
  /* ---------- one height, the same in every app of the family (50 px): buttons, fields, boxes of choice and the
     choices in buttons (the tabs of Configurações, Tema, Semana, Repete, the dates and De quem é). Out of it: the
     buttons with only an icon, the tiles of the AI, the rows of the lists and of the calendar, the switches and the colors. */
  .btn,
  .btn.sm,
  .dose-btn,
  .model,
  .pickf,
  .select,
  .field input[type="text"],
  .field input[type="password"],
  .money,
  .search-box {
    min-height: 50px;
  }
  .seg button {
    padding-top: 0;
    padding-bottom: 0;
  }
  .pick,
  .chip-row.grid .pick,
  .chip-row.c3 > .pick,
  .chip-row.c4 > .pick {
    min-height: 50px;
  }
  .chip-row.grid .pick {
    padding-top: 6px;
    padding-bottom: 6px;
  }
  .chip-row > .pick,
  .chip-row > .num-input,
  .chip-row > .inline-time,
  .field .time-row input,
  .time-row .num-input {
    min-height: 50px;
  }
  .chip-row > .pick {
    padding-top: 6px;
    padding-bottom: 6px;
  }
  /* the times of a medicine: the pill is the box of 50 */
  .time-pill {
    min-height: 50px;
  }
  /* Os horários e o + Horário na mesma grade de 2 colunas das frequências de cima, cada um na largura da coluna */
  .times:not(.med-dose-row > .times) {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .times:not(.med-dose-row > .times) > .time-pill {
    display: flex;
    justify-content: space-between;
    min-width: 0;
  }
  .times:not(.med-dose-row > .times) > .pick {
    min-height: 50px;
    width: 100%;
  }
  .time-pill .pickf.t .pf-v {
    font-size: 16px;
    font-weight: 500;
  }
  .time-pill .pickf {
    min-height: 42px;
  }
  .field .money input {
    padding-top: 0 !important;
    padding-bottom: 0 !important;
    min-height: 0;
  }
  /* the date field (date-picker.js): the shortcuts in columns of the same width (as in the ResolvIA), the month under them */
  date-pick {
    display: block;
  }
  .chip-row.grid .pick {
    justify-content: center;
    text-align: center;
    white-space: normal;
    line-height: 1.2;
    min-width: 0;
    padding-left: 10px;
    padding-right: 10px;
  }
  date-pick .cal {
    margin-top: 8px;
  }
  .field .flabel .tl {
    font-weight: 500;
    color: var(--rv-muted);
  }
  .dp-until {
    margin-top: 10px;
  }
  /* Opções › Atalho no celular: the steps, and the path on the whole width (never cut) with Copiar under it */
  .shortcut .steps {
    margin: 0 0 14px;
    padding-left: 22px;
    font-size: 14px;
  }
  .shortcut .steps b {
    color: var(--rv-text);
    font-weight: 600;
  }
  /* Embaixo do Copiar, o respiro de todo cartão (16 + os 6 do .panel), e no computador o Copiar à direita com 280 px */
  .shortcut .field {
    margin-bottom: 16px;
  }
  @media (min-width: 1000px) {
    .copy-row > .btn {
      justify-self: end;
      width: 280px;
    }
  }
  .copy-row input[type="text"] {
    min-width: 0;
    font-family: ui-monospace, monospace;
    font-size: 14px;
  }
  .tabs-end .i {
    width: 18px;
    height: 18px;
    display: block !important;
  }
  /* O Mês, a Semana, o Dia e a Lista do Calendário são abas, as mesmas das Configurações */
  .cal-tools > .seg.compact.cal-mode {
    display: flex;
    gap: 2px;
    padding: 4px;
    min-height: 50px;
    align-items: center;
    border: 1px solid var(--rv-line);
    border-radius: 14px;
    background: var(--rv-surface-2);
    min-width: 0;
  }
  .cal-tools > .seg.compact.cal-mode > button {
    flex: 1 1 auto;
    min-width: 0;
    height: 40px;
    min-height: 0;
    padding: 0 8px;
    border: 0;
    border-radius: 10px;
    background: none;
    color: var(--rv-muted);
    font-size: 15px;
    font-weight: 500;
    gap: 6px;
    white-space: nowrap;
  }
  .cal-tools > .seg.compact.cal-mode > button.on {
    background: var(--rv-surface);
    color: var(--rv-text);
    font-weight: 600;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.18);
  }
  :host([dark]) .cal-tools > .seg.compact.cal-mode > button.on {
    background: color-mix(in srgb, var(--rv-surface) 84%, var(--rv-text));
  }
  @media (max-width: 480px) {
    .cal-tools > .seg.compact.cal-mode {
      gap: 0;
      padding: 3px;
    }
    .cal-tools > .seg.compact.cal-mode > button {
      flex: 1 1 0;
      flex-direction: column;
      height: 52px;
      gap: 3px;
      padding: 0 2px;
      font-size: 14px;
      line-height: 1.1;
    }
  }
  @media (max-width: 340px) {
    .cal-tools > .seg.compact.cal-mode > button {
      font-size: 13px; /* em 320 px, «Semana» encostava na borda */
    }
  }
  /* every title of an option or a field with its icon; no line between the options of a section (the lists with the
     square of the icon keep it) */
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
  .sub-box > .row:not(:has(> .tile)):not(:has(> .emoji-icon)) {
    border-top: 0;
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
  .sub-box > .row:first-child {
    padding-top: 0;
  }
  .sub-box > .row:last-child {
    padding-bottom: 0;
  }
  @media (max-width: 360px) {    .sub-box {
      padding: 10px;
    }
  }
  .sub-box.sensor-list {
    display: grid;
    padding: 4px 14px;
  }
  .sensor-row code {
    font-size: 13px;
    padding: 1px 6px;
    border-radius: 6px;
    background: var(--rv-bg);
    color: var(--rv-text);
    overflow-wrap: anywhere;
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
  /* every card with a heading folds (a tap on it, the arrow at the end); each field of choices of a window too */
  .panel.fold > .fold-head,
  .sheet .field.foldable > .flabel,
  .sheet .field.foldable > .flabel-row {
    cursor: pointer;
    user-select: none;
    -webkit-tap-highlight-color: transparent;
  }
  .panel.fold > .fold-head {
    position: relative;
    /* A seta vai para dentro (--arrow-x, o _setas): o lugar dela cresce junto */
    padding-right: calc(30px + max(var(--arrow-x, 0px), 0px)) !important;
  }
  .sheet .field.foldable > .flabel {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  /* The title with a control beside it (Horário with Dia todo): the arrow after the control */
  .sheet .field.foldable > .flabel-row {
    justify-content: flex-start;
    gap: 8px;
  }
  .sheet .field.foldable > .flabel-row > .flabel {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }
  .sheet .field.foldable > .flabel-row > .mini-switch {
    margin-left: auto;
  }
  .sheet .field.foldable.shut > .flabel-row > .mini-switch {
    display: none;
  }
  .panel.fold > .fold-head::after,
  .sheet .field.foldable > .flabel::after,
  .sheet .field.foldable > .flabel-row::after {
    content: "";
    flex: none;
    width: 20px;
    height: 20px;
    background: var(--rv-muted);
    -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") center / 20px no-repeat;
    mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") center / 20px no-repeat;
    transition: transform 0.2s;
  }
  .panel.fold > .fold-head::after {
    position: absolute;
    right: var(--arrow-x, 0px);
    top: 50%;
    margin-top: -10px;
  }
  .sheet .field.foldable > .flabel::after {
    margin-left: auto;
    order: 2;
  }
  .sheet .field.foldable.shut > .flabel-row::after {
    margin-left: auto;
  }
  /* closed: what is chosen or written, after the title */
  .sheet .field > .flabel > .fl-val,
  .sheet .field > .flabel-row > .flabel > .fl-val {
    display: none;
  }
  .sheet .field.foldable.shut > .flabel-row > .flabel > .fl-val,
  .sheet .field.foldable.shut > .flabel > .fl-val {
    display: block;
    flex: 0 1 auto;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--rv-muted);
    font-weight: 500;
  }
  .panel.fold.folded > .fold-head::after,
  .sheet .field.foldable.shut > .flabel::after,
  .sheet .field.foldable.shut > .flabel-row::after {
    transform: rotate(-90deg);
  }
  .panel.fold.folded > :not(.fold-head),
  .sheet .field.foldable.shut > :not(.flabel):not(.flabel-row),
  /* O que vem logo depois do campo e é dele (o aviso e o Sem prazo do Prazo, a Próxima da manutenção) fecha junto */
  .sheet .field.foldable.shut + .with-prev,
  .sheet .field.foldable.shut + .with-prev + .with-prev {
    display: none !important;
  }
  .cat-pick .pick .cat-dot {
    flex: none;
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--c);
  }
  .panel.fold.folded > .fold-head {
    margin-bottom: 0;
  }
  /* Fechado, o mesmo respiro embaixo do título que em cima (o do cartão mais o do título) */
  .panel.fold.folded > .bills-head,
  .panel.fold.folded > .meds-head {
    padding-bottom: 10px;
  }
  .panel.fold.folded > .chores-head {
    padding-bottom: 12px;
  }
  .panel.agenda.fold.folded > .fold-head {
    padding-bottom: 8px;
  }
  .panel.cat-sec.fold.folded > .fold-head {
    padding-bottom: 4px;
  }
  .panel.chores.fold.folded > .more-head {
    padding-bottom: 12px;
  }
  .panel.upper-list > .grouping.is-closed:first-child {
    margin-top: 0;
  }
  .panel.fold > .fold-head:focus-visible,
  .sheet .field.foldable > .flabel:focus-visible,
  .sheet .field.foldable > .flabel-row:focus-visible {
    outline: 2px solid var(--rv-accent);
    outline-offset: 2px;
    border-radius: 10px;
  }
  /* inside a box of sub-options, the choices two by row, as everywhere */
  .sub-box .chip-row:not(.care-pick):not(.who) {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 7em), 1fr));
    gap: 8px;
  }
  .sub-box .chip-row .pick {
    justify-content: center;
    min-width: 0;
  }
  /* the buttons of the Agora (Tomei, Paguei, Feito, Entregue), the camera and the toast with their icons */
  .dose-btn,
  .cam-done,
  .toast button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
  }
  .dose-btn > .i,
  .cam-done > .i,
  .toast button > .i {
    width: 16px;
    height: 16px;
    flex: none;
  }
  /* Entre dois blocos de uma tela, 18 px (a busca, o cartão do Filtros e do Agrupar por, as abas, cada cartão); a linha sem cartão (a da contagem
     com o Selecionar, a do Abrir tudo sozinha, o mês do Calendário com as setas), a 8 px do bloco de cima e do de baixo */
  .panel.upper-list {
    margin-bottom: 18px;
  }
  .hero-ev {
    margin-bottom: 18px;
  }
  .cal-top {
    margin: -10px 0 8px 2px;
  }
  .cal-tools,
  .month,
  .day-search {
    margin-bottom: 18px;
  }
  .panel.fold.folded > .fold-head {
    box-sizing: border-box;
    display: flex;
    align-items: center;
    min-height: 78px;
    margin-top: 0 !important;
    margin-bottom: 0 !important;
    padding-top: 8px !important;
    padding-bottom: 8px !important;
  }
  /* 40 px para o dedo (o tests/screen_ruler.py confere): a área do toque cresce em volta do que é pequeno, sem mudar o desenho */
  @media (max-width: 999.98px), (pointer: coarse) {
    :where(.brand.brand-mark, .pick, .chat-ed-open, .usage-last > summary, .usage-where > summary, .round-last > summary, .text-btn, .ad-chip, .btn-pts, .statement-day) { position: relative; }
    :where(.brand.brand-mark, .pick, .chat-ed-open, .usage-last > summary, .usage-where > summary, .round-last > summary, .text-btn, .ad-chip, .btn-pts, .statement-day)::before { content: ""; position: absolute; left: 50%; top: 50%; width: max(100%, 40px); height: max(100%, 40px); transform: translate(-50%, -50%); }
    .field.foldable > .flabel-row { padding-block: 5px; margin-block: -5px; }
  }
`;
