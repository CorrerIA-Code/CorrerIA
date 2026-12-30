// O catálogo de rotinas e a janela de criar.
import { css } from "../../vendor/lit-all.min.js";

export const catalogStyles = css`
  .ev-done.missed {
    background: var(--rv-late-soft);
    color: var(--rv-late-ink);
  }
  .ev-done.skipped {
    background: var(--rv-warn-soft);
    color: var(--rv-warn);
  }
  .ev-row.done .ev-title {
    color: var(--rv-muted);
  }
  /* done or skipped: faded (only these: one whose time passed but is not done stays clear) */
  /* Everything faded but the mark, which stays as on Agora; As letras no cinza médio, que se lê (com 50% de força, davam 1,9 a 3,3), e a barra e os
     ícones com 60% */
  .ev-row.done > .ev-time > b {
    color: var(--rv-muted);
  }
  .ev-row.done > .ev-bar,
  .ev-row.done > .ev-rep,
  .ev-row.done .kind-ic {
    opacity: 0.6;
  }
  /* done in the grid: green (the color comes from the element), a bit faded */
  /* Mais › Rotinas: everything registered, one line each */
  .cat-search {
    margin-bottom: 14px;
  }
  .search-line.cat-search-box > .cat-search {
    flex: 1;
    min-width: 0;
    margin: 0;
  }
  .cat-sec .chores-head.sec-head {
    padding: 4px 0 8px;
  }
  .cat-row > .i,
  .person-row > .i {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-muted);
  }
  .cat-row .hint {
    white-space: normal;
    line-height: 1.35;
  }
  .cat-row .hint .late {
    color: var(--rv-late);
  }
  .cat-sec .chores-head + .cat-row {
    border-top: 0;
  }
  /* A linha do cadastro e o lápis lado a lado; a linha fina entre os cadastros passa para a .cat-line (sem ela no primeiro, logo depois do título) */
  .cat-line {
    display: flex;
    align-items: center;
    gap: 6px;
    border-top: 1px solid var(--rv-line);
  }
  .cat-line > .cat-row {
    flex: 1;
    min-width: 0;
    border-top: 0;
  }
  .cat-sec .chores-head + .cat-line,
  .panel > .cat-line:first-child {
    border-top: 0;
  }
  .cat-line > .cat-edit {
    flex: none;
    color: var(--rv-muted);
  }
  /* As Mais puladas e as Esquecidas, no fim de Mais › Rotinas: a linha (o anel à direita, nas Esquecidas) e embaixo dela o Fazer hoje e o Mudar a
     repetição, do mesmo tamanho; a linha fina entre uma rotina e outra */
  .left-line {
    border-top: 1px solid var(--rv-line);
    padding-bottom: 12px;
  }
  .cat-sec .chores-head + .left-line {
    border-top: 0;
  }
  .left-line > .left-row {
    border-top: 0;
  }
  .left-row .hint {
    white-space: normal;
    line-height: 1.35;
  }
  .left-row .hint .late {
    color: var(--rv-late);
  }
  .left-row > .left-ring {
    flex: none;
    display: inline-flex;
  }
  .left-actions {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 8px;
  }
  .left-actions.two {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  /* Selecionar (como no ResolvIA e no GerencIA): a linha da contagem com o Selecionar, a marca em cada linha e a barra de baixo com Apagar e Alterar */
  /* 1.117.0 (PADROES.md): a contagem à esquerda, 15 px, cinza; o Selecionar à direita, na cor do app */
  .result-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin: 0 2px 12px;
    min-height: 40px;
  }
  .result-head:not(.sel-head) > .result-n {
    color: var(--rv-muted);
    font-size: 15px;
  }
  .result-head .text-btn {
    font-size: 15px;
  }
  /* O Abrir tudo das Rotinas, logo à esquerda do Selecionar */
  .result-head > .fold-all-button {
    margin-left: auto;
  }
  .result-head.end {
    justify-content: flex-end;
  }
  .result-head.sel-head .result-n {
    flex: 1;
    min-width: 0;
    font-size: 16px;
  }
  /* Selecionar (a marca e a barra: search.js): a linha marcada tem o fundo suave, de cantos redondos, 10 px além do texto */
  .cat-line > .cat-row.selr {
    align-self: stretch; /* em duas colunas, da altura da vizinha */
    margin: 0 -10px;
    padding-inline: 10px;
    border-radius: 14px;
  }
  .cat-row.selr.on {
    background: var(--rv-accent-soft);
  }
  .cat-line:has(> .selr.on) {
    border-top-color: transparent;
  }
  @media (max-width: 999px) {
    .cat-line:has(> .selr.on) + .cat-line {
      border-top-color: transparent;
    }
  }
  .cat-row.outside {
    opacity: 0.45;
  }
  .cat-note {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 4px 0 0;
    font-size: 13px;
    color: var(--rv-muted);
  }
  .cat-note .i {
    width: 15px;
    height: 15px;
    flex: none;
  }
  .tg-ev.done,
  .tg-ad.done {
    opacity: 0.8;
  }
  .kind-state {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 10px 0 2px;
    padding: 10px 12px;
    border-radius: 14px;
    background: var(--rv-ok-soft);
    color: var(--rv-text);
    font-size: 15px;
  }
  .kind-state > .i {
    color: var(--rv-ok);
    flex: none;
  }
  .kind-state > span {
    flex: 1;
  }
  /* Feito em parte: the circle filled as much as was done, in place of the icon */
  .kind-state > .kind-pie {
    flex: none;
    margin-top: 0;
  }
  .fact > .kind-pie {
    flex: none;
    margin-top: 1px;
  }
  .btn.kind-act,
  .btn.remind {
    width: 100%;
    margin: 12px 0 2px;
  }

  /* model forms */
  .times {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }
  .time-pill {
    display: inline-flex;
    align-items: center;
    gap: 2px;
    padding: 2px 4px 2px 2px;
    border-radius: var(--rv-r-ctl);
    border: 1.5px solid var(--rv-line-strong);
  }
  .time-pill .pickf {
    min-height: 40px;
    padding: 0 6px 0 10px;
    border: 0;
    background: none;
  }
  .time-pill .pickf.t .pf-v {
    font-size: 17px;
  }
  /* Horário junto da Dose na mesma seção do remédio */
  .med-dose-row {
    display: flex;
    align-items: stretch;
    gap: 10px;
  }
  .med-dose-row > input[type="text"] {
    flex: 1;
    min-width: 0;
  }
  .med-dose-row > .times {
    flex: none;
  }
  .med-dose-row .time-pill {
    height: 100%;
    box-sizing: border-box;
  }
  .med-times {
    margin-top: 10px;
  }
  @media (min-width: 1000px) {
    .med-times {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      align-items: end;
      column-gap: 14px;
    }
    .med-times > .chip-row {
      margin-bottom: 0;
    }
  }
  /* Os 7 dias na largura do campo, do mesmo tamanho, com a altura e os cantos das escolhas em botões (50 px, 12 px) */
  .wdp-row {
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 1fr));
    gap: 6px;
    margin-top: 10px;
  }
  .wdp {
    width: 100%;
    min-width: 0;
    height: 50px;
    border-radius: 12px;
    border: 1.5px solid var(--rv-line-strong);
    font-weight: 700;
    color: var(--rv-text-2);
  }
  /* A letra no celular; o nome inteiro na tela grande */
  .wdp-n {
    display: none;
  }
  @media (min-width: 1000px) {
    .wdp {
      padding-inline: 2px;
      font-size: 14px;
    }
    .wdp-l {
      display: none;
    }
    .wdp-n {
      display: inline;
    }
  }
  .wdp.on {
    background: var(--rv-accent);
    border-color: var(--rv-accent);
    color: var(--rv-on-accent);
  }
  /* O campo de número é um campo de texto com inputmode="numeric", sem as setas do navegador, com a medida dos outros campos (o .field
     input[type="text"]); só mais estreito */
  .num-input {
    width: 78px !important;
    text-align: center;
  }
  /* A linha que o Outro abre, logo abaixo das escolhas: «A cada [10] [dias|semanas|meses]»; as unidades descem para uma linha delas quando não cabem
     ao lado do número */
  .other-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    margin-top: 10px;
  }
  .other-row > .seg.compact {
    flex: 1 1 170px;
    min-width: 0;
  }
  /* as quatro unidades: numa linha quando cabem com a letra de sempre (376 px); num cartão mais estreito, em duas colunas */
  .other-row > .seg.compact:has(> button:nth-child(4)) {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(clamp(25% - 6px, (376px - 100%) * 999, 50% - 4px), 1fr));
    flex-basis: 376px;
  }
  /* da mesma largura, também num cartão estreito: o que não couber é com o no-clipping.js */
  .other-row .seg.compact > button {
    flex: 1 1 0;
    min-width: 0;
    min-height: 50px;
  }
  .field-hint.other-strip {
    margin-top: 8px;
  }
  /* no computador, a rotina que só pode ser Depois de feita (editando) tem o Volta em ao lado do botão; numa janela mais estreita (com a Conversa do
     lado), numa linha só dele, embaixo */
  @media (min-width: 1000px) {
    .sheet .field:has(> .seg-grid[data-n="1"] + .other-row) {
      flex-flow: row wrap;
      column-gap: 14px;
    }
    .sheet .field:has(> .seg-grid[data-n="1"] + .other-row) > * {
      flex: 0 0 100%;
    }
    .sheet .field:has(> .seg-grid[data-n="1"] + .other-row) > .seg-grid {
      flex: 1 1 180px;
    }
    .sheet .field:has(> .seg-grid[data-n="1"] + .other-row) > .other-row {
      flex: 2 1 534px;
      margin: 0;
    }
    /* No Adicionar, as outras escolhas na linha de cima, na largura toda */
    .sheet .field:has(> .seg-grid[data-n="1"] + .other-row) > .seg-grid:not([data-n="1"]) {
      flex: 0 0 100%;
      margin-bottom: 8px;
    }
  }
  /* o De e o Até do Outro de um período: um embaixo do outro no celular, lado a lado no computador */
  .per-dates {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    align-items: start;
    gap: 14px 8px;
    margin-top: 14px;
  }
  .per-dates > .field.dp-field {
    margin: 0;
  }
  @media (min-width: 700px) {
    .per-dates {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }
  .money {
    display: flex;
    align-items: center;
    gap: 8px;
    border: 1.5px solid var(--rv-line-strong);
    border-radius: var(--rv-r-ctl);
    padding: 0 14px;
    background: var(--rv-surface-2);
  }
  .money > span {
    font-weight: 600;
    color: var(--rv-muted);
  }
  .field .money input {
    border: 0 !important;
    background: none !important;
    padding-left: 0 !important;
    font-family: var(--rv-display);
    font-size: 22px;
    font-weight: 600;
  }
  /* Horário of a routine: or a part of the day */
  .chip-row.per-row {
    margin-top: 8px;
  }
  /* Em que dia do mês (embaixo do Todo mês), à distância dos dias da semana e da linha do Outro */
  .chip-row.in-month {
    margin-top: 10px;
  }
  /* em 320 px, dois por linha e o terceiro na linha toda: em três, o «Último dia do mês» tomava três linhas */
  @media (max-width: 359px) {
    .chip-row.c3.in-month {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .chip-row.in-month > :last-child {
      grid-column: 1 / -1;
    }
  }

  .next-line {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: -6px 2px 18px;
    color: var(--rv-text-2);
    font-size: 15px;
  }
  .next-line .i {
    color: var(--rv-accent-ink);
    flex: none;
  }
  .switch-row {
    margin-bottom: 8px;
  }
  .switch-row .hint {
    white-space: normal;
  }
  /* A pessoa em Mais › Família é uma linha comum (o avatar, o nome, o resumo e o lápis), que abre a janela dela */
  .people-field {
    gap: 0;
  }
  /* o respiro de baixo é o da última linha (o do aviso e o do Adicionar, o do campo) */
  .people-field:has(> .person-row:last-child) {
    margin-bottom: 0;
  }
  .person-row:first-of-type {
    border-top: 0;
  }
  /* do tamanho do quadro do ícone das outras linhas (.row .tile) */
  .person-row > .avatar {
    width: 40px;
    height: 40px;
    font-size: 17px;
  }
  .person-row > .avatar .i {
    width: 22px;
    height: 22px;
  }
  .person-row .hint {
    white-space: normal;
    line-height: 1.35;
  }
`;
