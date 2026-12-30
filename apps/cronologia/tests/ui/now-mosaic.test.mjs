// tests/ui: CronologIA 1.155.0.
// - o Agora do computador numa grade só, em mosaico (_mosaic), com a Rotina da casa na largura toda e as rotinas em duas colunas.
// - o Tela cheia no alto, com as ações (_fullTopBtn).
// - nos Deméritos, o Procurar e o Novo demérito (.cat-new), como nos outros apps.
// - na janela do calendário, o Mostrar na agenda e o Abrir tela padrão no campo Opções; em Mais › Calendários, o Procurar.
// - o Placar em Configurações › Opções; em Recompensas, os Deméritos e o Valem pontos.
// - a seta de cada cartão que fecha a ARROW_BORDER px da borda (_arrows).
// - os Remédios na barra lateral, no lugar da seleção de calendários, com o Procurar (_sideMeds).
import { registerHooks } from "node:module";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "../_source.mjs";

registerHooks({ load: (url, ctx, next) => (url.endsWith(".woff2") ? { format: "module", source: `export default ${JSON.stringify(url)};`, shortCircuit: true } : next(url, ctx)) });
globalThis.__APP_VERSION__ = "0.0.0";
const defs = {};
globalThis.customElements = { define: (n, c) => (defs[n] = c), get: (n) => defs[n] };
globalThis.location = new URL("http://localhost:8099/");
const kept = {};
globalThis.localStorage = { getItem: (k) => (k in kept ? kept[k] : null), setItem: (k, v) => (kept[k] = String(v)), removeItem: (k) => delete kept[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [name, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[name] !== "function") history[name] = fn;
const { render, text, click, controls } = await import("../_lit.mjs");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const read = (p) => readFileSync(new URL(`../../${p}`, import.meta.url), "utf8");

async function newApp() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  return app;
}

/** Um elemento de mentira: as classes, o style e a caixa na tela. */
function box(r, cls = []) {
  const props = new Map();
  const classes = new Set(cls);
  return {
    r,
    style: { setProperty: (k, v) => props.set(k, String(v)), removeProperty: (k) => props.delete(k), getPropertyValue: (k) => props.get(k) || "" },
    classList: { add: (...c) => c.forEach((x) => classes.add(x)), remove: (...c) => c.forEach((x) => classes.delete(x)), contains: (c) => classes.has(c) },
    getBoundingClientRect: () => r,
    props,
  };
}
const rect = (left, top, width, height) => ({ left, top, width, height, right: left + width, bottom: top + height });
const rootWith = (sel, el) => ({ querySelector: (s) => (s === sel ? el : null), querySelectorAll: (s) => (s === sel ? el : []) });

describe("1.155.0: o Agora do computador em mosaico", () => {
  it("one grid with the cards in the order of the person; the Rotina da casa across, its rows in two columns", () => {
    const css = read("frontend/src/styles/styles.js");
    assert.match(css, /\.now-grid \{\s+display: grid;\s+grid-template-columns: repeat\(2, minmax\(0, 1fr\)\);\s+gap: 0 18px;/);
    assert.match(css, /\.now-grid\.mosaic \{\s+grid-auto-rows: 2px;\s+grid-auto-flow: row dense;\s+row-gap: 0;\s+align-items: stretch;/);
    assert.match(css, /\.now-grid\.mosaic > \* \{\s+margin: 0 0 18px;\s+grid-row-end: span var\(--mosaic, 1\);/);
    assert.match(css, /\.now-grid\.mosaic > \.folded \{\s+align-self: start;/);
    assert.match(css, /\.now-grid > \.panel\.chores \{\s+grid-column: 1 \/ -1;/);
    assert.match(css, /\.now-grid \.panel\.chores \{\s+display: grid;\s+grid-template-columns: repeat\(2, minmax\(0, 1fr\)\);/);
    // a linha fina em pé entre as duas colunas
    assert.match(css, /\.chore:nth-child\(odd of \.chore:not\(\.done\)\)[\s\S]{0,200}box-shadow: inset -1px 0 0 var\(--rv-line\);/);
    assert.doesNotMatch(css, /now-cols|now-main|now-side/);
  });

  it("_mosaic: each card spans its height; the last of each column stretches to the longest, a closed one never", async () => {
    const app = await newApp();
    app._desk = true;
    // duas colunas: à esquerda 100 e 300 de altura, à direita 200 (fechado, não estica) e um largo por cima
    const wide = box(rect(0, 0, 900, 50));
    const a = box(rect(0, 70, 440, 100));
    const b = box(rect(460, 70, 440, 200), ["folded"]);
    const c = box(rect(0, 190, 440, 300));
    const d = box(rect(460, 290, 440, 80));
    const g = box(rect(0, 0, 900, 600));
    g.children = [wide, a, b, c, d];
    const before = globalThis.getComputedStyle;
    globalThis.getComputedStyle = () => ({ gridTemplateColumns: "440px 440px" });
    try {
      Object.defineProperty(app, "renderRoot", { value: rootWith(".now-grid", g), configurable: true });
      app._mosaic();
      assert.ok(g.classList.contains("mosaic"));
      assert.ok(!g.classList.contains("measuring"), "measured, then released");
      assert.equal(a.props.get("--mosaic"), String(Math.ceil((100 + 18) / 2)));
      assert.equal(wide.props.get("--mosaic"), String(Math.ceil((50 + 18) / 2)));
      // a coluna da direita termina em 370 (o d), a da esquerda em 490: o d estica 60 linhas de 2 px
      assert.equal(d.props.get("--mosaic"), String(Math.ceil((80 + 18) / 2) + 60));
      assert.equal(c.props.get("--mosaic"), String(Math.ceil((300 + 18) / 2)), "the longest stays");
      assert.equal(b.props.get("--mosaic"), String(Math.ceil((200 + 18) / 2)), "a closed card is not stretched");
      // uma coluna só: nada de mosaico
      globalThis.getComputedStyle = () => ({ gridTemplateColumns: "900px" });
      app._mosaic();
      assert.ok(!g.classList.contains("mosaic"));
      assert.equal(a.props.get("--mosaic"), undefined);
      app._desk = false;
      globalThis.getComputedStyle = () => ({ gridTemplateColumns: "440px 440px" });
      app._mosaic();
      assert.ok(!g.classList.contains("mosaic"), "the phone");
    } finally {
      globalThis.getComputedStyle = before;
    }
    Object.defineProperty(app, "renderRoot", { value: rootWith("x", null), configurable: true });
    app._mosaic(); // sem a grade, nada
  });

  it("_mosaic: a later card that fits the hole before a wide one goes there (dense), and its stretch is of that stretch", async () => {
    const css = read("frontend/src/styles/styles.js");
    assert.match(css, /\.now-grid\.mosaic \{\s+grid-auto-rows: 2px;\s+grid-auto-flow: row dense;/);
    const app = await newApp();
    app._desk = true;
    // na ordem: os Remédios, a Rotina da casa (larga), os Avisos e as Tarefas; o dense pôs as Tarefas ao lado dos Remédios
    const meds = box(rect(0, 0, 440, 400));
    const routine = box(rect(0, 418, 900, 300));
    const notices = box(rect(0, 736, 440, 500));
    const tasks = box(rect(460, 0, 440, 250));
    const g = box(rect(0, 0, 900, 1300));
    g.children = [meds, routine, notices, tasks];
    const before = globalThis.getComputedStyle;
    globalThis.getComputedStyle = () => ({ gridTemplateColumns: "440px 440px" });
    try {
      Object.defineProperty(app, "renderRoot", { value: rootWith(".now-grid", g), configurable: true });
      app._mosaic();
      assert.equal(tasks.props.get("--mosaic"), String(Math.ceil((250 + 18) / 2) + 75), "the Tarefas stretch to the bottom of the Remédios");
      assert.equal(meds.props.get("--mosaic"), String(Math.ceil((400 + 18) / 2)));
      assert.equal(notices.props.get("--mosaic"), String(Math.ceil((500 + 18) / 2)), "alone under the wide one: not stretched by the Tarefas");
    } finally {
      globalThis.getComputedStyle = before;
    }
  });

  it("filaDoAgora: the order of the person, with the first group of half width right under the folhinha; one alone, across", async () => {
    const { nowQueue } = await import("../../frontend/src/screens/now/now-summary.js");
    const always = ["meds", "bills", "gavisos", "now", "day", "memoria", "home", "todos"];
    assert.deepEqual(nowQueue(always), { fila: always, solo: false }, "the order of always stays");
    assert.deepEqual(nowQueue(["home", "todos", "day", "gavisos", "meds", "memoria"]), { fila: ["day", "home", "todos", "gavisos", "meds", "memoria"], solo: false });
    assert.deepEqual(nowQueue(["gavisos", "day", "memoria", "home"]).fila, ["day", "memoria", "gavisos", "home"], "the whole group goes up: none is left alone");
    assert.deepEqual(nowQueue(["home", "meds"]), { fila: ["home", "meds"], solo: true }, "one of half width: across the page, in the order of the person");
    assert.deepEqual([nowQueue(["home"]).solo, nowQueue([])], [true, { fila: [], solo: true }]);
  });

  it("_mosaic: the folhinha grows to the height of the Resumo when nothing goes under it; a card left alone goes across the page, not in the Relatório", async () => {
    const app = await newApp();
    app._desk = true;
    const assemble = () => {
      const wallCalendar = box(rect(0, 0, 440, 270));
      const summary = box(rect(460, 0, 440, 400), ["panel", "home-summary"]);
      const routine = box(rect(0, 418, 900, 300));
      const memo = box(rect(0, 736, 440, 200));
      const tasks = box(rect(0, 954, 900, 120));
      const g = box(rect(0, 0, 900, 1100));
      g.children = [wallCalendar, summary, routine, memo, tasks];
      return { g, folhinha: wallCalendar, resumo: summary, memo };
    };
    const before = globalThis.getComputedStyle;
    globalThis.getComputedStyle = () => ({ gridTemplateColumns: "440px 440px" });
    try {
      const a = assemble();
      a.g.classList.add("solo");
      Object.defineProperty(app, "renderRoot", { value: rootWith(".now-grid", a.g), configurable: true });
      app._mosaic();
      assert.equal(a.folhinha.props.get("--mosaic"), String(Math.ceil((270 + 18) / 2) + 65), "130 px more: as tall as the Resumo, also with one card only");
      assert.equal(a.resumo.props.get("--mosaic"), String(Math.ceil((400 + 18) / 2)));
      assert.deepEqual([a.memo, a.folhinha, a.resumo].map((c) => c.classList.contains("is-wide")), [true, false, false]);
      assert.equal(a.memo.props.get("--mosaic"), String(Math.ceil((200 + 18) / 2)), "measured again in its new width");
      // (no próximo desenho, começa de novo: com companhia, volta à coluna dela)
      a.memo.r = rect(0, 0, 440, 200);
      a.memo.getBoundingClientRect = () => rect(0, 100, 440, 200);
      app._mosaic();
      assert.ok(!a.memo.classList.contains("is-wide"));
      const b = assemble();
      Object.defineProperty(app, "renderRoot", { value: rootWith(".rep-grid", b.g), configurable: true });
      app._mosaic();
      assert.ok(!b.memo.classList.contains("is-wide"), "the Relatório stays in its columns");
    } finally {
      globalThis.getComputedStyle = before;
    }
  });

  it("_mosaic: every closed card with the height of the tallest closed one; one closed alone keeps its own", async () => {
    const app = await newApp();
    app._desk = true;
    const memo = box(rect(0, 0, 440, 86), ["folded"]);
    const meds = box(rect(460, 0, 440, 104), ["folded"]);
    const isOpen = box(rect(0, 104, 440, 300));
    const g = box(rect(0, 0, 900, 600));
    g.children = [memo, meds, isOpen];
    const before = globalThis.getComputedStyle;
    globalThis.getComputedStyle = () => ({ gridTemplateColumns: "440px 440px" });
    try {
      Object.defineProperty(app, "renderRoot", { value: rootWith(".now-grid", g), configurable: true });
      app._mosaic();
      assert.equal(g.props.get("--folded-h"), "104px");
      assert.equal(memo.props.get("--mosaic"), String(Math.ceil((104 + 18) / 2)), "the low one takes the rows of the tall one");
      assert.equal(meds.props.get("--mosaic"), memo.props.get("--mosaic"));
      assert.equal(isOpen.props.get("--mosaic"), String(Math.ceil((300 + 18) / 2)), "an open one keeps its height");
      memo.classList.remove("folded");
      app._mosaic();
      assert.equal(g.props.get("--folded-h"), undefined, "one closed alone: nothing to match");
    } finally {
      globalThis.getComputedStyle = before;
    }
    const css = read("frontend/src/styles/styles.js");
    assert.match(css, /\.now-grid\.mosaic:not\(\.measuring\) > \.folded \{\s+min-height: var\(--folded-h, 0\);\s+display: flex;\s+flex-direction: column;\s+justify-content: center;/);
  });

  it("_mosaicAfter: once per frame, the mosaic and the arrows", async () => {
    const app = await newApp();
    const boards = [];
    const before = globalThis.requestAnimationFrame;
    globalThis.requestAnimationFrame = (f) => boards.push(f);
    let n = 0;
    app._mosaic = () => n++;
    app._arrows = () => n++;
    try {
      app._mosaicAfter();
      app._mosaicAfter();
      assert.equal(boards.length, 1);
      boards[0]();
      assert.equal(n, 2);
      app._mosaicAfter();
      assert.equal(boards.length, 2, "again after the frame");
    } finally {
      globalThis.requestAnimationFrame = before;
    }
  });
});

describe("1.159.0: a folha do MemorIA enche o cartão", () => {
  /** O cartão de mentira: a folha com `tudo` px de texto num lugar de `cabe` px. */
  function card(everything, fits, cls = "memo-ink") {
    const ink = box(rect(0, 0, 400, fits));
    ink.scrollHeight = everything;
    ink.clientHeight = fits;
    ink.matches = cls;
    const attrs = new Set();
    const p = {
      setAttribute: (k) => attrs.add(k),
      removeAttribute: (k) => attrs.delete(k),
      attrs,
      querySelector: (s) => (s === ".memo-ink:not(.open):not(.empty)" && cls === "memo-ink" ? ink : null),
    };
    return { p, ink };
  }

  it("_memoFill: before measuring, the 6 lines of always; after stretching, the lines that fit, or no Ver mais", async () => {
    const app = await newApp();
    const before = globalThis.getComputedStyle;
    globalThis.getComputedStyle = () => ({ lineHeight: "28px" });
    try {
      // o texto passa do lugar: 300 px de lugar são 10 linhas de 28 px
      let { p, ink } = card(900, 300);
      Object.defineProperty(app, "renderRoot", { value: rootWith(".now-grid .panel.memo", p), configurable: true });
      app._memoFill(true);
      assert.equal(ink.props.get("--memo-lines"), "10");
      assert.ok(!p.attrs.has("data-fits"), "the Ver mais stays");
      app._memoFill(false);
      assert.equal(ink.props.get("--memo-lines"), undefined, "measured with the 6 lines of always");
      // o texto inteiro cabe: o Ver mais some
      ({ p, ink } = card(250, 300));
      Object.defineProperty(app, "renderRoot", { value: rootWith(".now-grid .panel.memo", p), configurable: true });
      app._memoFill(true);
      assert.ok(p.attrs.has("data-fits"));
      assert.equal(ink.props.get("--memo-lines"), "none", "the whole text");
      app._memoFill(false);
      assert.ok(!p.attrs.has("data-fits"));
      // aberta (Ver menos) ou em branco: nada muda na folha
      ({ p, ink } = card(900, 300, "memo-ink open"));
      Object.defineProperty(app, "renderRoot", { value: rootWith(".now-grid .panel.memo", p), configurable: true });
      app._memoFill(true);
      assert.equal(ink.props.size, 0);
      // sem a linha do CSS, 28 px
      globalThis.getComputedStyle = () => ({});
      ({ p, ink } = card(900, 56));
      Object.defineProperty(app, "renderRoot", { value: rootWith(".now-grid .panel.memo", p), configurable: true });
      app._memoFill(true);
      assert.equal(ink.props.get("--memo-lines"), "2");
    } finally {
      globalThis.getComputedStyle = before;
    }
    Object.defineProperty(app, "renderRoot", { value: rootWith("x", null), configurable: true });
    app._memoFill(true); // sem o cartão, nada
  });

  it("the CSS: in the mosaic the sheet fills the card, the Ver mais at the end and gone when the text fits", () => {
    const css = read("frontend/src/screens/now/memoria-card.js");
    assert.match(css, /\.now-grid\.mosaic > \.panel\.memo \{\s+display: flex;\s+flex-direction: column;/);
    assert.match(css, /\.now-grid\.mosaic > \.panel\.memo > \.memo-pad \{\s+flex: 1 1 auto;\s+min-height: 0;/);
    assert.match(css, /\.now-grid\.mosaic > \.panel\.memo \.memo-ink \{\s+flex: 1 1 auto;\s+min-height: 0;\s+-webkit-line-clamp: var\(--memo-lines, 6\);/);
    assert.match(css, /\.now-grid\.mosaic > \.panel\.memo\[data-fits\] > \.memo-more \{\s+display: none;/);
    // o _mosaic mede com as 6 linhas e enche depois de esticar
    const app = read("frontend/src/core/cronologia-app.js");
    // O mesmo mosaico no Relatório (o _mosaicOf); a folha só no do Agora
    assert.match(app, /g\.classList\.remove\("mosaic"\);\s+if \(now\) this\._memoFill\(false\);/);
    assert.match(app, /excerpts\(\)\.forEach\(end\);\s+if \(now\) this\._memoFill\(true\);/);
    assert.match(app, /querySelector\("\.rep-grid"\);\s+if \(rel\) this\._mosaicOf\(rel, false\);/);
  });
});

describe("1.159.0: a Lista em duas colunas", () => {
  it("each day in its block; on the computer two columns with the thin line between, a day never split", async () => {
    const app = await newApp();
    const today = new Date();
    const src = new Date(today.getFullYear(), today.getMonth(), today.getDate());
    app._cursor = src;
    app._store.ensure(src, new Date(src.getTime() + 31 * 864e5));
    for (let i = 0; i < 50 && !app._store.query(src, new Date(src.getTime() + 31 * 864e5)).length; i++) await waits(20);
    const html = render(app._renderList()).html;
    assert.match(html, /class="panel agenda item-list"/);
    const days = html.split('class="agenda-day"').length - 1;
    assert.ok(days >= 2, `the preview has days ahead (${days})`);
    assert.equal(days, html.split('class="day-head').length - 1, "one day head in each block");
    const css = read("frontend/src/styles/cal-styles.js");
    // Uma grade, linha por linha
    assert.match(css, /@media \(min-width: 1000px\) \{\s+\.panel\.agenda\.item-list \{\s+position: relative;\s+display: grid;\s+grid-template-columns: repeat\(2, minmax\(0, 1fr\)\);\s+column-gap: 28px;\s+align-items: start;/);
    assert.doesNotMatch(css, /columns: 2;/, "never the columns that run top to bottom");
    assert.match(css, /\.panel\.agenda\.item-list:has\(> \.agenda-day:only-child\) \{\s+grid-template-columns: minmax\(0, 1fr\);/, "one day: the whole width");
    assert.match(css, /\.panel\.agenda\.item-list:has\(> \.agenda-day:nth-child\(2\)\)::before \{[^}]*left: 50%;\s+width: 1px;\s+background: var\(--rv-line\);/, "the thin line in the middle");
    assert.match(css, /\.panel\.agenda\.item-list > \.agenda-day:nth-child\(-n \+ 2\) > \.day-head \{\s+margin-top: 0;\s+border-top: 0;/, "the first row without the line on top");
  });
});

describe("1.155.0: a seta dos cartões que fecham", () => {
  it("_arrows: each arrow SETA_BORDA px from the right edge of its card, whatever the padding", async () => {
    const app = await newApp();
    const head = (card, end, w = 300) => Object.assign(box(rect(end - w, 0, w, 40)), { parentElement: box(card) });
    const withBreather = head(rect(0, 0, 500, 200), 482); // o cartão com 18 px de respiro
    const noBreather = head(rect(0, 0, 500, 200), 500); // o .chores, sem
    const hidden = head(rect(0, 0, 500, 200), 500, 0);
    Object.defineProperty(app, "renderRoot", { value: rootWith(".panel.fold > .fold-head", [withBreather, noBreather, hidden]), configurable: true });
    app._arrows();
    assert.equal(withBreather.props.get("--arrow-x"), "1px");
    assert.equal(noBreather.props.get("--arrow-x"), "19px");
    assert.equal(hidden.props.get("--arrow-x"), undefined);
    const css = read("frontend/src/styles/cal-styles.js");
    assert.match(css, /\.panel\.fold > \.fold-head::after \{[^}]*right: var\(--arrow-x, 0px\);/);
    assert.match(css, /padding-right: calc\(30px \+ max\(var\(--arrow-x, 0px\), 0px\)\) !important;/);
    Object.defineProperty(app, "renderRoot", { value: null, configurable: true });
    app._arrows();
  });
});

describe("1.155.0: o Tela cheia no alto", () => {
  it("in the actions of the top, on the Agora of a wide screen; not on other screens, in the Tela cheia nor inside the CorrerIA", async () => {
    const app = await newApp();
    app._wide = true;
    app._view = () => ({ name: "now" });
    let wasDone = null;
    app._setFull = (on) => (wasDone = on);
    const v = app._fullTopBtn();
    assert.match(render(v).html, /<button class="mic-top full-top"[^>]*aria-label="Tela cheia"/);
    assert.equal(text(v), "Tela cheia");
    v.values.find((x) => typeof x === "function")();
    assert.equal(wasDone, true);
    assert.match(render(app._renderTopActs()).html, /full-top/);
    app._view = () => ({ name: "calendar" });
    assert.equal(app._fullTopBtn(), nothing);
    app._view = () => ({ name: "now" });
    app._wide = false;
    assert.equal(app._fullTopBtn(), nothing);
    app._wide = true;
    app._fullOn = () => true;
    assert.equal(app._fullTopBtn(), nothing);
  });
});

describe("1.155.0: Mais › Calendários e a janela do calendário", () => {
  it("Procurar on top, with Abrir tudo in its line; nothing found says so", async () => {
    const app = await newApp();
    const row = app._renderCalendarsTab("lado");
    assert.match(render(row).html, /<div class="search-line"><div class="search-quick">/);
    app._view = () => ({ name: "more", tab: "calendarios" });
    assert.match(render(app._renderMore()).html, /<div class="search-line">[\s\S]*?<button type="button" class="fold-all-button" data-cabecas="\.panel\.fold > \.fold-head" data-escopo="\.page" data-min="1"/);
    const one = app._cals()[0];
    app._search = { cals: one.name };
    assert.match(text(app._renderCalendarsTab()), new RegExp(one.name));
    app._search = { cals: "nada assim zz" };
    assert.match(text(app._renderCalendarsTab()), /Nada com esse nome\. Tente outra palavra\. Limpar/);
  });

  it("the window: Mostrar na agenda and Abrir na tela padrão do HA inside the field Opções", async () => {
    const app = await newApp();
    app._isAdmin = () => true;
    app._openCalSheet(app._cals()[0]);
    const h = render(app._renderCalSheet()).html;
    assert.match(h, /<div class="field" data-f="opcoes">\s*<span class="flabel">Opções<\/span>\s*<div class="opt-rows">\s*<div class="row">[\s\S]*?Mostrar na agenda[\s\S]*?<button class="ha-row"[^>]*>[\s\S]*?Abrir na tela padrão do HA<\/button>\s*<\/div>\s*<\/div>/);
    const css = read("frontend/src/styles/styles.js");
    assert.match(css, /\.sheet \.opt-rows \{\s+margin-left: 26px;/);
  });
});

describe("1.155.0: o Placar nas Opções e Mais › Recompensas", () => {
  it("Configurações › Opções has the Placar (Usar recompensas)", async () => {
    const app = await newApp();
    assert.match(text(app._renderOptions()), /Placar Usar recompensas/);
    assert.match(read("frontend/src/core/routes.js"), /Deméritos e o que vale pontos\./);
  });

  it("Mais › Recompensas: the Deméritos with Procurar (the + makes the Novo demérito), then Valem pontos", async () => {
    const app = await newApp();
    const base = app._ix();
    const item = (summary, kind, points, who = "", more = {}) => ({ key: `k|${summary}|${who}`, cal: "calendar.casa", summary, kind, points, who, next: "2026-12-03", ...more });
    const catalog = [
      item("Tirar o lixo", "rotina", 5, "Beto", { next: "2026-12-02", time: "07:00" }),
      item("Lavar a louça", "rotina", 10),
      item("Lavar a louça", "rotina", 10),
      item("Trocar o filtro", "manutencao", 5, "", { next: "2026-11-28", late: true }),
      item("Sem pontos", "rotina", 0),
    ];
    // terça, 1º de dezembro de 2026
    app._now = new Date(2026, 11, 1, 10).getTime();
    app._ix = () => ({ ...base, catalog });
    app._score = () => ({ ...(base.score || {}), enabled: true, participants: ["Ana", "Beto"], entries: [] });
    let isOpen = null;
    app._openIndexItem = (c) => (isOpen = c.summary);
    const v = app._renderMoreRewards();
    const h = render(v).html;
    const t = text(v);
    assert.match(t, /^Deméritos/);
    // Com deméritos na lista, nada de Novo demérito no fim; o + da barra (o _addHere) abre a janela
    assert.ok(app._demerits().length > 0);
    assert.doesNotMatch(h, /cat-nova|Novo demérito/);
    const screen = { name: "more", tab: "recompensas" };
    assert.equal(app._addName(screen), "Novo demérito");
    app._addHere(screen);
    assert.deepEqual([app._sheet, app._form.mode, app._form.title], ["demerit", "add", ""]);
    assert.equal(app._inDemerits({ name: "more", tab: "avisos" }), false);
    assert.equal(app._addName({ name: "more", tab: "avisos" }), "Nova pessoa ou pet");
    assert.equal(app._addName({ name: "more", tab: "rotinas" }), "Nova rotina");
    assert.equal(app._addName({ name: "now" }), "Adicionar");
    // Na tela, sempre Adicionar; o nome do botão começa por ele, e o title diz o que cria
    assert.equal(app._addButtonLabel(screen), "Adicionar: novo demérito");
    assert.equal(app._addButtonLabel({ name: "more", tab: "rotinas" }), "Adicionar: nova rotina");
    assert.equal(app._addButtonLabel({ name: "now" }), "Adicionar");
    const view = app._view;
    for (const [tl, labelText] of [[screen, "Adicionar: novo demérito"], [{ name: "more", tab: "avisos" }, "Adicionar: nova pessoa ou pet"], [{ name: "routines" }, "Adicionar: nova rotina"], [{ name: "now" }, "Adicionar"], [{ name: "calendar" }, "Adicionar"]]) {
      app._view = () => tl;
      const top = render(app._renderTopActs()).html;
      const bt = top.match(/<button class="btn new-button sm"[^>]*>[\s\S]*?<\/button>/)[0];
      assert.equal(bt.split(/<[^>]+>/).join("").replace(/\s+/g, " ").trim(), "Adicionar", JSON.stringify(tl));
      assert.match(bt, new RegExp(`aria-label="${labelText}"`));
    }
    app._view = view;
    assert.match(h, /aria-label="Procurar nos deméritos e no que vale pontos"/);
    // a mais pontos primeiro; o repetido uma vez; o sem pontos fora: o quando de cada uma depois de quem
    assert.match(t, /Valem pontos Lavar a louça Rotina · qui, 3 dez \+10 Tirar o lixo Rotina · Beto · amanhã às 07:00 \+5 Trocar o filtro Manutenção · venceu há 3 dias \+5/);
    assert.doesNotMatch(t, /Sem pontos/);
    app._search = { rec: "filtro" };
    assert.match(text(app._renderWorthPoints()), /Trocar o filtro/);
    assert.doesNotMatch(text(app._renderWorthPoints()), /Lavar a louça/);
    app._search = { rec: "zz nada" };
    assert.equal(render(app._renderWorthPoints()).html.trim(), "", "nothing found: the card goes away");
    assert.match(text(app._renderMoreRewards()), /Nada com esse nome\. Tente outra palavra\. Limpar/);
    app._search = {};
    click(app._renderWorthPoints(), /Tirar o lixo/);
    assert.equal(isOpen, "Tirar o lixo", "a tap opens the item");
    app._ix = () => ({ ...base, catalog: [] });
    assert.match(text(app._renderWorthPoints()), /Nenhuma rotina vale pontos\. Escolha os pontos na ficha de cada rotina\./);
  });

  it("the placar off: says where to turn it on, and opens Configurações › Opções", async () => {
    const app = await newApp();
    app._scoreOn = () => false;
    app._score = () => ({ enabled: false });
    let wasDone = null;
    app._go = (p) => (wasDone = p);
    const v = app._renderMoreRewards();
    assert.match(text(v), /Placar desligado Ligue o Usar recompensas em Configurações › Opções\. Abrir as Opções/);
    const r = render(v);
    const bt = [...r.html.matchAll(/data-on-click="(\d+)"/g)];
    assert.ok(bt.length >= 1);
    v.values.flat(Infinity).forEach((x) => typeof x === "function" && x());
    assert.equal(wasDone, "/config/opcoes");
  });
});

describe("1.159.0: a barra lateral", () => {
  it("no Buscar, Rotinas beside Recompensas, nothing under the month; the month with the colors of the Mês", async () => {
    const app = await newApp();
    app._now = new Date(2026, 11, 3, 10, 0).getTime();
    app._cursor = new Date(2026, 11, 3);
    const ev = (summary, day) => ({ key: `k|${summary}`, cal: "calendar.casa", summary, start: new Date(2026, 11, day, 9), end: new Date(2026, 11, day, 10), allDay: false });
    const events = [ev("Feito", 1), ev("Esquecido", 2), ev("Hoje", 3), ev("Depois", 9)];
    app._events = (a, b) => events.filter((e) => e.start < b && e.end > a);
    app._checkOf = (e) => e.summary === "Feito";
    app._awayDay = (d) => d.getDate() === 9 && d.getMonth() === 11;
    app._scoreOn = () => true;
    const v = app._renderSide({ name: "now" });
    const h = render(v).html;
    assert.doesNotMatch(h, /Buscar|side-h|Remédios|Compromissos|side-search/);
    assert.deepEqual([...h.matchAll(/<span>([^<]+)<\/span><\/button>/g)].map((m) => m[1]).filter((x) => !/^\d|^IA$/.test(x)), ["Agora", "Calendário", "Rotinas", "Recompensas", "Gráficos", "Relatório", "Mais"]);
    assert.match(h, /class="sm-day  [^"]*all-done" aria-label="Terça, 1 de dezembro: 1 compromisso, tudo feito"/);
    assert.match(h, /class="sm-day  [^"]*left" aria-label="Ontem, quarta, 2 de dezembro: 1 compromisso, algo ficou para trás"/);
    assert.match(h, /class="sm-day[^"]* away [^"]*" aria-label="Quarta, 9 de dezembro \(férias\): 1 compromisso"/);
    assert.match(h, /aria-label="Hoje, quinta, 3 de dezembro: 1 compromisso" aria-pressed="false" aria-current="date"[^>]*><span class="num">3<\/span><span class="dots"><i style="background:/);
    let isOpen = null;
    app._openDay = (d) => (isOpen = d.getDate());
    click(v, /^Ontem, quarta, 2 de dezembro: 1 compromisso/);
    assert.equal(isOpen, 2);
    app._desk = true;
    assert.doesNotMatch(text(app._renderMenu()), /Rotinas Rotinas, remédios/, "the computer: Rotinas only on the sidebar");
    app._desk = false;
    assert.match(text(app._renderMenu()), /Rotinas Rotinas, remédios/);
    app._scoreOn = () => false;
    assert.equal((render(app._renderSide({ name: "now" })).html.match(/>Rotinas</g) || []).length, 1, "Recompensas off: Rotinas is the fourth tab, once");
    const css = read("frontend/src/styles/styles.js");
    assert.match(css, /@media \(min-width: 1000px\) \{\s+\.cal-page \.month \{\s+display: none;/);
    assert.match(css, /\.sm-day\.all-done:not\(\.sel\) \.num \{\s+color: var\(--rv-ok-ink\);/);
  });
});

describe("1.159.0: o mês da barra lateral com as regras do Mês", () => {
  it("green when all is done, red when something stayed behind, the vacation, the colors; the arrows and a tap", async () => {
    const app = await newApp();
    const today = new Date(2026, 11, 3, 10);
    app._now = today.getTime();
    app._cursor = new Date(2026, 11, 3);
    app._sideMonth = null;
    const ev = (d, color) => ({ summary: "Ana", start: new Date(2026, 11, d, 9), end: new Date(2026, 11, d, 10), _color: color });
    app._events = () => [ev(1, "#111"), ev(1, "#222"), ev(2, "#111"), ev(3, "#333")];
    app._colorOfEvent = (e) => ({ fill: e._color });
    app._dayState = (list, d) => (!list.length ? "" : d.getDate() === 1 ? "all-done" : d.getDate() === 2 ? "left" : "");
    app._awayDay = (d) => d.getDate() === 10 && d.getMonth() === 11;
    const h = render(app._renderSideMonth({ name: "calendar" })).html;
    assert.match(h, /class="sm-day[^"]*all-done"[^>]*aria-label="[^"]*: 2 compromissos, tudo feito"/);
    assert.match(h, /class="sm-day[^"]*left"[^>]*aria-label="[^"]*: 1 compromisso, algo ficou para trás"/);
    assert.match(h, /class="sm-day[^"]*away[^"]*"[^>]*aria-label="[^"]*\(férias\): 0 compromissos"/);
    assert.match(h, /class="sm-day[^"]*today[^"]*sel/, "today, chosen in the Calendário");
    assert.match(h, /<i style="background:#111"><\/i><i style="background:#222"><\/i>/);
    assert.doesNotMatch(render(app._renderSideMonth({ name: "now" })).html, /\bsel\b/, "no chosen day outside the Calendário");
    const v = app._renderSideMonth({ name: "now" });
    click(v, "Próximo mês");
    assert.equal(app._sideMonth.getMonth(), 0);
    assert.match(text(app._renderSideMonth({ name: "now" })), /Janeiro 2027/, "another year says the year");
    click(app._renderSideMonth({ name: "now" }), "Mês anterior");
    assert.equal(app._sideMonth.getMonth(), 11);
    let isOpen = null;
    app._openDay = (d) => (isOpen = d);
    const days = controls(app._renderSideMonth({ name: "now" })).filter((c) => /sm-day/.test(c.attrs));
    days.find((c) => /today/.test(c.attrs)).on.click({});
    assert.equal(isOpen.getDate(), 3);
    assert.equal(app._sideMonth, null, "the tap goes back to the month of the Calendário");
  });

  it("Hoje only away from today: another month on view or another day chosen; it goes back to today", async () => {
    const app = await newApp();
    const today = new Date(2026, 11, 3, 10);
    app._now = today.getTime();
    app._cursor = new Date(2026, 11, 3);
    app._sideMonth = null;
    const has = () => /Voltar para hoje/.test(render(app._renderSideMonth({ name: "calendar" })).html);
    assert.equal(has(), false, "today on view: no Hoje");
    click(app._renderSideMonth({ name: "calendar" }), "Próximo mês");
    assert.equal(has(), true, "another month");
    click(app._renderSideMonth({ name: "calendar" }), "Voltar para hoje");
    assert.equal(app._sideMonth, null);
    assert.equal(has(), false);
    app._cursor = new Date(2026, 11, 20);
    assert.equal(has(), true, "another day of this month");
    click(app._renderSideMonth({ name: "calendar" }), "Voltar para hoje");
    assert.deepEqual(app._cursor, new Date(2026, 11, 3), "the Calendário back to today");
    app._cursor = new Date(2027, 1, 12);
    assert.match(text(app._renderSideMonth({ name: "now" })), /Fevereiro 2027 Hoje/, "the Hoje after the name of the month");
    const css = read("frontend/src/styles/styles.js");
    assert.match(css, /\.sm-today \{[^}]*background: none;[^}]*color: var\(--rv-accent-ink\);/);
  });
});

describe("1.160.0: a lista do dia do Mês em duas colunas", () => {
  it("the rows of the day go in .mes-linhas; from 1000 px, two columns with the line between them", async () => {
    const app = await newApp();
    const today = new Date(2026, 11, 3, 10);
    app._now = today.getTime();
    app._cursor = new Date(2026, 11, 3);
    app._search = {};
    app._events = () => [{ summary: "Ana no dentista", start: new Date(2026, 11, 3, 9), end: new Date(2026, 11, 3, 10), cal: "calendar.casa" }];
    const real = app._renderDayRows.bind(app);
    let request = null;
    app._renderDayRows = (l, d, op) => ((request = op), "LINHAS");
    assert.match(render(app._renderMonth()).html, /<div class="panel agenda day-panel">[\s\S]*<div class="month-lines" data-results>LINHAS<\/div>/);
    assert.deepEqual(request, { grupos: true });
    app._renderDayRows = real;
    app._events = () => [];
    assert.doesNotMatch(render(app._renderMonth()).html, /month-lines/, "nothing on the day: no list");
    // os compromissos e o resto, cada parte num .day-group (na ordem: da esquerda para a direita, linha por linha)
    const ev = (h, kind) => ({ summary: `Ana ${h}`, start: new Date(2026, 11, 3, h), end: new Date(2026, 11, 3, h + 1), cal: "calendar.casa", kind });
    app._rowDone = () => false;
    app._partPickFor = () => nothing;
    app._renderRow = (e) => `[${e.summary}]`;
    const h = render(app._renderDayRows([ev(9), ev(11), ev(8, { kind: "rotina" })], new Date(2026, 11, 3), { grupos: true })).html;
    assert.match(h, /^(<!---->)*<div class="day-group">(<!---->)*\[Ana 9\](<!---->)*\[Ana 11\](<!---->)*<\/div>[\s\S]*<div class="day-sep ">Rotinas, tarefas e lembretes<\/div>[\s\S]*<div class="day-group">(<!---->)*\[Ana 8\]/);
    assert.doesNotMatch(render(app._renderDayRows([ev(9)], new Date(2026, 11, 3))).html, /day-group/, "the Lista and the others: no groups");
    const css = read("frontend/src/styles/cal-styles.js");
    const block = css.slice(css.indexOf("@media (min-width: 1000px) {", css.indexOf(".panel.agenda.item-list > .agenda-day:first-child")));
    assert.match(block, /^@media \(min-width: 1000px\) \{[\s\S]*?\.month-lines > \.day-group \{\s+position: relative;\s+display: grid;\s+grid-template-columns: repeat\(2, minmax\(0, 1fr\)\);\s+column-gap: 28px;/);
    assert.match(block, /\.month-lines > \.day-group:has\(> :nth-child\(2\)\)::before \{[^}]*left: 50%;\s+width: 1px;\s+background: var\(--rv-line\);/);
  });
});

describe("1.209.5: no fim da página, a folga fica enquanto o título está preso", () => {
  it("_trimSlack não tira a folga com o título preso; passado o 1 s, o _noSkip solta e tira o que ficou abaixo da tela", async () => {
    const app = await newApp();
    const st = {};
    const p = { scrollHeight: 2000, clientHeight: 900, scrollTop: 830, _folgaBase: 10, _folgaPx: 270,
      style: { set paddingBottom(v) { st.pb = v; }, get paddingBottom() { return st.pb || ""; }, removeProperty: () => (st.pb = "") } };
    app._folgaEm = p;
    const el = { isConnected: true, getBoundingClientRect: () => ({ top: 416 }), parentElement: null };
    app._segura = { el, y0: 416, ate: performance.now() + 1000 };
    app._trimSlack();
    assert.equal(p._folgaPx, 270, "preso: a folga fica, mesmo com 270 px abaixo da tela");
    app._segura.ate = performance.now() - 1;
    app._noSkip();
    assert.equal(app._segura, null, "passou o 1 s: o título solto");
    assert.deepEqual([p._folgaPx, app._folgaEm, st.pb], [0, null, ""], "e a folga que ficou abaixo da tela sai");
  });
});
