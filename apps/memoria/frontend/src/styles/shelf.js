// Meus blocos: a estante, os grupos, a barra de baixo e a lateral.
import { css } from "../../vendor/lit-all.min.js";

export const shelfStyles = css`
  .upper-list > .filters {
    margin: 4px 0 8px;
  }
  /* Cada grupo do Filtros tem o título dele (o .field das janelas): 8 px até os botões, 18 px até o seguinte */
  .upper-list > .filters > .field > .chip-row {
    margin: 0;
    padding: 0;
  }
  .upper-list > .filters > :last-child {
    margin-bottom: 0;
  }
  .seg.grouping-seg button {
    min-width: 0;
    min-height: 42px;
    /* Dentro do cartão, «De quem é» ainda cabe com 390 px */
    padding-inline: 4px;
  }
  /* No celular, quatro escolhas ou mais em duas por linha, com o ícone e o nome inteiro («Categoria» e «De quem é» não cabiam em quatro colunas) */
  @media (max-width: 440px) {
    .seg.grouping-seg[style*="--n:4"],
    .seg.grouping-seg[style*="--n:5"],
    .seg.grouping-seg[style*="--n:6"] {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .seg.grouping-seg[style*="--n:4"] button,
    .seg.grouping-seg[style*="--n:5"] button,
    .seg.grouping-seg[style*="--n:6"] button {
      min-height: 50px;
    }
    /* Com cinco, a última fica com a linha toda, sem vão */
    .seg.grouping-seg[style*="--n:5"] > :last-child {
      grid-column: 1 / -1;
    }
  }
  .shelf-grp > .grp-h {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    margin: 4px 0 12px;
    padding: 0 2px;
    border: 0;
    background: none;
    color: var(--rv-text);
    font: inherit;
    text-align: left;
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
  }
  .shelf-grp > .grp-h .tile {
    width: 36px;
    height: 36px;
    border-radius: 11px;
    flex: none;
  }
  .shelf-grp > .grp-h:not([style*="--c"]) .tile {
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .shelf-grp > .grp-h .tile .i {
    width: 19px;
    height: 19px;
  }
  /* O nome do grupo inteiro; quando a maior palavra dele não cabe ao lado da contagem, ela desce para a linha de baixo */
  .shelf-grp > .grp-h .grp-t {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    column-gap: 12px;
  }
  .shelf-grp > .grp-h b {
    flex: 1 1 min-content;
    min-width: 0;
    max-width: 100%;
    font-family: var(--rv-display);
    font-size: 20px;
    font-weight: 600;
    line-height: 1.2;
    overflow-wrap: break-word;
  }
  .shelf-grp > .grp-h .grp-n {
    flex: none;
    color: var(--rv-muted);
    font-size: 14px;
  }
  .shelf-grp > .grp-h > .arrow {
    flex: none;
    width: 20px;
    height: 20px;
    color: var(--rv-muted);
    transition: transform 0.2s;
  }
  .shelf-grp.shut > .grp-h > .arrow {
    transform: rotate(-90deg);
  }
  .shelf-grp.shut > .grp-h {
    margin-bottom: 14px;
  }
  /* Cada grupo é um cartão, como o .panel (o fundo, a borda, os cantos), com o título dentro e a linha fina embaixo dele quando aberto; em lista, as
     linhas ficam no mesmo cartão (sem um cartão dentro do outro) */
  .shelf-grp {
    background: var(--rv-surface);
    border: 1px solid var(--rv-line);
    border-radius: var(--rv-r-card);
    padding: 0 18px 18px;
    margin-bottom: 18px;
  }
  .shelf-grp > .grp-h {
    margin: 0;
    padding: 12px 2px;
  }
  .shelf-grp:not(.shut) > .grp-h {
    border-bottom: 1px solid var(--rv-line);
    margin-bottom: 16px;
  }
  .shelf-grp.shut {
    padding-bottom: 0;
  }
  .shelf-grp.shut > .grp-h {
    margin-bottom: 0;
  }
  .shelf-grp > .panel.shelf-list {
    margin: -16px 0 -18px;
    padding: 0;
    background: none;
    border: 0;
    border-radius: 0;
  }
  .foot b {
    font-family: var(--rv-display);
    font-size: 19px;
    color: var(--rv-muted);
    letter-spacing: 0.3px;
    font-weight: 600;
  }

  /* ---------- bottom nav ---------- */
  nav {
    position: relative;
    flex: none;
    background: var(--rv-nav);
    border-top: 1px solid var(--rv-line);
    padding-bottom: env(safe-area-inset-bottom, 0px);
  }
  .tab .i {
    width: 23px;
    height: 23px;
  }
  .side-brand {
    font-family: var(--rv-display);
    font-size: 23px;
    font-weight: 700;
    line-height: 1;
    padding: 4px 10px 18px;
    color: var(--rv-text);
  }
  .side-brand span {
    color: var(--rv-accent-ink);
  }
  .side-link .i {
    width: 20px;
    height: 20px;
    flex: none;
    color: var(--rv-muted);
  }
  /* The notes open now, beside Agora, like the ResolvIA (the same red pill) */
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
    box-sizing: border-box;
  }
  .side-link[aria-current="page"] .i {
    color: var(--rv-accent-ink);
  }
  .side-tile .i {
    width: 15px;
    height: 15px;
  }
  .sl-name {
    flex: 1;
    min-width: 0;
    overflow-wrap: break-word;
  }
  .side-fold .i {
    width: 20px;
    height: 20px;
  }
  @media (min-width: 1000px) {
    :host(:not([full])) .app {
      position: relative;
      padding-left: var(--rv-side-w);
    }
    :host(:not([full])) .side {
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
    /* a barra de baixo sai (a de escrever fica) */
    :host(:not([full])) nav:not(.write) {
      display: none;
    }
    /* A tela com 1040 px, como a do ResolvIA no computador (era 880) */
    /* A tela na largura toda, ao lado da barra lateral, como a Conversa do CorrerIA */
    :host(:not([full])) .page {
      max-width: none;
      padding: 30px 40px 56px;
    }
    :host(:not([full])) .page:has(.pad.spread) {
      max-width: none;
    }
    /* Cada grupo de Blocos (em Lista) e do Buscar na largura toda, com os blocos dele em duas colunas, na ordem de sempre (uma linha e depois a
       outra), sem as linhas entre eles; um bloco sozinho fica na coluna da esquerda. As capas ficam na grade delas */
    :host(:not([full])) .shelf-grp > .panel.shelf-list:not(:has(> .slice)),
    :host(:not([full])) .slice {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      column-gap: 28px;
      align-content: start;
    }
    :host(:not([full])) .shelf-grp > .panel.shelf-list > .row,
    :host(:not([full])) .slice > .row,
    :host(:not([full])) .shelf-grp > .panel.shelf-list > .bl-line {
      min-width: 0;
      border-top: 0;
    }
    :host(:not([full])) .shelf-grp > .panel.shelf-list > .bl-line > .row {
      border-top: 0;
    }
    /* o nome do app já está na barra lateral: no alto, o "Olá, Ana" */
    :host(:not([full])) .eyebrow .brand,
    :host(:not([full])) .eyebrow .sep {
      display: none;
    }
    /* fora do Home Assistant: o nome já está na barra lateral */
    :host(:not([full])) .topbar {
      display: none;
    }
    /* as janelas de baixo viram uma janela no meio da tela */
    :host(:not([full])) .sheet {
      left: var(--rv-side-w);
      top: 0;
      bottom: 0;
      height: fit-content;
      max-height: 86%;
      margin: auto;
      border-radius: 24px;
      --footer-bottom: 22px;
      animation-name: rv-win;
    }
    /* As janelas de adicionar e de editar com o dobro da largura (até 1280 px), 24 px de folga de cada lado */
    :host(:not([full])) .sheet.is-wide {
      max-width: min(1280px, calc(100vw - var(--rv-side-w) - 48px));
    }
    /* Na janela larga, o Colar, o Como está e o Organizar numa linha, do mesmo tamanho */
    :host(:not([full])) .sheet.is-wide .sheet-actions.tri {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
    :host(:not([full])) .sheet.is-wide .sheet-actions.tri > .btn.primary {
      grid-column: auto;
    }
    :host(:not([full])) .toast,
    :host(:not([full])) .toast.has-sheet {
      left: calc(50% + var(--rv-side-w) / 2);
      top: auto;
      bottom: 24px;
    }
    /* embaixo da janela, sem cobrir os botões do pé dela */
    :host(:not([full])) .toast.has-sheet {
      bottom: 12px;
    }
  }
  /* Em Capas, os grupos de poucas capas ficam lado a lado, em duas colunas (três numa tela larga), em vez de um cartão da largura toda para uma capa
     só; o que sobra sozinho fica com a linha. A ordem é a de sempre, e a capa tem até 165 px, como nos grupos grandes */
  @media (min-width: 1100px) {
    :host(:not([full])) .shelf-grps {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-start;
      gap: 18px;
      margin-bottom: 18px;
    }
    :host(:not([full])) .shelf-grps > .shelf-grp {
      flex: 1 1 100%;
      min-width: 0;
      margin: 0;
    }
    :host(:not([full])) .shelf-grps .shelf {
      grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
    }
    :host(:not([full])) .shelf-grps > .shelf-grp:is([data-covers="1"], [data-covers="2"]) {
      flex-basis: calc(50% - 9px);
    }
    :host(:not([full])) .shelf-grps > .shelf-grp[data-covers] .shelf {
      grid-template-columns: repeat(2, minmax(0, 165px));
    }
    :host(:not([full])) .shelf-grps > .shelf-grp[data-covers="3"] .shelf {
      grid-template-columns: repeat(3, minmax(0, 165px));
    }
  }
  /* daqui em diante cabem três capas em metade da tela; de 1880 px, em um terço dela. As mesmas três colunas em todos os grupos
     pequenos, para as capas de uma linha saírem iguais */
  @media (min-width: 1360px) {
    :host(:not([full])) .shelf-grps > .shelf-grp[data-covers] {
      flex-basis: calc(50% - 9px);
    }
    :host(:not([full])) .shelf-grps > .shelf-grp[data-covers] .shelf {
      grid-template-columns: repeat(3, minmax(0, 165px));
    }
  }
  @media (min-width: 1880px) {
    :host(:not([full])) .shelf-grps > .shelf-grp[data-covers] {
      flex-basis: calc(100% / 3 - 13px);
    }
  }
  @keyframes rv-win {
    from {
      opacity: 0;
      transform: translateY(14px) scale(0.98);
    }
  }
`;
