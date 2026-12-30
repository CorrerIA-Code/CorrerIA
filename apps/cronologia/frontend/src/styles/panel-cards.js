// Os cartões do painel, por assunto.
import { css } from "../../vendor/lit-all.min.js";

export const panelCardsStyles = css`
  /* The own design of each ready quadro (vis), the same as the Gráficos of the CorrerIA */
  .wall-vh {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    margin: 0 0 12px;
    padding: 12px 14px;
    border-radius: 14px;
    background: var(--rv-accent-soft);
    font-weight: 600;
  }
  .wall-vh > span {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }
  .wall-vh b {
    font-family: var(--rv-display);
    font-size: 26px;
    font-weight: 700;
    line-height: 1.1;
    color: var(--rv-accent-ink);
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
  .wall-vh .i {
    width: 18px;
    height: 18px;
    color: var(--rv-accent-ink);
  }
  .wall-vh.only {
    margin: 0;
  }
  /* 1.197.0 (o CorrerIA 1.135.0): o resumo sozinho que diz que está tudo bem (Tudo certo, todas acima de 20%), em verde */
  .wall-vh.only:not(.warning) {
    background: color-mix(in srgb, var(--rv-ok) 14%, transparent);
  }
  .wall-vh.only:not(.warning) b,
  .wall-vh.only:not(.warning) .i {
    color: var(--rv-ok-ink);
  }
  .wall-vh.warning {
    background: var(--rv-late-soft);
  }
  .wall-vh.warning b,
  .wall-vh.warning .i {
    color: var(--rv-late-ink);
  }
  .wall-vnum {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 10px;
  }
  .wall-vn {
    container-type: inline-size;
    display: grid;
    align-content: start;
    gap: 4px;
    min-width: 0;
    padding: 12px 14px;
    border-radius: 14px;
    border: 1px solid var(--rv-line);
    background: color-mix(in srgb, var(--rv-text) 4%, transparent);
  }
  .wall-vn.wall-vn-hero {
    grid-column: 1 / -1;
    border-color: transparent;
    background: var(--rv-accent-soft);
  }
  .wall-vn-t {
    display: flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
    color: var(--rv-muted);
    font-size: 14px;
  }
  .wall-vn-t .i {
    flex: none;
    width: 16px;
    height: 16px;
    color: var(--rv-accent-ink);
  }
  /* 1.197.0 (o CorrerIA 1.135.0): nada cortado com «…» nos desenhos próprios: o texto quebra entre as palavras */
  .wall-vn-t > span,
  .wall-vn small {
    overflow-wrap: anywhere;
  }
  .wall-vn-g {
    font-family: var(--rv-display);
    font-size: clamp(19px, calc(var(--k, 17) * 1cqi), 32px);
    font-weight: 700;
    line-height: 1.08;
    font-variant-numeric: tabular-nums;
    overflow-wrap: break-word;
    text-wrap: balance;
  }
  .wall-vn.wall-vn-hero .wall-vn-g {
    font-size: clamp(24px, calc(var(--k, 11) * 1cqi), 44px);
    color: var(--rv-accent-ink);
  }
  .wall-vn small {
    color: var(--rv-muted);
    font-size: 13.5px;
  }
  .wall-vn.atrasado .wall-vn-g {
    color: var(--rv-late);
  }
  .wall-vbar {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 12px;
  }
  .wall-vbar li {
    display: grid;
    gap: 4px;
    min-width: 0;
  }
  .wall-vb-l {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    min-width: 0;
  }
  .wall-vb-l > span {
    overflow-wrap: anywhere;
  }
  .wall-vb-l b {
    flex: none;
    font-family: var(--rv-display);
    font-size: 19px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
  }
  .wall-vbar small,
  .wall-vest small,
  .wall-va-t small,
  .wall-vl-t small,
  .wall-cover small {
    color: var(--rv-muted);
    font-size: 13.5px;
  }
  .wall-vb-t {
    position: relative;
    display: block;
    height: 10px;
    border-radius: 5px;
    overflow: hidden;
    background: color-mix(in srgb, var(--rv-text) 8%, transparent);
  }
  .wall-vb-t i {
    display: block;
    height: 100%;
    border-radius: 5px;
  }
  /* A marca de ontem (ref) */
  .wall-vb-t u {
    position: absolute;
    top: 0;
    bottom: 0;
    width: 3px;
    margin-left: -1.5px;
    border-radius: 2px;
    background: var(--rv-text);
    opacity: 0.55;
  }
  .wall-vbar li.atrasado .wall-vb-l b {
    color: var(--rv-late);
  }
  .wall-vest {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
    gap: 8px;
  }
  .wall-vest li:only-child {
    grid-column: 1 / -1; /* Um só (a Campainha, o Aspirador) na largura toda */
  }
  .wall-vest li {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
    padding: 10px 12px;
    border-radius: 12px;
    border: 1px solid var(--rv-line);
    background: color-mix(in srgb, var(--rv-text) 4%, transparent);
  }
  .wall-vest li > span,
  .wall-va-t,
  .wall-vl-t {
    display: grid;
    min-width: 0;
  }
  .wall-vest b,
  .wall-vest small,
  .wall-va-t b,
  .wall-vl-t b,
  .wall-vl-t small,
  .wall-cover small {
    overflow-wrap: anywhere;
  }
  .wall-vest b,
  .wall-va-t b,
  .wall-vl-t b {
    font-weight: 600;
  }
  .wall-vdot {
    flex: none;
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: var(--rv-accent);
    box-shadow: 0 0 0 4px var(--rv-accent-soft);
  }
  .wall-vest li.ok .wall-vdot {
    background: var(--rv-ok);
    box-shadow: 0 0 0 4px color-mix(in srgb, var(--rv-ok) 22%, transparent);
  }
  .wall-vest li.warning .wall-vdot {
    background: var(--rv-late);
    box-shadow: 0 0 0 4px color-mix(in srgb, var(--rv-late) 22%, transparent);
  }
  .wall-vest li.warning small {
    color: var(--rv-late);
  }
  .wall-slot {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  .wall-slot li {
    position: relative;
    display: grid;
    grid-template-columns: 76px 14px minmax(0, 1fr);
    column-gap: 10px;
    align-items: start;
    padding: 6px 0;
  }
  .wall-slot li::before {
    content: "";
    position: absolute;
    left: 92px;
    top: 0;
    bottom: 0;
    width: 2px;
    background: var(--rv-line);
  }
  .wall-slot li:first-child::before {
    top: 14px;
  }
  .wall-slot li:last-child::before {
    bottom: calc(100% - 14px);
  }
  .wall-slot li:only-child::before {
    display: none;
  }
  .wall-va-h {
    font-family: var(--rv-display);
    font-size: 17px;
    font-weight: 700;
    line-height: 1.3;
    color: var(--rv-accent-ink);
    text-align: right;
    overflow-wrap: anywhere;
    font-variant-numeric: tabular-nums;
  }
  .wall-va-p {
    position: relative;
    z-index: 1;
    width: 12px;
    height: 12px;
    margin: 4px 1px 0;
    box-sizing: border-box;
    border-radius: 50%;
    background: var(--rv-surface, var(--rv-bg));
    border: 3px solid var(--rv-accent);
  }
  .wall-slot li.atrasado .wall-va-p {
    border-color: var(--rv-late);
    background: var(--rv-late);
  }
  .wall-slot li.atrasado .wall-va-h {
    color: var(--rv-late);
  }
  .wall-slot li.hoje .wall-va-p {
    background: var(--rv-accent);
  }
  .wall-vlst {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 8px;
  }
  .wall-vlst li {
    display: flex;
    align-items: center;
    gap: 12px;
    min-width: 0;
    padding: 10px 12px;
    border-radius: 12px;
    border: 1px solid var(--rv-line);
    border-left: 4px solid var(--rv-line-strong, var(--rv-line));
    background: color-mix(in srgb, var(--rv-text) 4%, transparent);
  }
  .wall-vlst li.atrasado {
    border-left-color: var(--rv-late);
  }
  .wall-vlst li.hoje {
    border-left-color: var(--rv-accent);
  }
  .wall-vl-ic {
    flex: none;
    width: 38px;
    height: 38px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .wall-vl-ic .i {
    width: 20px;
    height: 20px;
  }
  .wall-vlst li.atrasado .wall-vl-ic {
    background: color-mix(in srgb, var(--rv-late) 16%, transparent);
    color: var(--rv-late-ink);
  }
  .wall-vl-t {
    flex: 1;
  }
  .wall-vlst li.atrasado .wall-vl-t small {
    color: var(--rv-late);
  }
  .wall-vl-v {
    flex: none;
    font-family: var(--rv-display);
    font-size: 18px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
  }
  .wall-covers {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(110px, 1fr));
    gap: 12px;
  }
  .wall-cover {
    display: grid;
    gap: 4px;
    align-content: start;
    min-width: 0;
  }
  .wall-vc-art {
    position: relative;
    display: grid;
    place-items: center;
    aspect-ratio: 2 / 3;
    border-radius: 12px;
    overflow: hidden;
    color: #fff;
    background: linear-gradient(150deg, var(--c), color-mix(in srgb, var(--c) 45%, #000));
  }
  .wall-vc-art .i {
    position: absolute;
    top: 8px;
    left: 8px;
    width: 18px;
    height: 18px;
    opacity: 0.85;
  }
  .wall-vc-art b {
    font-family: var(--rv-display);
    font-size: 36px;
    font-weight: 700;
    line-height: 1;
    text-shadow: 0 1px 3px rgb(0 0 0 / 0.35);
  }
  .wall-vc-n {
    font-weight: 600;
    font-size: 15px;
    line-height: 1.25;
    overflow-wrap: anywhere;
  }
  .wall-cover.hoje .wall-vc-art {
    box-shadow: 0 0 0 3px var(--rv-accent);
  }
  /* Próximo voo (cartão de embarque do CorrerIA 1.144.0) */
  .wall-flight { display: grid; gap: 10px; }
  .wall-flight-pass { position: relative; display: grid; gap: 12px; padding: 14px; border-radius: 16px; overflow: hidden;
    background: linear-gradient(155deg, color-mix(in srgb, var(--rv-accent) 12%, var(--rv-surface-2)), var(--rv-surface-2) 60%);
    border: 1px solid color-mix(in srgb, var(--rv-accent) 26%, var(--rv-line)); }
  .wall-flight.warning .wall-flight-pass { background: linear-gradient(155deg, color-mix(in srgb, var(--rv-late) 14%, var(--rv-surface-2)), var(--rv-surface-2) 62%);
    border-color: color-mix(in srgb, var(--rv-late) 36%, var(--rv-line)); }
  .wall-flight-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
  .wall-flight-code { display: inline-flex; align-items: center; gap: 6px; font-family: var(--rv-display); font-weight: 700; font-size: 15px; letter-spacing: 0.04em; color: var(--rv-text); }
  .wall-flight-code .i { width: 16px; height: 16px; color: var(--rv-accent-ink); }
  .wall-flight.warning .wall-flight-code .i { color: var(--rv-late-ink); }
  .wall-flight-note { font-style: normal; font-size: 12px; font-weight: 600; padding: 3px 8px; border-radius: 999px;
    background: color-mix(in srgb, var(--rv-text) 7%, transparent); color: var(--rv-muted); }
  .wall-flight-st { font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 999px;
    background: color-mix(in srgb, var(--rv-accent) 16%, transparent); color: var(--rv-accent-ink); }
  .wall-flight.hoje .wall-flight-st { background: color-mix(in srgb, var(--rv-ok) 14%, transparent); color: var(--rv-ok-ink); }
  .wall-flight.warning .wall-flight-st { background: color-mix(in srgb, var(--rv-late) 16%, transparent); color: var(--rv-late-ink); }
  .wall-flight-time { display: grid; gap: 2px; text-align: center; padding: 4px 0; }
  .wall-flight-time small { font-size: 13px; font-weight: 600; color: var(--rv-muted); }
  .wall-flight-time b { font-family: var(--rv-display); font-weight: 700; font-size: 28px; line-height: 1.08; color: var(--rv-accent-ink); font-variant-numeric: tabular-nums; }
  .wall-flight.warning .wall-flight-time b { color: var(--rv-late-ink); }
  .wall-flight-route { display: grid; grid-template-columns: minmax(0, 1fr) minmax(48px, 1fr) minmax(0, 1fr); align-items: center; gap: 8px; }
  .wall-flight-pt { display: grid; gap: 2px; min-width: 0; }
  .wall-flight-pt.at-right { text-align: right; }
  .wall-flight-pt b { font-family: var(--rv-display); font-weight: 700; font-size: 24px; line-height: 1; letter-spacing: 0.04em; color: var(--rv-text); }
  .wall-flight-pt span { font-size: 13px; color: var(--rv-muted); overflow-wrap: anywhere; }
  .wall-flight-pt small { font-family: var(--rv-display); font-weight: 600; font-size: 13px; color: var(--rv-accent-ink); font-variant-numeric: tabular-nums; }
  .wall-flight-track { display: flex; align-items: center; gap: 5px; color: var(--rv-accent-ink); }
  .wall-flight.warning .wall-flight-track { color: var(--rv-late); }
  .wall-flight-track i { flex: 1; height: 0; border-top: 2px dashed color-mix(in srgb, currentColor 45%, transparent); }
  .wall-flight-av { width: 18px; height: 18px; flex: none; transform: rotate(45deg); }
  .wall-flight-waiting { display: flex; align-items: center; justify-content: center; gap: 6px; padding: 8px 10px; border-radius: 10px;
    background: color-mix(in srgb, var(--rv-text) 5%, transparent); color: var(--rv-muted); font-size: 13px; text-align: center; }
  .wall-flight-waiting .i { width: 15px; height: 15px; flex: none; }
  .wall-flight-perforation { position: relative; margin: 2px -14px; border-top: 1.5px dashed color-mix(in srgb, var(--rv-text) 16%, transparent); }
  .wall-flight-perforation::before, .wall-flight-perforation::after { content: ""; position: absolute; top: -7px; width: 14px; height: 14px; border-radius: 50%;
    background: var(--rv-surface); border: 1px solid color-mix(in srgb, var(--rv-accent) 20%, var(--rv-line)); }
  .wall-flight-perforation::before { left: -7px; }
  .wall-flight-perforation::after { right: -7px; }
  .wall-flight-meta { display: grid; grid-template-columns: repeat(auto-fit, minmax(56px, 1fr)); gap: 6px; }
  .wall-flight-meta > div { display: grid; gap: 2px; min-width: 0; }
  .wall-flight-meta span { font-size: 13px; font-weight: 600; color: var(--rv-muted); }
  .wall-flight-meta b { font-family: var(--rv-display); font-weight: 700; font-size: 15px; color: var(--rv-text); font-variant-numeric: tabular-nums; }
  .wall-flight-meta > div.dest b { color: var(--rv-accent-ink); }
  .wall-flight.warning .wall-flight-meta > div.dest b { color: var(--rv-late-ink); }
  .wall-flight-next { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
  .wall-flight-next li { display: flex; align-items: center; gap: 8px; padding: 8px 10px; border-radius: 12px; background: var(--rv-surface-2); border: 1px solid var(--rv-line); min-width: 0; }
  .wall-flight-next .i { width: 15px; height: 15px; color: var(--rv-accent-ink); flex: none; }
  .wall-flight-next li.atrasado .i, .wall-flight-next li.atrasado .wall-vp-f { color: var(--rv-late); }
  .wall-vp-t { flex: 1; min-width: 0; display: grid; gap: 1px; }
  .wall-vp-t b { font-size: 13.5px; font-weight: 600; color: var(--rv-text); }
  .wall-vp-t small { font-size: 12px; color: var(--rv-muted); overflow-wrap: anywhere; }
  .wall-vp-f { flex: none; font-family: var(--rv-display); font-weight: 700; font-size: 13px; color: var(--rv-accent-ink); font-variant-numeric: tabular-nums; }
  /* The bars: the name, the bar and the value in one line */
  .wall-board-tile > .wall-board-tile-bar {
    align-items: center;
  }
  .wall-board-tile > .wall-board-tile-bar > dt {
    flex: 1.15 1 0;
  }
  .wall-board-tile-t {
    flex: 1 1 0;
    min-width: 40px;
    height: 10px;
    border-radius: 5px;
    overflow: hidden;
    background: color-mix(in srgb, var(--rv-text) 10%, var(--rv-card, transparent));
  }
  .wall-board-tile-t > span {
    display: block;
    height: 100%;
    border-radius: 5px;
  }
  .wall-board-tile.bars > div {
    border-top: 0;
  }
  .wall-nav {
    margin-left: auto;
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  .wall-nav small {
    margin-right: 4px;
  }
  .wall-nav-bt {
    width: 34px;
    height: 34px;
    border-radius: 50%;
    border: 1px solid var(--rv-line);
    background: transparent;
    color: var(--rv-text);
    display: inline-grid;
    place-items: center;
    cursor: pointer;
    padding: 0;
  }
  .wall-nav-bt svg {
    width: 18px;
    height: 18px;
  }
`;
