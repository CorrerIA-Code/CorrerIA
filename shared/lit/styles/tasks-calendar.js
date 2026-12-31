// O que é igual no ResolvIA e no CronologIA (o MemorIA tem o dele).
import { css } from "../../../vendor/lit-all.min.js";

export const tasksCalendarStyles = css`
  .page-sub {
    color: var(--rv-muted);
    font-size: 16px;
    line-height: 1.5;
    margin: -8px 2px 20px;
  }
  /* A linha fina em pé entre o que abre e a chave */
  .opener-sep {
    flex: none;
    align-self: center;
    width: 1px;
    height: 32px;
    margin: 0 4px 0 2px;
    background: var(--rv-line);
  }
  .now-cards .icon-btn:disabled {
    opacity: 0.3;
  }
  .lc-main {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .lc-meta {
    font-size: 14px;
    color: var(--rv-muted);
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .bar > i {
    display: block;
    height: 100%;
    border-radius: inherit;
    background: var(--c, var(--rv-accent));
    transition: width 0.5s cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .tag.rep {
    border-color: transparent;
    background: var(--rv-surface-2);
    color: var(--rv-text-2);
  }
  .item.done .tag.rep {
    background: var(--cs, var(--rv-accent-soft));
    color: var(--ci, var(--rv-accent-ink));
  }
  /* O cômodo com a cor do InventarIA, como a lista */
  .tag.room.color {
    border-color: transparent;
    background: var(--cs);
    color: var(--ci);
  }
  .progress {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 8px 2px 16px;
    font-size: 14px;
    color: var(--rv-muted);
    font-weight: 500;
    font-variant-numeric: tabular-nums;
  }
  .items > .item:not(.dragging):nth-child(n + 13) {
    content-visibility: auto;
    contain-intrinsic-size: auto none auto 64px;
  }
  .result-head.sel-head {
    justify-content: flex-start;
  }
  mark {
    background: var(--rv-accent-soft);
    color: inherit;
    border-radius: 4px;
    padding: 0 1px;
  }
  /* A Ordem dos cartões também pela alça (o mesmo .grip dos itens) */
  .nc-row.dragging {
    position: relative;
    z-index: 5;
    background: var(--rv-surface);
    border-radius: 12px;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.18);
  }
  .nc-row.shifting {
    transition: transform 0.16s ease;
  }
  .skeleton {
    height: 18px;
    border-radius: 6px;
    margin: 20px 0;
    background: linear-gradient(90deg, var(--rv-skeleton), var(--rv-surface-2), var(--rv-skeleton));
    background-size: 200% 100%;
    animation: rv-shimmer 1.2s linear infinite;
  }
  /* ---------- search ---------- */
  /* A busca da Lista, a do Agora e a dos cadastros com o visual do Procurar das Configurações (o .search-quick do search.js): o fundo cinza, a borda
     fina, os cantos de 12 px, 50 px e a lupa dentro, à esquerda */
  .search-box {
    display: flex;
    align-items: center;
    gap: 10px;
    box-sizing: border-box;
    min-height: 50px;
    background: var(--rv-surface-2);
    border: 1px solid var(--rv-field-line);
    border-radius: 12px;
    padding: 0 4px 0 14px;
    margin-bottom: 14px;
    color: var(--rv-muted);
  }
  /* ---------- chips / pickers ---------- */
  .pick {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    border: 1.5px solid var(--rv-line-strong);
    border-radius: 12px;
    padding: 8px 13px;
    font-size: 14px;
    font-weight: 500;
    color: var(--rv-text-2);
    white-space: nowrap;
    max-width: 100%;
    position: relative;
  }
  /* Cômodo locked by the equipment (Novo › Tarefa): the rooms of the items stay marked, the others fade */
  .chip-row.locked .pick:disabled {
    cursor: default;
    opacity: 0.4;
  }
  .chip-row.locked .pick.on:disabled {
    opacity: 1;
  }
  .chip-row.grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 9.5em), 1fr));
    gap: 8px;
  }
  .chip-row.grid .pick > span {
    overflow: visible;
    text-overflow: clip;
  }
  .seg button {
    flex: 1;
    padding: 9px 6px;
    border: 1.5px solid var(--rv-line-strong);
    border-radius: 12px;
    font-weight: 500;
    font-size: 14px;
    color: var(--rv-text-2);
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
  }
  /* ---------- bottom nav ---------- */
  nav {
    flex: none;
    background: var(--rv-nav);
    border-top: 1px solid var(--rv-line);
    padding-bottom: env(safe-area-inset-bottom, 0px);
  }
  .field .time-row {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-top: 4px;
  }
  .field .time-row .tl {
    color: var(--rv-muted);
    font-weight: 500;
    font-size: 14px;
  }
  .ai-box {
    display: flex;
    gap: 10px;
    align-items: flex-start;
    padding: 11px 13px;
    border-radius: 12px;
    background: color-mix(in srgb, var(--rv-warn, #b45309) 12%, var(--rv-surface));
    border: 1px solid color-mix(in srgb, var(--rv-warn, #b45309) 32%, transparent);
    font-size: 14px;
    line-height: 1.45;
    color: var(--rv-text-2);
    margin-bottom: 18px;
  }
  /* the boxes open the sheet of select-sheet.js, never the window of the phone */
  select:not([multiple]) {
    pointer-events: none;
  }
  /* ---------- Dados ---------- */
  .data-row {
    padding: 14px 0;
    border-top: 1px solid var(--rv-line);
  }
  .data-row > b {
    display: block;
    font-weight: 600;
  }
  .data-row > p {
    margin: 2px 0 10px;
    font-size: 14px;
    line-height: 1.45;
    color: var(--rv-muted);
  }
  .opts > li {
    display: flex;
    align-items: center;
    gap: 10px 14px;
    padding: 10px 0;
  }
  /* Dados: every button the same width; on the phone it goes under its text, all lined up */
  .opts > li {
    flex-wrap: wrap;
  }
  /* Sensores no Home Assistant: the entities, one per line */
  .sensor-list {
    display: grid;
    gap: 2px;
    padding: 4px 0 14px;
  }
  .sensor-row {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 2px 10px;
    padding: 8px 0;
    border-top: 1px solid var(--rv-line);
    font-size: 13.5px;
    color: var(--rv-muted);
  }
  .sensor-row code {
    font-size: 13px;
    padding: 1px 6px;
    border-radius: 6px;
    background: var(--rv-surface-2);
    color: var(--rv-text);
  }
  /* ---------- 1.82.0, the pattern of the family ---------- */
  /* the tabs that don't fit: the end where there are more fades, with an arrow */
  .tabs-wrap {
    position: sticky;
    top: 0;
    z-index: 4;
    margin: 0 0 14px;
  }
  /* the tabs of Configurações: they keep their width and the bar scrolls sideways if the screen is too narrow */
  .more-tabs {
    overflow-x: auto;
    scrollbar-width: none;
    overscroll-behavior-x: contain;
  }
  .side-badge {
    margin-left: auto;
    min-width: 22px;
    height: 20px;
    padding: 0 6px;
    border-radius: 11px;
    background: var(--rv-late);
    color: var(--rv-on-late);
    font-family: var(--rv-display);
    font-size: 13px;
    font-weight: 600;
    line-height: 20px;
    text-align: center;
    font-variant-numeric: tabular-nums;
  }
  @media (min-width: 1000px) {
    .app {
      position: relative;
      padding-left: var(--rv-side-w);
    }
    .side {
      position: absolute;
      inset: 0 auto 0 0;
      width: var(--rv-side-w);
      display: flex;
      flex-direction: column;
      gap: 2px;
      padding: 22px 14px 18px;
      overflow-y: auto;
      border-right: 1px solid var(--rv-line);
      background: var(--rv-bg);
    }
    nav {
      display: none;
    }
    .page {
      max-width: 880px;
      padding: 30px 40px 56px;
    }
    /* the app name is on the sidebar: the header keeps "Olá, Davi" */
    .eyebrow .brand,
    .eyebrow .sep {
      display: none;
    }
    /* outside Home Assistant: the name is already on the sidebar */
    .topbar {
      display: none;
    }
    .toast,
    .toast.has-sheet {
      left: calc(50% + var(--rv-side-w) / 2);
      top: auto;
      bottom: 24px;
    }
    /* embaixo da janela, sem cobrir os botões do pé dela: mais largo, o aviso comprido aparece inteiro em duas linhas, que cabem ali */
    .toast.has-sheet {
      bottom: 12px;
      max-width: min(880px, calc(100% - var(--rv-side-w) - 28px));
    }
  }
  @keyframes rv-pop {
    from {
      opacity: 0;
      transform: translateY(14px) scale(0.98);
    }
  }
  @media (min-width: 1000px) {
    /* A tela na largura toda, ao lado da barra lateral, como a Conversa do CorrerIA */
    .page {
      max-width: none;
      padding: 28px 40px 72px;
    }
    .head-row {
      min-height: 44px;
    }
    .page > .brand-head {
      margin-bottom: 18px;
    }
    .brand-head > *,
    .brand-head > .head-row > * {
      grid-column: 1;
    }
    .brand-head > .head-row {
      display: contents;
    }
    .brand-head > .head-row > .top-acts {
      grid-column: 2;
      grid-row: 1 / span 4;
      justify-self: stretch;
      flex-wrap: wrap;
      justify-content: flex-end;
      align-content: flex-start;
      min-width: 0;
      container-type: inline-size;
    }
    .mic-top {
      margin: 0;
      width: 40px;
      height: 40px;
    }
    .top-acts .mic-top .top-lbl {
      display: inline;
    }
    /* the microphone goes with the actions (the one by the title is for the phone) */
    .head-row > .mic-top {
      display: none;
    }
    .fact-row {
      display: grid;
      grid-template-columns: 150px minmax(0, 1fr) auto;
      gap: 12px;
      align-items: center;
      padding: 9px 0; /* o ícone de cada linha embaixo do ícone do título */
      border-bottom: 1px solid var(--rv-line);
    }
    .fact-row.go {
      cursor: pointer;
    }
    .fact-row .fact-name {
      display: flex;
      align-items: center;
      gap: 12px;
      color: var(--rv-muted);
      font-size: 14px;
    }
    .fact-row .fv.late {
      color: var(--rv-late);
    }
  }
  @media (min-width: 1000px) {
  @container (max-width: 420px) {
      .fact-row {
        grid-template-columns: minmax(0, 1fr) auto;
        row-gap: 0;
      }
      .fact-row .fact-value:not(.fv) {
        grid-row: 2;
        grid-column: 1 / -1;
        padding-left: 44px;
      }
  }
  }
  .voice.on .voice-ring {
    animation: rv-breathe 1.6s ease-in-out infinite;
  }
  @keyframes rv-breathe {
    50% {
      opacity: 0.6;
    }
  }
  .page > .result-head {
    margin: -10px 2px 8px;
  }
  .tabs-wrap {
    margin-bottom: 18px;
  }
  p, .lead, .hint, .g-empty { text-wrap: pretty; }
  .skeleton[aria-busy="true"] {
    --skeleton-tone: color-mix(in oklab, var(--rv-surface) 86%, var(--rv-text));
    --skeleton-highlight: color-mix(in oklab, var(--rv-surface) 74%, var(--rv-text));
  }
  @media (forced-colors: active) {
    .skeleton[aria-busy="true"] { --skeleton-tone: GrayText; --skeleton-highlight: GrayText; }
  }
  .g-panel.folded { padding-bottom: 6px; }
  .g-row.bare { grid-template-columns: minmax(0, 1fr) auto; }
  .g-tile { grid-row: 1 / 3; width: 34px; height: 34px; border-radius: 11px; display: grid; place-items: center; background: var(--cs, var(--rv-surface-2)); color: var(--ci, var(--rv-text-2)); }
  .g-n { font-family: var(--rv-display); font-size: 20px; font-weight: 600; line-height: 1; text-align: right; font-variant-numeric: tabular-nums; }
  .g-bar { grid-column: 2 / -1; height: 8px; border-radius: 4px; background: var(--rv-surface-2); overflow: hidden; }
  .g-row.bare .g-bar { grid-column: 1 / -1; }
  .g-row.with-pct .g-bar { grid-column: 2 / 3; }
  .g-row.bare.with-pct .g-bar { grid-column: 1 / 2; }
  .g-bar i { display: block; height: 100%; border-radius: 4px; background: var(--c, var(--rv-accent)); }
  .g-pct { font-size: 13px; line-height: 1; color: var(--rv-muted); text-align: right; font-variant-numeric: tabular-nums; }
  @media (min-width: 1000px) {
    .g-grid > .g-panel.folded { align-self: start; }
    .g-grid > .g-panel.g-full { grid-column: 1 / -1; }
  }
  .bar {
    height: 5px;
    border-radius: 3px;
    background: var(--rv-surface-2);
    overflow: hidden;
    margin-top: 4px;
  }
  .tag.late {
    border-color: transparent;
    background: var(--rv-late-soft);
    color: var(--rv-late-ink, var(--rv-late));
  }
  .progress .bar {
    flex: 1;
    margin: 0;
    height: 6px;
  }
  /* the rooms and the equipments of a maintenance or a task, like the ResolvIA */
  .tag.room {
    background: color-mix(in srgb, var(--rv-muted) 14%, transparent);
    color: var(--rv-text-2);
  }
  .row .hint {
    font-size: 14px;
    color: var(--rv-muted);
    margin-top: 2px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  @media (max-width: 359.98px) {
    .row .hint {
      white-space: normal; /* em 320 px, a segunda linha inteira, em duas */
    }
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
    --footer-bottom: calc(22px + env(safe-area-inset-bottom, 0px)); /* O de baixo da janela, o mesmo no pé preso */
    padding: 10px 20px var(--footer-bottom);
    scroll-padding-top: 76px;
    scroll-padding-bottom: 96px; /* o pé preso */
    box-shadow: var(--rv-shadow);
    animation: rv-up 0.3s cubic-bezier(0.2, 0.9, 0.25, 1) both;
  }
  .ai-box .i {
    flex: none;
    width: 18px;
    height: 18px;
    margin-top: 1px;
    color: var(--rv-warn, #b45309);
  }
  @media (min-width: 1000px) {
    /* As janelas de adicionar e de editar com o dobro da largura (até 1280 px), 24 px de folga de cada lado */
    .sheet.is-wide {
      max-width: min(1280px, calc(100vw - var(--rv-side-w) - 48px));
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
  @media (forced-colors: active) {
    :focus-visible { outline: 2px solid Highlight !important; outline-offset: 2px; }
    .btn, .panel, .chip, .tab { border: 1px solid ButtonBorder; }
  }
  .seg button {
    padding-top: 0;
    padding-bottom: 0;
  }
  @media (min-width: 1000px) {
    .fact-row .sec-ic .i {
      width: 18px;
      height: 18px;
    }
  }
`;
