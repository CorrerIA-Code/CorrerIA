// Os cartões: as linhas, as chaves, as opções, os passos e as listas de dados.
import { css } from "../../../vendor/lit-all.min.js";

export const cardsStyles = css`
  .panel {
    background: var(--rv-surface);
    border: 1px solid var(--rv-line);
    border-radius: var(--rv-r-card);
    padding: 6px 18px;
    margin-bottom: 18px;
  }
  /* section headings of Sobre (the same as the other apps): icon in a soft square + big title */
  .more-head {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 16px 0 10px;
  }
  .more-head h2 {
    margin: 0;
    font-family: var(--rv-display);
    font-size: 23px;
    font-weight: 700;
    line-height: 1.1;
    letter-spacing: 0.005em;
    color: var(--rv-text);
  }
  .more-ic {
    display: grid;
    place-items: center;
    flex: none;
    width: 38px;
    height: 38px;
    border-radius: 11px;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .now-cards .row.off .label {
    color: var(--rv-muted);
  }
  .more-ic .i {
    width: 21px;
    height: 21px;
    stroke-width: 2;
  }
  .panel.fold.folded > .more-head {
    padding-bottom: 16px;
  }
  /* Fechado, todo cartão com título tem a mesma altura, 78 px por dentro (o respiro de 20 px, o quadrado de 38 px e o respiro de 20 px), com o
     título no meio; antes, de 64 a 89 px */
  .panel.fold.folded {
    padding-top: 0 !important;
    padding-bottom: 0 !important;
  }
  .more-head + .panel-lead {
    margin-top: 0;
  }
  .sec-actions {
    padding-bottom: 16px;
  }
  .panel > .panel-lead:last-child {
    margin-bottom: 18px;
  }
  .tile {
    width: 42px;
    height: 42px;
    border-radius: 14px;
    display: grid;
    place-items: center;
    background: var(--cs);
    color: var(--ci);
    flex: none;
  }
  .field-hint {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    font-size: 13px;
    line-height: 1.45;
    color: var(--rv-muted);
    margin-top: 2px;
  }
  .panel.items {
    padding-top: 2px;
    padding-bottom: 2px;
  }
  .item.shifting {
    transition: transform 0.18s ease;
  }
  .check:active {
    transform: scale(0.88);
  }
  .grip:active {
    cursor: grabbing;
  }
  /* ---------- settings ---------- */
  .row {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 13px 0;
    border-top: 1px solid var(--rv-line);
    width: 100%;
    text-align: left;
    min-height: 54px;
  }
  .row .grow {
    flex: 1;
    min-width: 0;
  }
  .row .label {
    font-size: 16px;
    font-weight: 600;
  }
  .row .tile {
    width: 40px;
    height: 40px;
    border-radius: 12px;
  }
  .row .tile .i {
    width: 20px;
    height: 20px;
  }
  .switch {
    position: relative;
    width: 50px;
    height: 30px;
    flex: none;
  }
  .switch input {
    position: absolute;
    inset: 0;
    opacity: 0;
    margin: 0;
    cursor: pointer;
    z-index: 1;
  }
  .switch .track {
    position: absolute;
    inset: 0;
    border-radius: 15px;
    background: var(--rv-line-strong);
    transition: background 0.18s;
  }
  .switch .track::after {
    content: "";
    position: absolute;
    top: 3px;
    left: 3px;
    width: 24px;
    height: 24px;
    border-radius: 50%;
    background: #fff;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.3);
    transition: transform 0.2s cubic-bezier(0.3, 1.4, 0.5, 1);
  }
  .switch input:checked + .track {
    background: var(--rv-accent);
  }
  .switch input:checked + .track::after {
    transform: translateX(20px);
  }
  .switch input:focus-visible + .track {
    outline: 2px solid var(--rv-accent-ink);
    outline-offset: 2px;
  }
  /* PADROES.md: o Abrir tudo e o Fechar tudo (o fold-all.js), na cor do app, sem caixa, à direita */
  .fold-all-button {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-height: 40px;
    padding: 0 2px;
    background: none;
    border: 0;
    color: var(--rv-accent-ink);
    font: inherit;
    font-size: 15px;
    font-weight: 600;
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
  }
  .fold-all-button[hidden] {
    display: none;
  }
  /* PADROES.md: sem a busca ao lado, no fim de uma linha fina; escondido o botão, a linha some junto */
  .fold-all-line {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 0 0 10px;
  }
  :is(.page, .about, .chart-page) > .fold-all-line {
    margin: -10px 0 8px;
  }
  .fold-all-line::before {
    content: "";
    flex: 1;
    height: 1px;
    background: var(--rv-line);
  }
  .fold-all-line:has(> .fold-all-button[hidden]) {
    display: none;
  }
  /* the path on the whole width (never cut, also at 320 px), Copiar under it */
  .copy-row {
    display: grid;
    gap: 8px;
  }
  /* ---------- Leitura por IA ---------- */
  .panel-lead {
    margin: 0 0 14px;
    font-size: 14px;
    line-height: 1.5;
    color: var(--rv-muted);
  }
  .ai-state.ok .dot {
    background: var(--rv-ok);
    box-shadow: 0 0 0 3px color-mix(in srgb, var(--rv-ok) 20%, transparent);
  }
  .ai-state b {
    display: block;
    font-weight: 600;
  }
  .ai-actions {
    display: flex;
    margin: 18px 0 6px;
  }
  /* No fim do cartão, o mesmo respiro do alto dele, como nos de Dados */
  .panel > .ai-actions:last-child { margin-bottom: 16px; }
  .steps-box {
    margin: 10px 0 14px;
    font-size: 14px;
  }
  .steps {
    margin: 6px 0 0;
    padding-left: 20px;
    color: var(--rv-text-2);
    line-height: 1.5;
  }
  .steps li + li {
    margin-top: 4px;
  }
  .btn-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  /* Dados: one line per file, what it is and its button; every button the same width (as in the GerencIA: no line between
     the options of a card) */
  .opts {
    list-style: none;
    margin: 0 0 4px;
    padding: 0;
  }
  .opts .ot {
    flex: 1;
    min-width: min(100%, 13em);
  }
  .opts .ot b {
    display: block;
    font-weight: 600;
    font-size: 16px;
  }
  /* O formato do Exportar com o ícone pequeno antes do nome, e a frase embaixo dele */
  .opts .ot b:has(> .lbl-ic) {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .opts .ot:has(> b > .lbl-ic) > span {
    padding-left: 26px;
  }
  #dados .sec-actions .btn.danger {
    color: var(--rv-late);
    border-color: color-mix(in srgb, var(--rv-late) 55%, transparent);
  }
  /* Criar backup and Ver backups side by side, dividing the line on the phone; A grid of two equal columns (with flex, the two texts gave 153 and
     155 px), 250 px each from 1000 px on; no icon where it does not fit */
  #dados .sec-actions.two {
    display: grid;
    grid-template-columns: 1fr 1fr;
  }
  @media (min-width: 1000px) {
    #dados .sec-actions.two {
      grid-template-columns: 280px 280px;
      justify-content: end;
    }
    .cfg-pairs #dados .sec-actions.two {
      grid-template-columns: repeat(2, minmax(0, 280px));
    }
    .cfg-pairs #dados .sec-actions.two .btn {
      width: auto;
    }
    .cfg-pairs #dados .opts .btn {
      margin-left: auto;
      max-width: 100%;
    }
  }
  .data-note {
    margin: 8px 0 0;
    font-size: 13px;
    color: var(--rv-late);
  }
  .data-list {
    margin-top: 10px;
  }
  .data-item {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 0;
    border-top: 1px solid var(--rv-line);
  }
  .data-item > div {
    flex: 1;
    min-width: 0;
  }
  /* 1.231.0 (Apagados, como no ResolvIA e no MemorIA): o ícone ao lado do nome, e a linha de baixo alinhada a ele */
  .data-item b:has(> .lbl-ic) {
    display: flex;
    gap: 8px;
    overflow-wrap: anywhere;
  }
  .data-item b > .lbl-ic {
    margin-top: 2px;
  }
  @media (max-width: 599px) {
    .data-list.deleted .data-item {
      flex-wrap: wrap;
    }
    .data-list.deleted .btn {
      flex: 1 0 100%;
      margin-bottom: 4px;
    }
  }
  .row .grow:has(> .label > .lbl-ic) > .hint {
    padding-left: 26px;
    white-space: normal;
  }
  /* as sub-opções (o estado das Recompensas, a IA do Usar IA, o Horário, o Quem recebe e o Testar do Avisar no
     celular): num quadro recuado, logo abaixo da chave, para ver de qual opção são */
  .sub-op {
    padding: 0 0 14px 26px;
  }
  @media (max-width: 360px) {
    .sub-op {
      padding-left: 10px;
    }
  }
  .sub-box > .ai-actions {
    margin-top: 12px;
  }
  :host(:not([data-focus="teclado"])) :focus-visible,
  :host(:not([data-focus="teclado"])) .switch input:focus-visible + .track {
    outline: none !important;
  }
`;
