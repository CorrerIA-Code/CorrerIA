// tests/ui: o que o app faz depois de desenhar (o updated, no app inteiro com a MockApi da prévia): o foco no campo do
// Buscar (com o cursor no fim), a semana do Calendário rolada até a hora de agora (no dia de hoje) ou até as 7, a aba das
// Configurações à vista na barra de abas, e o que cada aba lê ao abrir (Integrações: a IA, o uso e a MemorIA; Dados: os
// backups). E o A seguir com vários compromissos na mesma hora (um por linha, cada um com até quando e o calendário).
import { registerHooks } from "node:module";
import { describe, it } from "node:test";
import assert from "node:assert/strict";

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
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));

async function open() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  assert.equal(app._ready, true, app._bootError || "the app opened");
  return app;
}

/** The app with a page that has the elements asked for (the others: none). */
async function withPage(els) {
  const app = await open();
  Object.defineProperty(app, "renderRoot", { value: { querySelector: (s) => els[s] || null, querySelectorAll: () => [] }, configurable: true });
  app.toggleAttribute = () => {};
  app.setAttribute = () => {};
  app.removeAttribute = () => {};
  return app;
}

describe("after drawing", () => {
  it("the field of the Buscar gets the focus with the cursor at the end, once; one that refuses the cursor too", async () => {
    const field = { value: "dent", focos: 0, focus() { this.focos++; }, setSelectionRange(a, b) { this.sel = [a, b]; } };
    const app = await withPage({ "input[data-q='buscar']": field });
    app._focusSearch = true;
    app.updated(new Map());
    app.updated(new Map());
    assert.equal(field.focos, 1);
    assert.deepEqual(field.sel, [4, 4]);
    field.setSelectionRange = () => { throw new Error("type=search"); };
    app._focusSearch = true;
    app.updated(new Map());
    assert.equal(app._focusSearch, false);
  });

  it("the week of the Calendário scrolls to an hour before now on today, else to 7:00; no grid yet: it waits", async () => {
    const grid = { scrollTop: 0 };
    const app = await withPage({});
    app._scrollWeek = true;
    app.updated(new Map());
    assert.equal(app._scrollWeek, true, "no grid yet");
    Object.defineProperty(app, "renderRoot", { value: { querySelector: (s) => (s === ".tgrid-scroll" ? grid : null), querySelectorAll: () => [] }, configurable: true });
    app._path = "/calendario";
    app._cursor = new Date(2020, 0, 1);
    app.updated(new Map());
    assert.equal(app._scrollWeek, false);
    const seven = grid.scrollTop;
    assert.ok(seven > 0, "another day: 7:00");
    app._cursor = new Date();
    app._scrollWeek = true;
    app.updated(new Map());
    assert.equal(grid.scrollTop, (seven / 7) * Math.max(0, new Date().getHours() - 1), "today: an hour before now");
  });

  it("Configurações: the open tab comes into sight; Integrações reads the AI, the use and the MemorIA; Dados the backups", async () => {
    const on = { offsetLeft: 500, offsetWidth: 100 };
    const bar = { scrollLeft: 0, clientWidth: 300, querySelector: () => on };
    const app = await withPage({ ".more-tabs": bar });
    const readSet = [];
    app._refreshAi = (f) => readSet.push(["ia", f]);
    app._loadUsage = () => readSet.push(["uso"]);
    app._loadMemoria = () => readSet.push(["memoria"]);
    app._loadBackups = () => readSet.push(["backups"]);
    app._memoriaOn = () => true;
    app._path = "/config/integracoes";
    app.updated(new Map([["_path", ""]]));
    assert.equal(bar.scrollLeft, 308, "the tab at the right comes in");
    on.offsetLeft = 100;
    app._path = "/config/dados";
    app.updated(new Map([["_path", ""]]));
    assert.equal(bar.scrollLeft, 92, "the tab at the left comes in");
    on.offsetLeft = 150;
    app.updated(new Map([["_path", ""]]));
    assert.equal(bar.scrollLeft, 92, "in sight: stays");
    app._memoriaOn = () => false;
    app._path = "/config/integracoes";
    app.updated(new Map([["_path", ""]]));
    assert.deepEqual(readSet, [["ia", false], ["uso"], ["memoria"], ["backups"], ["backups"], ["ia", false], ["uso"]]);
  });

  it("o Calendário em hoje segue para o novo hoje quando o dia vira; em outro dia, fica onde a pessoa pôs", async (t) => {
    t.mock.timers.enable({ apis: ["Date"], now: new Date(2026, 11, 31, 22).getTime() });
    const app = await withPage({});
    app._path = "/calendario";
    const back = (when) => {
      t.mock.timers.setTime(when.getTime());
      Object.defineProperty(document, "visibilityState", { value: "visible", configurable: true });
      app._onVisible();
    };
    back(new Date(2026, 11, 31, 23));
    assert.deepEqual(app._cursor, new Date(2026, 11, 31));
    back(new Date(2027, 0, 1, 7));
    assert.deepEqual(app._cursor, new Date(2027, 0, 1));
    app._addHere(app._view());
    assert.equal(app._form.date, "2027-01-01", "o Adicionar é no dia de hoje");
    app._closeSheet();
    app._cursor = new Date(2027, 1, 14);
    back(new Date(2027, 0, 2, 7));
    assert.deepEqual(app._cursor, new Date(2027, 1, 14));
  });

  it("os Gráficos e o Relatório pedem os números de novo ao voltar para a tela e quando o dia vira", async (t) => {
    t.mock.timers.enable({ apis: ["Date"], now: new Date(2026, 11, 31, 23, 50).getTime() });
    const app = await withPage({});
    const asked = [];
    const numbers = {
      periodo: { startYmd: "2026-12-01", startBr: "01/12/2026", endBr: "31/12/2026", dias: 31, semana: 1 },
      notas: [], remedios: [], rotinas: [], compromissos: [], compromissosTotal: 0, pontos: [],
      resumo: { total: 1, mediaDia: 0.1, eventos: 1, eventosRealizados: 1, eventosPct: 100, rotinasTotal: 0, rotinasFeitas: 0, rotinasPct: 0, remediosTotal: 0, remediosTomados: 0, remediosPct: 0, pontosTotal: 0 },
    };
    app.api.reportData = async (qs) => (asked.push(qs), numbers);
    for (const [path, kind, title] of [["/graficos", "graf", "Gráficos"], ["/relatorio", "rel", "Relatório"]]) {
      t.mock.timers.setTime(new Date(2026, 11, 31, 23, 50).getTime());
      app._now = Date.now();
      asked.length = 0;
      const draw = async (before) => {
        app.updated(new Map(before === undefined ? [] : [["_path", before]]));
        assert.match(text(app.render()), new RegExp(title));
        for (let i = 0; i < 100 && app[`_${kind}Busy`]; i++) await waits(10);
      };
      app._path = path;
      await draw("");
      await draw();
      assert.equal(asked.length, 1, `${kind}: na tela, não pede sem parar`);
      app._path = "";
      app.updated(new Map([["_path", path]]));
      app._path = path;
      await draw("");
      assert.equal(asked.length, 2, `${kind}: ao voltar`);
      t.mock.timers.setTime(new Date(2027, 0, 1, 0, 1).getTime());
      app._now = Date.now();
      await draw();
      await draw();
      assert.equal(asked.length, 3, `${kind}: no dia seguinte, uma vez`);
    }
    assert.match(text(app.render()), /01\/01\/2027 às 00:01/, "a hora do Relatório é a dos números dele");
    t.mock.timers.setTime(new Date(2027, 0, 1, 9, 30).getTime());
    app._now = Date.now();
    assert.match(text(app.render()), /01\/01\/2027 às 00:01/);
  });

  it("A seguir with several at the same time: the time once, each one on its line", async () => {
    const app = await open();
    const s = new Date(2026, 10, 17, 18, 0);
    const itemList = [
      { summary: "Treino", cal: "calendar.casa", start: s, end: new Date(2026, 10, 17, 19, 30), location: "Clube" },
      { summary: "Dentista", cal: "calendar.nada", start: s, end: new Date(2026, 10, 17, 19, 0) },
    ];
    app._cal = (id) => (id === "calendar.casa" ? { name: "Casa" } : null);
    app._clock = () => "";
    const t = text(app._ticketMany(itemList, { label: "A seguir", pill: "em 40 min", now: new Date(2026, 10, 17, 17, 20) })).replace(/\s+/g, " ");
    assert.match(t, /A seguir em 40 min 2 compromissos 18:00 · hoje/);
    assert.match(t, /Treino até 19:30 · Casa · Clube/);
    assert.match(t, /Dentista até 19:00/);
    assert.match(render(app._ticketMany(itemList, { label: "A seguir", pill: "", now: s })).html, /aria-label="A seguir: 2 compromissos às 18:00"/);
  });
});

