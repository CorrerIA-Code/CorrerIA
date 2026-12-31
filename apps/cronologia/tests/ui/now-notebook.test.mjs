// tests/ui: CronologIA: o caderno (o olá e o que falta hoje; sem nada, o carimbo EM DIA) no alto do Agora e, no computador, ao lado dele, a busca e
// o cartão Resumo. Na Tela cheia, nada disso. Os dados são de uma casa inventada (Ana, Beto).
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
const { render, text } = await import("../_lit.mjs");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { names, todayRemaining } = await import("../../frontend/src/screens/now/now-summary.js");
const { MONTHS, WEEKDAYS } = await import("../../frontend/src/helpers/util.js");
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

// 10/03/2026, 10:00 (terça)
const NOW = new Date(2026, 2, 10, 10, 0);
const home = (more = {}) => ({
  meds: [
    { key: "m1", summary: "Vitamina D", who: "Ana", state: "atrasado", taken: false, start: "2026-03-10T08:00:00" },
    { key: "m2", summary: "Ômega 3", who: "Beto", state: "tomado", taken: true, start: "2026-03-10T08:00:00" },
    { key: "m3", summary: "Colírio", who: "Ana", state: "pulado", taken: false, start: "2026-03-10T09:00:00" },
  ],
  routines: [
    { key: "r1", summary: "Regar as plantas", done: null, period: "noite" },
    { key: "r2", summary: "Varrer a varanda", done: { by: "Beto" }, period: "manha" },
  ],
  bills: [
    { key: "b1", summary: "Internet", value: 99.9, due: "2026-03-08", paid: false, overdue: true, cal: "calendar.x" },
    { key: "b2", summary: "Água", value: 50, due: "2026-03-15", paid: false, overdue: false, cal: "calendar.x" },
  ],
  maint: [],
  checks: {},
  people: [],
  caregivers: [],
  gerencia: { ligado: false, contas: [] },
  todos: {
    lists: [],
    items: [
      { key: "t1", summary: "Trocar a lâmpada", done: false, overdue: true, days: -2 },
      { key: "t2", summary: "Pagar o boleto", done: false, overdue: false, days: 0 },
      { key: "t3", summary: "Lavar o carro", done: false, overdue: false, days: 3 },
      { key: "t4", summary: "Arrumar a gaveta", done: false, undated: true },
    ],
  },
  ...more,
});

