// O que é igual no CronologIA e no MemorIA (o ResolvIA tem o dele).
import { css } from "../../../vendor/lit-all.min.js";

export const calendarNotesStyles = css`
  input,
  textarea {
    font: inherit;
    color: inherit;
  }
  /* O título pequeno de um grupo («Sem prazo», o estado do prêmio) tem a medida do título de campo, sem maiúsculas */
  .overline {
    font-size: 14px;
    font-weight: 500;
    line-height: 1.3;
    color: var(--rv-text-2);
  }
  .panel > .overline {
    padding: 16px 0 6px;
  }
  .quick input::placeholder {
    color: var(--rv-muted);
  }
  .items > .item:first-child,
  .panel > .overline + .item {
    border-top: 0;
  }
  .check::after {
    /* bigger touch target */
    content: "";
    position: absolute;
    inset: -10px;
  }
  .grip {
    width: 36px;
    height: 36px;
    margin: -5px -8px -5px 0;
    display: grid;
    place-items: center;
    color: var(--rv-faint);
    touch-action: none;
    cursor: grab;
    flex: none;
  }
  .row.col {
    flex-direction: column;
    align-items: stretch;
  }
  .grouping.is-closed > .grouping-l > .arrow {
    transform: rotate(-90deg);
  }
  /* Os botões de um número das Configurações, dois a dois, e o Outro sozinho no fim */
  .chip-row.grid.number-choice {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .chip-row.grid.number-choice > .pick:last-child:nth-child(odd) {
    grid-column: 1 / -1;
  }
  .seg.grouping-seg {
    display: grid;
    grid-template-columns: repeat(var(--n, 3), minmax(0, 1fr));
  }
  /* A janela de uma tarefa no próprio ResolvIA (o quadro da mesma origem); a janela de lá tem o título e o X */
  .sheet.sheet-rv {
    height: min(860px, 94dvh);
    max-height: 94dvh;
    padding: 0;
    overflow: hidden;
  }
  .sheet-rv > iframe {
    display: block;
    width: 100%;
    height: 100%;
    border: 0;
    background: transparent;
    opacity: 0;
  }
  .sheet-rv.ready > iframe {
    opacity: 1;
  }
  .sheet-rv > .rv-waiting {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    color: var(--rv-muted);
  }
  .sheet-rv.ready > .rv-waiting {
    display: none;
  }
  .imp-options {
    display: flex;
    flex-direction: column;
    gap: 10px;
    margin-bottom: 14px;
  }
  .imp-opt {
    display: flex;
    align-items: center;
    gap: 13px;
    padding: 13px 14px;
    border-radius: 16px;
    border: 1.5px solid var(--rv-line-strong);
    text-align: left;
  }
  .imp-opt:disabled {
    opacity: 0.45;
  }
  .imp-opt > .i {
    color: var(--rv-faint);
    width: 18px;
    height: 18px;
  }
  .imp-ic {
    width: 42px;
    height: 42px;
    border-radius: 13px;
    display: grid;
    place-items: center;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
    flex: none;
  }
  .imp-tx {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .imp-tx small {
    font-size: 13px;
    color: var(--rv-muted);
  }
  .icon-btn.mini {
    width: 36px;
    height: 36px;
    color: var(--rv-faint);
  }
  .toast button {
    flex: none;
    color: var(--rv-accent);
    font-weight: 600;
    padding: 6px 8px;
    border-radius: 8px;
  }
  .time-chip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 6px 6px 6px 12px;
    border-radius: 12px;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
    font-family: var(--rv-display);
    font-weight: 600;
    font-size: 17px;
    font-variant-numeric: tabular-nums;
  }
  /* ---------- MemorIA bits ---------- */
  .boot-msg {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    min-height: 60vh;
    padding: 24px;
    color: var(--rv-muted);
    text-align: center;
  }
  .icon-btn.ghost {
    pointer-events: none;
  }
  .hint-card {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 11px 13px;
    margin: -2px 0 16px;
    border-radius: 12px;
    background: color-mix(in srgb, var(--rv-warn, #b45309) 12%, var(--rv-surface));
    border: 1px solid color-mix(in srgb, var(--rv-warn, #b45309) 32%, transparent);
    color: var(--rv-text-2);
    font-size: 14px;
    line-height: 1.4;
  }
  .hint-card > .i {
    color: var(--rv-warn, #b45309);
  }
  .hint-card .text-btn {
    flex: none;
  }
  .pick .pick-sub {
    font-size: 12px;
    font-weight: 500;
    opacity: 0.75;
    font-variant-numeric: tabular-nums;
  }
  code {
    font-family: ui-monospace, "SFMono-Regular", Menlo, monospace;
    font-size: 13px;
    background: var(--rv-surface-2);
    padding: 1px 5px;
    border-radius: 6px;
  }
  .select {
    width: 100%;
    font: inherit;
    font-size: 16px;
    color: var(--rv-text);
    background-color: var(--rv-bg);
    border: 1.5px solid var(--rv-field-line);
    border-radius: var(--rv-r-ctl);
    padding: 12px 40px 12px 14px;
    appearance: none;
    -webkit-appearance: none;
    background-image: var(--rv-sel-arrow);
    background-position: right 14px center;
    background-size: 18px;
    background-repeat: no-repeat;
  }
  @media (min-width: 1000px) {
    .ai-actions {
      justify-content: flex-end;
    }
    #dados .sec-actions:not(.two) {
      display: flex;
      justify-content: flex-end;
    }
  }
  #dados .sec-actions.two .btn {
    width: auto;
    min-width: 0;
  }
  .sheet .data-list {
    margin: 0 0 8px;
  }
  .data-item > div:has(> b > .lbl-ic) > span {
    padding-left: 26px;
    margin-top: 2px;
    white-space: normal;
  }
  h1, h2, h3 { text-wrap: balance; }
  .now-cards .row {
    gap: 10px;
    padding: 8px 0;
  }
  .now-cards .tile {
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .tabs-wrap > .more-tabs {
    position: relative;
    top: auto;
    z-index: 0;
    margin: 0;
  }
  .sensor-row {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 2px 10px;
    padding: 9px 0;
    border-top: 1px solid var(--rv-line);
    font-size: 13.5px;
    color: var(--rv-muted);
  }
  .sensor-row:first-child {
    border-top: 0;
  }
  .page-title > .page-ic {
    width: 42px;
    height: 42px;
    border-radius: 12px;
  }
  .rep-tools > .panel.upper-list {
    margin: 0;
  }
  .tag.list {
    border-color: transparent;
    background: var(--cs);
    color: var(--ci);
  }
  .item {
    position: relative;
    display: flex;
    align-items: flex-start;
    gap: 12px;
    padding: 13px 0;
    border-top: 1px solid var(--rv-line);
  }
  .grouping-l > .arrow {
    width: 18px;
    height: 18px;
    margin-left: auto;
    color: var(--rv-muted);
    transition: transform 0.2s;
  }
  .foot b {
    font-family: var(--rv-display);
    font-size: 19px;
    color: var(--rv-muted);
    letter-spacing: 0.3px;
    font-weight: 600;
  }
  /* o campo logo depois do estado da IA (Falar e IA): 14 px abaixo do estado, 18 px entre um campo e outro */
  .ai-state ~ .field {
    margin: 18px 0 0;
  }
  .imp-ic .i {
    width: 21px;
    height: 21px;
  }
  .imp-tx b {
    font-size: 16px;
    font-weight: 600;
  }
  .imp-error.soft .i {
    color: var(--rv-accent-ink);
  }
  .brand span {
    color: var(--rv-accent-ink);
  }
  .ai-state span {
    display: block;
    font-size: 14px;
    color: var(--rv-muted);
    line-height: 1.45;
  }
  .btn.danger.sm {
    color: var(--rv-late);
  }
  .data-item span {
    display: block;
    font-size: 13px;
    color: var(--rv-muted);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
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
  .side-link[aria-current="page"] .i {
    color: var(--rv-accent-ink);
  }
  .now-cards {
    list-style: none;
    margin: 0;
    padding: 0 4px;
  }
  .seg.compact .i {
    width: 16px;
    height: 16px;
  }
  .lbl-ic {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-accent-ink, var(--rv-accent));
  }
  .sub-box {
    padding: 12px 14px 14px;
    border: 1px solid var(--rv-line);
    border-radius: 14px;
    background: var(--rv-surface-2);
  }
  @media (max-width: 360px) {
    .sub-box {
      padding: 10px;
    }
  }
  .page-title > .page-ic .i {
    width: 23px;
    height: 23px;
  }
  @media (min-width: 1000px) {
    .rep-tools > .btn {
      justify-self: end;
      width: 280px;
    }
  }
  .time-chip .i {
    width: 15px;
    height: 15px;
  }
  .tabs-end .i {
    width: 18px;
    height: 18px;
    display: block !important;
  }
`;
