// As linhas do painel: os compromissos, as rotinas e os números.
import { css } from "../../vendor/lit-all.min.js";

export const panelLinesStyles = css`
  /* The quadro Fotos: the photo fills the block (four by three where the column has no height to fill) */
  .panel.pn-fotos {
    position: relative;
    aspect-ratio: 4 / 3;
    padding: 0;
    overflow: hidden;
  }
  .pn-ft,
  .pn-ft img {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
  }
  .pn-ft {
    overflow: hidden;
  }
  .pn-ft img {
    object-fit: contain;
  }
  .pn-ft .fundo {
    object-fit: cover;
    filter: blur(28px) brightness(0.7);
    transform: scale(1.15);
  }
  .pn-ft-leg {
    position: absolute;
    inset: auto 0 0;
    padding: 40px 16px 14px;
    background: linear-gradient(transparent, rgba(0, 0, 0, 0.8) 40px);
    color: #fff;
  }
  .pn-ft-leg b {
    font-size: 20px;
  }
  .pn-ft-leg p {
    display: -webkit-box;
    margin: 4px 0 0;
    font-size: 14px;
    line-height: 1.4;
    overflow: hidden;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 4;
  }
  .pn-ft-leg small {
    display: block;
    margin-top: 4px;
    font-size: 13px;
  }
  .pn-fotos > .pn-nav {
    position: absolute;
    top: 12px;
    right: 12px;
    padding: 4px 6px 4px 12px;
    border-radius: 999px;
    background: rgba(0, 0, 0, 0.55);
    color: #fff;
  }
  .pn-fotos > .pn-nav > * {
    color: inherit;
  }
  .pn-fotos .pn-nav-bt {
    border-color: rgba(255, 255, 255, 0.4);
  }
  @media (prefers-reduced-motion: no-preference) {
    .pn-ft.entra {
      animation: pn-ft-entra 0.9s ease-out;
    }
  }
  @keyframes pn-ft-entra {
    from {
      opacity: 0;
    }
  }
  .pn-qd > .big dd {
    font-size: 30px;
    color: var(--rv-accent);
  }
  .pn-qd > .big dt {
    color: var(--rv-text);
    font-weight: 600;
  }
  .pn-allday {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    padding: 6px 4px 4px 92px;
  }
  .pn-chip.more {
    background: var(--rv-surface-2);
    color: var(--rv-muted);
  }
  .pn-chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    max-width: 100%;
    padding: 6px 12px;
    border-radius: 999px;
    background: var(--cs);
    color: var(--rv-text);
    font-size: 15px;
    font-weight: 600;
  }
  .pn-chip .i {
    width: 16px;
    height: 16px;
    color: var(--ci);
  }
  :host([dark]) .pn-chip .i {
    color: var(--c);
  }
  .pn-chip span {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  /* Acontecendo agora, the first thing (above A seguir): what goes on now */
  .pn-now {
    display: flex;
    gap: 6px;
    margin-bottom: 14px;
    padding: 12px 8px 10px 16px;
    border-radius: 22px;
    background: color-mix(in srgb, var(--c) 12%, var(--rv-surface));
    border: 1.5px solid color-mix(in srgb, var(--c) 50%, var(--rv-line));
    box-shadow: var(--rv-shadow);
  }
  .pn-now-head {
    display: flex;
    align-items: center;
    gap: 9px;
    padding: 6px 10px 2px;
  }
  .pn-now-head .overline {
    color: var(--ci);
    font-weight: 700;
    font-size: 15px;
  }
  :host([dark]) .pn-now-head .overline {
    color: var(--c);
  }
  .pn-now-head small {
    margin-left: auto;
    font-size: 13px;
    font-weight: 600;
    color: var(--rv-text-2);
  }
  /* the big round icon, the size of the clock of A seguir, with its ring and a pulse around it */
  .pn-now-badge {
    flex: none;
    align-self: center;
    width: 80px;
    height: 80px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--rv-surface);
    color: var(--ci);
    box-shadow:
      inset 0 0 0 6px color-mix(in srgb, var(--c) 75%, transparent),
      0 0 0 0 color-mix(in srgb, var(--c) 50%, transparent);
    animation: pn-live 2.2s ease-out infinite;
  }
  :host([dark]) .pn-now-badge {
    color: var(--c);
  }
  .pn-now-badge .i {
    width: 40px;
    height: 40px;
    stroke-width: 2.4;
  }
  .pn-now-body {
    flex: 1;
    min-width: 0;
  }
  @keyframes pn-live {
    0% {
      box-shadow:
        inset 0 0 0 6px color-mix(in srgb, var(--c) 75%, transparent),
        0 0 0 0 color-mix(in srgb, var(--c) 50%, transparent);
    }
    70%,
    100% {
      box-shadow:
        inset 0 0 0 6px color-mix(in srgb, var(--c) 75%, transparent),
        0 0 0 14px transparent;
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .pn-now-badge {
      animation: none;
    }
  }
  .pn-now .pn-line.big .pn-tx b {
    font-size: 30px;
  }
  /* Dois ou mais ao mesmo tempo, cada um numa linha mais baixa, para todos ficarem à vista */
  .pn-now.varios .pn-line.big .pn-tx b {
    font-size: 21px;
  }
  .pn-now.varios .pn-line.big .pn-tx small {
    font-size: 14px;
  }
  .pn-now.varios .pn-went {
    margin-top: 5px;
  }
  .pn-went {
    display: block;
    width: 100%;
    height: 5px;
    margin-top: 7px;
    border-radius: 3px;
    background: color-mix(in srgb, var(--c) 18%, transparent);
    overflow: hidden;
  }
  .pn-went i {
    display: block;
    height: 100%;
    border-radius: 3px;
    background: var(--c);
  }
  /* Sem lugar ao lado da hora, o «1 remédio» inteiro embaixo dela */
  .pn-big {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0 10px;
    margin-top: 2px;
  }
  .pn-big b {
    font-family: var(--rv-display);
    font-size: 52px;
    font-weight: 600;
    line-height: 1;
    font-variant-numeric: tabular-nums;
  }
  .pn-big small {
    font-size: 19px;
    color: var(--rv-text-2);
    white-space: nowrap;
  }
  /* one line: the time (Depois), the icon, the text, who, the button */
  .pn-line {
    position: relative;
    display: flex;
    align-items: center;
    gap: 12px;
    min-height: 56px;
    padding: 5px 4px;
  }
  /* O nome fica com pelo menos 140 px; o que não cabe ao lado (quem, os pontos, as bolinhas de quem fez, o botão) desce para uma segunda linha, à
     direita, embaixo do nome (o horário e o ícone ficam na primeira) */
  .pn-main {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 12px;
  }
  .pn-act {
    flex: none;
    max-width: 100%;
    margin-left: auto;
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    align-items: center;
    gap: 8px;
  }
  .pn-t {
    width: 58px;
    flex: none;
    text-align: right;
    font-family: var(--rv-display);
    font-size: 23px;
    font-weight: 600;
    color: var(--rv-text-2);
    font-variant-numeric: tabular-nums;
  }
  .pn-dot {
    width: 12px;
    height: 12px;
    flex: none;
    border-radius: 50%;
    background: var(--c);
    box-shadow: 0 0 0 4px var(--rv-surface);
    position: relative;
    z-index: 1;
  }
  .pn-ic {
    width: 38px;
    height: 38px;
    flex: none;
    border-radius: 11px;
    display: grid;
    place-items: center;
    background: var(--cs);
    color: var(--ci);
  }
  :host([dark]) .pn-ic {
    color: var(--c);
  }
  .pn-ic .i {
    width: 20px;
    height: 20px;
  }
  .pn-due {
    flex-direction: column;
    font-family: var(--rv-display);
    font-size: 19px;
    font-weight: 700;
    color: var(--rv-text-2);
    background: var(--rv-surface-2);
  }
  .pn-due.today {
    background: var(--rv-today-soft);
    color: var(--rv-today);
  }
  .pn-tx {
    flex: 1 1 140px;
    min-width: 0;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    text-align: left;
  }
  .pn-tx b {
    max-width: 100%;
    font-size: 19px;
    font-weight: 600;
    line-height: 1.25;
    overflow-wrap: anywhere; /* O nome principal inteiro, em quantas linhas precisar */
  }
  .pn-tx small {
    max-width: 100%;
    font-size: 14px;
    color: var(--rv-muted);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .pn-line.big .pn-tx b {
    font-family: var(--rv-display);
    font-size: 27px;
    line-height: 1.15;
  }
  .pn-line.big .pn-tx small {
    font-size: 16px;
  }
  /* O nome do que acontece agora e do que vem a seguir, em até duas linhas (antes, «Chamada co…») */
  .pn-line.big .pn-tx b {
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    white-space: normal;
    overflow-wrap: anywhere;
  }
  .pn-line.late .pn-tx small {
    color: var(--rv-late-ink);
  }
  .pn-line.late .pn-ic {
    background: var(--rv-late-soft);
    color: var(--rv-late-ink);
  }
  /* O Amanhã cedo com as letras no cinza médio (com tudo a 60%, a linha de baixo dava 2,6) */
  .pn-line.soon .pn-t,
  .pn-line.soon .pn-tx b {
    color: var(--rv-muted);
  }
  .pn-line.soon .pn-dot,
  .pn-line.soon .pn-ic {
    opacity: 0.6;
  }
  .pn-av {
    width: 34px;
    height: 34px;
    flex: none;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--cs);
    color: var(--ci);
    font-family: var(--rv-display);
    font-weight: 700;
    font-size: 17px;
  }
  :host([dark]) .pn-av {
    color: var(--c);
  }
  .pn-av .i {
    width: 18px;
    height: 18px;
  }
  .pn-line .pts {
    flex: none;
  }
  .pn-line .dose-btn {
    min-width: 0;
    min-height: 38px;
    padding: 0 12px;
  }
  /* Depois: a line down the times */
  .pn-tl {
    position: relative;
    padding: 0 6px 8px 0;
  }
  .pn-tl::before {
    content: "";
    position: absolute;
    left: 79px;
    top: 14px;
    bottom: 22px;
    width: 2px;
    background: var(--rv-line);
  }
  .pn-sep {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 8px 0 2px 92px;
    color: var(--rv-text-2);
    font-size: 14px;
    font-weight: 500;
    line-height: 1.3;
  }
  .pn-sep::after {
    content: "";
    flex: 1;
    height: 1px;
    background: var(--rv-line);
  }
  /* Tarefas do dia: the groups by when */
  .pn-grp {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 12px 2px 2px;
    color: var(--rv-text-2);
    font-size: 14px;
    font-weight: 500;
    line-height: 1.3;
  }
  .pn-grp .i {
    width: 17px;
    height: 17px;
    color: var(--rv-muted);
  }
  /* A linha fina entre o nome do período e o horário */
  .pn-grp::after {
    content: "";
    flex: 1;
    order: 1;
    height: 1px;
    background: var(--rv-line);
  }
  .pn-grp small {
    order: 2;
    font-size: 13px;
    font-weight: 600;
    color: var(--rv-muted);
  }
  .pn-grp.late,
  .pn-grp.late .i {
    color: var(--rv-late);
  }
  .pn-grp.cur small {
    color: var(--rv-today);
  }
  .pn-tasks .part-pick {
    margin-top: 4px;
  }
`;