describe("inside the CorrerIA, after drawing; a calendar that changes; Agora with something going on", () => {
  it("the Placar and the fixed blocks are told to the page around only when they change", async () => {
    const app = await withPage({});
    const spokenList = [];
    app._embedChat = true;
    app._started = true;
    app._tellChatSlot = () => {};
    let scoreboard = true;
    app._scoreboardHere = () => scoreboard;
    app._recurringsHave = () => ({ folha: scoreboard });
    app._tellParent = (k, v) => spokenList.push([k, v.tem]);
    app.updated(new Map());
    app.updated(new Map());
    scoreboard = false;
    app.updated(new Map());
    assert.deepEqual(spokenList, [["placar", true], ["fixos", { folha: true }], ["placar", false], ["fixos", { folha: false }]]);
  });
  it("a new calendar or one that went away: the names read again; a known one that changed: only its state", async () => {
    const app = await open();
    let readItems = 0;
    app.api.registry = async () => (readItems++, { entities: { "calendar.novo": {} } });
    const id = Object.keys(app._states).find((k) => k.startsWith("calendar."));
    assert.ok(id, "the preview has calendars");
    app._onCalendar({ entity_id: id, new_state: { state: "on", attributes: {} } });
    await new Promise((r) => setImmediate(r));
    assert.equal(readItems, 0, "a known one changed: no reading");
    assert.equal(app._states[id].state, "on");
    const before = readItems;
    app._onCalendar({ entity_id: "calendar.novo", new_state: { state: "off", attributes: {} } });
    app._onCalendar({ entity_id: "calendar.novo", new_state: null });
    await new Promise((r) => setImmediate(r));
    assert.equal(readItems, before + 2);
    assert.equal("calendar.novo" in app._states, false);
    assert.deepEqual(app._entities, { "calendar.novo": {} });
    app.api.registry = async () => Promise.reject(new Error("fora do ar"));
    app._onCalendar({ entity_id: "calendar.outro", new_state: null });
    await new Promise((r) => setImmediate(r));
  });
  it("Agora with an appointment going on: its card says until when, and what comes next", async () => {
    const app = await open();
    // meio-dia de hoje: perto da meia-noite, o Dentista (1 h depois) caía amanhã e saía do Depois
    const now = new Date(); now.setHours(12, 0, 0, 0);
    const ev = (summary, a, b) => ({ summary, cal: "calendar.casa", uid: summary, start: new Date(now.getTime() + a * 60000), end: new Date(now.getTime() + b * 60000), allDay: false });
    app._now = now.getTime();
    app._events = () => [ev("Reunião", -30, 30), ev("Dentista", 60, 120)];
    const t = text(app._renderNow()).replace(/\s+/g, " ");
    assert.match(t, /Agora termina [^]*Reunião[^]*Depois \d\d:\d\d Dentista/);
  });
});
