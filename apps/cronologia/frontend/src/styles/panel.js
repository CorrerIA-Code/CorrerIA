// A Agora em painel e a tela cheia: as colunas, os cartões e as horas.
import { css } from "../../vendor/lit-all.min.js";

export const panelStyles = css`
  /* The top of the panel in one line, half the height: Hoje and the date on the left, the clock on the right */
  .wall-panel > .brand-head {
    display: flex;
    align-items: center;
    gap: 14px;
    margin: 0 2px 14px;
  }
  .wall-panel > .brand-head > .title-row {
    display: contents;
  }
  .wall-panel > .brand-head .page-title {
    order: 1;
    flex: none;
    margin: 0;
    font-size: 30px;
  }
  .wall-panel > .brand-head .page-title > .page-ic {
    width: 34px;
    height: 34px;
    border-radius: 10px;
  }
  .wall-panel > .brand-head .page-title > .page-ic .i {
    width: 19px;
    height: 19px;
  }
  .wall-panel > .brand-head .full-clock {
    order: 3;
    margin: 0;
    font-size: 44px;
  }
  /* O ícone do relógio antes da hora e a temperatura de agora depois, menores, na cor do app */
  .full-clock {
    display: inline-flex;
    align-items: center;
    gap: 10px;
  }
  .full-clock > .fc-ic {
    width: 0.62em;
    height: 0.62em;
    color: var(--rv-accent);
  }
  /* A temperatura do tamanho da hora, e o ícone do tempo do tamanho do ícone do relógio */
  .full-clock > .full-temp {
    display: inline-flex;
    align-items: center;
    gap: 10px;
    margin-left: 8px;
    font-size: inherit;
    color: var(--rv-muted);
  }
  .full-clock > .full-temp .i {
    width: 0.62em;
    height: 0.62em;
    color: var(--rv-accent);
  }
  /* Na Tela cheia (a TV da casa), as listas rolam sem a barra à vista */
  .wall-panel,
  .wall-panel * {
    scrollbar-width: none;
  }
  .wall-panel::-webkit-scrollbar,
  .wall-panel *::-webkit-scrollbar {
    display: none;
    width: 0;
    height: 0;
  }
  /* The quick request; After the clock, before Conversar; the answer opens under it, over the panel */
  .wall-panel > .brand-head .wall-ask {
    order: 4;
    flex: 0 1 460px;
    min-width: 200px;
    position: relative;
    display: flex;
    align-items: center;
    gap: 8px;
    height: 46px;
    padding: 0 5px 0 14px;
    border: 1px solid var(--rv-line);
    border-radius: 999px;
    background: var(--rv-surface);
  }
  .wall-ask > .i {
    width: 18px;
    height: 18px;
    flex: none;
    color: var(--rv-accent);
  }
  .wall-ask input {
    flex: 1;
    min-width: 0;
    height: 100%;
    border: 0;
    outline: 0;
    background: transparent;
    color: var(--rv-text);
    font: inherit;
    font-size: 16px;
  }
  .wall-ask-bt {
    width: 36px;
    height: 36px;
    flex: none;
    border: 0;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--rv-accent);
    color: #fff;
    cursor: pointer;
  }
  .wall-ask-bt[disabled] {
    opacity: 0.6;
  }
  .wall-ask-bt .i {
    width: 18px;
    height: 18px;
  }
  .wall-ask.busy .wall-ask-bt .i {
    animation: wall-rotate 1s linear infinite;
  }
  @keyframes wall-rotate {
    to {
      transform: rotate(360deg);
    }
  }
  /* Com o Procurar ao lado, o Pedir algo pode ficar estreito: a resposta tem pelo menos 420 px (cresce para a esquerda) */
  .wall-answer {
    position: absolute;
    top: calc(100% + 8px);
    right: 0;
    z-index: 20;
    box-sizing: border-box;
    width: max(100%, 420px);
    padding: 12px 14px;
    border: 1px solid var(--rv-line);
    border-radius: 16px;
    background: var(--rv-surface);
    box-shadow: 0 12px 32px rgb(0 0 0 / 0.18);
  }
  .wall-answer-t {
    margin: 0 0 10px;
    max-height: 10em;
    overflow-y: auto;
    white-space: pre-line;
    font-size: 15px;
    line-height: 1.45;
  }
  .wall-answer.error .wall-answer-t {
    color: var(--rv-late);
  }
  .wall-answer-bts {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
  .wall-answer-bts .icon-btn {
    margin-left: auto;
  }
  .wall-panel > .brand-head .full-btn {
    order: 5;
    width: 40px;
    height: 40px;
    margin: 0;
  }
  /* The Conversa of the CorrerIA around (open: pressed; a new answer: the dot) */
  .wall-panel > .brand-head .full-btn.conv {
    position: relative;
    width: 46px;
    height: 46px;
    background: var(--rv-accent);
    color: var(--rv-on-accent);
  }
  .wall-panel > .brand-head .full-btn.conv.on {
    box-shadow: 0 0 0 3px var(--rv-accent-soft);
  }
  .wall-panel > .brand-head .full-btn.conv.is-new::after {
    content: "";
    position: absolute;
    top: 0;
    right: 0;
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: var(--rv-late);
    border: 2px solid var(--rv-bg);
  }
  /* O número das mensagens não lidas do CorrerIA, no lugar do ponto */
  .wall-panel > .brand-head .full-btn.conv > .side-badge {
    margin: 0 -4px 0 0;
  }
  /* the columns: the time (A seguir, Depois), the day (Tarefas do dia, the placar) and the sheet of the MemorIA */
  .wall-col {
    min-width: 0;
    display: flex;
    flex-direction: column;
  }
  /* The place of the Conversa of the CorrerIA (it draws it over this, in its own page) */
  .wall-chat-slot {
    min-height: 300px;
    border-radius: 20px;
  }
  /* The Conversa on top and the sheet of the MemorIA under it, half each (in the three columns, the .wall-together; in the nine blocks, the .wall-col.nine-cols) */
  .wall-together > .wall-chat-slot,
  .wall-together > .full-memo {
    flex: 1 1 0;
    min-height: 220px;
  }
  .wall-together > .wall-chat-slot {
    margin-bottom: 20px;
  }
  .wall-col > .panel {
    margin-bottom: 16px;
  }
  .wall-col > .hero-ev {
    margin-bottom: 16px;
  }
  /* O placar completo, com o duelo; quando o grande não cabe na coluna (_placarCabe põe o data-tight), o mesmo duelo mais baixo: o avatar ao lado
     do nome e dos pontos, o × no meio, a barra e a linha de baixo */
  .wall-panel #placar-agora[data-tight] {
    padding-top: 0;
  }
  .wall-panel #placar-agora[data-tight] > .chores-head {
    padding-top: 10px;
    padding-bottom: 4px;
  }
  .wall-panel #placar-agora[data-tight] .duel-side {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    align-items: center;
    justify-items: start;
    column-gap: 10px;
    row-gap: 0;
  }
  .wall-panel #placar-agora[data-tight] .duel-side.right {
    grid-template-columns: minmax(0, 1fr) auto;
    justify-items: end;
    text-align: right;
  }
  .wall-panel #placar-agora[data-tight] .duel-side > * {
    grid-column: 2;
  }
  .wall-panel #placar-agora[data-tight] .duel-side.right > * {
    grid-column: 1;
  }
  .wall-panel #placar-agora[data-tight] .duel-side > .avatar {
    grid-column: 1;
    grid-row: 1 / span 2;
    width: 44px;
    height: 44px;
    font-size: 19px;
  }
  .wall-panel #placar-agora[data-tight] .duel-side.right > .avatar {
    grid-column: 2;
  }
  .wall-panel #placar-agora[data-tight] .crown {
    top: -13px;
  }
  .wall-panel #placar-agora[data-tight] .crown .i {
    width: 18px;
    height: 18px;
  }
  .wall-panel #placar-agora[data-tight] .duel-name {
    grid-row: 1;
    margin-top: 0;
    font-size: 15px;
  }
  .wall-panel #placar-agora[data-tight] .duel-pts {
    grid-row: 2;
    font-size: 36px;
  }
  /* «5 tarefas · 1 demérito» na largura do lado (ao lado do avatar, quebrava em duas linhas) */
  .wall-panel #placar-agora[data-tight] .duel-side > small,
  .wall-panel #placar-agora[data-tight] .duel-side.right > small {
    grid-column: 1 / -1;
    grid-row: 3;
    font-size: 13px;
  }
  .wall-panel #placar-agora[data-tight] .tug {
    height: 8px;
    margin-top: 12px;
  }
  .wall-panel #placar-agora[data-tight] .board-foot {
    padding: 7px 16px 9px;
    font-size: 14px;
  }
  /* The Quadro de sensores of the CorrerIA: the name on the left, the value on the right, in one line each */
  .wall-board-tile {
    margin: 0;
    display: grid;
    gap: 2px;
  }
  .wall-board-tile > div {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    padding: 6px 0;
    border-top: 1px solid var(--rv-line);
  }
  .wall-board-tile > div:first-child {
    border-top: 0;
  }
  .wall-board-tile dt {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--rv-muted);
  }
  .wall-board-tile dd {
    margin: 0;
    flex: none;
    font-family: var(--rv-font-c, inherit);
    font-weight: 700;
    font-size: 20px;
    font-variant-numeric: tabular-nums;
  }
  /* Cada parte com o ícone na cor do app */
  .wall-board-tile .wall-board-tile-p {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    white-space: nowrap;
  }
  .wall-board-tile .wall-board-tile-p + .wall-board-tile-p {
    margin-left: 14px;
  }
  .wall-board-tile .wall-board-tile-ic {
    width: 18px;
    height: 18px;
    color: var(--rv-accent);
    align-self: center;
  }
  /* As linhas em colunas e os cartões */
  .wall-board-tile.cols {
    grid-template-columns: repeat(var(--c, 1), minmax(0, 1fr));
    column-gap: 24px;
  }
  .wall-board-tile.cols > div {
    border-top: 0;
    border-bottom: 1px solid var(--rv-line);
  }
  .wall-card-summary {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    margin: 0 0 12px;
    font-weight: 600;
  }
  .wall-card-summary b {
    font-family: var(--rv-font-c, inherit);
    font-size: 26px;
    font-weight: 700;
    color: var(--rv-accent-ink);
  }
  .wall-cards {
    display: grid;
    grid-template-columns: repeat(var(--c, 2), minmax(0, 1fr));
    gap: 12px;
  }
  .wall-card {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    grid-template-areas: "ic n" "ic g" "ic t" "ic p";
    column-gap: 14px;
    align-items: center;
    min-width: 0;
    padding: 14px 16px;
    border-radius: 16px;
    border: 1px solid var(--rv-line);
    background: color-mix(in srgb, var(--rv-text) 4%, transparent);
  }
  .wall-card-ic {
    grid-area: ic;
    align-self: start;
    width: 52px;
    height: 52px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--rv-accent-soft);
    color: var(--rv-accent);
  }
  .wall-card-ic .i {
    width: 28px;
    height: 28px;
  }
  .wall-card-n,
  .wall-card-p {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--rv-muted);
  }
  .wall-card-n {
    grid-area: n;
    font-size: 15px;
  }
  .wall-card-p {
    grid-area: p;
    font-size: 14px;
  }
  .wall-card-g {
    grid-area: g;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-family: var(--rv-font-c, inherit);
    font-size: 36px;
    font-weight: 700;
    line-height: 1.05;
    font-variant-numeric: tabular-nums;
  }
  .wall-card-t {
    grid-area: t;
    font-size: 16px;
    font-weight: 600;
  }
  .wall-card-t::first-letter {
    text-transform: uppercase;
  }
  .wall-card.atrasado .wall-card-ic {
    background: color-mix(in srgb, var(--rv-late) 16%, transparent);
    color: var(--rv-late-ink);
  }
  .wall-card.atrasado .wall-card-g {
    color: var(--rv-late);
  }
  .wall-card.ic-frio .wall-card-ic {
    background: color-mix(in srgb, #1c7ed6 16%, transparent);
    color: #1c7ed6;
  }
  .wall-card.ic-calor .wall-card-ic {
    background: color-mix(in srgb, #e8590c 16%, transparent);
    color: #e8590c;
  }
  .wall-card.ic-seco .wall-card-ic {
    background: color-mix(in srgb, #0c8599 16%, transparent);
    color: #0c8599;
  }
  @media (prefers-reduced-motion: no-preference) {
    .wall-card.ic-frio .wall-card-ic .i,
    .wall-card.ic-vento .wall-card-ic .i,
    .wall-card.ic-ligado .wall-card-ic .i,
    .wall-card.ic-auto .wall-card-ic .i {
      animation: wall-rotate 8s linear infinite;
    }
    .wall-card.ic-vento .wall-card-ic .i {
      animation-duration: 3s;
    }
    .wall-card.ic-seco .wall-card-ic .i,
    .wall-card.ic-calor .wall-card-ic .i,
    .wall-card.ic-tocando .wall-card-ic .i {
      animation: wall-pulse 2.4s ease-in-out infinite;
    }
  }
  @keyframes wall-rotate {
    to {
      transform: rotate(360deg);
    }
  }
  @keyframes wall-pulse {
    50% {
      transform: scale(0.86);
      opacity: 0.75;
    }
  }
`;
