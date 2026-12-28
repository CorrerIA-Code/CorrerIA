// A Agora em painel e a tela cheia: as colunas, os cartões e as horas.
import { css } from "../../vendor/lit-all.min.js";

export const panelStyles = css`
  /* The top of the panel in one line, half the height: Hoje and the date on the left, the clock on the right */
  .painel > .brand-head {
    display: flex;
    align-items: center;
    gap: 14px;
    margin: 0 2px 14px;
  }
  .painel > .brand-head > .title-row {
    display: contents;
  }
  .painel > .brand-head .page-title {
    order: 1;
    flex: none;
    margin: 0;
    font-size: 30px;
  }
  .painel > .brand-head .page-title > .page-ic {
    width: 34px;
    height: 34px;
    border-radius: 10px;
  }
  .painel > .brand-head .page-title > .page-ic .i {
    width: 19px;
    height: 19px;
  }
  .painel > .brand-head .full-clock {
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
    font-size: 1em;
    color: var(--rv-muted);
  }
  .full-clock > .full-temp .i {
    width: 0.62em;
    height: 0.62em;
    color: var(--rv-accent);
  }
  /* Na Tela cheia (a TV da casa), as listas rolam sem a barra à vista */
  .painel,
  .painel * {
    scrollbar-width: none;
  }
  .painel::-webkit-scrollbar,
  .painel *::-webkit-scrollbar {
    display: none;
    width: 0;
    height: 0;
  }
  /* The quick request; After the clock, before Conversar; the answer opens under it, over the panel */
  .painel > .brand-head .pn-pedir {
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
  .pn-pedir > .i {
    width: 18px;
    height: 18px;
    flex: none;
    color: var(--rv-accent);
  }
  .pn-pedir input {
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
  .pn-pedir-bt {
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
  .pn-pedir-bt[disabled] {
    opacity: 0.6;
  }
  .pn-pedir-bt .i {
    width: 18px;
    height: 18px;
  }
  .pn-pedir.ocupado .pn-pedir-bt .i {
    animation: pn-gira 1s linear infinite;
  }
  @keyframes pn-gira {
    to {
      transform: rotate(360deg);
    }
  }
  /* Com o Procurar ao lado, o Pedir algo pode ficar estreito: a resposta tem pelo menos 420 px (cresce para a esquerda) */
  .pn-resp {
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
  .pn-resp-t {
    margin: 0 0 10px;
    max-height: 10em;
    overflow-y: auto;
    white-space: pre-line;
    font-size: 15px;
    line-height: 1.45;
  }
  .pn-resp.erro .pn-resp-t {
    color: var(--rv-late);
  }
  .pn-resp-bts {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
  .pn-resp-bts .icon-btn {
    margin-left: auto;
  }
  .painel > .brand-head .full-btn {
    order: 5;
    width: 40px;
    height: 40px;
    margin: 0;
  }
  /* The Conversa of the CorrerIA around (open: pressed; a new answer: the dot) */
  .painel > .brand-head .full-btn.conv {
    position: relative;
    width: 46px;
    height: 46px;
    background: var(--rv-accent);
    color: var(--rv-on-accent);
  }
  .painel > .brand-head .full-btn.conv.on {
    box-shadow: 0 0 0 3px var(--rv-accent-soft);
  }
  .painel > .brand-head .full-btn.conv.novo::after {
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
  .painel > .brand-head .full-btn.conv > .side-badge {
    margin: 0 -4px 0 0;
  }
  /* the columns: the time (A seguir, Depois), the day (Tarefas do dia, the placar) and the sheet of the MemorIA */
  .pn-col {
    min-width: 0;
    display: flex;
    flex-direction: column;
  }
  /* The place of the Conversa of the CorrerIA (it draws it over this, in its own page) */
  .pn-chat-slot {
    min-height: 300px;
    border-radius: 20px;
  }
  /* The Conversa on top and the sheet of the MemorIA under it, half each (in the three columns, the .pn-junto; in the nine blocks, the .pn-col.nove) */
  .pn-junto > .pn-chat-slot,
  .pn-junto > .full-memo {
    flex: 1 1 0;
    min-height: 220px;
  }
  .pn-junto > .pn-chat-slot {
    margin-bottom: 20px;
  }
  .pn-col > .panel {
    margin-bottom: 16px;
  }
  .pn-col > .hero-ev {
    margin-bottom: 16px;
  }
  /* O placar completo, com o duelo; quando o grande não cabe na coluna (_placarCabe põe o data-apertado), o mesmo duelo mais baixo: o avatar ao lado
     do nome e dos pontos, o × no meio, a barra e a linha de baixo */
  .painel #placar-agora[data-apertado] {
    padding-top: 0;
  }
  .painel #placar-agora[data-apertado] > .chores-head {
    padding-top: 10px;
    padding-bottom: 4px;
  }
  .painel #placar-agora[data-apertado] .duel-side {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    align-items: center;
    justify-items: start;
    column-gap: 10px;
    row-gap: 0;
  }
  .painel #placar-agora[data-apertado] .duel-side.right {
    grid-template-columns: minmax(0, 1fr) auto;
    justify-items: end;
    text-align: right;
  }
  .painel #placar-agora[data-apertado] .duel-side > * {
    grid-column: 2;
  }
  .painel #placar-agora[data-apertado] .duel-side.right > * {
    grid-column: 1;
  }
  .painel #placar-agora[data-apertado] .duel-side > .avatar {
    grid-column: 1;
    grid-row: 1 / span 2;
    width: 44px;
    height: 44px;
    font-size: 19px;
  }
  .painel #placar-agora[data-apertado] .duel-side.right > .avatar {
    grid-column: 2;
  }
  .painel #placar-agora[data-apertado] .crown {
    top: -13px;
  }
  .painel #placar-agora[data-apertado] .crown .i {
    width: 18px;
    height: 18px;
  }
  .painel #placar-agora[data-apertado] .duel-name {
    grid-row: 1;
    margin-top: 0;
    font-size: 15px;
  }
  .painel #placar-agora[data-apertado] .duel-pts {
    grid-row: 2;
    font-size: 36px;
  }
  /* «5 tarefas · 1 demérito» na largura do lado (ao lado do avatar, quebrava em duas linhas) */
  .painel #placar-agora[data-apertado] .duel-side > small,
  .painel #placar-agora[data-apertado] .duel-side.right > small {
    grid-column: 1 / -1;
    grid-row: 3;
    font-size: 13px;
  }
  .painel #placar-agora[data-apertado] .tug {
    height: 8px;
    margin-top: 12px;
  }
  .painel #placar-agora[data-apertado] .board-foot {
    padding: 7px 16px 9px;
    font-size: 14px;
  }
  /* The Quadro de sensores of the CorrerIA: the name on the left, the value on the right, in one line each */
  .pn-qd {
    margin: 0;
    display: grid;
    gap: 2px;
  }
  .pn-qd > div {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    padding: 6px 0;
    border-top: 1px solid var(--rv-line);
  }
  .pn-qd > div:first-child {
    border-top: 0;
  }
  .pn-qd dt {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--rv-muted);
  }
  .pn-qd dd {
    margin: 0;
    flex: none;
    font-family: var(--rv-font-c, inherit);
    font-weight: 700;
    font-size: 20px;
    font-variant-numeric: tabular-nums;
  }
  /* Cada parte com o ícone na cor do app */
  .pn-qd .pn-qd-p {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    white-space: nowrap;
  }
  .pn-qd .pn-qd-p + .pn-qd-p {
    margin-left: 14px;
  }
  .pn-qd .pn-qd-ic {
    width: 18px;
    height: 18px;
    color: var(--rv-accent);
    align-self: center;
  }
  /* As linhas em colunas e os cartões */
  .pn-qd.cols {
    grid-template-columns: repeat(var(--c, 1), minmax(0, 1fr));
    column-gap: 24px;
  }
  .pn-qd.cols > div {
    border-top: 0;
    border-bottom: 1px solid var(--rv-line);
  }
  .pn-card-resumo {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    margin: 0 0 12px;
    font-weight: 600;
  }
  .pn-card-resumo b {
    font-family: var(--rv-font-c, inherit);
    font-size: 26px;
    font-weight: 700;
    color: var(--rv-accent);
  }
  .pn-cards {
    display: grid;
    grid-template-columns: repeat(var(--c, 2), minmax(0, 1fr));
    gap: 12px;
  }
  .pn-card {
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
  .pn-card-ic {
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
  .pn-card-ic .i {
    width: 28px;
    height: 28px;
  }
  .pn-card-n,
  .pn-card-p {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--rv-muted);
  }
  .pn-card-n {
    grid-area: n;
    font-size: 15px;
  }
  .pn-card-p {
    grid-area: p;
    font-size: 14px;
  }
  .pn-card-g {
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
  .pn-card-t {
    grid-area: t;
    font-size: 16px;
    font-weight: 600;
  }
  .pn-card-t::first-letter {
    text-transform: uppercase;
  }
  .pn-card.atrasado .pn-card-ic {
    background: color-mix(in srgb, var(--rv-late, #e5484d) 16%, transparent);
    color: var(--rv-late, #e5484d);
  }
  .pn-card.atrasado .pn-card-g {
    color: var(--rv-late, #e5484d);
  }
  .pn-card.ic-frio .pn-card-ic {
    background: color-mix(in srgb, #1c7ed6 16%, transparent);
    color: #1c7ed6;
  }
  .pn-card.ic-calor .pn-card-ic {
    background: color-mix(in srgb, #e8590c 16%, transparent);
    color: #e8590c;
  }
  .pn-card.ic-seco .pn-card-ic {
    background: color-mix(in srgb, #0c8599 16%, transparent);
    color: #0c8599;
  }
  @media (prefers-reduced-motion: no-preference) {
    .pn-card.ic-frio .pn-card-ic .i,
    .pn-card.ic-vento .pn-card-ic .i,
    .pn-card.ic-ligado .pn-card-ic .i,
    .pn-card.ic-auto .pn-card-ic .i {
      animation: pn-gira 8s linear infinite;
    }
    .pn-card.ic-vento .pn-card-ic .i {
      animation-duration: 3s;
    }
    .pn-card.ic-seco .pn-card-ic .i,
    .pn-card.ic-calor .pn-card-ic .i,
    .pn-card.ic-tocando .pn-card-ic .i {
      animation: pn-pulsa 2.4s ease-in-out infinite;
    }
  }
  @keyframes pn-gira {
    to {
      transform: rotate(360deg);
    }
  }
  @keyframes pn-pulsa {
    50% {
      transform: scale(0.86);
      opacity: 0.75;
    }
  }
`;
