// Os cartões do painel, por assunto.
import { css } from "../../vendor/lit-all.min.js";

export const panelCardsStyles = css`
  /* The own design of each ready quadro (vis), the same as the Gráficos of the CorrerIA */
  .pn-vh {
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
  .pn-vh > span {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }
  .pn-vh b {
    font-family: var(--rv-display);
    font-size: 26px;
    font-weight: 700;
    line-height: 1.1;
    color: var(--rv-accent-ink);
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
  .pn-vh .i {
    width: 18px;
    height: 18px;
    color: var(--rv-accent-ink);
  }
  .pn-vh.so {
    margin: 0;
  }
  /* 1.197.0 (o CorrerIA 1.135.0): o resumo sozinho que diz que está tudo bem (Tudo certo, todas acima de 20%), em verde */
  .pn-vh.so:not(.alerta) {
    background: color-mix(in srgb, var(--rv-ok, #1f9d63) 14%, transparent);
  }
  .pn-vh.so:not(.alerta) b,
  .pn-vh.so:not(.alerta) .i {
    color: var(--rv-ok-ink);
  }
  .pn-vh.alerta {
    background: var(--rv-late-soft, color-mix(in srgb, var(--rv-late) 14%, transparent));
  }
  .pn-vh.alerta b,
  .pn-vh.alerta .i {
    color: var(--rv-late);
  }
  .pn-vnum {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 10px;
  }
  .pn-vn {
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
  .pn-vn.pn-vn-hero {
    grid-column: 1 / -1;
    border-color: transparent;
    background: var(--rv-accent-soft);
  }
  .pn-vn-t {
    display: flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
    color: var(--rv-muted);
    font-size: 14px;
  }
  .pn-vn-t .i {
    flex: none;
    width: 16px;
    height: 16px;
    color: var(--rv-accent-ink);
  }
  /* 1.197.0 (o CorrerIA 1.135.0): nada cortado com «…» nos desenhos próprios: o texto quebra entre as palavras */
  .pn-vn-t > span,
  .pn-vn small {
    overflow-wrap: anywhere;
  }
  .pn-vn-g {
    font-family: var(--rv-display);
    font-size: clamp(19px, calc(var(--k, 17) * 1cqi), 32px);
    font-weight: 700;
    line-height: 1.08;
    font-variant-numeric: tabular-nums;
    overflow-wrap: break-word;
    text-wrap: balance;
  }
  .pn-vn.pn-vn-hero .pn-vn-g {
    font-size: clamp(24px, calc(var(--k, 11) * 1cqi), 44px);
    color: var(--rv-accent-ink);
  }
  .pn-vn small {
    color: var(--rv-muted);
    font-size: 13.5px;
  }
  .pn-vn.atrasado .pn-vn-g {
    color: var(--rv-late);
  }
  .pn-vbar {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 12px;
  }
  .pn-vbar li {
    display: grid;
    gap: 4px;
    min-width: 0;
  }
  .pn-vb-l {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    min-width: 0;
  }
  .pn-vb-l > span {
    overflow-wrap: anywhere;
  }
  .pn-vb-l b {
    flex: none;
    font-family: var(--rv-display);
    font-size: 19px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
  }
  .pn-vbar small,
  .pn-vest small,
  .pn-va-t small,
  .pn-vl-t small,
  .pn-vcapa small {
    color: var(--rv-muted);
    font-size: 13.5px;
  }
  .pn-vb-t {
    position: relative;
    display: block;
    height: 10px;
    border-radius: 5px;
    overflow: hidden;
    background: color-mix(in srgb, var(--rv-text) 8%, transparent);
  }
  .pn-vb-t i {
    display: block;
    height: 100%;
    border-radius: 5px;
  }
  /* A marca de ontem (ref) */
  .pn-vb-t u {
    position: absolute;
    top: 0;
    bottom: 0;
    width: 3px;
    margin-left: -1.5px;
    border-radius: 2px;
    background: var(--rv-text);
    opacity: 0.55;
  }
  .pn-vbar li.atrasado .pn-vb-l b {
    color: var(--rv-late);
  }
  .pn-vest {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
    gap: 8px;
  }
  .pn-vest li:only-child {
    grid-column: 1 / -1; /* Um só (a Campainha, o Aspirador) na largura toda */
  }
  .pn-vest li {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
    padding: 10px 12px;
    border-radius: 12px;
    border: 1px solid var(--rv-line);
    background: color-mix(in srgb, var(--rv-text) 4%, transparent);
  }
  .pn-vest li > span,
  .pn-va-t,
  .pn-vl-t {
    display: grid;
    min-width: 0;
  }
  .pn-vest b,
  .pn-vest small,
  .pn-va-t b,
  .pn-vl-t b,
  .pn-vl-t small,
  .pn-vcapa small {
    overflow-wrap: anywhere;
  }
  .pn-vest b,
  .pn-va-t b,
  .pn-vl-t b {
    font-weight: 600;
  }
  .pn-vdot {
    flex: none;
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: var(--rv-accent);
    box-shadow: 0 0 0 4px var(--rv-accent-soft);
  }
  .pn-vest li.ok .pn-vdot {
    background: var(--rv-ok, #1f9d63);
    box-shadow: 0 0 0 4px color-mix(in srgb, var(--rv-ok, #1f9d63) 22%, transparent);
  }
  .pn-vest li.alerta .pn-vdot {
    background: var(--rv-late);
    box-shadow: 0 0 0 4px color-mix(in srgb, var(--rv-late) 22%, transparent);
  }
  .pn-vest li.alerta small {
    color: var(--rv-late);
  }
  .pn-vag {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  .pn-vag li {
    position: relative;
    display: grid;
    grid-template-columns: 76px 14px minmax(0, 1fr);
    column-gap: 10px;
    align-items: start;
    padding: 6px 0;
  }
  .pn-vag li::before {
    content: "";
    position: absolute;
    left: 92px;
    top: 0;
    bottom: 0;
    width: 2px;
    background: var(--rv-line);
  }
  .pn-vag li:first-child::before {
    top: 14px;
  }
  .pn-vag li:last-child::before {
    bottom: calc(100% - 14px);
  }
  .pn-vag li:only-child::before {
    display: none;
  }
  .pn-va-h {
    font-family: var(--rv-display);
    font-size: 17px;
    font-weight: 700;
    line-height: 1.3;
    color: var(--rv-accent-ink);
    text-align: right;
    overflow-wrap: anywhere;
    font-variant-numeric: tabular-nums;
  }
  .pn-va-p {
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
  .pn-vag li.atrasado .pn-va-p {
    border-color: var(--rv-late);
    background: var(--rv-late);
  }
  .pn-vag li.atrasado .pn-va-h {
    color: var(--rv-late);
  }
  .pn-vag li.hoje .pn-va-p {
    background: var(--rv-accent);
  }
  .pn-vlst {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 8px;
  }
  .pn-vlst li {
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
  .pn-vlst li.atrasado {
    border-left-color: var(--rv-late);
  }
  .pn-vlst li.hoje {
    border-left-color: var(--rv-accent);
  }
  .pn-vl-ic {
    flex: none;
    width: 38px;
    height: 38px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .pn-vl-ic .i {
    width: 20px;
    height: 20px;
  }
  .pn-vlst li.atrasado .pn-vl-ic {
    background: color-mix(in srgb, var(--rv-late) 16%, transparent);
    color: var(--rv-late);
  }
  .pn-vl-t {
    flex: 1;
  }
  .pn-vlst li.atrasado .pn-vl-t small {
    color: var(--rv-late);
  }
  .pn-vl-v {
    flex: none;
    font-family: var(--rv-display);
    font-size: 18px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
  }
  .pn-vcapas {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(110px, 1fr));
    gap: 12px;
  }
  .pn-vcapa {
    display: grid;
    gap: 4px;
    align-content: start;
    min-width: 0;
  }
  .pn-vc-arte {
    position: relative;
    display: grid;
    place-items: center;
    aspect-ratio: 2 / 3;
    border-radius: 12px;
    overflow: hidden;
    color: #fff;
    background: linear-gradient(150deg, var(--c), color-mix(in srgb, var(--c) 45%, #000));
  }
  .pn-vc-arte .i {
    position: absolute;
    top: 8px;
    left: 8px;
    width: 18px;
    height: 18px;
    opacity: 0.85;
  }
  .pn-vc-arte b {
    font-family: var(--rv-display);
    font-size: 36px;
    font-weight: 700;
    line-height: 1;
    text-shadow: 0 1px 3px rgb(0 0 0 / 0.35);
  }
  .pn-vc-n {
    font-weight: 600;
    font-size: 15px;
    line-height: 1.25;
    overflow-wrap: anywhere;
  }
  .pn-vcapa.hoje .pn-vc-arte {
    box-shadow: 0 0 0 3px var(--rv-accent);
  }
  /* Próximo voo (cartão de embarque do CorrerIA 1.144.0) */
  .pn-voo { display: grid; gap: 10px; }
  .pn-voo-pass { position: relative; display: grid; gap: 12px; padding: 14px; border-radius: 16px; overflow: hidden;
    background: linear-gradient(155deg, color-mix(in srgb, var(--rv-accent) 12%, var(--rv-surface-2)), var(--rv-surface-2) 60%);
    border: 1px solid color-mix(in srgb, var(--rv-accent) 26%, var(--rv-line)); }
  .pn-voo.alerta .pn-voo-pass { background: linear-gradient(155deg, color-mix(in srgb, var(--rv-late) 14%, var(--rv-surface-2)), var(--rv-surface-2) 62%);
    border-color: color-mix(in srgb, var(--rv-late) 36%, var(--rv-line)); }
  .pn-voo-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
  .pn-voo-cod { display: inline-flex; align-items: center; gap: 6px; font-family: var(--rv-display); font-weight: 700; font-size: 15px; letter-spacing: 0.04em; color: var(--rv-text); }
  .pn-voo-cod .i { width: 16px; height: 16px; color: var(--rv-accent-ink); }
  .pn-voo.alerta .pn-voo-cod .i { color: var(--rv-late); }
  .pn-voo-nota { font-style: normal; font-size: 12px; font-weight: 600; padding: 3px 8px; border-radius: 999px;
    background: color-mix(in srgb, var(--rv-text) 7%, transparent); color: var(--rv-muted); }
  .pn-voo-st { font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 999px;
    background: color-mix(in srgb, var(--rv-accent) 16%, transparent); color: var(--rv-accent-ink); }
  .pn-voo.hoje .pn-voo-st { background: color-mix(in srgb, var(--rv-ok) 14%, transparent); color: var(--rv-ok-ink); }
  .pn-voo.alerta .pn-voo-st { background: color-mix(in srgb, var(--rv-late) 16%, transparent); color: var(--rv-late); }
  .pn-voo-tempo { display: grid; gap: 2px; text-align: center; padding: 4px 0; }
  .pn-voo-tempo small { font-size: 12px; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase; color: var(--rv-muted); }
  .pn-voo-tempo b { font-family: var(--rv-display); font-weight: 700; font-size: 28px; line-height: 1.08; color: var(--rv-accent-ink); font-variant-numeric: tabular-nums; }
  .pn-voo.alerta .pn-voo-tempo b { color: var(--rv-late); }
  .pn-voo-rota { display: grid; grid-template-columns: minmax(0, 1fr) minmax(48px, 1fr) minmax(0, 1fr); align-items: center; gap: 8px; }
  .pn-voo-pt { display: grid; gap: 2px; min-width: 0; }
  .pn-voo-pt.dir { text-align: right; }
  .pn-voo-pt b { font-family: var(--rv-display); font-weight: 700; font-size: 24px; line-height: 1; letter-spacing: 0.04em; color: var(--rv-text); }
  .pn-voo-pt span { font-size: 12.5px; color: var(--rv-muted); overflow-wrap: anywhere; }
  .pn-voo-pt small { font-family: var(--rv-display); font-weight: 600; font-size: 13px; color: var(--rv-accent-ink); font-variant-numeric: tabular-nums; }
  .pn-voo-trilha { display: flex; align-items: center; gap: 5px; color: var(--rv-accent-ink); }
  .pn-voo.alerta .pn-voo-trilha { color: var(--rv-late); }
  .pn-voo-trilha i { flex: 1; height: 0; border-top: 2px dashed color-mix(in srgb, currentColor 45%, transparent); }
  .pn-voo-av { width: 18px; height: 18px; flex: none; transform: rotate(45deg); }
  .pn-voo-aguarda { display: flex; align-items: center; justify-content: center; gap: 6px; padding: 8px 10px; border-radius: 10px;
    background: color-mix(in srgb, var(--rv-text) 5%, transparent); color: var(--rv-muted); font-size: 12.5px; text-align: center; }
  .pn-voo-aguarda .i { width: 15px; height: 15px; flex: none; }
  .pn-voo-perf { position: relative; margin: 2px -14px; border-top: 1.5px dashed color-mix(in srgb, var(--rv-text) 16%, transparent); }
  .pn-voo-perf::before, .pn-voo-perf::after { content: ""; position: absolute; top: -7px; width: 14px; height: 14px; border-radius: 50%;
    background: var(--rv-surface); border: 1px solid color-mix(in srgb, var(--rv-accent) 20%, var(--rv-line)); }
  .pn-voo-perf::before { left: -7px; }
  .pn-voo-perf::after { right: -7px; }
  .pn-voo-meta { display: grid; grid-template-columns: repeat(auto-fit, minmax(56px, 1fr)); gap: 6px; }
  .pn-voo-meta > div { display: grid; gap: 2px; min-width: 0; }
  .pn-voo-meta span { font-size: 12px; font-weight: 600; letter-spacing: 0.05em; text-transform: uppercase; color: var(--rv-muted); }
  .pn-voo-meta b { font-family: var(--rv-display); font-weight: 700; font-size: 15px; color: var(--rv-text); font-variant-numeric: tabular-nums; }
  .pn-voo-meta > div.dest b { color: var(--rv-accent-ink); }
  .pn-voo.alerta .pn-voo-meta > div.dest b { color: var(--rv-late); }
  .pn-voo-prox { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
  .pn-voo-prox li { display: flex; align-items: center; gap: 8px; padding: 8px 10px; border-radius: 12px; background: var(--rv-surface-2); border: 1px solid var(--rv-line); min-width: 0; }
  .pn-voo-prox .i { width: 15px; height: 15px; color: var(--rv-accent-ink); flex: none; }
  .pn-voo-prox li.atrasado .i, .pn-voo-prox li.atrasado .pn-vp-f { color: var(--rv-late); }
  .pn-vp-t { flex: 1; min-width: 0; display: grid; gap: 1px; }
  .pn-vp-t b { font-size: 13.5px; font-weight: 600; color: var(--rv-text); }
  .pn-vp-t small { font-size: 12px; color: var(--rv-muted); overflow-wrap: anywhere; }
  .pn-vp-f { flex: none; font-family: var(--rv-display); font-weight: 700; font-size: 13px; color: var(--rv-accent-ink); font-variant-numeric: tabular-nums; }
  /* The bars (option 2 of the owner): the name, the bar and the value in one line */
  .pn-qd > .pn-qd-bar {
    align-items: center;
  }
  .pn-qd > .pn-qd-bar > dt {
    flex: 1.15 1 0;
  }
  .pn-qd-t {
    flex: 1 1 0;
    min-width: 40px;
    height: 10px;
    border-radius: 5px;
    overflow: hidden;
    background: color-mix(in srgb, var(--rv-text) 10%, var(--rv-card, transparent));
  }
  .pn-qd-t > span {
    display: block;
    height: 100%;
    border-radius: 5px;
  }
  .pn-qd.barras > div {
    border-top: 0;
  }
  .pn-nav {
    margin-left: auto;
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  .pn-nav small {
    margin-right: 4px;
  }
  .pn-nav-bt {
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
  .pn-nav-bt svg {
    width: 18px;
    height: 18px;
  }
`;
