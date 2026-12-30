// A tarefa na lista e a tela Buscar, com os filtros.
import { css } from "../../vendor/lit-all.min.js";

export const itemsStyles = css`
  .item {
    position: relative;
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    justify-content: flex-end;
    gap: 4px 12px;
    padding: 13px 0;
    border-top: 1px solid var(--rv-line);
  }
  .items > .item:first-child {
    border-top: 0;
  }
  .item.dragging {
    z-index: 2;
    background: var(--rv-surface);
    border-radius: 14px;
    box-shadow: var(--rv-shadow), 0 0 0 10px var(--rv-surface);
    border-top-color: transparent;
    transition: none !important;
  }
  .check {
    width: 24px;
    height: 24px;
    margin-top: -1px;
    border-radius: 9px;
    border: 2.2px solid var(--rv-line-strong);
    display: grid;
    place-items: center;
    flex: none;
    color: transparent;
    position: relative;
    transition: background 0.18s, border-color 0.18s, transform 0.12s;
  }
  .check::after {
    /* bigger touch target: 44 px (the inset counts from inside the border) */
    content: "";
    position: absolute;
    inset: -12.2px;
  }
  .check .i {
    width: 16px;
    height: 16px;
    stroke-width: 3.2;
  }
  .check.on {
    background: var(--c, var(--rv-accent));
    border-color: var(--c, var(--rv-accent));
    color: var(--rv-on-accent);
    animation: rv-pop 0.32s cubic-bezier(0.2, 1.8, 0.4, 1);
  }
  /* Selecionar (a marca e a barra: search.js): a linha marcada tem o fundo suave, de cantos redondos, 10 px além do texto;
     nas duas colunas do computador, ele para antes da linha em pé (--sel-e e --sel-d) */
  .item.selecting {
    isolation: isolate;
    cursor: pointer;
    -webkit-user-select: none;
    user-select: none;
  }
  .item.selecting > .sel-mark {
    margin: -2px 0;
  }
  .item.selecting.picked {
    border-top-color: transparent;
  }
  .item.selecting.picked::before {
    content: "";
    position: absolute;
    z-index: -1;
    inset: 0 var(--sel-d, -10px) 0 var(--sel-e, -10px);
    border-radius: 14px;
    background: var(--rv-accent-soft);
  }
  @media (max-width: 999px) {
    .item.selecting.picked + .item {
      border-top-color: transparent;
    }
  }
  /* o cadeado de quem não entra na seleção (a lista não deixa mudar) */
  .item.selecting.locked > .sel-mark {
    border-color: transparent;
    color: var(--rv-muted);
  }
  /* Buscar: how many, and Selecionar; selecting: X, how many, Todos/Nenhum */
  /* 2.97.0 (PADROES.md): a contagem à esquerda, em 15 px, cinza; o Selecionar à direita, na cor do app */
  .result-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin: 4px 2px 12px;
    min-height: 40px;
  }
  .result-head .page-sub {
    margin: 0;
    font-size: 15px;
  }
  .result-head .text-btn {
    font-size: 15px;
    font-weight: 600;
  }
  .result-head .text-btn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    white-space: nowrap;
  }
  .result-head .text-btn .i {
    width: 18px;
    height: 18px;
  }
  .result-head .result-n {
    flex: 1;
    min-width: 0;
    font-size: 15px; /* A medida de toda contagem */
  }
  .item.selecting.locked {
    cursor: default;
  }
  .item.selecting.locked .it-text {
    color: var(--rv-muted);
  }
  .chip-row.ext-row.bulk-ext .keep {
    grid-column: 1 / -1;
  }
  .chip-row.ext-row.bulk-ext.choice-line .keep {
    grid-column: auto; /* No computador, os três numa linha só (o no-clipping.js), sem sobrar um vão */
  }
  /* 2.177.0 (o nome principal sai inteiro): quando uma palavra do nome não cabe ao lado dos pontos e da alça (no celular
     estreito), são eles que descem, à direita; ela não parte no meio. Só o nome conta: a nota e as etiquetas, não */
  .it-body {
    flex: 1;
    flex-basis: min-content;
    min-width: 0;
    max-width: calc(100% - 36px);
    cursor: pointer;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .item.selecting > .it-body {
    max-width: calc(100% - 38px);
  }
  .it-body > :not(.it-text) {
    contain: inline-size;
  }
  .it-text {
    font-size: 16px;
    font-weight: 500;
    line-height: 1.4;
    overflow-wrap: break-word;
    transition: color 0.2s;
  }
  .item.done .it-text {
    color: var(--rv-muted);
    text-decoration: line-through;
    text-decoration-thickness: 1.5px;
  }
  .it-desc {
    font-size: 14px;
    color: var(--rv-muted);
    line-height: 1.45;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
    overflow-wrap: anywhere;
  }
  .chips {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  /* No nome, o link não aumenta a linha (o círculo ficava acima do nome) */
  .it-text .lnk {
    margin: -1px 0;
  }
  .lnk span {
    min-width: 0;
    overflow-wrap: break-word;
  }
  .it-desc .lnk span {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .lnk .i {
    width: 14px;
    height: 14px;
  }
  .item.done .lnk {
    color: var(--rv-muted);
    background: var(--rv-surface-2);
  }
  .grip {
    position: relative;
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
  /* 44 px de toque, como o .check */
  .grip::after,
  .icon-btn.mini::after {
    content: "";
    position: absolute;
    inset: -4px;
  }

  /* O Limpar, no fim do cartão dos Concluídos aberto */
  .panel.items > .clear {
    display: flex;
    width: 100%;
    margin: 12px 0 18px;
  }
  /* A casa sem nenhuma lista: o botão logo embaixo do texto, no mesmo cartão */
  .no-list .empty:not(:last-child) {
    padding-bottom: 18px;
  }
  .no-list .btn-row {
    margin: 0;
  }
  .empty .big-stamp {
    display: inline-block;
    transform: rotate(-6deg);
    border: 4px solid var(--rv-accent-ink);
    color: var(--rv-accent-ink);
    border-radius: 12px;
    padding: 6px 16px 4px;
    font-family: var(--rv-display);
    font-weight: 700;
    font-size: 22px; /* a do carimbo do Agora (.stamp) */
    letter-spacing: 2px;
    margin-bottom: 16px;
    animation: rv-stamp2 0.5s cubic-bezier(0.2, 1.6, 0.4, 1) both;
  }
  /* the box of the home (like the InventarIA): typing opens Buscar */
  .home-search {
    margin: 0 0 16px;
  }
  kbd {
    flex: none;
    font-size: 12px;
    font-weight: 500;
    line-height: 1;
    color: var(--rv-muted);
    border: 1px solid var(--rv-line-strong);
    border-bottom-width: 2px;
    border-radius: 5px;
    padding: 3px 6px;
    background: var(--rv-surface);
  }
  .home-search kbd {
    margin-right: 10px;
  }
  .side-link kbd {
    margin-left: auto;
  }
  @media (pointer: coarse) {
    kbd {
      display: none;
    }
  }
  /* Buscar › Incluir: buttons of the same width, two by row */
  /* 2.97.0 (PADROES.md, "O alto das listas"): o Filtros e o Agrupar por, uma linha cada, iguais nos apps: o ícone na cor do
     app, 15 px, peso 500, na cor do texto; um embaixo do outro, sem vão; o conteúdo aberto logo abaixo */
  .filters-label {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    min-height: 40px;
    padding: 0 2px;
    background: none;
    border: 0;
    text-align: left;
    font-size: 15px;
    font-weight: 500;
    color: var(--rv-text);
    margin: 0;
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
  }
  /* O Filtros e o Agrupar por num cartão só, o .panel, com o que abrem dentro dele */
  .panel.upper-list > .include > :last-child {
    margin-bottom: 0; /* O último bloco aberto sem o vão dele: embaixo sobrava o triplo do respiro de cima */
  }
  /* O Procurar das listas da barra lateral */
  /* 2.123.0 («Toda busca igual»): o fundo cinza, a borda e os cantos do Procurar das Configurações */
  .side-search {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0 4px 8px;
    padding: 0 10px;
    min-height: 40px;
    border: 1px solid var(--rv-field-line);
    border-radius: 12px;
    background: var(--rv-surface-2);
    color: var(--rv-muted);
  }
  .filters-label > .lbl-ic {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-accent-ink);
  }
  .include:not(.shut) {
    margin: 4px 0 8px;
  }
  /* Incluir folds with a tap (the arrow at the end); closed, only the ones on; open again on each visit */
  .filters-label::after {
    content: "";
    flex: none;
    width: 18px;
    height: 18px;
    margin-left: auto;
    background: var(--rv-muted);
    -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") center / 18px no-repeat;
    mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") center / 18px no-repeat;
    transition: transform 0.2s;
  }
  .filters.shut,
  .include.shut {
    display: none;
  }
  /* O Agrupar por fechado mostra o escolhido ao lado do título */
  .filters-label .filters-val {
    flex: 0 1 auto;
    min-width: 0;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    color: var(--rv-muted);
    font-weight: 500;
  }
  /* Incluir › De quem é, a person's lists (with the ones of everyone) */
  .filters-sub {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: -6px 0 8px;
    font-size: 13px;
    font-weight: 500;
    color: var(--rv-text-2);
  }
  .filters {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    margin: 0 0 18px;
  }
  .filters .pick {
    justify-content: center;
    min-width: 0;
    min-height: 42px;
    padding-left: 10px; /* O respiro das escolhas das janelas; com 13, em 360 px o «Equipamentos» perdia o fim */
    padding-right: 10px;
    white-space: normal;
    text-align: center;
    line-height: 1.2;
  }
  /* Buscar › Agrupar por; No padrão da família (o dos Consumíveis do InventarIA): as escolhas numa barra só, do mesmo tamanho, e cada grupo com o
     ícone, o nome, quantos e a seta */
  .seg.grouping-seg {
    display: grid;
    grid-template-columns: repeat(var(--n, 3), minmax(0, 1fr));
    margin: 0 0 18px;
  }
  .seg.grouping-seg button {
    min-width: 0;
    padding-left: 6px;
    padding-right: 6px;
  }
  /* Em 320 px, com três escolhas, o «Cômodo» perdia a última letra (o no-clipping.js aceita 1 px) */
  @media (max-width: 360px) {
    .seg.grouping-seg button {
      gap: 4px;
      padding-left: 3px;
      padding-right: 3px;
    }
  }
  .panel.search-list > .grp-h {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    padding: 12px 0;
    margin: 0;
    background: none;
    border: 0;
    text-align: left;
    color: inherit;
    font: inherit;
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
  }
  .panel.search-list > .grp-h .tile {
    width: 36px;
    height: 36px;
    border-radius: 11px;
  }
  /* sem a cor de uma lista (Prazo, Cômodo): o ícone na cor do app */
  .panel.search-list:not([style*="--cs"]) > .grp-h .tile {
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  /* O grupo de um cômodo ou de uma pessoa com cor: o ícone na cor dele */
  .panel.search-list > .grp-h .tile[style*="--cs"] {
    background: var(--cs);
    color: var(--ci);
  }
  .panel.search-list > .grp-h .tile .i {
    width: 18px;
    height: 18px;
  }
  /* 2.177.0 (o nome principal sai inteiro): o nome do grupo e quantos, ao lado. O nome comprido passa para a linha de baixo;
     quantos só desce para baixo dele quando uma palavra não cabe ao lado (o celular estreito) */
  .grp-t {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0 12px;
  }
  .grp-t > b,
  .grp-t > h2 {
    flex: 1;
    flex-basis: min-content;
    min-width: 0;
    max-width: 100%;
    overflow-wrap: break-word;
  }
  .grp-h .grp-t > b {
    font-family: var(--rv-display);
    font-size: 20px;
    font-weight: 600;
    line-height: 1.2;
  }
  .grp-h .grp-n {
    flex: none;
    color: var(--rv-muted);
    font-size: 14px;
  }
  .panel.search-list > .grp-h::after {
    content: "";
    flex: none;
    width: 18px;
    height: 18px;
    background: var(--rv-muted);
    -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") center / 18px no-repeat;
    mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") center / 18px no-repeat;
    transition: transform 0.2s;
  }
  /* O mesmo respiro em cima e embaixo, aberto ou fechado */
  .panel.search-list > .grp-h[aria-expanded="false"] {
    padding: 12px 0;
  }
  .panel.search-list > .grp-h[aria-expanded="false"]::after {
    transform: rotate(-90deg);
  }
  /* an odd one at the end (only Cômodos or only Equipamentos on) takes the whole row */
  .filters .pick:last-child:nth-child(odd) {
    grid-column: 1 / -1;
  }
  /* Com lugar, todas as escolhas numa linha só, do mesmo tamanho, como o Agrupar por (o --n no style); no celular estreito, como antes: duas por
     linha e o ímpar do fim na linha toda */
  .include {
    container-type: inline-size;
  }
  @container (min-width: 560px) {
    .filters[style*="--n"] {
      grid-template-columns: repeat(var(--n), minmax(0, 1fr));
    }
    .filters[style*="--n"] .pick:last-child:nth-child(odd) {
      grid-column: auto;
    }
  }
`;
