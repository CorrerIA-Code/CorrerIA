// Recompensas: os prêmios, a mesada, os créditos e quem fez.
import { css } from "../../vendor/lit-all.min.js";

export const rewardsStyles = css`
  /* O Prêmio como os outros cartões das Recompensas (o .panel.chores): o cabeçalho do _panelHead e, embaixo, a linha do prêmio, as pessoas e o da
     próxima vez, 16 px dos lados como ele */
  .panel.prize {
    padding: 0 0 6px;
  }
  .prize-head {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 2px 16px 0;
  }
  .prize-head > .text-btn {
    margin-left: auto;
  }
  /* the other Recompensas sections: the same icon tile as the Prêmios one */
  .chores-head.sec-head {
    align-items: center;
    justify-content: flex-start;
    gap: 12px;
    padding: 16px 16px 8px;
  }
  .sec-head .overline {
    flex: 1;
    min-width: 0;
  }
  /* O título e a contagem na mesma linha, a contagem à direita; sem lugar para os dois (o Extrato e os Deméritos no celular), a contagem desce para
     baixo do título, e um nunca fica por cima do outro */
  .sec-tx {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 2px 12px;
  }
  .sec-head > .sec-tx > .overline {
    flex: 0 1 auto;
  }
  /* no celular, o Fechar tudo do título (o Extrato) tem uma linha só dele, à direita, até onde vai a seta; ela continua na
     linha do título */
  @media (max-width: 699px) {
    .sec-head:has(> .fold-all-button:not([hidden])) {
      display: grid;
      grid-template-columns: auto minmax(0, 1fr);
      row-gap: 0;
    }
    .sec-head:has(> .fold-all-button:not([hidden]))::after {
      grid-row: 1 / 2;
    }
    .sec-head > .fold-all-button {
      grid-column: 1 / -1;
      justify-self: end;
      margin: 0 -30px -8px 0;
    }
  }
  /* O anel dos Remédios de hoje no cabeçalho de um cartão que conta X de Y */
  .head-ring {
    flex: none;
    display: inline-flex;
  }
  .sec-ic {
    width: 38px;
    height: 38px;
    flex: none;
    display: grid;
    place-items: center;
    border-radius: 11px;
  }
  .sec-ic .i {
    width: 20px;
    height: 20px;
  }
  .cat-sec > .sec-head .sec-ic {
    width: 36px;
    height: 36px;
  }
  .sec-ic.ok {
    background: var(--rv-ok-soft);
    color: var(--rv-ok);
  }
  .sec-ic.late {
    background: var(--rv-late-soft);
    color: var(--rv-late-ink);
  }
  .sec-ic.accent {
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  /* O ícone de um grupo na cor do cômodo ou da pessoa (Mais › Rotinas › Agrupar por) */
  .sec-ic.color {
    background: var(--cs);
    color: var(--ci);
  }
  .sec-ic.muted {
    background: var(--rv-surface-2);
    color: var(--rv-muted);
  }
  .sec-ic.gold {
    background: rgba(242, 193, 78, 0.22);
    color: #b58200;
  }
  :host([dark]) .sec-ic.gold {
    color: #f2c14e;
  }
  .sec-ic.violet {
    background: rgba(185, 155, 255, 0.2);
    color: #7b5cd6;
  }
  :host([dark]) .sec-ic.violet {
    color: #b99bff;
  }
  /* inside the day's agenda (its own padding) and next to the bills' total */
  .panel.agenda > .sec-head {
    padding: 10px 2px 6px;
  }
  .bills-head {
    align-items: center !important;
    gap: 12px;
  }
  .bills-head .overline {
    flex: 1;
    min-width: 0;
  }
  .panel.prize.set > .sec-head .sec-ic {
    background: #f2c14e;
    color: #5b3e00;
  }
  .prize-tx {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }
  .prize-tx b {
    font-family: var(--rv-display);
    font-size: 21px;
    font-weight: 600;
    line-height: 1.2;
    overflow-wrap: anywhere;
  }
  .prize-empty {
    color: var(--rv-muted);
    font-size: 15px;
    line-height: 1.35;
  }
  /* A mesada pelos pontos: o cartão de Recompensas, as linhas no Placar da Tela cheia e os dois valores de cada pessoa */
  .allowance-list {
    display: grid;
    gap: 14px;
    padding: 0 16px 18px;
  }
  .allowance-list.targets {
    padding: 14px 0 4px;
  }
  .allowance-row {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .allowance-row .avatar {
    background: var(--cs);
    color: var(--ci);
  }
  .allowance-row .rank-main {
    gap: 3px;
  }
  .allowance-row small {
    font-size: 13px;
    color: var(--rv-text-2);
  }
  .allowance-row .rank-pts {
    white-space: nowrap;
  }
  .allowance-op {
    display: grid;
    gap: 18px;
  }
  .allowance-op .field {
    margin: 0;
  }
  .allowance-fields {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 230px), 1fr));
    gap: 8px 18px;
  }
  .allowance-field {
    display: grid;
    grid-template-columns: 82px minmax(0, 1fr);
    align-items: center;
    gap: 8px;
    font-size: 15px;
  }
  .allowance-field .money {
    padding: 0 10px;
  }
  .field .allowance-field .money input {
    padding-right: 0 !important;
    font-size: 16px;
  }
  /* a prize for each person */
  .prize-people {
    display: grid;
    gap: 8px;
    margin: 12px 16px 0;
  }
  .prize-person {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 8px 12px 8px 8px;
    border-radius: 14px;
    background: var(--cs, var(--rv-surface-2));
  }
  .prize-person.lead {
    box-shadow: inset 0 0 0 1.5px var(--ci, var(--rv-accent));
  }
  .pp-tx {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }
  .pp-tx small {
    font-size: 13px;
    color: var(--rv-text-2);
  }
  .pp-tx b {
    font-family: var(--rv-display);
    font-size: 19px;
    font-weight: 600;
    line-height: 1.2;
    overflow-wrap: anywhere;
  }
  .pp-tx i {
    font-style: normal;
    color: var(--rv-muted);
  }
  .pp-lead {
    color: #e0a100;
    display: grid;
  }
  :host([dark]) .pp-lead {
    color: #f2c14e;
  }
  .prize-next {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 6px;
    margin: 12px 16px 0;
    padding: 10px 0 6px;
    border-top: 1px solid var(--rv-line);
    font-size: 15px;
    color: var(--rv-text-2);
  }
  .prize-next > span:first-child {
    display: flex;
    align-items: center;
    gap: 8px;
    flex: 1;
    min-width: 0;
  }
  .prize-next .i {
    width: 17px;
    height: 17px;
    flex: none;
    color: var(--rv-muted);
  }

  .pts {
    flex: none;
    min-width: 46px;
    padding: 4px 8px;
    border-radius: 10px;
    text-align: center;
    font-family: var(--rv-display);
    font-weight: 700;
    font-size: 15px;
    background: rgba(242, 193, 78, 0.2);
    color: #8a6100;
    font-variant-numeric: tabular-nums;
  }
  :host([dark]) .pts {
    color: #f2c14e;
  }
  .pts.got {
    background: var(--cs, var(--rv-ok-soft));
    color: var(--ci, var(--rv-ok-ink));
  }
  .chore.done .pts.got {
    text-decoration: none;
  }
  /* done with points: who got them (initial in their color) and the points */
  .won {
    flex: none;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-width: 46px;
    padding: 3px 10px 3px 3px;
    border-radius: 12px;
    background: var(--cs, var(--rv-ok-soft));
    color: var(--ci, var(--rv-ok-ink));
    font-family: var(--rv-display);
    font-weight: 700;
    font-size: 15px;
    font-variant-numeric: tabular-nums;
  }
  /* Todos (feito por todos): o ícone das pessoas, sem a cor de uma pessoa */
  .qw-btn.everyone {
    background: var(--rv-surface-2);
    color: var(--rv-accent-ink);
  }
  .qw-btn.everyone .i {
    width: 20px;
    height: 20px;
  }
  .who-btn.everyone {
    border-color: var(--rv-line-strong);
    background: var(--rv-surface-2);
  }
  .who-btn.everyone .avatar {
    background: var(--rv-accent-soft, var(--rv-surface));
    color: var(--rv-accent-ink);
  }
  .who-btn.everyone .avatar .i {
    width: 17px;
    height: 17px;
  }
  .won.everyone {
    background: var(--rv-ok-soft);
    color: var(--rv-ok-ink);
  }
  .won.everyone .won-who {
    background: var(--rv-ok);
  }
  .won.everyone .won-who .i {
    width: 15px;
    height: 15px;
  }
  .won-who {
    width: 24px;
    height: 24px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--c);
    color: #fff;
    font-size: 13px;
  }
  :host([dark]) .won-who {
    color: #1b1b1b;
  }
  /* O +N da manutenção é um botão (Feito, com os pontos): o ícone antes */
  .btn-pts {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 4px;
    min-width: 58px;
    padding: 8px 10px;
    background: #f2c14e;
    color: #4a3200;
  }
  .btn-pts > .i {
    width: 15px;
    height: 15px;
  }
  .chk.wrench {
    border: 0;
    background: var(--rv-surface-2);
    color: var(--rv-muted);
  }
  .chk.wrench.vencida {
    background: var(--rv-late-soft);
    color: var(--rv-late-ink);
  }
  .chk.wrench.perto {
    background: var(--rv-warn-soft);
    color: var(--rv-warn);
  }
  .chk.wrench .i {
    width: 16px;
    height: 16px;
    stroke-width: 2;
  }
`;
