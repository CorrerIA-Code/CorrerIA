// O Falar, a tela cheia e as telas largas.
import { css } from "../../vendor/lit-all.min.js";

export const wideScreensStyles = css`
  /* Logo antes do pé preso, o vão de baixo na margem (a sombra do pé, de 12 px, passava 4 px por cima do cartão) */
  .voice:has(+ .sheet-actions) {
    margin-bottom: 12px;
    padding-bottom: 4px;
  }
  .voice-mic .i {
    position: relative;
    width: 40px;
    height: 40px;
  }
  /* a janela do Falar (o _passoFalar) até 440 px, no meio, também quando é um passo da janela larga de adicionar (lá, sem o .is-wide); no celular,
     como antes */
  .sheet.speak {
    max-width: 440px;
  }
  .heard .i {
    flex: none;
    width: 17px;
    height: 17px;
    margin-top: 2px;
    color: var(--rv-accent-ink);
  }

  /* Falar: the microphone at the top right of every screen */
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
  .mic-top .i {
    width: 22px;
    height: 22px;
  }
  .mic-top:active {
    transform: scale(0.94);
  }
  /* ---------- Tela cheia: only the cards of Agora, for the tablet on the wall or the TV ---------- */
  :host([full]) .topbar,
  :host([full]) nav,
  :host([full]) .side,
  :host([full]) .brand-head .head-row,
  :host([full]) .home-search,
  :host([full]) .add-line {
    display: none !important;
  }
  .title-row {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .title-row > .page-title {
    flex: 1;
    min-width: 0;
  }
  .full-btn {
    flex: none;
    width: 44px;
    height: 44px;
    margin-top: 4px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .full-btn .i {
    width: 22px;
    height: 22px;
  }
  .full-clock {
    flex: none;
    font-family: var(--rv-display);
    font-size: 64px;
    font-weight: 600;
    line-height: 1;
    font-variant-numeric: tabular-nums;
    margin-top: 4px;
  }
  .full-btn:active {
    transform: scale(0.94);
  }
  @media (min-width: 1000px) {
    :host([full]) .app {
      padding-left: 0;
    }
    :host([full]) .page {
      max-width: none;
    }
  }
  /* With a sheet of the MemorIA now, the sheet on one side (whole, big, like a page of the notebook) and the other cards on the other; on the phone
     and the tablet standing (under 1100 px the side of the cards would be too narrow), the sheet first, the whole width */
  .full-cols {
    display: grid;
    gap: 14px;
  }
  .full-memo .panel.memo {
    background: none;
    border: 0;
    box-shadow: none;
    overflow: visible;
  }
  .full-memo .memo-pad {
    margin: 6px 12px 10px 20px;
  }
  .full-memo .memo-leaf {
    padding-bottom: 22px;
  }
  .full-memo .memo-top {
    min-height: 52px;
    padding-top: 8px;
    font-size: 24px;
  }
  .full-memo .memo-ink {
    font-size: 28px;
    line-height: 36px;
  }
  .full-memo .memo-ink.normal {
    font-size: 19px;
  }
  .full-memo .pautado .memo-ink {
    background-image: repeating-linear-gradient(to bottom, transparent 0 35px, var(--rule) 35px 36px);
  }
  .full-memo .quadriculado .memo-ink,
  .full-memo .pontilhado .memo-ink {
    background-size: 36px 36px;
  }
  .full-memo .memo-ink .box {
    width: 23px;
    height: 23px;
    vertical-align: -3px;
  }
  @media (min-width: 1100px) {
    .full-cols {
      /* The bigger part for the sheet */
      grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
      gap: 32px;
      align-items: start;
    }
    /* The page the height of the screen: the sheet always fits whole (no scrollbar beside it; what doesn't fit scrolls inside the sheet) and the
       side of the cards goes down on its own */
    :host([full]) main {
      display: flex;
      flex-direction: column;
    }
    :host([full]) main > .page {
      width: 100%;
      flex: none;
    }
    :host([full]) main > .full-page {
      flex: 1 1 0;
      min-height: 0;
      display: flex;
      flex-direction: column;
      padding-bottom: 14px;
    }
    .full-page > .brand-head {
      flex: none;
    }
    .full-page > .full-cols {
      flex: 1 1 0;
      min-height: 0;
      grid-template-rows: minmax(0, 1fr);
      align-items: stretch;
    }
    .full-memo {
      display: flex;
      flex-direction: column;
      min-height: 0;
    }
    .full-memo .panel.memo {
      flex: 1 1 0;
      min-height: 0;
      display: flex;
      flex-direction: column;
      margin: 0;
      padding: 0;
    }
    .full-memo .memo-pad {
      flex: 1 1 0;
      min-height: 0;
      display: flex;
      flex-direction: column;
    }
    .full-memo .memo-leaf {
      flex: 1 1 0;
      min-height: 0;
    }
    .full-memo .memo-top {
      flex: none;
    }
    .full-memo .memo-ink {
      flex: 1 1 0;
      min-height: 0;
      overflow-y: auto;
      overscroll-behavior: contain;
      /* the lines of the paper go with the text */
      background-attachment: local;
    }
    .full-memo .memo-ink::-webkit-scrollbar-thumb {
      background-color: color-mix(in srgb, var(--ink-soft) 55%, transparent);
    }
  }

  /* the box of Agora: typing opens the search (Calendário › Lista) */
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

  /* O contorno só com o teclado (o data-focus="teclado" que o keyboard-keys.js põe no host), na cor do app, 2 px, com os cantos do próprio elemento; nas
     linhas de lista, por dentro. Com o mouse e o dedo, e no foco que o app põe de volta depois de desenhar a tela, nada (o campo de texto fica com a
     borda dele). */
  .row:focus-visible,
  .menu-row:focus-visible,
  .more-row:focus-visible,
  .tk-row:focus-visible,
  .ev-row:focus-visible,
  .bring-row:focus-visible,
  .eq-row:focus-visible,
  .side-link:focus-visible {
    outline-offset: -2px;
  }
  .now-search {
    margin: 0 0 16px;
  }
  .now-search > .home-search {
    flex: 1;
    min-width: 0;
    margin: 0;
  }
  :host([full]) .now-search {
    display: none;
  }
  /* 1.151.0 («Adicionar pelo CorrerIA», ?novo=<tipo>&janela=1): a página é a janela, e o CorrerIA põe a moldura: a janela
     ocupa a página toda, sem a sombra e os cantos (o fundo escuro e a alça nem são desenhados); o fundo é o do cartão */
  :host([janela]) .app {
    background: var(--rv-surface);
    padding-left: 0;
  }
  :host([janela]) .sheet {
    inset: 0;
    left: 0;
    max-width: none;
    max-height: none;
    height: auto;
    margin: 0;
    border-radius: 0;
    box-shadow: none;
    animation: none;
    padding-top: 10px;
    --footer-bottom: calc(22px + env(safe-area-inset-bottom, 0px)); /* encosta na borda do aparelho em qualquer largura */
  }
  /* a janela é a página toda: o aviso, no alto, em qualquer largura */
  :host([janela]) .toast,
  :host([janela]) .toast.has-sheet {
    left: 50%;
    top: calc(16px + env(safe-area-inset-top, 0px));
    bottom: auto;
  }

  /* No computador, o Conversar, o Falar e os outros botões redondos do alto com 50 px, a altura do Adicionar; sem o nome, o círculo também com 50. O
     nome de todos com a mesma letra (14 px, peso 600) e, no Adicionar, o texto branco no laranja (o .btn.sm, que vem depois do .btn.new-button, deixava o
     texto escuro) */
  @media (min-width: 1000px) {
    .top-acts .mic-top {
      height: 50px;
      min-width: 50px;
      font-size: 14px;
      font-weight: 600;
      line-height: 1;
    }
  }
  .btn.new-button.sm {
    color: #fff;
  }

  /* Embaixo do título, a linha de 6 px, com os cantos redondos, no cinza dos campos, na largura toda. Na Tela cheia, não. */
  .page:not(.full-page) > .brand-head::after {
    content: "";
    display: block;
    grid-column: 1 / -1;
    height: 6px;
    margin-top: 14px;
    border-radius: 3px;
    background: var(--rv-surface-2);
  }
  :host {
    accent-color: var(--rv-accent, #62B5FF);
  }
  @supports (container-type: scroll-state) {    @container sticky-bar scroll-state(stuck: top) {
      .more-tabs { box-shadow: 0 6px 18px color-mix(in srgb, #000 20%, transparent); }
    }
  }
  .sr-only { position: absolute !important; width: 1px !important; height: 1px !important; margin: -1px !important; overflow: hidden !important; clip-path: inset(50%) !important; white-space: nowrap !important; border: 0 !important; }
  .skeleton[aria-busy="true"] .skel-bar, .skeleton[aria-busy="true"] .skel-kpi {
    border-radius: 10px;
    background: linear-gradient(90deg, var(--skeleton-tone) 25%, var(--skeleton-highlight) 50%, var(--skeleton-tone) 75%);
    background-size: 200% 100%;
    animation: skel-shimmer 1.4s ease-in-out infinite;
  }
  .skeleton[aria-busy="true"] .skel-bar { height: 14px; margin: 10px 0; }
  .skeleton[aria-busy="true"] .skel-kpi { height: 132px; }
  /* Ao filtrar, os Gráficos e o Relatório de antes ficam à vista, um pouco apagados, até os novos chegarem; a resposta rápida (menos de 150 ms) não
     apaga nada */
  .reading { opacity: 0.55; transition: opacity 0.2s ease 0.15s; }
  @media (prefers-reduced-motion: reduce) {
    .skeleton[aria-busy="true"] .skel-bar, .skeleton[aria-busy="true"] .skel-kpi { animation: none; background: var(--skeleton-tone); }
    .reading { transition: opacity 0s linear 0.15s; }
  }
  @media (forced-colors: active) {
    :focus-visible { outline: 2px solid Highlight !important; outline-offset: 2px; }
    .btn, .panel, .chip, .tab { border: 1px solid ButtonBorder; }
    .tab.on, .chip.on, .btn.pri { border: 2px solid Highlight; }
    .skeleton[aria-busy="true"] :is(.skel-bar, .skel-kpi) { forced-color-adjust: none; }
  }
`;
