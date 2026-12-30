// Agora, Minhas listas e os cartões das tarefas, com as etiquetas, os consertos e as garantias.
import { css } from "../../vendor/lit-all.min.js";

export const listsStyles = css`
  /* Agora › Ordem dos cartões: the line at the end of Agora and the list in the sheet, like the CronologIA */
  .now-order {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    width: 100%;
    min-height: 50px; /* o PADROES.md: uma altura só */
    padding: 10px 4px 14px;
    color: var(--rv-muted);
    font-weight: 600;
    font-size: 14px;
  }
  .now-cards {
    list-style: none;
    margin: 0;
    padding: 0; /* Os cartões na linha da busca e do Resumo (ficavam 2 px para dentro) */
  }
  .now-cards .row {
    gap: 12px;
    padding: 6px 0;
  }
  .now-cards .row:first-child {
    border-top: 0;
  }
  /* O campo que diz o próprio resumo (os Passos: «3 de 7»), só fechado */
  .fl-val {
    display: none;
    order: 1;
    color: var(--rv-muted);
  }
  .sheet .field.foldable.shut > .flabel > .fl-val {
    display: inline;
  }
  .instructions-lines.imp-list {
    margin-bottom: 0;
  }
  .instructions-lines > .add-row {
    width: 100%;
    justify-content: center;
  }
  /* A janela Passos: uma linha para cada um, o círculo do Selecionar à esquerda, com 44 px de toque ou mais */
  .instructions-n {
    margin: 0 0 8px;
    color: var(--rv-muted);
    font-size: 15px;
    font-variant-numeric: tabular-nums;
  }
  .instructions-list {
    margin-bottom: 18px;
  }
  .step-l {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    min-height: 50px;
    padding: 10px 0;
    border: 0;
    border-bottom: 1px solid var(--rv-line);
    background: none;
    color: var(--rv-text);
    font: inherit;
    font-size: 16px;
    line-height: 1.35;
    text-align: left;
    cursor: pointer;
    overflow-wrap: anywhere;
  }
  .step-l.completed > span:last-child {
    color: var(--rv-muted);
    text-decoration: line-through;
  }
  .more-head .mh-count {
    margin-left: auto;
    font-size: 14px;
    color: var(--rv-muted);
    font-variant-numeric: tabular-nums;
  }
  .more-head + .item,
  .more-head + .list-card {
    border-top: 0;
  }
  /* Mais › Listas: the line about tapping goes above the lists */
  .lists-panel > .panel-lead:first-child {
    margin: 14px 0 4px;
  }
  .list-card {
    width: 100%;
    display: flex;
    align-items: center;
    gap: 13px;
    padding: 14px 0;
    text-align: left;
    border-top: 1px solid var(--rv-line);
  }
  .panel > .list-card:first-child {
    border-top: 0;
  }
  /* A lista que não responde, apagada só no ícone; o texto continua legível */
  .list-card.off .tile {
    opacity: 0.5;
  }
  .list-card.off .lc-title,
  .list-card.off .lc-num {
    color: var(--rv-muted);
  }
  .tile .i {
    width: 21px;
    height: 21px;
  }
  .lc-title {
    font-size: 16px;
    font-weight: 600;
    line-height: 1.25;
    overflow-wrap: anywhere;
  }
  .bar {
    height: 5px;
    border-radius: 3px;
    background: var(--rv-surface-2);
    overflow: hidden;
    margin-top: 4px;
  }
  .lc-num {
    font-family: var(--rv-display);
    font-weight: 600;
    font-size: 19px;
    line-height: 1;
    min-width: 26px;
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
  .lc-num.zero {
    color: var(--ci);
  }
  .lc-num .i {
    width: 20px;
    height: 20px;
    margin-left: auto;
  }
  .tag .i {
    width: 13px;
    height: 13px;
  }
  /* Na linha de um item, as etiquetas numa grade de duas colunas iguais; a que não cabe corta no fim, com reticências */
  .item .it-body > .chips {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    max-width: 440px;
  }
  .item .it-body > .chips > .tag {
    display: block;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .item .it-body > .chips > .tag > .i {
    display: inline-block;
    margin-right: 5px;
    vertical-align: -2px;
  }
  .tag.late {
    border-color: transparent;
    background: var(--rv-late-soft);
    color: var(--rv-late-ink, var(--rv-late));
  }
  .tag.today {
    border-color: transparent;
    background: var(--rv-today-soft);
    color: var(--rv-today);
  }
  .tag.pts {
    border-color: transparent;
    background: color-mix(in srgb, #e0a100 18%, transparent);
    color: #7d5600;
    font-variant-numeric: tabular-nums;
  }
  :host([dark]) .tag.pts {
    color: #f2c14e;
  }
  /* Na linha da tarefa, à direita do nome e antes da alça, o +N dourado da CronologIA; nunca encolhe (o nome quebra a linha) */
  .item > .pts {
    flex: none;
    min-width: 46px;
    padding: 1px 8px;
    border-radius: 10px;
    text-align: center;
    font-family: var(--rv-display);
    font-weight: 700;
    font-size: 15px;
    line-height: 20px;
    background: color-mix(in srgb, #e0a100 18%, transparent);
    color: #7d5600;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  :host([dark]) .item > .pts {
    color: #f2c14e;
  }
  /* Agora › Atrasados › Adiar: pequeno, na linha do item, com 44 px de toque (como a alça) */
  .item > .snooze {
    position: relative;
    flex: none;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-height: 36px;
    margin: -6px 0;
    padding: 0 10px;
    border: 1.5px solid var(--rv-line-strong);
    border-radius: 12px;
    color: var(--rv-text-2);
    font-size: 14px;
    font-weight: 500;
  }
  .item > .snooze::after {
    content: "";
    position: absolute;
    inset: -5.5px;
  }
  .item > .snooze .i {
    width: 17px;
    height: 17px;
  }
  /* no celular estreito, só o ícone: o lugar é da lista e do prazo do item */
  @media (max-width: 374px) {
    .item > .snooze {
      padding: 0 8px;
    }
    .item > .snooze span {
      display: none;
    }
  }
  /* O concluído e o que não dá para marcar no Selecionar, os pontos no cinza do app, sem a transparência que apagava o número */
  .item.done > .pts,
  .item.selecting.locked > .pts {
    background: var(--rv-surface-2);
    color: var(--rv-muted);
  }
  /* O Ninguém do placar embaixo da grade de pessoas, na largura toda, 18 px abaixo (o vão antes do botão de baixo) */
  .who-grid + .btn {
    width: 100%;
    margin-top: 18px;
  }
  /* o campo logo depois do estado da IA (Falar e IA): 14 px abaixo do estado, 18 px entre um campo e outro */
  .ai-state + .field {
    margin: 14px 0 0;
  }
  .ai-state + .field + .field {
    margin: 18px 0 0;
  }
  .who-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
    gap: 10px;
  }
  .who-btn {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    padding: 16px 10px;
    border-radius: var(--rv-r-ctl);
    background: var(--rv-surface-2);
    font-size: 16px;
  }
  .who-btn:active {
    transform: scale(0.97);
  }
  /* A pessoa com a cor da CronologIA */
  .who-btn[style*="--cs"] .who-av {
    background: var(--cs);
    color: var(--ci);
  }
  .who-av {
    width: 48px;
    height: 48px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
    font-family: var(--rv-display, inherit);
    font-weight: 700;
    font-size: 22px;
  }
  .tag.info {
    border-color: transparent;
    background: var(--rv-surface-2);
    color: var(--rv-muted);
  }
  .field-hint .i {
    width: 17px;
    height: 17px;
    margin-top: 1px;
    color: var(--rv-accent-ink);
  }
  .offline .i {
    width: 17px;
    height: 17px;
  }
  .tag.room {
    background: color-mix(in srgb, var(--rv-muted) 14%, transparent);
    color: var(--rv-text-2);
  }
  /* Serviço externo: someone from outside does it; its own color, so it stands out from the room and the items */
  .tag.ext {
    background: var(--rv-ext-soft);
    color: var(--rv-ext);
    border-color: color-mix(in srgb, var(--rv-ext) 35%, transparent);
  }
  .chip-row.ext-row {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr)); /* Em 320 px, o «Serviço externo» saía da margem */
  }
  .chip-row.ext-row .pick {
    justify-content: center;
  }
  .ext-who {
    width: 100%;
    margin-top: 10px;
  }
  /* 2.192.0 (Quem consertou): os nomes de quem já veio, o conserto de antes e a garantia */
  .flabel + .ext-who {
    margin-top: 0;
  }
  .ext-who ~ .already-came {
    margin-top: 8px;
  }
  .repair-tip {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-top: 10px;
    padding: 12px 14px;
    border: 1px solid var(--rv-line);
    border-radius: 12px;
  }
  .repair-tip > div {
    flex: 1;
    min-width: 0;
  }
  .repair-tip b {
    display: block;
    font-size: 15px;
    font-weight: 600;
    overflow-wrap: anywhere;
  }
  .repair-tip span {
    font-size: 13px;
    color: var(--rv-muted);
    overflow-wrap: anywhere;
  }
  .warranty.warranty {
    display: flex;
    align-items: center;
    gap: 6px;
    margin-top: 4px;
    white-space: normal;
  }
  .warranty .i {
    flex: none;
    width: 16px;
    height: 16px;
  }
  .warranty.warranty.worth {
    color: var(--rv-text);
  }
  .warranty.worth .i {
    color: var(--rv-accent-ink);
  }
  .btn.zap {
    flex: none;
    color: var(--rv-text);
    text-decoration: none;
  }
  .repair {
    flex: 1;
    min-width: 0;
    padding: 0;
    border: 0;
    background: none;
    color: inherit;
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  .repairs .data-item span {
    white-space: normal;
    overflow-wrap: anywhere;
  }
  @media (max-width: 599px) {
    .repairs .data-item,
    .repair-tip {
      flex-wrap: wrap;
    }
    .repairs .repair,
    .repair-tip > div,
    .repairs .btn.zap,
    .repair-tip .btn.zap {
      flex: 1 0 100%;
    }
  }
  .tag.list {
    border-color: transparent;
    background: var(--cs);
    color: var(--ci);
  }
`;
