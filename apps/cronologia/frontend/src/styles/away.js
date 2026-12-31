// O dia da Agora, as férias, as viagens e os voos.
import { css } from "../../vendor/lit-all.min.js";

export const awayStyles = css`
  /* The same circle as Agora's (.chk.on), a bit smaller: green with the ✓; a task of the ResolvIA, the square. Under the time (Manhã, Qualquer hora,
     18:00), not after the title */
  .ev-done {
    display: grid;
    place-items: center;
    flex: none;
    width: 20px;
    height: 20px;
    margin-top: 5px;
    border-radius: 50%;
    background: var(--rv-ok);
    color: #fff;
  }
  .ev-done.sq {
    border-radius: 6px;
  }
  .ev-done .i {
    width: 12px;
    height: 12px;
    stroke-width: 3.5;
  }
  /* Feito em parte: the circle filled as much as was done (done in part, or the rest still to do), as .chk.part */
  .ev-done.part {
    background: conic-gradient(var(--rv-ok) var(--f), transparent 0);
    box-shadow: inset 0 0 0 2px var(--rv-ok);
  }
  /* in the Calendário, under Rotinas, tarefas e lembretes: the width of the list */
  .day-sep + .part-pick {
    margin: 10px 0 6px;
  }
  /* Modo férias: the banner of Agora, the mark of the days away */
  /* sky to sand, the same every day (not the color of the day): it has to stand out */
  .away-card {
    --aw-ink: #0c4a6e;
    --aw-sky: #0284c7;
    position: relative;
    overflow: hidden;
    margin: -2px 0 16px;
    padding: 16px 16px 14px;
    border-radius: var(--rv-r-card);
    border: 1px solid #bae6fd;
    background: linear-gradient(135deg, #e0f2fe 0%, #f0f9ff 52%, #fef3c7 100%);
    color: var(--aw-ink);
  }
  :host([dark]) .away-card {
    --aw-ink: #e0f2fe;
    --aw-sky: #38bdf8;
    border-color: rgba(56, 189, 248, 0.32);
    background: linear-gradient(135deg, rgba(14, 165, 233, 0.26) 0%, rgba(14, 165, 233, 0.1) 55%, rgba(245, 158, 11, 0.16) 100%);
  }
  /* a big faint plane in the corner */
  .away-card::after {
    content: "";
    position: absolute;
    right: -26px;
    bottom: -34px;
    width: 130px;
    height: 130px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(255, 255, 255, 0.55), transparent 70%);
    pointer-events: none;
  }
  :host([dark]) .away-card::after {
    background: radial-gradient(circle, rgba(56, 189, 248, 0.16), transparent 70%);
  }
  .aw-top {
    display: flex;
    align-items: center;
    gap: 14px;
  }
  .aw-ic {
    flex: none;
    display: grid;
    place-items: center;
    width: 52px;
    height: 52px;
    border-radius: 16px;
    background: var(--aw-sky);
    color: #fff;
    box-shadow: 0 6px 16px rgba(2, 132, 199, 0.28);
  }
  :host([dark]) .aw-ic {
    color: #082f49;
  }
  .aw-ic .i {
    width: 28px;
    height: 28px;
  }
  .aw-tx {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }
  .aw-over {
    font-size: 14px;
    font-weight: 700;
    color: color-mix(in srgb, var(--aw-sky) 60%, var(--aw-ink));
  }
  .aw-title {
    font-family: var(--rv-display);
    font-size: 23px;
    font-weight: 700;
    line-height: 1.1;
    color: var(--aw-ink);
  }
  .aw-tx small {
    margin-top: 2px;
    font-size: 13.5px;
    font-weight: 600;
    color: var(--aw-ink);
    opacity: 0.75;
  }
  .away-card .aw-end {
    position: relative;
    z-index: 1;
    display: flex;
    justify-content: center;
    width: 100%;
    margin-top: 12px;
    padding: 10px 12px;
    border-radius: 14px;
    border: 1px solid rgba(2, 132, 199, 0.28);
    background: rgba(255, 255, 255, 0.7);
    color: var(--aw-ink);
    font-weight: 700;
  }
  :host([dark]) .away-card .aw-end {
    background: rgba(255, 255, 255, 0.1);
  }
  .aw-bar {
    position: relative;
    height: 8px;
    margin: 14px 0 2px;
    border-radius: 99px;
    background: rgba(2, 132, 199, 0.16);
    overflow: hidden;
  }
  .aw-bar > span {
    display: block;
    height: 100%;
    border-radius: inherit;
    background: linear-gradient(90deg, var(--aw-sky), #f59e0b);
  }
  .aw-chips {
    position: relative;
    z-index: 1;
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 12px;
  }
  .aw-chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 5px 10px;
    border-radius: 10px;
    background: rgba(255, 255, 255, 0.72);
    color: var(--aw-ink);
    font-size: 13px;
    font-weight: 600;
  }
  :host([dark]) .aw-chip {
    background: rgba(255, 255, 255, 0.07);
  }
  .aw-chip .i {
    width: 15px;
    height: 15px;
    color: var(--aw-sky);
  }
  .aw-chip.meds .i {
    color: var(--rv-ok);
  }
  .away-day {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0 0 10px;
    padding: 8px 12px;
    border-radius: 12px;
    background: var(--rv-accent-soft);
    color: var(--rv-text-2);
    font-size: 13.5px;
    font-weight: 600;
  }
  .away-day .i {
    width: 16px;
    height: 16px;
    color: var(--rv-accent-ink);
  }
  /* O Procurar da lista do dia, no Mês; Em cima do cartão do dia, como o da Lista */
  .day-search {
    margin: 0 0 12px;
  }
  .day-search .search-quick {
    margin: 0;
  }
  .cell.away:not(.sel) b {
    color: var(--rv-accent-ink);
  }
  .cell.away::after {
    content: "";
    position: absolute;
    left: 12%;
    right: 12%;
    bottom: 2px;
    height: 3px;
    border-radius: 2px;
    background: var(--rv-accent);
    opacity: 0.45;
  }
  .away-dates {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 16px;
    margin-top: 12px;
  }
  .away-dates .field {
    margin: 0;
  }
  .field-hint.away-cal {
    margin-top: 10px;
  }
  .aw-flights {
    position: relative;
    z-index: 1;
    display: flex;
    flex-direction: column;
    gap: 10px;
    margin-top: 12px;
  }
  .aw-flight {
    padding: 12px 14px;
    border-radius: 14px;
    background: rgba(255, 255, 255, 0.84);
    border: 1px solid rgba(2, 132, 199, 0.22);
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    font-size: 13px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .aw-flight.warning {
    border-color: color-mix(in srgb, var(--rv-late) 45%, transparent);
  }
  :host([dark]) .aw-flight {
    background: rgba(15, 23, 42, 0.5);
    border-color: rgba(56, 189, 248, 0.26);
  }
  .aw-flight-top {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
  .aw-flight-code {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 3px 9px;
    border-radius: 99px;
    background: color-mix(in srgb, var(--rv-accent) 14%, transparent);
    color: var(--rv-accent-ink);
    font-family: var(--rv-display);
    font-size: 13.5px;
    font-weight: 700;
    letter-spacing: 0.02em;
  }
  .aw-flight-code .i {
    width: 14px;
    height: 14px;
  }
  .aw-flight-st {
    padding: 2px 9px;
    border-radius: 99px;
    font-size: 12px;
    font-weight: 600;
    line-height: 1.4;
  }
  .aw-flight-st.ok {
    background: color-mix(in srgb, var(--rv-ok) 14%, transparent);
    color: var(--rv-ok-ink);
  }
  .aw-flight-st.live {
    background: color-mix(in srgb, var(--rv-accent) 16%, transparent);
    color: var(--rv-accent-ink);
  }
  .aw-flight-st.bad {
    background: var(--rv-late);
    color: var(--rv-on-late);
  }
  .aw-flight-note,
  .aw-flight-date {
    font-size: 12px;
    color: var(--rv-muted);
  }
  .aw-flight-date {
    margin-left: auto;
    font-weight: 600;
  }
  .aw-flight-track {
    display: grid;
    grid-template-columns: auto minmax(56px, 1fr) auto;
    align-items: center;
    gap: 12px;
    padding: 4px 2px;
  }
  .aw-flight-pt {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 2px;
  }
  .aw-flight-pt.at-right {
    align-items: flex-end;
  }
  .aw-flight-pt b {
    font-family: var(--rv-display);
    font-size: 20px;
    font-weight: 700;
    line-height: 1.05;
    letter-spacing: 0.03em;
    color: var(--rv-text);
  }
  .aw-flight-pt small {
    font-size: 13px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: var(--rv-muted);
  }
  .aw-flight-line {
    display: flex;
    align-items: center;
    gap: 8px;
    color: var(--rv-accent-ink);
  }
  .aw-flight-line i {
    flex: 1;
    height: 0;
    border-top: 2px dashed color-mix(in srgb, var(--rv-accent) 42%, transparent);
  }
  .aw-flight-line .i {
    width: 17px;
    height: 17px;
    flex: none;
    transform: rotate(45deg);
  }
  .aw-flight-sub {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    color: var(--rv-muted);
  }
  .aw-flight-sub:empty {
    display: none;
  }
  .aw-flight-chip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 3px 9px;
    border-radius: 8px;
    background: var(--rv-surface-2);
    color: var(--rv-text);
    font-size: 12px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .aw-flight-chip .i {
    width: 13px;
    height: 13px;
    color: var(--rv-muted);
  }
  .aw-flight-chip.highlight {
    background: color-mix(in srgb, var(--rv-accent) 14%, transparent);
    color: var(--rv-accent-ink);
  }
  .aw-flight-delay {
    padding: 1px 7px;
    border-radius: 99px;
    background: var(--rv-late);
    color: var(--rv-on-late);
    font-weight: 600;
    font-size: 12px;
    white-space: nowrap;
  }
  .flight-ic {
    width: 34px;
    height: 34px;
    border-radius: 10px;
    display: grid;
    place-items: center;
    flex: none;
    background: color-mix(in srgb, var(--rv-accent) 14%, transparent);
    color: var(--rv-accent-ink);
  }
  .flight-ic .i {
    width: 17px;
    height: 17px;
  }
  /* Com o Ninguém em casa desligado, os voos são a primeira coisa do quadro: sem a faixa vazia e a linha */
  .sub-box > .flights-box:first-child {
    margin-top: 0;
    padding-top: 0;
    border-top: 0;
  }
  .flights-box {
    margin-top: 14px;
    padding-top: 12px;
    border-top: 1px solid var(--rv-line);
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .flights-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  /* O título de um campo (o ícone de 18 px na cor do app e 14 px, peso 500) */
  .flights-head .label {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 14px;
    font-weight: 500;
    color: var(--rv-text-2);
  }
  .flights-head .label .i {
    width: 18px;
    height: 18px;
    flex: none;
    color: var(--rv-accent-ink);
  }
  .flights-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .flight-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 10px 12px;
    border-radius: 12px;
    border: 1px solid var(--rv-line);
    background: var(--rv-card);
  }
  .flight-info {
    min-width: 0;
    flex: 1;
  }
  .flight-title {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    font-size: 14px;
  }
  .flight-meta {
    margin-top: 2px;
    font-size: 13px;
    line-height: 1.5;
    color: var(--rv-muted);
  }
  .flight-acts {
    display: flex;
    gap: 4px;
    flex: none;
  }
  /* No celular, os botões na linha do código do voo, e o texto embaixo, na largura toda */
  @media (max-width: 699px) {
    .flight-row {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 4px 10px;
    }
    .flight-ic {
      display: none;
    }
    .flight-info {
      display: contents;
    }
    .flight-acts {
      grid-area: 1 / 2;
      margin: -4px -8px 0 0;
    }
    .flight-meta {
      grid-column: 1 / -1;
      margin-top: 0;
    }
  }
  .airlabs-st {
    font-size: 14px;
    font-weight: 600;
    color: var(--rv-muted);
    margin: 0 0 12px;
  }
  .airlabs-st.ok {
    color: var(--rv-ok-ink);
  }
  .airlabs-help {
    margin: 0 0 12px;
    font-size: 13.5px;
    color: var(--rv-muted);
  }
  .airlabs-quota {
    --c: var(--rv-ok);
    display: grid;
    gap: 8px;
    margin: 0 0 14px;
    padding: 11px 13px;
    border-radius: 12px;
    background: color-mix(in srgb, var(--c) 11%, var(--rv-bg));
    border: 1px solid color-mix(in srgb, var(--c) 32%, var(--rv-line));
  }
  .airlabs-quota.notice { --c: var(--rv-warn, #c27803); }
  .football-steps {
    margin-bottom: 18px;
  }
  .airlabs-quota.error { --c: var(--rv-late-ink); }
  .airlabs-quota-top {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: 4px 10px;
    font-size: 14px;
  }
  .airlabs-quota-k {
    font-size: 14px;
    font-weight: 600;
    color: var(--c);
  }
  .airlabs-quota-v {
    font-size: 16px;
    font-weight: 700;
    color: var(--rv-ink);
    font-variant-numeric: tabular-nums;
  }
  .airlabs-quota-r {
    margin-left: auto;
    font-size: 13px;
    font-weight: 600;
    color: var(--c);
    font-variant-numeric: tabular-nums;
  }
  .airlabs-quota-bar {
    height: 7px;
    border-radius: 999px;
    overflow: hidden;
    background: color-mix(in srgb, var(--c) 18%, transparent);
  }
  .airlabs-quota-bar i {
    display: block;
    height: 100%;
    border-radius: 999px;
    background: var(--c);
    transition: width 0.2s;
  }
  .airlabs-badge {
    display: inline-flex;
    align-items: center;
    margin-left: 6px;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    background: var(--rv-accent-soft);
    color: color-mix(in srgb, var(--rv-accent-ink) 82%, var(--rv-text)); /* como o nome do calendário no Agora: a letra pequena sobre o fundo clarinho */
  }
  /* Levar para o ResolvIA: a list for the maintenance and one for the routines */
  .field.mirror-pick {
    margin: 6px 0 18px;
  }
  /* Casa ou Bens: before the rooms of a task, two halves of the same size */
  .seg.where {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr)); /* Nenhum, Casa, Bens */
  }
  .seg.where button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    min-width: 0;
    padding-left: 4px;
    padding-right: 4px;
  }
  .seg.where .i {
    width: 18px;
    height: 18px;
  }
`;
