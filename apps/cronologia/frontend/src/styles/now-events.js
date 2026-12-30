// Agora: os compromissos, as rotinas de hoje, as faixas e o que está atrasado.
import { css } from "../../vendor/lit-all.min.js";

export const nowEventsStyles = css`
  /* ---------- agenda rows ---------- */
  .panel.agenda {
    padding: 6px 14px 8px;
  }
  .panel.agenda > .overline {
    padding: 14px 4px 6px;
  }
  .ev-row {
    display: flex;
    align-items: stretch;
    gap: 10px;
    width: 100%;
    padding: 9px 4px;
    text-align: left;
    border-radius: 12px;
  }
  .ev-row:active {
    background: var(--rv-surface-2);
  }
  /* a line with the initials of each person on the right (Marcar por outras pessoas); Como no Depois da Tela cheia: o nome fica com pelo menos 140
     px (218: a hora, a barra, os espaços e ele); sem lugar, os botões descem para baixo dele, à direita. O mesmo nas linhas do Agora e das
     Recompensas (.chore, .maint e .dm-top) */
  .ev-line {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0 6px;
  }
  .ev-line > .ev-row {
    flex: 1 1 218px;
    min-width: 0;
  }
  .ev-line > .qwho {
    padding: 4px 2px 4px 0;
  }
  .ev-time {
    width: 46px;
    flex: none;
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    padding-top: 1px;
    font-family: var(--rv-display);
    font-variant-numeric: tabular-nums;
  }
  .ev-time b {
    font-size: 17px;
    font-weight: 600;
    line-height: 1.15;
  }
  /* a routine or task without a time: "Qualquer hora" */
  .ev-time b.any {
    font-size: 13.5px;
    letter-spacing: -0.01em;
    padding-top: 2px;
  }
  /* a routine for a part of the day: "Manhã" and its little sun */
  .ev-time small.per {
    display: flex;
    justify-content: flex-end;
  }
  .ev-time small.per .i {
    width: 15px;
    height: 15px;
  }
  .ev-time small {
    font-size: 13px;
    font-weight: 500;
    color: var(--rv-muted);
    line-height: 1.2;
  }
  .ev-bar {
    width: 4px;
    flex: none;
    border-radius: 4px;
    background: var(--c);
  }
  .ev-main {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    justify-content: center;
  }
  .ev-title {
    font-size: 16px;
    font-weight: 600;
    line-height: 1.3;
    overflow-wrap: anywhere;
  }
  /* the calendar's name in the row: smaller, in italics */
  .ev-sub .ev-cal {
    font-size: 0.86em;
    font-style: italic;
  }
  .ev-sub {
    font-size: 14px;
    color: var(--rv-muted);
    line-height: 1.35;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  @media (max-width: 360px) {
    .ev-sub {
      white-space: normal; /* em 320 px, a linha de baixo inteira, em mais linhas */
    }
  }
  /* A chuva e a temperatura na hora do compromisso */
  .ev-weather {
    white-space: nowrap;
  }
  .ev-weather .i {
    display: inline-block;
    width: 16px;
    height: 16px;
    margin-right: 4px;
    vertical-align: -3px;
  }
  .ev-weather.raining {
    color: var(--rv-text-2);
    font-weight: 600;
  }
  .ev-rep {
    align-self: center;
    color: var(--rv-faint);
  }
  .ev-rep .i {
    width: 16px;
    height: 16px;
  }
  .ev-row.live {
    background: var(--cs);
    --rv-muted: var(--rv-text-2); /* no fundo da cor do calendário, a letra cinza ficava fraca, também na linha já feita */
  }
  .now-line {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 2px 4px;
    color: var(--rv-late);
    font-family: var(--rv-display);
    font-size: 13px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .now-line::after {
    content: "";
    flex: 1;
    height: 2px;
    border-radius: 2px;
    background: var(--rv-late);
  }
  .now-line span {
    width: 46px;
    text-align: right;
  }
  .empty-line {
    margin: 6px 4px 10px;
    color: var(--rv-muted);
    font-size: 15px;
  }
  /* Agrupado por Quem faz, Cômodo ou Frequência, a Nova rotina no fim, na largura do cartão */
  .cat-new {
    display: flex;
    margin: 4px 0 12px;
  }
  .cat-new .btn {
    width: 100%;
    min-height: 50px;
  }
  @media (min-width: 1000px) {
    .cat-new {
      justify-content: flex-end;
    }
    .cat-new .btn {
      width: 280px;
    }
  }
  .add-line {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    padding: 10px 4px 8px 60px;
    color: var(--rv-accent-ink);
    font-weight: 600;
    font-size: 14px;
  }
  .add-line .i {
    width: 18px;
    height: 18px;
  }
  /* Agora › Ordem dos cartões: the button at the end of Agora and the list in the sheet */
  .add-line.now-order {
    justify-content: center;
    padding: 14px 4px 18px;
    color: var(--rv-muted);
  }
  .now-cards {
    list-style: none;
    margin: 0;
    padding: 0 4px;
  }
  /* Rotina da casa: the done ones folded */
  /* Pular: a routine skipped this time (not done): gray, the yellow skip mark in place of the check */
  .chore.done.skipped .chk.on {
    background: var(--rv-warn-soft);
    border-color: transparent;
    color: var(--rv-warn);
  }
  .chore.done.skipped .chore-tx b {
    color: var(--rv-muted);
    text-decoration: none;
  }
  .btn.kind-skip {
    width: 100%;
    margin-top: 8px;
  }
  /* Pular e Amanhã lado a lado, do mesmo tamanho */
  .kind-later {
    display: grid;
    gap: 8px;
    margin-top: 8px;
  }
  .kind-later.two {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  /* Pular, Hoje e Amanhã (num atrasado) */
  .kind-later.three {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .kind-later.three > .btn {
    padding-inline: 6px;
  }
  .kind-later > .btn {
    width: 100%;
    margin-top: 0;
    min-width: 0;
  }
  /* O Pagar hoje e o Pagar amanhã da conta do GerencIA; o marcado cheio na cor do app (o mesmo toque tira). E o Outro dia, embaixo deles no celular,
     na largura toda; numa janela larga, os três numa linha. O mês abre embaixo */
  .kind-later.pay-on {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    margin: 0 0 14px;
  }
  .kind-later.pay-on > :last-child {
    grid-column: 1 / -1;
  }
  @media (min-width: 560px) {
    .kind-later.pay-on {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
    .kind-later.pay-on > :last-child {
      grid-column: auto;
    }
  }
  .pay-month {
    margin: 0 0 14px;
  }
  .pay-month > .field-hint {
    margin-top: 8px;
  }
  .pay-when.on {
    background: var(--rv-accent);
    border-color: var(--rv-accent);
    color: var(--rv-on-accent);
  }
  .kind-state.skipped .i {
    color: var(--rv-warn);
  }
  .add-line.done-fold {
    padding-left: 18px;
    color: var(--rv-muted);
  }
  .empty-line.all-done {
    display: flex;
    align-items: center;
    gap: 8px;
    color: var(--rv-ok-ink);
    font-weight: 600;
  }
  .empty-line.all-done .i {
    width: 18px;
    height: 18px;
  }
  /* Modo férias in Recompensas: what is paused, with the plane */
  .empty-line.away-line {
    display: flex;
    align-items: flex-start;
    gap: 8px;
  }
  .empty-line.away-line .i {
    flex: none;
    width: 18px;
    height: 18px;
    margin-top: 2px;
    color: var(--rv-accent-ink);
  }
  /* a day in a list: a calendar leaf (weekday, day), the date, how many */
  .day-head {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    margin-top: 10px;
    padding: 16px 4px 6px;
    font-family: var(--rv-display);
    font-size: 19px;
    font-weight: 600;
    text-align: left;
    border-top: 2px solid var(--rv-line);
  }
  .panel.agenda > .overline + .day-head,
  .panel.agenda > .day-head:first-child,
  .panel.agenda.item-list > .agenda-day:first-child > .day-head {
    margin-top: 0;
    border-top: 0;
    padding-top: 10px;
  }
  /* Os dias da Lista numa grade de duas colunas, linha por linha, com a linha fina em pé no meio (o::before, no meio do cartão: os dois lados com o
     mesmo respiro); na primeira linha, o dia sem a linha de cima; um dia só, na largura toda */
  @media (min-width: 1000px) {
    .panel.agenda.item-list {
      position: relative;
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      column-gap: 28px;
      align-items: start;
    }
    .panel.agenda.item-list:has(> .agenda-day:only-child) {
      grid-template-columns: minmax(0, 1fr);
    }
    .panel.agenda.item-list:has(> .agenda-day:nth-child(2))::before {
      content: "";
      position: absolute;
      top: 14px;
      bottom: 14px;
      left: 50%;
      width: 1px;
      background: var(--rv-line);
    }
    .panel.agenda.item-list > .agenda-day {
      min-width: 0;
    }
    .panel.agenda.item-list > .agenda-day:nth-child(-n + 2) > .day-head {
      margin-top: 0;
      border-top: 0;
      padding-top: 10px;
    }
    /* Os compromissos do dia e, depois do «Rotinas, tarefas e lembretes», o resto, cada parte (.day-group) numa grade de duas colunas, linha por
       linha, com a linha fina em pé no meio */
    .month-lines > .day-group {
      position: relative;
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      column-gap: 28px;
    }
    .month-lines > .day-group:has(> :nth-child(2))::before {
      content: "";
      position: absolute;
      top: 4px;
      bottom: 4px;
      left: 50%;
      width: 1px;
      background: var(--rv-line);
    }
    .month-lines > .day-group > * {
      min-width: 0;
    }
  }
  .dh-cal {
    flex: none;
    display: flex;
    flex-direction: column;
    align-items: stretch;
    width: 42px;
    border-radius: 10px;
    overflow: hidden;
    border: 1px solid var(--rv-line-strong);
    background: var(--rv-surface-2);
    text-align: center;
  }
  /* «seg», em 12px */
  .dh-cal small {
    font-family: var(--rv-body);
    font-size: 12px;
    font-weight: 600;
    line-height: 1.2;
    padding: 2px 0 1px;
    background: var(--rv-accent-soft);
    color: color-mix(in srgb, var(--rv-accent-ink) 82%, var(--rv-text)); /* a letra pequena sobre o fundo clarinho: 4,5 ou mais nas 11 cores */
  }
  .dh-cal b {
    font-size: 19px;
    line-height: 1;
    padding: 4px 0 5px;
  }
  .day-head.today .dh-cal,
  .day-title.today .dh-cal {
    border-color: var(--rv-accent);
  }
  .day-head.today .dh-cal small,
  .day-title.today .dh-cal small {
    background: var(--rv-accent);
    color: var(--rv-on-accent);
  }
  .dh-label {
    flex: 1;
    min-width: 0;
  }
  .dh-count {
    font-family: var(--rv-body);
    font-size: 12px;
    font-weight: 600;
    color: var(--rv-muted);
    background: var(--rv-surface-2);
    border-radius: 8px;
    padding: 2px 8px;
  }
  .day-head.today {
    color: var(--rv-accent-ink);
  }

  /* ---------- Agora ---------- */
  .hero-ev {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 2px;
    width: 100%;
    text-align: left;
    padding: 16px 18px 16px;
    margin-bottom: 14px;
    border-radius: var(--rv-r-card);
    background: linear-gradient(135deg, var(--cs), transparent 140%), var(--rv-surface);
    border: 1px solid var(--rv-line);
    border-left: 6px solid var(--c);
  }
  .hero-ev .overline {
    color: var(--ci);
    font-weight: 700;
  }
  .hero-ev.empty {
    border-left-color: var(--rv-line-strong);
  }
  .hero-ev.empty .overline {
    color: var(--rv-muted);
  }
  .hero-title {
    font-family: var(--rv-display);
    font-size: 23px;
    font-weight: 600;
    line-height: 1.1;
    margin-top: 2px;
    overflow-wrap: anywhere;
  }
  /* appointment ticket ("Agora" / "A seguir") */
  .hero-ev.ticket {
    position: relative;
    padding: 0;
    gap: 0;
    border: 1px solid var(--rv-line);
    border-left: 1px solid var(--rv-line);
    background: radial-gradient(120% 140% at 0% 0%, var(--cs) 0%, transparent 55%), var(--rv-surface);
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.07);
    overflow: visible;
  }
  :host([dark]) .hero-ev.ticket {
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.35);
  }
`;
