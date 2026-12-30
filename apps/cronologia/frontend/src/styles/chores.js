// As tarefas da casa e a manutenção.
import { css } from "../../vendor/lit-all.min.js";

export const choresStyles = css`
  /* Rotina e manutenção */
  .panel.chores {
    padding: 0 0 4px;
  }
  .chores-head {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    padding: 14px 16px 4px;
  }
  .chores-head.sub {
    border-top: 1px solid var(--rv-line);
    margin-top: 6px;
  }
  .chores-head small {
    color: var(--rv-muted);
    font-size: 13px;
  }
  .chore {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 4px 16px;
  }
  .chk {
    width: 30px;
    height: 30px;
    flex: none;
    border-radius: 50%;
    border: 2px solid var(--rv-line-strong);
    display: grid;
    place-items: center;
  }
  .chk.on {
    background: var(--rv-ok);
    border-color: var(--rv-ok);
    color: #fff;
  }
  .chk .i {
    width: 17px;
    height: 17px;
    stroke-width: 3;
  }
  /* A área do toque dos pequenos tem 44 px, uma caixa invisível em volta; o desenho é o mesmo (e, entre os de quem fez, uma acaba onde a outra
     começa: 38 px e 6 de vão) */
  button.chk,
  .qw-btn,
  .dose-done,
  .hist-gift,
  .statement-row .icon-btn.mini {
    position: relative;
  }
  button.chk::before,
  .qw-btn::before,
  .dose-done::before,
  .hist-gift::before,
  .statement-row .icon-btn.mini::before {
    content: "";
    position: absolute;
    left: 50%;
    top: 50%;
    width: 44px;
    height: 44px;
    transform: translate(-50%, -50%);
  }
  /* Feito em parte: the circle filled as much as was done */
  .chk.part {
    border-color: var(--rv-ok);
    background: conic-gradient(var(--rv-ok) var(--f), transparent 0);
  }
  .part-pick {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 6px;
    margin: 2px 16px 8px;
  }
  /* a auditoria UX de 9/12: 50 px, com a borda e os cantos dos botões, e a marcada cheia na cor do app (era a pílula de 36 px) */
  .part-opt {
    min-height: 50px;
    border-radius: 12px;
    border: 1px solid var(--rv-line-strong);
    background: transparent;
    color: var(--rv-text);
    font: 600 13px/1 var(--rv-body, inherit);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    padding: 0 6px;
    white-space: nowrap;
  }
  .part-opt.on {
    background: var(--rv-accent);
    border-color: var(--rv-accent);
    color: var(--rv-on-accent);
  }
  .part-opt .pie {
    width: 14px;
    height: 14px;
    flex: none;
    border-radius: 50%;
    background: conic-gradient(currentColor var(--f), transparent 0);
    box-shadow: inset 0 0 0 1.5px currentColor;
  }
  .chore-tx {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    padding: 7px 0;
    text-align: left;
  }
  /* Com os botões de quem fez, o nome com pelo menos 140 px, ou eles descem (o .ev-line) */
  .chore:has(> .qwho),
  .maint:has(> .qwho) {
    flex-wrap: wrap;
    align-content: center;
    row-gap: 2px;
  }
  .chore:has(> .qwho) > .chore-tx {
    flex-basis: 140px;
  }
  .maint:has(> .qwho) > .maint-main {
    flex-basis: 196px;
  }
  .chore > .qwho,
  .maint > .qwho {
    padding: 4px 0;
  }
  .chore-tx b {
    font-weight: 600;
    line-height: 1.25;
  }
  .chore-tx small {
    font-size: 13.5px;
    color: var(--rv-muted);
  }
  /* Late or due today, in a tag as in the ResolvIA */
  .due-tag {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 1px 7px;
    border-radius: 7px;
    font-size: 13px;
    font-weight: 700;
    white-space: nowrap;
    vertical-align: 1px;
  }
  .due-tag .i {
    width: 13px;
    height: 13px;
  }
  .due-tag.today {
    background: var(--rv-today-soft);
    color: var(--rv-today);
  }
  .due-tag.late {
    background: color-mix(in srgb, var(--rv-late) 12%, transparent);
    color: var(--rv-late-ink);
  }
  :host([dark]) .due-tag.late {
    color: color-mix(in srgb, var(--rv-late) 85%, #fff);
  }
  .chore.done .chore-tx b {
    color: var(--rv-muted);
    text-decoration: line-through;
    text-decoration-color: var(--rv-faint);
  }
  .maint {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 2px 12px 2px 10px;
    margin: 2px 6px;
    border-radius: 14px;
  }
  .maint.vencida {
    background: var(--rv-late-soft);
  }
  .maint-main {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 6px 0;
    text-align: left;
  }
  .maint-tx {
    min-width: 0;
    display: flex;
    flex-direction: column;
  }
  .maint-tx b {
    font-weight: 600;
    line-height: 1.25;
  }
  .maint-tx small {
    font-size: 13.5px;
    color: var(--rv-muted);
  }
  .maint.vencida .maint-tx small {
    color: var(--rv-late-ink);
  }
  .maint .dose-btn {
    min-width: 72px;
  }
  .maint-list {
    margin: 0 -8px 8px;
  }
  /* O Como se faz numa linha só dele, embaixo do nome, que não perde largura */
  :is(.dose, .chore, .maint):has(> .how-to-line) {
    flex-wrap: wrap;
    row-gap: 2px;
  }
  .how-to-line {
    flex: 0 0 100%;
    display: flex;
    padding: 0 0 8px 58px;
  }
  .chore > .how-to-line {
    padding-left: 42px;
  }
  @media (max-width: 359.98px) {
    .dose > .how-to-line {
      padding-left: 50px; /* a hora e o vão são menores (o .dose-time do routines.js) */
    }
  }
  .maint > .how-to-line {
    padding-left: 56px;
  }
  .wall-main > .how-to-line {
    padding: 0 0 4px;
  }
  /* na ficha, numa linha só dele, com o mesmo vão dos botões de baixo */
  .btn.how-to-btn:has(+ .ev-acts) {
    margin-bottom: 10px;
  }
  .panel.bills .add-line,
  .panel.chores .add-line {
    padding-left: 16px;
  }

  /* model events in the calendar screens */
  .kind-ic {
    display: inline-flex;
    vertical-align: -2px;
    margin-right: 5px;
    color: var(--ci);
  }
  .kind-ic .i {
    width: 15px;
    height: 15px;
  }
`;
