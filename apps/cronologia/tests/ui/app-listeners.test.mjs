// tests/ui: o app acompanha a tela, no app inteiro com a MockApi da prévia: a largura (o computador, a Tela cheia só numa
// tela grande), o tema do aparelho e a tela cheia do navegador (entrar põe a entrada no histórico e pede a tela cheia; o
// Esc do navegador, ou o Voltar, sai também da Tela cheia do app; sair pelo botão tira a entrada e sai da do navegador).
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
const { doc } = installDom();
// o histórico: as entradas que o app põe e os Voltar que ele pede
const inputs = [];
let laps = 0;
Object.assign(history, { state: null, pushState: (s) => (inputs.push(s), (history.state = s)), replaceState: (s) => (history.state = s), back: () => laps++, forward() {}, go() {} });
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
  app._path = "";
  return app;
}

/** O documento com a tela cheia do navegador de mentira: o requestFullscreen e o exitFullscreen anotados. */
function browserFullScreen() {
  const requests = [];
  const listeners = {};
  doc.fullscreenElement = null;
  doc.addEventListener = (t, fn) => (listeners[t] = fn);
  doc.removeEventListener = (t) => delete listeners[t];
  doc.exitFullscreen = async () => {
    requests.push("sair");
    doc.fullscreenElement = null;
  };
  doc.ownerDocument = doc;
  doc.requestFullscreen = async () => {
    requests.push("entrar");
    doc.fullscreenElement = doc;
  };
  doc.documentElement = doc;
  return { pedidos: requests, ouvintes: listeners };
}

describe("the app follows the screen", () => {
  it("the computer (1000 px) and the big screen (1100 px); a screen that gets narrow leaves the Tela cheia", async () => {
    const app = await open();
    app._deskMq = { matches: true };
    app._onDesk();
    assert.equal(app._desk, true, "the Agora in two columns");
    app._wideMq = { matches: true };
    app._onWide();
    assert.equal(app._wide, true);
    app._full = true;
    app._wideMq = { matches: false };
    app._onWide();
    assert.equal(app._wide, false);
    assert.equal(app._full, false, "narrow: no Tela cheia");
  });

  it("the theme of the device changed: Escuro and Claro, chosen here, stay as chosen", async () => {
    const app = await open();
    app._theme = "dark";
    app._onScheme();
    assert.equal(app._dark, true);
    app._theme = "light";
    app._onScheme();
    assert.equal(app._dark, false);
  });

  it("Tela cheia: the entry in the history and the full screen of the browser; its Esc leaves the Tela cheia of the app too", async () => {
    const app = await open();
    const { pedidos: requests, ouvintes: listeners } = browserFullScreen();
    app._wide = true;
    inputs.length = 0;
    app._setFull(true);
    assert.equal(app._full, true);
    assert.deepEqual(inputs.at(-1), { rvFull: true });
    await waits(0);
    assert.deepEqual(requests, ["entrar"]);
    listeners.fullscreenchange();
    assert.equal(app._fsOn, true);
    app._setFull(true);
    assert.equal(inputs.length, 1, "on already: nothing again");
    // the Esc of the browser: out of its full screen, and the app leaves its Tela cheia (taking its entry back)
    doc.fullscreenElement = null;
    laps = 0;
    listeners.fullscreenchange();
    assert.equal(app._full, false);
    assert.equal(laps, 1, "the entry of the Tela cheia goes back");
    listeners.fullscreenchange();
    assert.equal(app._full, false, "nothing more");
  });

  it("leaving by the button: out of the full screen of the browser; by the Voltar (popped): no Voltar more", async () => {
    const app = await open();
    const { pedidos: requests } = browserFullScreen();
    app._wide = true;
    app._setFull(true);
    await waits(0);
    laps = 0;
    app._setFull(false);
    await waits(0);
    assert.deepEqual(requests, ["entrar", "sair"]);
    assert.equal(laps, 1);
    app._setFull(true);
    await waits(0);
    laps = 0;
    app._setFull(false, true);
    assert.equal(laps, 0, "the Voltar already took the entry");
  });

  it("a browser that does not let the full screen: only the app without its top", async () => {
    const app = await open();
    browserFullScreen();
    doc.requestFullscreen = () => {
      throw new Error("não deixa");
    };
    history.pushState = () => {
      throw new Error("sem histórico");
    };
    try {
      app._setFull(true);
      assert.equal(app._full, true);
    } finally {
      history.pushState = (s) => (inputs.push(s), (history.state = s));
    }
  });

  it("the api given after the app is on the page: it starts then", async () => {
    const App = defs["cronologia-app"];
    const app = new App();
    let started = 0;
    app._start = async () => started++;
    app.willUpdate(new Map([["api", undefined]]));
    assert.equal(started, 0, "without the api");
    app.api = new MockApi();
    Object.defineProperty(app, "isConnected", { value: true });
    app.willUpdate(new Map([["api", undefined]]));
    assert.equal(started, 1);
    app.willUpdate(new Map([["_path", undefined]]));
    assert.equal(started, 1, "another change: nothing");
  });
});