describe("1.182.0: o caderno e o Resumo do Agora", () => {
  it("hojeFalta: the doses not taken (not the skipped), the routines not done, the tasks of today or late, the bills due", async () => {
    const app = await newApp();
    app._now = NOW.getTime();
    app._home = home();
    const f = todayRemaining(app, NOW);
    assert.deepEqual(f.medsFalta.map((m) => m.key), ["m1"]);
    assert.equal(f.meds.length, 2, "the skipped dose leaves the count");
    assert.deepEqual(f.rotFalta.map((r) => r.key), ["r1"]);
    assert.deepEqual(f.todos.map((t) => t.key), ["t1", "t2"]);
    assert.deepEqual(f.contas.map((b) => b.id), ["b1"]);
    assert.equal(f.total, 5);
    assert.deepEqual(f.atrasados.map((a) => a.nome), ["Vitamina D", "Trocar a lâmpada", "Internet"]);
    // nas férias, a casa e as tarefas descansam
    app._awayNow = () => true;
    const fe = todayRemaining(app, NOW);
    assert.equal(fe.rot.length + fe.todos.length, 0);
    assert.equal(fe.total, 2);
  });

  it("the late bills of the same name come in one row, and all of them count", async () => {
    const app = await newApp();
    app._now = NOW.getTime();
    const rent = (id, due) => ({ id, descricao: "Aluguel", valor: 1000, vencimento: due, atrasada: true, pago: false });
    app._home = home({ meds: [], routines: [], bills: [], todos: { lists: [], items: [] }, gerencia: { ligado: true, contas: [rent("a", "2026-01-05"), rent("b", "2026-02-05"), rent("c", "2026-03-05")] } });
    assert.match(text(app._renderNowHero(NOW)), /3\s*para hoje, 3 atrasados\s*3 contas/);
    const late = app._summaryRows(NOW).find((l) => l.nome === "Atrasados");
    assert.deepEqual([late.valor, late.lado], ["Aluguel", "3"]);
    assert.equal(app._nowAttention(), 3, "the red number on the bar");
  });

  it("1.183.0, the tear-off calendar (the signature of the CronologIA): the month, the day, the hello, how many for today and what they are; nothing left: EM DIA", async () => {
    const app = await newApp();
    app._now = NOW.getTime();
    app._home = home();
    const v = app._renderNowHero(NOW);
    const h = render(v).html;
    assert.match(h, /<div class="calendar-leaf now-hero">/);
    assert.equal((h.match(/class="fl-ring"/g) || []).length, 2, "the two rings of a desk calendar");
    assert.equal((h.match(/class="fl-bottom/g) || []).length, 2, "the pages of the next days underneath");
    assert.doesNotMatch(h, /class="ring"|hero-card/, "not the notebook of the ResolvIA");
    // O dia da semana em frase normal («Terça»), sem as maiúsculas espaçadas
    const day = WEEKDAYS[NOW.getDay()];
    assert.match(text(v), new RegExp(`^${MONTHS[NOW.getMonth()]}\\s*${NOW.getFullYear()}\\s*${NOW.getDate()}\\s*${day[0].toUpperCase() + day.slice(1)}\\s*Bom dia`));
    assert.match(text(v), /5\s*para hoje/);
    assert.match(text(v), /1 remédio · 1 rotina · 2 tarefas · 1 conta/);
    assert.doesNotMatch(h, /class="fl-stamp"/);
    app._home = home({ meds: [], routines: [], bills: [], todos: { lists: [], items: [] } });
    const t = text(app._renderNowHero(NOW));
    assert.match(t, /Tudo\s*em dia/);
    assert.match(t, /Nada pendente hoje\. Aproveita\./);
    assert.match(render(app._renderNowHero(NOW)).html, /<div class="fl-stamp">EM DIA<\/div>/);
    // before the index arrives: nothing (it would say «em dia» for nothing)
    app._home = null;
    assert.equal(app._renderNowHero(NOW), nothing);
    assert.equal(app._renderNowSummary(NOW), nothing);
  });

  it("the Resumo: one row per subject, the late first, each one leads to its card", async () => {
    const app = await newApp();
    app._now = NOW.getTime();
    app._home = home();
    const nextItem = { summary: "Dentista", start: new Date(2026, 2, 10, 15, 0), end: new Date(2026, 2, 10, 16, 0) };
    const rows = app._summaryRows(NOW, { next: nextItem });
    assert.deepEqual(rows.map((l) => l.nome), ["Atrasados", "A seguir", "Remédios", "Rotinas", "Tarefas", "Contas"]);
    assert.deepEqual(rows.map((l) => l.lado), ["3", "15:00", "1/2", "1/2", "2", "R$ 99,90"]);
    assert.equal(rows[0].valor, "Vitamina D, Trocar a lâmpada e mais 1");
    assert.equal(rows[2].valor, "Vitamina D · Ana");
    assert.equal(rows[5].valor, "Internet · atrasada");
    assert.equal(rows[0].tom, "late");
    const v = app._renderNowSummary(NOW, { next: nextItem });
    const h = render(v).html;
    assert.match(h, /<section class="panel home-summary" id="agora-resumo">\s*<div class="chores-head sec-head ">/);
    assert.match(text(v), /^Resumo/);
    assert.equal((h.match(/class="fact-row go"/g) || []).length, 6);
    assert.match(h, /<span class="fact-value fv late">3<\/span>/);
    // the row leads to its card: opens it when closed and scrolls to it
    const seen = [];
    const head = {};
    const card = { classList: { contains: (c) => c === "folded" }, querySelector: () => head, scrollIntoView: (o) => seen.push(o) };
    Object.defineProperty(app, "renderRoot", { value: { querySelector: (s) => (s === "#remedios-hoje" ? card : null), querySelectorAll: () => [] }, configurable: true });
    const didFold = [];
    app._toggleFold = (el) => didFold.push(el);
    rows[2].ir();
    assert.deepEqual(didFold, [head]);
    assert.deepEqual(seen, [{ behavior: "smooth", block: "start" }]);
    rows[3].ir(); // #casa não está na tela: nada
    assert.equal(seen.length, 1);
    // the appointment opens
    const openItems = [];
    app._openEvent = (e) => openItems.push(e);
    rows[1].ir();
    assert.deepEqual(openItems, [nextItem]);
  });

  it("the Resumo with everything done and with nothing", async () => {
    const app = await newApp();
    app._now = NOW.getTime();
    app._home = home({
      meds: [{ key: "m2", summary: "Ômega 3", who: "", state: "tomado", taken: true }],
      routines: [{ key: "r2", summary: "Varrer a varanda", done: { by: "Beto" } }],
      bills: [{ key: "b2", summary: "Água", value: null, due: "2026-03-11", paid: false, overdue: false, cal: "calendar.x" }],
      todos: { lists: [], items: [] },
    });
    const nowEv = { summary: "Reunião", start: new Date(2026, 2, 10, 9, 30), end: new Date(2026, 2, 10, 10, 30) };
    const l = app._summaryRows(NOW, { current: nowEv });
    assert.deepEqual(l.map((x) => [x.nome, x.valor, x.lado, !!x.ir]), [
      ["Agora", "Reunião", "até 10:30", true],
      ["Remédios", "Todos tomados", "1/1", false],
      ["Rotinas", "Tudo feito hoje", "1/1", false],
      ["Contas", "Água · vence amanhã", "1", true],
    ]);
    app._home = home({ meds: [], routines: [], bills: [], todos: { lists: [], items: [] } });
    const empty = app._summaryRows(NOW);
    assert.deepEqual(empty.map((x) => [x.nome, x.valor, x.lado, x.ir]), [["Hoje", "Nada pendente", "Em dia", null]]);
    const h = render(app._renderNowSummary(NOW)).html;
    assert.match(h, /class="fact-row " role="group" tabindex="-1"/);
    assert.equal(names(["A", "B"]), "A, B");
  });

  it("the row keys: Enter leads (not while composing, not another key); a row without a card binds nothing", async () => {
    const app = await newApp();
    app._now = NOW.getTime();
    // a routine of yesterday (late), a task of today (not late) and a bill due today
    app._home = home({
      meds: [],
      routines: [{ key: "r1", summary: "Regar as plantas", done: null, yesterday: true }],
      bills: [{ key: "b3", summary: "Luz", value: 80, due: "2026-03-10", paid: false, overdue: false, cal: "calendar.x" }],
      todos: { lists: [], items: [{ key: "t2", summary: "Pagar o boleto", done: false, overdue: false, days: 0 }] },
    });
    const l = app._summaryRows(NOW);
    assert.deepEqual(l.map((x) => [x.nome, x.tom, x.valor]), [
      ["Atrasados", "late", "Regar as plantas"],
      ["Rotinas", "late", "Regar as plantas"],
      ["Tarefas", "violet", "Pagar o boleto"],
      ["Contas", "gold", "Luz · vence hoje"],
    ]);
    const trips = [];
    app._goToCard = (id) => trips.push(id);
    const r = render(app._renderNowSummary(NOW));
    const keyNames = r.fns.filter((_, i) => r.html.includes(`data-on-keydown="${i}"`));
    assert.equal(keyNames.length, 4);
    keyNames[2]({ key: "Enter", isComposing: false, keyCode: 13 });
    keyNames[2]({ key: "Enter", isComposing: true, keyCode: 229 });
    keyNames[2]({ key: "Enter", isComposing: false, keyCode: 229 });
    keyNames[2]({ key: "Escape", isComposing: false, keyCode: 27 });
    assert.deepEqual(trips, ["tarefas"]);
    // with nothing pending: the one row is a group, with no click and no keydown
    app._home = home({ meds: [], routines: [], bills: [], todos: { lists: [], items: [] } });
    const v = render(app._renderNowSummary(NOW));
    assert.equal(v.fns.length, 2);
    assert.ok(v.fns.every((f) => f === nothing), "no click and no keydown (lit binds nothing)");
  });

  it("Agora: the search in a line of its own, the notebook and the Resumo on top of the cards on the computer; the notebook alone on the phone; none in Tela cheia", async () => {
    const app = await newApp();
    app._home = home();
    app._desk = true;
    const h = render(app._renderNow()).html;
    // O Procurar em cima, e a folhinha e o Resumo, os dois primeiros da grade dos cartões
    assert.match(h, /<div class="search-line now-search">[\s\S]*?<div class="now-grid "><div class="calendar-leaf now-hero">[\s\S]*?<\/div><section class="panel home-summary" id="agora-resumo">[\s\S]*?<\/section>\s*<div class="panel meds/);
    assert.equal((h.match(/now-search/g) || []).length, 1);
    assert.doesNotMatch(h, /home-top|home-side/);
    app._desk = false;
    const c = render(app._renderNow()).html;
    assert.match(c, /<div class="calendar-leaf now-hero">/);
    assert.doesNotMatch(c, /agora-resumo|now-grid/);
    app._fullOn = () => true;
    const t = render(app._renderNow()).html;
    assert.doesNotMatch(t, /now-hero|agora-resumo/);
  });

  it("the CSS: the Resumo only on the computer, beside the notebook, as in the ResolvIA", () => {
    const css = read("frontend/src/screens/now/now-summary.js");
    assert.match(css, /\.facts \{\s+display: none;/);
    // As colunas dos cartões; Na própria grade deles, a folhinha à esquerda, o Resumo à direita e o primeiro cartão embaixo da folhinha; para a
    // altura do Resumo, quem cresce é a folha do dia
    assert.match(css, /@media \(min-width: 1000px\) \{[\s\S]*?\.now-grid > \.calendar-leaf \{\s+grid-column: 1;\s+display: flex;\s+flex-direction: column;/);
    assert.match(css, /\.now-grid > \.calendar-leaf > \.fl-leaf \{\s+flex: 1 0 auto;/);
    assert.match(css, /\.now-grid > \.panel\.home-summary \{\s+grid-column: 2;[\s\S]*?\.now-grid > \.home-summary \+ \* \{\s+grid-column: 1;/);
    assert.match(read("frontend/src/styles/styles.js"), /\.now-page > \.now-search \{\s+margin-bottom: 18px;/);
    assert.match(read("frontend/src/styles/styles.js"), /\.fact-row \{\s+display: grid;\s+grid-template-columns: 150px minmax\(0, 1fr\) auto;/);
    assert.match(css, /\.fact-row:last-child \{\s+border-bottom: 0;/);
    assert.doesNotMatch(css, /:hover/, "passing the mouse paints nothing");
    // The tear-off calendar, its own drawing (the band in the color of the app, the day in it, the perforation); the notebook of the ResolvIA is
    // gone from here
    assert.match(css, /\.fl-top \{[\s\S]*?background: var\(--rv-accent\);/);
    assert.match(css, /\.fl-num \{[\s\S]*?color: var\(--rv-accent-ink\);/);
    assert.match(css, /\.fl-leaf \{[\s\S]*?background-image: radial-gradient\(/);
    assert.doesNotMatch(read("frontend/src/styles/styles.js"), /\.hero-card|\.rings \{/);
    assert.match(read("frontend/src/styles/index.js"), /nowSummaryStyles,\s+attachmentsStyles,\s+unsafeCSS\(medInfoStyles\),\s+\];/);
  });
});
