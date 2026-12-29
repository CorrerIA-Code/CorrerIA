// A janela do compromisso e a ajuda do Importar.
import { css } from "../../vendor/lit-all.min.js";

export const eventSheetStyles = css`
  /* Pelo pé, não pelo meio. O .chip-row.dur tem 10 px de margem em cima e o horário não: centrados, os botões ficavam 5 px abaixo das horas. E, com
     as escolhas em duas linhas (a Frequência), o número fica na linha do A cada…, a de baixo */
  @media (min-width: 1000px) {
    .sheet .field:has(> :is(.seg, .chip-row) + :is(.time-row:not(.outro-row), .times, .dp-until)) {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      align-items: end;
      column-gap: 14px;
    }
    .sheet .field:has(> :is(.seg, .chip-row) + :is(.time-row:not(.outro-row), .times, .dp-until)) > * {
      grid-column: 1 / -1;
    }
    .sheet .field:has(> :is(.seg, .chip-row) + :is(.time-row:not(.outro-row), .times, .dp-until)) > :is(.seg, .chip-row):has(+ :is(.time-row, .times, .dp-until)) {
      grid-column: 1;
      grid-row: 2;
      margin-bottom: 0;
    }
    .sheet .field:has(> :is(.seg, .chip-row) + :is(.time-row:not(.outro-row), .times, .dp-until)) > :is(.seg, .chip-row) + :is(.time-row, .times, .dp-until) {
      grid-column: 2;
      grid-row: 2;
      margin: 0;
    }
    .sheet .field > .dp-until {
      min-width: 260px;
    }
  }
  /* No remédio, as três escolhas do Por quanto tempo em duas colunas deixam um lugar vazio ao lado do Até uma data; o Por N dias e a data vão para
     lá, em vez de numa linha só deles. O calendário aberto da data ocupa a largura toda, embaixo */
  @media (min-width: 360px) and (max-width: 999.98px) {
    .sheet .field:has(> .chip-row.dur-op[data-n="3"]) {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
    }
    .sheet .field:has(> .chip-row.dur-op[data-n="3"]) > * {
      grid-column: 1 / -1;
    }
    .sheet .field > .chip-row.dur-op[data-n="3"] {
      display: contents;
    }
    .sheet .field > .chip-row.dur-op[data-n="3"] > .pick {
      grid-column: auto;
    }
    .sheet .field > .chip-row.dur-op[data-n="3"] + :is(.time-row, .dp-until) {
      grid-column: 2;
      margin: 0;
      min-width: 0;
    }
    .sheet .field > .chip-row.dur-op[data-n="3"] + .time-row {
      flex-wrap: nowrap;
      justify-content: center;
      align-items: center;
    }
    .sheet .field > .chip-row.dur-op[data-n="3"] + .dp-until:has(> .cal) {
      grid-column: 1 / -1;
    }
  }
  .fact {
    display: flex;
    align-items: flex-start;
    gap: 12px;
    font-size: 16px;
    line-height: 1.4;
    color: var(--rv-text);
    text-decoration: none;
  }
  .fact > .i {
    color: var(--rv-muted);
    margin-top: 0;
  }
  .fact.link span {
    color: var(--rv-accent-ink);
    font-weight: 500;
  }
  .fact .i.sm {
    width: 16px;
    height: 16px;
    margin-top: 3px;
    color: var(--rv-accent-ink);
  }
  .fact.notes span {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    color: var(--rv-text-2);
    font-size: 15px;
  }
  .fact.notes a {
    color: var(--rv-accent-ink);
  }
  .sheet-note .i {
    display: inline-block;
    width: 15px;
    height: 15px;
    vertical-align: -2px;
  }

  /* ---------- event form ---------- */
  .flabel-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .flabel-row .flabel {
    font-size: 14px;
    font-weight: 500;
  }
  .mini-switch {
    display: inline-flex;
    align-items: center;
    gap: 10px;
    font-size: 14px;
    font-weight: 500;
    color: var(--rv-text-2);
  }
  /* A text of one line that can be long (a title, a demérito, a prize, a place) shows all of it, growing with the text (and the corner makes it
     bigger, text-areas.js) */
  .field textarea.grow,
  textarea.rv-title {
    field-sizing: content;
    min-height: 50px;
    max-height: 40vh;
  }
  textarea.rv-title {
    min-height: 0;
    resize: none;
    line-height: 1.35;
    font: inherit;
    font-size: 16px;
    font-weight: 600;
    color: var(--rv-text);
  }
  .ev-title-input {
    font-size: 18px !important;
    font-weight: 600;
    resize: none;
  }
  .field .time-row {
    flex-wrap: wrap;
    margin-top: 10px;
  }
  .chip-row.dur {
    margin-top: 10px;
  }
  .chip-row.dur .pick {
    padding-left: 12px;
    padding-right: 12px;
  }

  /* ---------- import review ---------- */
  .rv-list {
    display: flex;
    flex-direction: column;
    gap: 10px;
    margin-bottom: 14px;
  }
  .rv-card {
    border: 1.5px solid var(--rv-line-strong);
    border-radius: 16px;
    padding: 10px 10px 8px 12px;
  }
  /* O que não vai esmaece; a linha de baixo, não (é onde diz que já está no calendário) */
  .rv-card.off .rv-title,
  .rv-card.off .rv-when {
    opacity: 0.5;
  }
  .rv-top {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .rv-title {
    flex: 1;
    min-width: 0;
    border: 0;
    outline: 0;
    background: none;
    font-size: 16px;
    font-weight: 600;
    padding: 6px 0;
  }
  .rv-when {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px;
    margin: 6px 0 2px 44px;
  }
  .rv-times {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    white-space: nowrap;
  }
  /* o Dia todo ao lado da data: a mesma altura e o mesmo canto do campo pequeno (.pickf.sm) */
  .rv-when .pick {
    min-height: 36px;
    padding: 4px 10px;
    border-radius: 10px;
  }
  .rv-meta {
    margin: 4px 0 0 44px;
    font-size: 13px;
    color: var(--rv-muted);
  }
  .rv-card .imp-error {
    margin: 8px 0 0;
  }
  .help-card {
    border: 1px solid var(--rv-line);
    background: var(--rv-surface-2);
    border-radius: 16px;
    padding: 12px 14px;
    margin-bottom: 10px;
  }
  .help-card > b {
    display: flex;
    align-items: center;
    gap: 8px;
    font-weight: 600;
  }
  .help-card > b .i {
    width: 19px;
    height: 19px;
    color: var(--rv-accent-ink);
  }
  .help-card p {
    margin: 6px 0 4px;
    font-size: 14px;
    line-height: 1.5;
    color: var(--rv-text-2);
  }
  .help-card .text-btn {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    text-decoration: none;
  }
  .help-card .text-btn .i {
    width: 15px;
    height: 15px;
  }
  .imp-opt.danger .imp-ic {
    color: var(--rv-late);
  }
  .imp-opt.danger b {
    color: var(--rv-late);
  }

  /* ---------- modelos: remédios, contas, rotina, manutenção ---------- */
  :host {
    --rv-ok: #1f9d63;
    --rv-ok-ink: #167547; /* O verde das letras, 4,5:1 também sobre o --rv-ok-soft (o #1f9d63 dava 2,9) */
    --rv-ok-soft: rgba(31, 157, 99, 0.13);
    --rv-warn: #9a5d00;
    --rv-warn-soft: rgba(232, 163, 23, 0.16);
  }
  :host([dark]) {
    --rv-ok: #4fd18f;
    --rv-ok-ink: #4fd18f;
    --rv-ok-soft: rgba(79, 209, 143, 0.15);
    --rv-warn: #ffbe4d;
    --rv-warn-soft: rgba(255, 190, 77, 0.15);
  }
`;
