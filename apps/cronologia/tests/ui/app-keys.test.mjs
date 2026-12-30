// tests/ui: as teclas do app inteiro (com a MockApi da prévia) na Tela cheia do Agora: o Esc sai (não com uma janela,
// a câmera ou dentro do CorrerIA; o Esc de dentro de uma janela fica nela), as setas passam as folhas do MemorIA (não com
// Ctrl, Alt, Shift ou Meta, nem escrevendo), o Ctrl+Espaço abre a Conversa e o «/» vai ao Buscar (não escrevendo,
// nem com uma janela aberta, nem na Tela cheia).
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

/** A key on the page: what it is, where it came from (the element of composedPath) and whether the app took it. */
const keyName = (key, more = {}, target = null) => {
  const ev = { key, code: key === " " ? "Space" : key, ctrlKey: false, metaKey: false, altKey: false, shiftKey: false, ...more, tomada: false };
  ev.preventDefault = () => (ev.tomada = true);
  ev.composedPath = () => (target ? [target] : []);
  return ev;
};
const inside = (sel) => ({ closest: (s) => (s.split(",").some((x) => sel.includes(x.trim())) ? {} : null) });

describe("the keys of the app", () => {
  it("Tela cheia: Esc leaves it, but not with a window, the camera, inside the CorrerIA or from inside a window", async () => {
    const app = await open();
    app._wide = true;
    app._path = "";
    const outside = [];
    app._setFull = (on) => outside.push(on);
    app._full = true;
    for (const [state, target] of [[{ _sheet: { name: "form" } }, null], [{ _cam: {} }, null], [{ _embed: true }, null], [{}, inside(".sheet")]]) {
      Object.assign(app, state);
      app._onKey(keyName("Escape", {}, target));
      for (const k of Object.keys(state)) app[k] = k === "_embed" ? false : null;
    }
    assert.deepEqual(outside, [], "nothing left the Tela cheia");
    app._onKey(keyName("Escape", {}, inside("div")));
    app._onKey(keyName("Escape"));
    assert.deepEqual(outside, [false, false]);
  });

  it("Tela cheia: → and ← step the sheets of the MemorIA; not with a modifier, a window or while typing", async () => {
    const app = await open();
    app._wide = true;
    app._path = "";
    app._full = true;
    const steps = [];
    app._memoStep = (n) => (steps.push(n), n > 0);
    const right = keyName("ArrowRight");
    app._onKey(right);
    const leftSide = keyName("ArrowLeft");
    app._onKey(leftSide);
    assert.deepEqual(steps, [1, -1]);
    assert.equal(right.tomada, true, "a step taken: the key does not scroll the page");
    assert.equal(leftSide.tomada, false, "no step back: the key goes on");
    for (const m of ["ctrlKey", "metaKey", "altKey", "shiftKey"]) app._onKey(keyName("ArrowRight", { [m]: true }));
    app._onKey(keyName("ArrowRight", {}, inside("input")));
    app._sheet = { name: "form" };
    app._onKey(keyName("ArrowRight"));
    app._sheet = null;
    app._wide = false;
    app._onKey(keyName("ArrowRight"));
    assert.deepEqual(steps, [1, -1], "none of these stepped");
  });

  it("Ctrl+Space: the Conversa; «/»: the Buscar, but not while typing, with a modifier, a window or the Tela cheia", async () => {
    const app = await open();
    let conversation = 0;
    app._toggleChatKey = () => (++conversation, conversation === 1);
    const ctrl = keyName(" ", { ctrlKey: true });
    app._onKey(ctrl);
    assert.equal(ctrl.tomada, true);
    const ctrl2 = keyName(" ", { ctrlKey: true });
    app._onKey(ctrl2);
    assert.equal(ctrl2.tomada, false, "nothing to toggle: the key goes on");
    app._onKey(keyName(" ", { ctrlKey: true, altKey: true }));
    assert.equal(conversation, 2);
    let search = 0;
    app._toSearch = () => search++;
    app._onKey(keyName("/", {}, inside("textarea")));
    app._onKey(keyName("/", { ctrlKey: true }));
    app._sheet = { name: "form" };
    app._onKey(keyName("/"));
    app._sheet = null;
    app._wide = true;
    app._path = "";
    app._full = true;
    app._onKey(keyName("/"));
    app._full = false;
    app._onKey(keyName("a"));
    assert.equal(search, 0);
    const bar = keyName("/");
    app._onKey(bar);
    assert.equal(search, 1);
    assert.equal(bar.tomada, true);
  });
});
