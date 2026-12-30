// A janela da tarefa: o prazo, as repetições, os campos e os botões.
import { css, unsafeCSS } from "../../vendor/lit-all.min.js";
import { CHOICES_CSS } from "../helpers/util.js";

export const editItemStyles = css`
  /* Opções › Prazos › Avisar o que vence hoje, the piece of every app of the family (the model is the GerencIA):
     the time in a box of the app (half to half an hour, no AM/PM) in the first of two equal halves (the second is for
     "A cada", where an app has it), a button for each person of the house (the same size, side by side) and Testar no
     meu celular with the whole width under them */
  .due-alert {
    padding: 4px 0 6px;
  }
  .due-alert .field {
    margin: 10px 0 0;
  }
  .alert-when {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }
  .alert-when > * {
    min-width: 0;
  }
  /* o Horário sozinho (sem o A cada) na largura dos outros botões do quadro */
  .alert-when > :only-child {
    grid-column: 1 / -1;
  }
  .due-alert .remind-test {
    width: 100%;
    margin-top: 14px;
  }
  .sheet .btn.remind {
    width: 100%;
    margin-bottom: 10px;
  }
  .due-who {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }
  .due-who .dw {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 7px;
    min-width: 0;
    min-height: 50px;
    padding: 6px 12px;
    border-radius: 12px;
    border: 1.5px solid var(--rv-line-strong);
    background: var(--rv-surface-2);
    color: var(--rv-text);
    font-size: 14px;
    text-align: center;
  }
  .due-who .dw .i {
    width: 17px;
    height: 17px;
    flex: none;
    color: var(--rv-muted);
  }
  .due-who .dw b {
    min-width: 0;
    line-height: 1.2;
    overflow-wrap: break-word;
    font-weight: 600;
  }
  .due-who .dw span {
    color: var(--rv-muted);
    font-size: 13px;
    white-space: nowrap;
  }
  .due-who .dw.on {
    border-color: var(--rv-accent);
    background: color-mix(in srgb, var(--rv-accent) 16%, var(--rv-surface-2));
  }
  .due-who .dw.on .i {
    color: var(--rv-accent-ink);
  }
  .due-who .dw.off b {
    color: var(--rv-muted);
  }
  /* A pessoa com a cor da CronologIA: o ícone na cor; marcada, o fundo tingido e a borda */
  .due-who .dw.color .i {
    color: var(--ci);
  }
  .due-who .dw.color.on {
    border-color: var(--c);
    background: var(--cs);
  }
  .pick .i {
    width: 17px;
    height: 17px;
  }
  .pick.list .dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--c);
    flex: none;
  }
  /* the choices of a form (Prazo, Repete, Lista): buttons of the same width, like the EconomIA */
  /* Cômodo locked by the equipment: the rooms of the items stay marked, the others fade */
  .pick:disabled {
    cursor: default;
    opacity: 0.5; /* como o .btn:disabled */
  }
  /* Pontos para quem concluir: os botões na mesma grade, três por linha no celular */
  .chip-row.grid.pts-row {
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 6.6em), 1fr));
  }
  ${unsafeCSS(CHOICES_CSS)}
  /* no computador, a fileira que o no-clipping.js pôs numa linha só */
  .chip-row.grid.choice-line > .pick {
    grid-column: auto !important;
  }
  .chip-row.grid .pick {
    justify-content: center;
    min-height: 44px;
    padding: 8px 10px;
    text-align: center;
    white-space: normal;
    line-height: 1.2;
    min-width: 0;
  }

  /* Outro horário: the box of the times, out of sight (the button opens it in the sheet of select-sheet.js) */
  .time-box {
    position: absolute;
    width: 1px;
    height: 1px;
    opacity: 0;
    overflow: hidden;
    clip-path: inset(50%);
    pointer-events: none;
  }
  .panel > .row:first-child {
    border-top: 0;
  }
  .row .hint {
    font-size: 14px;
    color: var(--rv-muted);
    margin-top: 2px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .icon-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(46px, 1fr));
    gap: 8px;
  }
  .ig {
    aspect-ratio: 1;
    border-radius: var(--rv-r-ctl);
    display: grid;
    place-items: center;
    color: var(--rv-muted);
    background: var(--rv-surface-2);
  }
  .ig.on {
    background: var(--cs);
    color: var(--ci);
    box-shadow: inset 0 0 0 2px var(--c);
  }
  .side-tile.no {
    background: none;
  }
  .row .tile.no {
    background: var(--rv-surface-2);
    box-shadow: inset 0 0 0 1.5px var(--rv-line-strong);
  }
  .foot b {
    font-family: var(--rv-display);
    font-size: 19px;
    color: var(--rv-muted);
    letter-spacing: 0.3px;
    font-weight: 600;
  }
  .tab .i {
    width: 23px;
    height: 23px;
  }
  .sheet {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 21;
    max-width: 640px;
    margin: 0 auto;
    max-height: 90%;
    overflow-y: auto;
    overscroll-behavior: contain;
    background: var(--rv-surface);
    border-radius: 28px 28px 0 0;
    /* A folga de baixo, uma só para a janela e para o pé preso */
    --footer-bottom: calc(22px + env(safe-area-inset-bottom, 0px));
    padding: 10px 20px var(--footer-bottom);
    scroll-padding-top: 76px;
    scroll-padding-bottom: 96px; /* o pé preso */
    box-shadow: var(--rv-shadow);
    animation: rv-up 0.3s cubic-bezier(0.2, 0.9, 0.25, 1) both;
  }
  .field textarea,
  .field input[type="text"] {
    width: 100%;
    border: 1.5px solid var(--rv-field-line);
    background: var(--rv-bg);
    border-radius: var(--rv-r-ctl);
    padding: 12px 14px;
    font-size: 16px;
    outline: 0;
    resize: none;
    line-height: 1.4;
  }
  /* O campo de número é um campo de texto com inputmode="numeric", sem as setas do navegador, com a medida dos outros campos; só mais estreito (o
     padding do campo também dentro da linha do Outro, que tem o seu) */
  .field input.num,
  .field .time-row input.num {
    width: 84px;
    padding: 12px 14px;
    text-align: center;
  }
  .field textarea:focus,
  .field input:focus {
    border-color: var(--rv-accent);
  }
  /* O campo que o Salvar recusa vazio tem a borda na cor do app, com a mesma espessura; recusado (aria-invalid), a borda vermelha, a do Apagar, até
     a pessoa escrever */
  .field textarea[aria-required="true"],
  .field input[aria-required="true"] {
    border-color: color-mix(in srgb, var(--rv-accent) 55%, var(--rv-field-line));
  }
  .field textarea[aria-invalid="true"],
  .field input[aria-invalid="true"],
  .field textarea[aria-invalid="true"]:focus,
  .field input[aria-invalid="true"]:focus {
    border-color: var(--rv-late);
  }
  /* O que falta escrever, embaixo do campo recusado */
  .field [aria-invalid="true"] ~ .field-hint,
  .field .with-brand:has([aria-invalid="true"]) ~ .field-hint {
    color: var(--rv-late);
  }
  /* Repete › Todo ano: o mês ao lado do dia */
  .field .time-row .rep-month {
    flex: 1;
    max-width: 220px;
    min-width: 0;
  }
  @media (max-width: 374px) {
    .field .rep-modes ~ .time-row {
      gap: 8px;
    }
    .field .rep-modes ~ .time-row input.num {
      width: 54px;
      padding: 12px 4px;
    }
    .field .rep-modes ~ .time-row .tl {
      white-space: nowrap;
    }
    .field .rep-modes ~ .time-row .rep-month {
      padding-left: 10px;
    }
  }
  .field .time-row input {
    width: auto;
    padding: 9px 12px;
    font-size: 16px;
  }
  /* Depois de uma nota, de um aviso, da lista da revisão, dos cartões da Ordem dos cartões ou do Falar, os mesmos 18 px de depois de um campo;
     depois do Mais detalhes fechado, o respiro acaba na linha dele */
  .sheet > :is(.sheet-note, .imp-error, .imp-loading, .imp-list, .now-cards, .more-photos, .voice) + .sheet-actions {
    margin-top: 18px;
  }
  .detail-fields[hidden] + .sheet-actions {
    --footer-upper: -8px;
  }
  /* Nova tarefa › Mais detalhes, a linha que dobra (o mesmo .grouping-l) entre os campos e os botões */
  .sheet > .detail-line {
    margin: -8px 0 8px;
    padding: 0; /* o ícone e a seta na linha dos outros campos */
  }
  .detail-fields[hidden] {
    display: none;
  }
  .btn {
    flex: 1;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    min-height: 50px;
    border-radius: var(--rv-r-ctl);
    font-weight: 500;
    font-size: 15px;
    padding: 0 18px;
    transition: transform 0.12s;
  }
  .btn > .i {
    width: 18px; /* Eram 22 px, o ícone solto */
    height: 18px;
    flex: none;
  }
  /* PADROES.md: a ação principal em verde, as escolhas na cor do app */
  .btn.primary {
    background: var(--action, #1a7f37);
    color: #fff;
    font-weight: 600;
  }
  /* o Abrir tudo e o Fechar tudo da janela no cabeçalho, antes do X; numa tela estreita, só o ícone */
  .sheet-head > .fold-all-button.dt-header {
    flex: none;
    margin-left: auto;
  }
  .result-head .fold-all-button {
    margin-left: auto;
  }
  .result-head .fold-all-button:not([hidden]) + .text-btn {
    margin-left: 18px;
  }
  /* PADROES.md: o Nova <coisa> e o Adicionar <coisa> das telas em laranja, #c83c0a, fora da paleta */
  .btn.new-button {
    background: var(--new, #c83c0a);
    border-color: transparent;
    color: #fff;
    font-weight: 600;
  }
  .btn.outline {
    border: 1.5px solid var(--rv-line-strong);
  }
  a.btn.outline {
    color: var(--rv-text); /* O que abre outro app é um link: na cor dos outros botões */
  }
  /* PADROES.md: Apagar sempre em vermelho, o contorno e o texto */
  .btn.danger {
    flex: none;
    color: var(--rv-late);
    border: 1.5px solid color-mix(in srgb, var(--rv-late) 55%, transparent);
  }
  /* PADROES.md: botões lado a lado têm o mesmo tamanho; na confirmação, metade para cada um */
  .confirm-text + .sheet-actions > .btn {
    flex: 1 1 0;
    min-width: 0;
    padding-inline: 10px; /* em 320 px, mais lugar para o nome */
  }
`;
