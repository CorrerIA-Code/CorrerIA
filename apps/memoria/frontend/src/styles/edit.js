// Editar bloco e folha, Selecionar, os filtros, as categorias e a câmera.
import { css, unsafeCSS } from "../../vendor/lit-all.min.js";
import { CHOICES_CSS } from "../helpers/util.js";

export const editStyles = css`
  .shelf-list {
    padding-top: 2px;
    padding-bottom: 2px;
  }
  .block-row .label,
  .block-row .hint {
    display: block;
  }
  .block-row .label {
    overflow-wrap: break-word; /* O nome inteiro, em quantas linhas precisar */
  }
  .block-row .chev {
    width: 20px;
    height: 20px;
    flex: none;
    color: var(--rv-muted);
  }
  /* Folhas: uma linha por folha. O nome (a primeira linha do texto) vai inteiro; o trecho, até duas linhas; embaixo, o bloco, que encolhe, e o dia,
     sempre inteiro */
  .slice {
    contain-intrinsic-size: auto none auto 1300px;
  }
  .slice:not(:first-child),
  .shelf-grp ~ .shelf-grp .slice {
    content-visibility: auto;
  }
  .page-sheet .excerpt {
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    white-space: normal;
    overflow-wrap: break-word;
    line-height: 1.45;
  }
  .page-sheet .where-to {
    display: flex;
    white-space: pre;
  }
  .page-sheet .where-to > :first-child {
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .page-sheet .where-to > :last-child {
    flex: none;
  }
  /* Folhas e Blocos › Lista: quantos; em Blocos, com o Selecionar, como no ResolvIA: X, quantos, Todos/Nenhum; embaixo, Alterar */
  .sel-head {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 40px;
    margin: 2px 0 6px;
  }
  /* o PADROES.md, «Espaçamentos»: a linha da contagem, sem cartão, a 8 px do bloco de cima e do de baixo (os botões dela
     já têm o respiro); os blocos ficam a 18 px uns dos outros */
  .page > .sel-head {
    margin: -10px 0 8px;
  }
  .sel-head .sel-n {
    flex: 1;
    min-width: 0;
    color: var(--rv-muted);
    font-size: 15px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .sel-head.on .sel-n {
    color: var(--rv-text);
    font-size: 16px;
    font-weight: 600;
  }
  .sel-head .text-btn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-height: 40px;
    padding: 0 6px;
  }
  .sel-head .text-btn .i {
    width: 18px;
    height: 18px;
  }
  .sel-head .icon-btn {
    margin-left: -8px;
  }
  /* O Abrir tudo e o Fechar tudo dos grupos, colado à esquerda do Selecionar */
  .sel-head > .fold-all-button {
    flex: none;
    margin-right: 8px;
  }
  .block-row.selr {
    margin: 0 -10px;
    padding-inline: 10px;
    width: calc(100% + 20px);
    border-radius: 14px;
  }
  .block-row.selr.on {
    background: var(--rv-accent-soft);
    border-top-color: transparent;
  }
  .block-row.selr.on + .block-row {
    border-top-color: transparent;
  }
  /* Sobre o fundo da linha marcada, o cinza do que vem embaixo do nome ficava fraco (4,35) */
  .block-row.selr.on .hint {
    color: var(--rv-text-2);
  }
  /* a marca do Selecionar (search.js) na cor do app: dentro da linha, a --rv-accent é a do bloco */
  .block-row.selr .sel-mark.on {
    background: var(--mm-app-color, var(--rv-accent));
    border-color: var(--mm-app-color, var(--rv-accent));
  }
  .block-row.add .tile {
    background: transparent;
    border: 1.5px dashed var(--rv-line-strong, var(--rv-line));
    color: var(--rv-muted);
  }
  .block-row.add .label {
    color: var(--rv-muted);
  }
  .block-row:active {
    opacity: 0.7;
  }
  /* Blocos › Arquivados: um grupo como os outros, com o ícone cinza */
  .shelf-grp.archived > .grp-h .tile {
    background: color-mix(in srgb, var(--rv-muted) 16%, transparent);
    color: var(--rv-muted);
  }
  .arch-row .tile {
    background: var(--cs);
    color: var(--ci);
    opacity: 0.75;
  }
  .arch-row .label {
    color: var(--rv-text-2);
  }
  /* the block's screen, archived: in place of "Abre sozinho" */
  .hint-card.arch-card {
    background: var(--rv-surface-2);
  }
  .hint-card.arch-card > span {
    flex: 1;
    min-width: 0;
  }
  .hint-card.arch-card > .i,
  .hint-card.arch-card > .arch-txt > .i {
    flex: none;
    color: var(--rv-muted);
  }
  /* Sem o botão dos ajustes no alto, o texto do arquivado abre o Ajustes do bloco (como o Abre sozinho) */
  .hint-card.arch-card > .arch-txt {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 12px;
    text-align: left;
    line-height: inherit;
    -webkit-tap-highlight-color: transparent;
  }
  /* Ajustes do bloco › Opções: a chave Arquivar com a frase do que faz, no quadro recuado (como no ResolvIA) */
  :is(.block-opts, .cat-opts, .only-field) .opt-rows {
    margin: 4px 0 0 26px;
    padding: 0 12px;
    border: 1px solid var(--rv-line);
    border-radius: 14px;
  }
  :is(.block-opts, .cat-opts, .only-field) .opt-rows .row {
    padding: 8px 0;
    border: 0;
  }
  :is(.block-opts, .cat-opts, .only-field) .opt-rows .row + .row {
    border-top: 1px solid var(--rv-line);
  }
  :is(.block-opts, .cat-opts, .only-field) .opt-rows .row .label {
    font-size: 14px;
    font-weight: 500;
    color: var(--rv-text-2);
  }
  :is(.block-opts, .cat-opts, .only-field) .opt-rows .row .hint {
    white-space: normal;
  }
  /* A opção que depende da de cima fica recuada embaixo dela, até o texto da de cima, sem a linha entre as duas */
  :is(.block-opts, .cat-opts, .only-field) .opt-rows .row.sub-row {
    padding-left: 26px;
  }
  :is(.block-opts, .cat-opts, .only-field) .opt-rows .row + .row.sub-row {
    padding-top: 0;
    border-top: 0;
  }
  /* O Gemini Notebook nas Opções do Ajustes do bloco: o status com o ponto (uma chave, sem o botão) */
  .block-opts .nb-status {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-top: 8px;
    font-size: 14px;
    color: var(--rv-text);
  }
  .block-opts .nb-status .dot {
    width: 9px;
    height: 9px;
    border-radius: 50%;
    flex: none;
    background: var(--rv-faint);
  }
  .block-opts .nb-status.ok .dot {
    background: var(--rv-ok);
  }
  .block-opts .nb-status.bad {
    color: var(--rv-late);
  }
  .block-opts .nb-status.bad .dot {
    background: var(--rv-late);
  }
  /* the choices of a sheet (Categoria, De quem é, the periods, the blocks): a grid of buttons of the same size, like the
     other apps; a long name goes to a second line inside its button */
  .chip-row.grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 8em), 1fr));
    gap: 8px;
  }
  .chip-row.grid .pick {
    justify-content: center;
    min-height: 44px;
    padding: 8px 10px;
    min-width: 0;
    white-space: normal;
    text-align: center;
    line-height: 1.2;
  }
  .chip-row.grid .pick > span {
    overflow: visible;
    text-overflow: clip;
    min-width: 0;
  }
  /* Manhã, Tarde and Noite always side by side, the hour under the name */
  .chip-row.grid.periods-pick {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .chip-row.grid.periods-pick .pick {
    flex-wrap: wrap;
    column-gap: 6px;
    row-gap: 2px;
  }
  .chip-row.grid.periods-pick .pick-sub {
    flex-basis: 100%;
  }
  .chip-row.grid.two {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .chip-row.grid.owner-pick {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  ${unsafeCSS(CHOICES_CSS)}
  .chip-row.grid.choice-line > .pick,
  .chip-track.choice-line > .pick {
    grid-column: auto !important;
  }
  /* Blocos: whose the block is, on its sticker */
  .cover .sticker .owner {
    display: block;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  /* os botões embaixo de uma tela vazia: do mesmo tamanho e na largura do cartão, também em 320 px (passavam 8 px da borda; o
     nome que não cabe numa linha vai para duas, o no-clipping.js) */
  .page > .sheet-actions .btn {
    flex: 1 1 0;
    min-width: 0;
    padding: 0 10px;
    gap: 6px;
    white-space: nowrap;
  }
  /* Agora with nothing with a time: whose the blocks with a time are */
  .now-empty .now-whose {
    margin-top: 10px;
    font-size: 14px;
  }
  /* Buscar: Incluir arquivados */
  .search-opts {
    margin: -6px 0 16px;
  }
  .upper-list .search-opts {
    margin-top: 0;
  }
  /* Buscar › Filtros: o título fecha e abre De quem e Incluir arquivados, com a seta no canto */
  .filters-label::after {
    content: "";
    flex: none;
    width: 18px;
    height: 18px;
    margin-left: auto;
    background: var(--rv-muted);
    -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") center / 18px no-repeat;
    mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") center / 18px no-repeat;
    transition: transform 0.15s;
  }
  /* Mais › Categorias */
  .cat-row .chev {
    width: 20px;
    height: 20px;
    color: var(--rv-muted);
  }
  .cat-row:active {
    opacity: 0.7;
  }
  .cats-panel .empty {
    padding-top: 18px;
  }
  /* Os cartões Ativas e Inativas de Categorias, com quantas ao lado do título */
  .cats-panel > .more-head > .mh-count {
    margin-left: auto;
    font-size: 14px;
    font-weight: 600;
    color: var(--rv-muted);
  }
  .cats-panel.inactive .cat-row .tile {
    opacity: 0.6;
  }
  .cats-panel .panel-lead {
    margin-top: 14px;
  }
  .cats-panel .panel-lead + .row {
    border-top: 0;
  }
  /* Falar and Conversar: the buttons at the top right of the screens (like the other apps) */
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
  /* O Adicionar do alto, só no computador (fora da Tela cheia), à direita; com 50 px, como o Adicionar do alto do InventarIA (o Conversar e o Falar
     ficam com 44) */
  /* Os botões do alto juntos (no celular, como se não houvesse a caixa) */
  .head-row > .top-acts {
    display: contents;
  }
  .head-row .add-top {
    display: none;
  }
  @media (min-width: 1000px) {
    :host(:not([full])) .head-row .add-top {
      display: inline-flex;
      flex: none;
      width: auto;
      min-height: 50px;
      height: 50px;
      padding: 0 18px 0 14px;
      border-radius: 10px;
      font-size: 14px;
    }
  }
  /* No computador, o Conversar e o Falar com o nome */
  @media (min-width: 1000px) {
    .head-row .mic-top {
      display: inline-flex;
      align-items: center;
      width: auto;
      height: 44px;
      padding: 0 16px 0 12px;
      border-radius: 10px;
      gap: 8px;
      font-size: 14px;
      font-weight: 600;
      line-height: 1;
    }
    .head-row .mic-top .top-lbl {
      display: inline;
    }
    /* O alto é uma grade; à esquerda o MemorIA e o título, à direita os botões, que guardam o lugar deles só com o ícone (284 px): um título
       comprido quebra a linha. Sem lugar, o nome dos botões some (fica o ícone, o Adicionar com o nome) e, por último, os botões quebram a linha.
       Nunca por cima do título. */
    :host(:not([full])) .brand-head {
      display: grid;
      grid-template-columns: minmax(0, max-content) minmax(284px, 1fr);
      column-gap: 20px;
      align-items: start;
    }
    :host(:not([full])) .brand-head > *,
    :host(:not([full])) .brand-head > .head-row > * {
      grid-column: 1;
    }
    :host(:not([full])) .brand-head > .head-row {
      display: contents;
    }
    .head-row > .top-acts {
      display: flex;
      flex: 1 1 0;
      flex-wrap: wrap;
      justify-content: flex-end;
      align-items: center;
      align-content: flex-start;
      gap: 8px;
      min-width: 0;
      container-type: inline-size;
    }
    :host(:not([full])) .brand-head > .head-row > .top-acts {
      grid-column: 2;
      grid-row: 1 / span 4;
      justify-self: stretch;
    }
    .head-row > .top-acts .mic-top {
      margin: 0;
    }
    .head-row.dh-brand > .eyebrow {
      flex: 0 1 auto;
    }
  }
  @container (max-width: 372px) {
    .head-row > .top-acts .mic-top .top-lbl {
      display: none;
    }
    .head-row > .top-acts .mic-top {
      width: 44px;
      padding: 0;
      justify-content: center;
      border-radius: 50%;
    }
  }
  .panel .ai-switch {
    border-top: 0;
    padding-top: 0;
  }
  /* Integrações › CorrerIA: who used it last */
  .ai-state.correria-usage {
    margin-top: 12px;
  }
  .voice-mic .i {
    position: relative;
    width: 40px;
    height: 40px;
  }
  .voice.on .voice-ring {
    animation: mm-breathe 1.6s ease-in-out infinite;
  }
  @keyframes mm-breathe {
    50% {
      opacity: 0.6;
    }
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
  .cam-done {
    justify-self: end;
    padding: 12px 16px;
    border-radius: var(--rv-r-ctl);
    background: var(--rv-accent);
    color: var(--rv-on-accent);
    font-weight: 600;
    font-size: 15px;
  }
  .extra-row {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    margin: 0 0 18px;
  }
  :host([dark]) .toast button {
    color: var(--rv-accent-ink-light);
  }
`;
