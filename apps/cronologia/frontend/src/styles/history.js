// O histórico da pontuação e o extrato.
import { css } from "../../vendor/lit-all.min.js";

export const historyStyles = css`
  .score-actions {
    display: flex;
    gap: 8px;
    padding: 10px 16px 12px;
    margin-top: 4px;
    border-top: 1px solid var(--rv-line);
  }
  /* Novo demérito, Tarefa com pontos and Pontos avulsos at the width of the card on the phone (two share the line), 250 px on the computer, like the
     other buttons of the family */
  .score-actions {
    flex-wrap: wrap;
  }
  .score-actions .btn {
    flex: 1 1 calc(50% - 4px);
    min-width: fit-content;
    min-height: 50px;
    font-size: 15px;
    padding: 0 12px;
    white-space: nowrap;
  }
  /* No computador, à direita, com 280 px, como os botões dos cartões da família */
  @media (min-width: 1000px) {
    .score-actions {
      justify-content: flex-end;
    }
    .score-actions .btn {
      flex: none;
      width: 280px;
    }
  }
  .panel.score-today .empty-line {
    padding: 4px 16px 8px;
  }

  .panel.history {
    padding: 0 0 6px;
  }
  .hist-row {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 7px 16px;
  }
  .feed-tx,
  .hist-tx {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }
  .feed-tx b,
  .hist-tx b {
    font-weight: 600;
    line-height: 1.25;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  /* Quem venceu e o placar inteiros; em 320 px, em duas linhas */
  .hist-tx b {
    white-space: normal;
  }
  .feed-tx small,
  .hist-tx small {
    font-size: 13px;
    color: var(--rv-muted);
    overflow-wrap: anywhere; /* A segunda linha inteira, em duas se precisar */
  }
  .hist-ic {
    width: 34px;
    height: 34px;
    flex: none;
    border-radius: 50%;
    display: grid;
    place-items: center;
    font-family: var(--rv-display);
    font-weight: 700;
    background: var(--cs, var(--rv-surface-2));
    color: var(--ci, var(--rv-muted));
    box-shadow: 0 0 0 2px #f2c14e;
  }
  .hist-ic.tie {
    box-shadow: none;
  }

  /* ---------- Recompensas: Extrato ---------- */
  /* O título de cada dia fecha e abre o dia (quantas linhas e a seta, à direita) */
  .statement .statement-day {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    min-height: 36px;
    padding: 8px 16px 2px;
    background: none;
    border: 0;
    font: inherit;
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-align: left;
    color: var(--rv-muted);
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
  }
  /* O ícone do dia, antes do nome, na cor do app */
  .statement .statement-day .statement-ic {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-accent);
  }
  .statement .statement-day .statement-n {
    font-size: 12px;
    font-weight: 500;
    letter-spacing: 0;
  }
  .statement .statement-day .statement-arrow {
    flex: none;
    width: 18px;
    height: 18px;
    order: 2;
  }
  /* A linha fina do nome do dia até a seta, como nas Rotinas futuras */
  .statement .statement-day::after,
  .future-day::after {
    content: "";
    flex: 1 1 24px;
    min-width: 16px;
    height: 1px;
    background: var(--rv-line);
    order: 1;
  }
  .statement.plog > .statement-date:first-child > .statement-day {
    padding-top: 0;
  }
  .panel.statement {
    padding: 0 0 6px;
  }
  .statement-row {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    padding: 7px 6px 7px 16px;
  }
  .hist-row:has(.hist-open) {
    padding: 0 8px 0 0;
  }
  .hist-open {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 7px 4px 7px 16px;
    text-align: left;
    border-radius: 12px;
  }
  .hist-open > .i {
    width: 18px;
    height: 18px;
    flex: none;
    color: var(--rv-faint);
  }
  /* A linha 14 px embaixo do resultado e o Procurar 18 px depois dela, como a linha embaixo do título das telas */
  .plog-result {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 4px 0 14px;
    margin-bottom: 18px;
    border-bottom: 1px solid var(--rv-line);
  }
  .statement.plog {
    margin: 0 -16px;
  }
  .statement.plog .statement-row {
    padding-right: 16px;
  }
  .statement .empty-line {
    padding: 4px 16px 10px;
    color: var(--rv-muted);
  }
  .statement-row .icon-btn.mini,
  .statement-x-gap {
    flex: none;
    width: 36px;
    margin-top: -1px;
  }
  .statement-row .avatar,
  .statement-row .hist-ic {
    margin-top: 2px;
  }
  .statement-row .feed-tx b {
    white-space: normal;
    font-weight: 600;
    font-size: 15px;
  }
  .statement-row .pts {
    margin-top: 2px;
  }
  .statement-row.closed .hist-ic .i {
    width: 17px;
    height: 17px;
  }
  .pts.swap {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 3px;
    background: var(--rv-surface-2);
    color: var(--rv-muted);
  }
  .pts.swap .i {
    width: 13px;
    height: 13px;
  }
  .hist-gift {
    width: 36px;
    height: 36px;
    flex: none;
    border-radius: 50%;
    display: grid;
    place-items: center;
    border: 1.5px solid var(--rv-line-strong);
    color: var(--rv-muted);
  }
  .hist-gift.on {
    background: var(--rv-ok);
    border-color: var(--rv-ok);
    color: #fff;
  }
  .hist-gift .i {
    width: 17px;
    height: 17px;
  }
  /* O empate, igual ao entregue (o círculo cheio), no amarelo e com o aperto de mãos */
  .hist-gift.tie {
    background: var(--rv-warn);
    border-color: var(--rv-warn);
    color: #fff;
  }
  :host([dark]) .hist-gift.tie {
    color: #2a1d02;
  }

  .who-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
    gap: 10px;
    margin-bottom: 14px;
  }
  /* event sheet with Marcar por outras pessoas: the people side by side, in place of Feito */
  .who-act {
    margin: 6px 0 4px;
  }
  .who-act .flabel b {
    color: var(--rv-accent-ink);
    font-weight: 700;
  }
  .who-grid.inline {
    margin-bottom: 0;
  }
  /* O Quem fez da ficha em duas colunas iguais, cada botão com os 50 px da família (o Todos também, sozinho na linha de baixo); antes, numa ficha
     larga, a grade fazia 3 ou 4 colunas, as pessoas ficavam na metade da linha e o Todos numa faixa embaixo */
  .who-grid.inline {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  /* O Todos, o último, sozinho na linha (duas pessoas: A e D em cima, o Todos embaixo), na largura toda; o mesmo no Quem fez dos Pontos avulsos.
     Numa linha só (o .choice-line do no-clipping.js, no computador), fica como os outros. */
  .who-grid > .who-btn.everyone:last-child:nth-child(odd),
  .chip-row:not(.choice-line) > .pick.person.everyone:last-child:nth-child(odd) {
    grid-column: 1 / -1;
  }
  .who-grid.inline .who-btn {
    flex-direction: row;
    justify-content: center;
    min-width: 0;
    min-height: 50px;
    padding: 0 10px;
    font-size: 15px;
  }
  .who-btn {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    padding: 16px 8px 14px;
    border-radius: var(--rv-r-ctl);
    border: 1.5px solid var(--c);
    background: var(--cs);
    font-size: 16px;
  }

  details.score-set {
    padding: 0 16px;
  }
  .add-line.center {
    width: 100%;
    justify-content: center;
    padding-left: 4px;
    margin: 4px 0 8px;
    color: var(--rv-text-2);
  }
  details.score-set summary {
    list-style: none;
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 15px 0;
    cursor: pointer;
  }
  details.score-set summary::-webkit-details-marker {
    display: none;
  }
  details.score-set summary > .i:last-child {
    transform: rotate(-90deg);
  }
  details.score-set[open] summary > .i:last-child {
    transform: none;
  }
  details.score-set summary .i {
    color: var(--rv-muted);
    transition: transform 0.2s;
  }
`;
