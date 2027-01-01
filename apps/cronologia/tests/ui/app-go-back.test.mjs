// tests/ui: o Voltar do celular (o popstate) no app inteiro, com a MockApi da prévia, em cada estado: a janela do
// CorrerIA não mexe; o passo do Trazer compromissos volta às opções; a janela aberta de dentro de outra volta para ela (não com
// a câmera); o microfone para sem fechar a janela; a Tela cheia sai (não dentro do CorrerIA); a seleção acaba; o caminho
// vira o canônico. E o Fechar de uma janela conta as entradas dela (a de baixo, o passo, a que sobrou, o microfone).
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
await import("../_lit.mjs");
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

const goBack = (app, state) => {
  history.state = state;
  app._onPopState();
};

describe("the Back of the phone, each state", () => {
  it("the window of the CorrerIA: nothing; the step of Trazer compromissos: back to the choices", async () => {
    const app = await open();
    app._dialog = true;
    app._sheet = "form";
    goBack(app, {});
    assert.equal(app._sheet, "form", "the CorrerIA's own Back");
    app._dialog = false;
    app._sheet = "import";
    app._form = { step: "paste", error: "x" };
    app._step = true;
    goBack(app, { rvSheet: true });
    assert.equal(app._step, false);
    assert.equal(app._sheet, "import");
    assert.equal(app._form.step, "pick");
    assert.equal(app._form.error, null);
    // the step of another window: only the flag goes, the rest of the Back goes on (the window closes)
    app._sheet = "form";
    app._form = {};
    app._step = true;
    goBack(app, {});
    assert.equal(app._step, false);
    assert.equal(app._sheet, null);
  });

  it("a revisão do Trazer compromissos com correções: o Voltar pergunta e a janela fica; de novo, volta para as opções sem salvar", async () => {
    const app = await open();
    const { forward } = history;
    let forwards = 0;
    history.forward = () => forwards++;
    const review = (mexeu) => ({ step: "review", mexeu, items: [{ title: "Consulta", on: true }] });
    app._sheet = "import";
    app._form = review(false);
    app._step = true;
    goBack(app, { rvSheet: true });
    assert.deepEqual([app._form.step, forwards], ["pick", 0], "sem correção, sem pergunta");
    app._form = review(true);
    app._step = true;
    goBack(app, { rvSheet: true });
    assert.deepEqual([app._form.step, app._leaving, forwards], ["review", true, 1]);
    goBack(app, { rvSheet: true, rvStep: true }); // o history.forward chegou
    assert.deepEqual([app._form.step, app._leaving, app._guardaPula], ["review", true, false]);
    goBack(app, { rvSheet: true });
    assert.deepEqual([app._sheet, app._form.step, app._leaving, app._hasChanged()], ["import", "pick", false, false]);
    // aberta do Novo: a mesma pergunta, e depois o Novo de baixo
    app._form = review(true);
    app._parentSheet = { sheet: "form", form: { title: "Aniversário" }, guarda: null };
    goBack(app, { rvSheet: true });
    assert.deepEqual([app._sheet, app._leaving], ["import", true]);
    goBack(app, { rvSheet: true, rvSub: true });
    goBack(app, { rvSheet: true });
    assert.deepEqual([app._sheet, app._form.title, app._leaving], ["form", "Aniversário", false]);
    // sem o passo nem o Novo (o arquivo .ics): a janela inteira
    app._sheet = "import";
    app._form = review(true);
    goBack(app, {});
    assert.deepEqual([app._sheet, app._leaving], ["import", true]);
    goBack(app, { rvSheet: true });
    goBack(app, {});
    assert.equal(app._sheet, null);
    history.forward = forward;
  });

  it("the window opened from another goes back to it; not with the camera, nor with no window", async () => {
    const app = await open();
    const parent = { sheet: "add", form: { a: 1 }, guarda: null };
    app._sheet = "import";
    app._form = { step: "pick" };
    app._parentSheet = parent;
    goBack(app, { rvSheet: true });
    assert.equal(app._sheet, "add");
    assert.deepEqual(app._form, { a: 1 });
    assert.equal(app._parentSheet, null);
    app._parentSheet = parent;
    app._cam = { stop() {} };
    app._closeCamera = () => (app._cam = null);
    goBack(app, { rvSheet: true, rvCam: true });
    assert.equal(app._parentSheet, parent, "the camera first");
    app._cam = null;
    app._sheet = null;
    goBack(app, { rvSheet: true });
    assert.equal(app._parentSheet, null, "no window: the parent is forgotten");
    assert.equal(app._sheet, null);
  });

  it("recording: the Back stops it and the window stays; the Tela cheia leaves, not inside the CorrerIA; the selection ends", async () => {
    const app = await open();
    app._sheet = "form";
    app._form = { step: "voice", rec: "on" };
    let hasStopped = 0;
    app._rec = {};
    app._stopVoice = () => (hasStopped++, (app._rec = null));
    goBack(app, { rvSheet: true });
    assert.equal(hasStopped, 1);
    assert.equal(app._sheet, "form");
    assert.equal(app._form.rec, "off");
    app._sheet = null;
    const fullScreen = [];
    app._setFull = (on, popped) => fullScreen.push([on, popped]);
    app._full = true;
    app._embed = true;
    goBack(app, {});
    app._embed = false;
    goBack(app, { rvFull: true });
    goBack(app, {});
    assert.deepEqual(fullScreen, [[false, true]]);
    app._full = false;
    app._csel = { ids: [] };
    goBack(app, { rvSel: true });
    assert.ok(app._csel, "its entry is still there");
    goBack(app, {});
    assert.equal(app._csel, null);
  });

  it("the path of the entry becomes the canonical one", async () => {
    const app = await open();
    goBack(app, { rvPath: "/calendario" });
    assert.equal(app._path, "/calendario");
    goBack(app, { rvPath: "/config/integracoes" });
    assert.equal(app._path, "/config");
    assert.equal(history.state.rvPath, "/config", "the entry is fixed too");
    goBack(app, { rvPath: "/nada" });
    assert.equal(app._path, "", "a path that is no screen: the Agora");
    goBack(app, null);
    assert.equal(app._path, "");
  });

  it("closing a window goes back over its entries: the window under it, the step, the one left by the camera, the microphone", async () => {
    const app = await open();
    const trips = [];
    app._popEntry = (flag, n) => (trips.push(n), Promise.resolve());
    const close = (state, st) => {
      Object.assign(app, { _sheet: "form", _form: {} }, state);
      history.state = st;
      return app._closeSheet();
    };
    await close({}, { rvSheet: true });
    await close({ _parentSheet: { sheet: "add" } }, { rvSheet: true, rvSub: true, rvStep: true, rvOver: true });
    await close({ _parentSheet: { sheet: "add" }, _leftover: true }, { rvSheet: true, rvSub: true });
    await close({ _leftover: true }, { rvSheet: true });
    await close({}, null);
    assert.deepEqual(trips, [1, 4, 2, 2, 1]);
    assert.equal(app._leftover, false);
    app._sheet = null;
    await app._closeSheet();
    assert.equal(trips.length, 5, "nothing open: nothing to close");
  });
});

