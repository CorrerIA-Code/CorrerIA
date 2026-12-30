// O Calendário: o mês, a semana e as horas do dia.
import { css } from "../../vendor/lit-all.min.js";

export const calendarPageStyles = css`
  /* ---------- Calendário ---------- */
  /* the top line (app name, Conversar, microphone) spans the whole width, like on the other screens */
  .cal-page > .head-row {
    margin-left: 2px;
  }
  .cal-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin: 2px 0 12px 2px;
  }
  .cal-month-box {
    min-width: 0;
  }
  /* O mês embaixo do título Calendário, menor */
  .cal-month-name {
    font-family: var(--rv-display);
    font-size: 23px;
    font-weight: 700;
    line-height: 1.1;
    margin: 0;
  }
  /* A semana que passa de um mês para o outro («28 dez – 3 jan») quebra em duas linhas, em vez de cortada, em 320 px */
  .cal-month-box .cal-month-name {
    overflow-wrap: anywhere;
  }
  .cal-nav {
    display: flex;
    align-items: center;
    margin-right: -8px;
  }
  .cal-nav > .today-btn {
    flex: none;
    height: 40px;
    min-height: 40px;
    padding: 0 14px;
    margin-right: 6px;
  }
  .cal-tools {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 14px;
  }
  .seg.compact {
    flex: 1;
  }
  .seg.compact button {
    font-size: 14px;
    gap: 5px;
    padding-left: 4px;
    padding-right: 4px;
  }
  .seg.compact .i {
    width: 16px;
    height: 16px;
  }
  /* No celular, as cinco abas com o ícone em cima do nome (cabem as cinco na largura toda, agora que o Hoje subiu para a linha do mês) */
  .month {
    background: var(--rv-surface);
    border: 1px solid var(--rv-line);
    border-radius: var(--rv-r-card);
    padding: 10px 8px 8px;
    margin-bottom: 14px;
    touch-action: pan-y;
  }
  .wd {
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 1fr)); /* Em 320 px a última coluna saía do cartão */
    text-align: center;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.06em;
    color: var(--rv-muted);
    padding-bottom: 6px;
  }
  .cells {
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 1fr));
    gap: 2px;
  }
  .cell {
    position: relative;
    height: 50px;
    border-radius: 12px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: flex-start;
    gap: 3px;
    padding-top: 6px;
  }
  .cell .num {
    width: 28px;
    height: 28px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    font-family: var(--rv-display);
    font-size: 17px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .cell.out .num {
    color: var(--rv-muted);
    font-weight: 500;
  }
  /* O feriado nacional, o número em vermelho como nas folhinhas */
  .cell.holiday:not(.sel):not(.today) .num,
  .ws-day.holiday:not(.sel) b {
    color: var(--rv-late-ink);
  }
  .holiday-line {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 2px 4px 10px;
    font-size: 14px;
    font-weight: 600;
    color: var(--rv-late);
  }
  .holiday-line svg {
    width: 16px;
    height: 16px;
    flex: none;
  }
  .dh-holiday {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    margin-left: 8px;
    font-size: 13px;
    font-weight: 600;
    color: var(--rv-late);
  }
  .dh-holiday svg {
    width: 14px;
    height: 14px;
  }
  .cell.today .num {
    color: var(--rv-accent-ink);
    box-shadow: inset 0 0 0 2px var(--rv-accent);
  }
  .cell.sel .num {
    background: var(--rv-accent);
    color: var(--rv-on-accent);
    box-shadow: none;
  }
  /* Mês: everything done that day (green), something left behind (red) */
  .cell.all-done:not(.sel) .num {
    color: var(--rv-ok-ink);
    background: var(--rv-ok-soft);
  }
  .cell.left:not(.sel) .num {
    color: var(--rv-late-ink);
    background: var(--rv-late-soft);
  }
  /* Os dias do outro mês, sem o círculo (com 60% de força, o número dava 2,7) */
  .cell.out.all-done:not(.sel) .num,
  .cell.out.left:not(.sel) .num {
    background: none;
  }
  .cell .dots {
    display: flex;
    gap: 3px;
    align-items: center;
    height: 6px;
  }
  .cell .dots i {
    width: 6px;
    height: 6px;
    border-radius: 50%;
  }
  .cell .dots b {
    font-size: 12px;
    line-height: 6px;
    color: var(--rv-muted);
  }
  .cell.out .dots i {
    opacity: 0.5;
  }
  .cell:active {
    background: var(--rv-surface-2);
  }
  .day-title {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 12px 4px 6px;
    font-family: var(--rv-display);
    font-size: 21px;
    font-weight: 600;
  }
  /* the day of Mês: the same calendar leaf as the days of Lista */
  .day-title .dt-label {
    flex: 1;
    min-width: 0;
  }
  .day-title .text-btn {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-family: var(--rv-body);
  }
  .day-title .text-btn .i {
    width: 17px;
    height: 17px;
  }

  /* week strip and hour grid */
  .week-strip {
    display: grid;
    grid-template-columns: 34px repeat(var(--n, 7), 1fr);
    gap: 2px;
    margin-bottom: 6px;
  }
  .week-strip::before {
    content: "";
  }
  .week-strip.day-strip {
    grid-template-columns: repeat(7, 1fr);
  }
  .week-strip.day-strip::before {
    display: none;
  }
  .ws-day {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 4px 0 6px;
    border-radius: 12px;
    font-size: 12px;
    font-weight: 600;
    color: var(--rv-muted);
    text-transform: lowercase;
  }
  .ws-day b {
    font-family: var(--rv-display);
    font-size: 19px;
    font-weight: 600;
    color: var(--rv-text);
    width: 32px;
    height: 32px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    font-variant-numeric: tabular-nums;
  }
  .ws-day.today b {
    color: var(--rv-accent-ink);
    box-shadow: inset 0 0 0 2px var(--rv-accent);
  }
  .ws-day.sel b {
    background: var(--rv-accent);
    color: var(--rv-on-accent);
    box-shadow: none;
  }
  /* everything done that day (green), something left behind (red), as in the Mês */
  .ws-day.all-done:not(.sel) b {
    color: var(--rv-ok-ink);
    background: var(--rv-ok-soft);
  }
  .ws-day.left:not(.sel) b {
    color: var(--rv-late-ink);
    background: var(--rv-late-soft);
  }
  /* Semana / Dia › Qualquer hora: a counter per day (done/total), the list opens from it */
  .tgrid-any {
    display: grid;
    grid-template-columns: 34px repeat(var(--n), 1fr);
    gap: 2px;
    align-items: center;
    padding: 2px 0 6px;
  }
  .tg-label.any-ic {
    display: grid;
    place-items: center;
    padding-top: 0;
  }
  .tg-label.any-ic .i {
    width: 17px;
    height: 17px;
  }
  .tg-any {
    justify-self: center;
    min-width: 0;
    max-width: 100%;
    padding: 3px 6px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    color: var(--rv-accent-ink);
    background: var(--rv-accent-soft);
    white-space: nowrap;
  }
  /* all done that day: green */
  .tg-any.all {
    color: var(--rv-ok-ink);
    background: var(--rv-ok-soft);
  }
  .any-bar {
    display: flex;
    align-items: center;
    gap: 10px;
    width: 100%;
    margin: 0 0 8px;
    padding: 11px 14px;
    border-radius: 14px;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
    font-weight: 600;
    font-size: 15px;
    text-align: left;
  }
  .any-bar span {
    flex: 1;
  }
  .any-bar b {
    font-variant-numeric: tabular-nums;
  }
  .any-bar .i {
    width: 18px;
    height: 18px;
  }
  .any-bar.all {
    background: var(--rv-ok-soft);
    color: var(--rv-ok-ink);
  }
  .any-list .chore .chk.ro {
    display: grid;
    place-items: center;
    border: 0;
    background: var(--cs);
    color: var(--ci);
  }
  .any-list .chore .chk.ro .i {
    width: 15px;
    height: 15px;
  }
  .tgrid-allday {
    display: grid;
    grid-template-columns: 34px repeat(var(--n), 1fr);
    gap: 2px;
    align-items: start;
    padding: 4px 0 6px;
    border-bottom: 1px solid var(--rv-line);
  }
  .tg-label {
    font-size: 12px;
    line-height: 1.1;
    color: var(--rv-muted);
    padding-top: 3px;
  }
  .tg-adcol {
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
  }
  .tg-ad {
    font-size: 12px;
    font-weight: 600;
    line-height: 1.25;
    padding: 2px 5px;
    border-radius: 6px;
    background: var(--cs);
    color: var(--rv-text);
    border-left: 3px solid var(--c);
    text-align: left;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .tg-admore {
    font-size: 12px;
    color: var(--rv-muted);
    padding-left: 4px;
  }
  .tgrid-scroll {
    max-height: calc(100vh - 330px);
    min-height: 360px;
    overflow-y: auto;
    overscroll-behavior: contain;
    border-radius: 0 0 16px 16px;
  }
  .tgrid {
    position: relative;
    display: grid;
    grid-template-columns: 34px repeat(var(--n), 1fr);
    gap: 2px;
    height: calc(24 * var(--hh));
    background-image: repeating-linear-gradient(to bottom, var(--rv-line) 0 1px, transparent 1px var(--hh));
    background-position: 34px 0;
    background-size: calc(100% - 34px) 100%;
    background-repeat: no-repeat;
  }
  .tg-hours {
    position: relative;
  }
  .tg-hours span {
    position: absolute;
    right: 4px;
    transform: translateY(-50%);
    font-size: 12px;
    font-weight: 600;
    color: var(--rv-muted);
    font-variant-numeric: tabular-nums;
  }
  .tg-col {
    position: relative;
    min-width: 0;
  }
  .tg-col.today {
    background: var(--rv-accent-faint);
    border-radius: 6px;
  }
  .tg-ev {
    position: absolute;
    left: calc(var(--lane) * 100% + 1px);
    width: calc(100% / var(--lanes) - 2px);
    display: flex;
    flex-direction: column;
    align-items: stretch;
    overflow: hidden;
    padding: 3px 0;
    container-type: inline-size;
    border-radius: 7px;
    background: var(--cs);
    border-left: 3px solid var(--c);
    color: var(--rv-text);
    text-align: left;
    box-shadow: 0 0 0 1px var(--rv-bg);
    background-color: var(--rv-surface);
    background-image: linear-gradient(var(--cs), var(--cs));
  }
  /* O nome nas linhas inteiras que cabem (linhasDoBloco, no events.js), e a hora embaixo, nunca por cima */
  .tg-ev b {
    flex: none;
    margin: 0 5px;
    font-size: 12px;
    font-weight: 600;
    line-height: 1.2;
    overflow: hidden;
    display: -webkit-box;
    -webkit-line-clamp: var(--ln, 1);
    -webkit-box-orient: vertical;
    overflow-wrap: break-word;
  }
  .tg-ev.single b {
    display: block;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  /* a medicine dose: pill icon, dashed border all around and stripes, so it doesn't look like an event */
  .tg-ev.med {
    border: 1.5px dashed var(--c);
    border-radius: 10px;
    background-image: repeating-linear-gradient(135deg, var(--cs) 0 6px, transparent 6px 11px), linear-gradient(var(--cs), var(--cs));
  }
  .tg-ev.med b .i {
    display: inline-block;
    width: 12px;
    height: 12px;
    margin-right: 3px;
    vertical-align: -2px;
    color: var(--ci);
  }
  /* taken: solid green (the color comes from the element), no stripes */
  .tg-ev.med.done {
    border-style: solid;
    background-image: linear-gradient(var(--cs), var(--cs));
  }
  .tg-ev small {
    flex: none;
    margin: 0 5px;
    font-size: 12px;
    line-height: 1.1;
    color: var(--rv-muted);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  /* num bloco estreito (vários lado a lado, a Semana no celular), só o nome, em todas as linhas que cabem: a altura já diz a hora; o ícone do
     remédio fica, menor, com o nome ao lado, sem quebrar depois dele */
  @container (max-width: 52px) {
    .tg-ev b,
    .tg-ev.single b {
      display: block;
      max-height: calc(var(--ls, 1) * 14.4px);
      margin: 0 2px;
      white-space: normal;
      overflow-wrap: normal; /* Só entre as palavras; a que não cabe termina com «…» */
      text-overflow: ellipsis;
    }
    .tg-ev small {
      display: none;
    }
    .tg-ev.med b {
      word-break: break-all;
    }
    .tg-ev.med b .i {
      width: 10px;
      height: 10px;
      margin-right: 2px;
      vertical-align: -1px;
    }
  }
  /* mais estreito ainda, da dose só o desenho */
  @container (max-width: 26px) {
    .tg-ev.med b {
      font-size: 0;
      text-align: center;
    }
    .tg-ev.med b .i {
      margin: 0;
    }
  }
  .tg-now {
    position: absolute;
    left: -2px;
    right: 0;
    height: 2px;
    background: var(--rv-late);
    border-radius: 2px;
    z-index: 2;
    pointer-events: none;
  }
  .tg-now::before {
    content: "";
    position: absolute;
    left: -4px;
    top: -4px;
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--rv-late);
  }

  /* ---------- Agendas ---------- */
  .cal-row.off .tile,
  .cal-row.off .label {
    opacity: 0.5;
  }

  /* ---------- event sheet ---------- */
  /* o alto da ficha: o mesmo das outras janelas (.sheet-head), com o pontinho do calendário antes do nome dele */
  .ev-swatch {
    display: inline-block;
    width: 10px;
    height: 10px;
    margin-right: 6px;
    border-radius: 50%;
    background: var(--c);
  }
  .ev-head-text {
    flex: 1;
    min-width: 0;
  }
  .ev-head-text h3 {
    font-size: 22px;
    font-weight: 600;
    line-height: 1.15;
    overflow-wrap: anywhere;
  }
  .ev-cal {
    margin: 4px 0 0;
    font-size: 14px;
    color: var(--rv-muted);
  }
  .ev-cal b {
    color: var(--ci);
    font-weight: 600;
  }
  .ev-cal b.is-overdue {
    color: var(--rv-late);
  }
  .ev-facts {
    display: flex;
    flex-direction: column;
    gap: 12px;
    margin-bottom: 16px;
  }
  /* As informações na seção Detalhes (fecha como os outros campos da janela) */
  .ev-info > .ev-facts {
    margin-bottom: 0;
  }
  /* Os botões da janela (Feito, Quem fez?, Pular, Amanhã) e os do pé com o mesmo vão de 10 px entre as linhas, como entre as pessoas do Quem fez */
  .ev-acts {
    display: grid;
    gap: 10px;
    margin-bottom: 10px;
  }
  .ev-acts:empty {
    display: none;
  }
  .ev-acts > .field.who-act,
  .ev-acts > .btn.kind-act,
  .ev-acts > .btn.remind,
  .ev-acts > .btn.kind-skip,
  .ev-acts > .btn.ev-done-btn,
  .ev-acts > .kind-later,
  .ev-acts > .kind-state {
    margin: 0;
  }
  .ev-acts + .sheet-actions,
  .ev-acts + .sheet-note {
    margin-top: 0;
  }
  /* O pé preso a 10 px dos botões de cima, sem cobrir a borda deles */
  .ev-acts + .sheet-actions {
    --footer-upper: -9px;
  }
  /* Alinha a divisão entre Duplicar e Editar exatamente com a divisão entre os dois botões de cima (Tomou/Pular ou Pular/Amanhã) */
  .ev-acts > .kind-later {
    gap: 10px;
  }
  @media (min-width: 520px) {
    .ev-acts:is(.choice-line, :has(> .kind-later.two:last-child), :has(> .kind-later.two + .remind)) + .sheet-actions:has(> .btn.trash):has(> .btn:nth-child(3):last-child) {
      display: grid;
      grid-template-columns: 50px calc(50% - 65px) 1fr;
    }
  }
  /* Na tela grande, as escolhas à esquerda e o número, os horários ou a data à direita, na mesma linha; no celular, um embaixo do outro, como antes */
  .chip-row.with-bottom {
    margin-bottom: 10px;
  }
`;
