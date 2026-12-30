// As peças iguais nos três módulos em Lit: as etiquetas, o círculo de marcar, os botões, o alto da janela, o estado da IA e o menu do lado.
import { css } from "../../../vendor/lit-all.min.js";

export const partsStyles = css`
  /* As linhas e as etiquetas */
  .item.dragging {
    z-index: 2;
    background: var(--rv-surface);
    border-radius: 14px;
    box-shadow: var(--rv-shadow), 0 0 0 10px var(--rv-surface);
    border-top-color: transparent;
    transition: none !important;
  }
  .tile .i {
    width: 21px;
    height: 21px;
  }
  .tag.today {
    border-color: transparent;
    background: var(--rv-today-soft);
    color: var(--rv-today);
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
  .check.on {
    background: var(--c, var(--rv-accent));
    border-color: var(--c, var(--rv-accent));
    color: var(--rv-on-accent);
    animation: rv-pop 0.32s cubic-bezier(0.2, 1.8, 0.4, 1);
  }
  .data-item b {
    display: block;
    font-weight: 600;
    font-size: 15px;
    font-variant-numeric: tabular-nums;
  }

  /* Os botões: o principal em verde, o Nova coisa em laranja, o Apagar em vermelho */
  .btn.primary {
    background: var(--action, #1a7f37);
    color: #fff;
    font-weight: 600;
  }
  .btn.new-button {
    background: var(--new, #c83c0a);
    border-color: transparent;
    color: #fff;
    font-weight: 600;
  }
  .btn.new-button.sm {
    color: #fff;
  }
  .btn.outline {
    border: 1.5px solid var(--rv-line-strong);
  }
  a.btn.outline {
    color: var(--rv-text); /* O que abre outro app é um link: na cor dos outros botões */
  }
  .btn.danger {
    flex: none;
    color: var(--rv-late);
    border: 1.5px solid color-mix(in srgb, var(--rv-late) 55%, transparent);
  }
  /* o Pronto da câmera: o botão principal, como em qualquer janela */
  .cam-done {
    justify-self: end;
    display: inline-flex;
    align-items: center;
    gap: 9px;
    min-height: 50px;
    padding: 0 18px;
    border-radius: var(--rv-r-ctl);
    background: var(--action, #1a7f37);
    color: #fff;
    font-weight: 600;
    font-size: 15px;
  }
  /* os botões de texto (Limpar, Todos, Selecionar…) com o ícone antes */
  .text-btn > .i {
    width: 18px;
    height: 18px;
    flex: none;
  }
  .icon-btn.mini .i {
    width: 18px;
    height: 18px;
  }

  /* A janela, o nome do app e o microfone do alto */
  .sheet-head .back {
    width: 40px;
    height: 40px;
    margin-left: -10px;
    margin-right: -6px;
    color: var(--rv-text);
  }
  /* o Falar tem até 440 px, também quando é um passo da janela larga de adicionar */
  .sheet.speak {
    max-width: 440px;
  }
  .brand {
    font-family: var(--rv-display);
    font-size: 21px;
    font-weight: 600;
    letter-spacing: 0;
    text-transform: none;
    color: var(--rv-text);
  }
  .head-row {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 26px;
  }
  .head-row .eyebrow {
    flex: 1;
    min-width: 0;
  }
  .eyebrow .greeting {
    white-space: nowrap;
  }
  .eyebrow .sep {
    white-space: pre;
  }
  /* o «Olá, nome» que não cabe ao lado do nome do app cai na segunda linha, fora da vista: nada de um pontinho solto. O respiro guarda a área do toque do nome */
  @media (max-width: 999.98px) {
    .head-row > .eyebrow {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      row-gap: 40px;
      box-sizing: border-box;
      max-height: 42px;
      margin-block: -8px;
      padding-block: 8px;
      overflow: hidden;
    }
  }
  .mic-top {
    flex: none;
    width: 44px;
    height: 44px;
    margin: -6px -2px -6px 0;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .mic-top:active {
    transform: scale(0.94);
  }
  /* no computador, o mesmo ícone do Adicionar, ao lado */
  @media (min-width: 1000px) {
    .top-acts .mic-top .i {
      width: 18px;
      height: 18px;
    }
  }
  :host([dark]) .toast button {
    color: var(--rv-accent-ink-light);
  }

  /* As Configurações e o menu do lado */
  .ai-state .dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    margin-top: 6px;
    flex: none;
    background: var(--rv-faint);
  }
  .ai-state.warn .dot {
    background: #e8a317;
    box-shadow: 0 0 0 3px rgba(232, 163, 23, 0.2);
  }
  .ai-state.bad .dot {
    background: var(--rv-late);
    box-shadow: 0 0 0 3px var(--rv-late-soft);
  }
  .ai-state + .field {
    margin: 14px 0 0;
  }
  .opts .ot span {
    display: block;
    margin-top: 2px;
    font-size: 14px;
    line-height: 1.4;
    color: var(--rv-muted);
  }
  .shortcut .steps b {
    color: var(--rv-text);
    font-weight: 600;
  }
  .sh-ic {
    flex: none;
    width: 32px;
    height: 32px;
    padding: 7px;
    border-radius: 9px;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink, var(--rv-accent));
  }
  .side-link .i {
    width: 20px;
    height: 20px;
    flex: none;
    color: var(--rv-muted);
  }
  .side-fold .i {
    width: 20px;
    height: 20px;
  }

  @media (forced-colors: active) {
    .tab.on, .chip.on, .btn.pri { border: 2px solid Highlight; }
  }
`;
