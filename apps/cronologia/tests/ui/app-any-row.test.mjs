// tests/ui: uma linha de Qualquer hora (o _renderAnyRow, no app inteiro com a MockApi da prévia): para marcar, feita
// (com o Desmarcar ou só a marca), pulada, feita em parte (o círculo cheio do que foi feito, «falta N%»), o Quem fez com
// os pontos, a tarefa de uma lista, a conta do GerencIA e o ícone do que é quando não se marca aqui. Nomes inventados.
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

/** One line of Qualquer hora with what the marker says (stubbed: the rules of _markerOf have their own tests). */
function row(app, e, marker, { ck = null, parte: part = null, cal = { name: "Casa" } } = {}) {
  app._markerOf = () => ({ kind: e.kind ? e.kind.kind : e.todo ? "tarefa" : e.gerencia ? "conta" : null, pts: 0, mark: null, unmark: null, quick: false, done: false, ...marker });
  app._checkOf = () => ck;
  app._partOfEvent = () => part;
  app._cal = () => cal;
  const v = app._renderAnyRow(e, "2026-11-17");
  return { t: text(v).replace(/\s+/g, " ").trim(), h: render(v).html };
}
const routine = (over = {}) => ({ summary: "Louça", cal: "calendar.casa", uid: "l", kind: { kind: "rotina", who: "Ana" }, ...over });

describe("a line of Qualquer hora", () => {
  it("to mark: the check with Marcar; done: Desmarcar, or only the mark when it cannot be undone here", async () => {
    const app = await open();
    let r = row(app, routine(), { mark: () => {}, pts: 10 });
    assert.match(r.h, /aria-label="Marcar Louça"/);
    assert.equal(r.t, "Louça Ana · Casa +10");
    r = row(app, routine(), { done: true, unmark: () => {}, pts: 10 }, { ck: {} });
    assert.match(r.h, /chk on[^"]*" style="" aria-label="Desmarcar Louça"/);
    assert.match(r.h, /pts got/);
    r = row(app, routine(), { done: true }, { ck: {} });
    assert.match(r.h, /<span class="chk on\s*"[^>]*aria-label="Feito"/);
  });
  it("skipped: the skip mark; done in part or the rest to do: the circle filled; falta N%", async () => {
    const app = await open();
    let r = row(app, routine(), { done: true }, { ck: { skipped: true } });
    assert.match(r.h, /aria-label="Pulada"/);
    assert.match(r.h, /class="chore done skipped"/);
    r = row(app, routine(), { done: true }, { ck: { part: { frac: 0.25 } } });
    assert.match(r.h, /style="--f:25%" aria-label="Feita em parte"/);
    r = row(app, routine(), { done: true }, { ck: { part: { frac: 0.25 } }, parte: { done: 0.5 } });
    assert.match(r.h, /--f:50%/, "what was done in part counts first");
    r = row(app, routine(), {}, { parte: { done: 0.75 } });
    assert.match(r.h, /--f:75%/);
    assert.equal(r.t, "Louça Ana · falta 25% · Casa");
  });
  it("Quem fez with the points; a task of a list, a bill of the GerencIA; nothing to mark: the icon of what it is", async () => {
    const app = await open();
    app._renderQuickWho = (name, pts) => `Quem fez ${name} ${pts}`;
    let r = row(app, routine(), { quick: true, pts: 5, mark: () => {} });
    assert.equal(r.t, "Louça +5 · Ana · Casa Quem fez Louça 5");
    r = row(app, { summary: "Regar", todo: { listName: "Jardim" } }, {}, { cal: null });
    assert.equal(r.t, "Regar Jardim");
    assert.match(r.h, /chk ro/);
    r = row(app, { summary: "Luz", gerencia: { id: 1 } }, {}, { cal: null });
    assert.equal(r.t, "Luz GerencIA");
    r = row(app, { summary: "Filtro", kind: { kind: "manutencao" } }, {}, { cal: null });
    assert.equal(r.t, "Filtro Manutenção", "no one, no calendar: what it is");
    r = row(app, { summary: "Passeio" }, { kind: null }, { cal: null });
    assert.equal(r.t, "Passeio");
  });
});