describe("a window opened from another, and opening an event", () => {
  it("with nothing open, it is a window of its own; over another: its entry, or the one left by the camera taken over; the CorrerIA window puts none", async () => {
    const app = await open();
    const pos = [];
    const swap = [];
    history.pushState = (st) => (pos.push(st), (history.state = st));
    history.replaceState = (st) => (swap.push(st), (history.state = st));
    app._sheet = null;
    history.state = {};
    await app._openSubSheet("import", { step: "pick" });
    assert.ok(!app._parentSheet, "nothing under it");
    assert.equal(app._sheet, "import");
    app._sheet = "form";
    app._form = { mode: "add" };
    await app._openSubSheet("import", { step: "pick" });
    assert.equal(app._parentSheet.sheet, "form");
    assert.equal(pos.at(-1).rvSub, true);
    app._sheet = "form";
    app._leftover = true;
    await app._openSubSheet("import", {});
    assert.equal(swap.at(-1).rvSub, true, "the entry left by the camera becomes this one");
    assert.equal(app._leftover, false);
    const before = pos.length + swap.length;
    app._dialog = true;
    app._sheet = "form";
    await app._openSubSheet("import", {});
    assert.equal(pos.length + swap.length, before);
    app._dialog = false;
    history.pushState = () => {
      throw new Error("sem histórico");
    };
    app._sheet = "form";
    await app._openSubSheet("import", {});
  });
  it("an event done on another day says when and by whom; today's opens the routine", async () => {
    const app = await open();
    let toast = "";
    let isOpen = null;
    app._showToast = (t) => (toast = t);
    app._openIndexItem = (it) => (isOpen = it);
    app._openEvent({ summary: "Cama", movedDone: { day: "2026-11-01", by: "Ana" } });
    assert.match(toast, /^Cama: feita .* por Ana$/);
    app._openEvent({ summary: "Cama", movedDone: { day: "2026-11-01" } });
    assert.doesNotMatch(toast, /por/);
    app._openEvent({ summary: "Cama", movedDone: { item: { key: "k" } } });
    assert.deepEqual(isOpen, { key: "k" });
  });
});
