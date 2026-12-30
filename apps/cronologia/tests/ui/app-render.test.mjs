// tests/ui: The whole app drawn without a browser, and no method written over by a this.<name> = … 1.145.0 put `this._memoHas = memoFull !==
// nothing` in the render (for the _recurringsHave of rewards.js), and _memoHas was a method of memoria-card.js: the next render called this._memoHas in
// _renderMemoBtn, a TypeError, and Lit kept the first drawing, «Abrindo a agenda…» (the app and the Tela cheia, also inside the CorrerIA). The tests
// of the mixins use a Host of their own and never met the two together: here, (1) every file of frontend/src is read and no `this.<name> =` may
// write over a method of the same class (for the app, of itself and of all its mixins), and (2) the real app, with the preview's MockApi, in the
// panel of the CorrerIA (?painel=1&conversa=1), is drawn three times.
import { registerHooks } from "node:module";
import { readdirSync, readFileSync } from "../_source.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";

// before the app loads: the address of the panel (EMBED and EMBED_CHAT are read once), the element it defines, the fonts
// that esbuild inlines (here only a name) and the storage of the device
registerHooks({ load: (url, ctx, next) => (url.endsWith(".woff2") ? { format: "module", source: `export default ${JSON.stringify(url)};`, shortCircuit: true } : next(url, ctx)) });
globalThis.__APP_VERSION__ = "0.0.0";
const defs = {};
globalThis.customElements = { define: (n, c) => (defs[n] = c), get: (n) => defs[n] };
globalThis.location = new URL("http://localhost:8099/?painel=1&conversa=1");
const kept = {};
globalThis.localStorage = { getItem: (k) => (k in kept ? kept[k] : null), setItem: (k, v) => (kept[k] = String(v)), removeItem: (k) => delete kept[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
const { render } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");

const SRC = new URL("../../frontend/src/", import.meta.url);
const NOT_A_METHOD = new Set(["if", "for", "while", "switch", "catch", "function", "return", "with", "do", "else", "try"]);

/** The classes of the files ({file: text}): where, whether a mixin or the app, the methods and the this.<name> = …. */
export function classes(files) {
  const out = [];
  for (const [file, text] of Object.entries(files)) {
    const rows = text.split(/\r?\n/);
    rows.forEach((hdr, i) => {
      const c = /^(\s*)(?:export\s+)?class\b.*\{\s*$/.exec(hdr);
      if (!c) return;
      const end = new RegExp(`^${c[1]}\\}`);
      const met = new RegExp(`^${c[1]}  (?:static\\s+|async\\s+|get\\s+|set\\s+|\\*\\s*)*([A-Za-z_$][\\w$]*)\\s*\\(.*\\)\\s*\\{`);
      const cls = { arquivo: file, linha: i + 1, mixin: /class extends Base\b/.test(hdr), app: /extends \w+\(\w+/.test(hdr), metodos: new Set(), atribui: [] };
      for (let j = i + 1; j < rows.length && !end.test(rows[j]); j++) {
        const m = met.exec(rows[j]);
        if (m && !NOT_A_METHOD.has(m[1])) cls.metodos.add(m[1]);
        for (const a of rows[j].matchAll(/this\.([A-Za-z_$][\w$]*)\s*(?:\|\||&&|\?\?)?=(?![=>])\s*([^;]*)/g)) cls.atribui.push({ nome: a[1], linha: j + 1, resto: a[2] });
      }
      out.push(cls);
    });
  }
  return out;
}

/** Every this.<name> = … over a method: of the same class or, in the app, of the app or of any of its mixins. */
export function superscripts(files) {
  const group = (c) => (c.mixin || c.app ? "app" : `${c.arquivo}:${c.linha}`);
  const cs = classes(files);
  const methods = {};
  for (const c of cs) for (const m of c.metodos) (methods[group(c)] ||= new Set()).add(m);
  // a name with a set is a property: writing over it is what it is for
  const withSet = new Set(Object.values(files).flatMap((s) => [...s.matchAll(/^\s*set ([\w$]+)\(/gm)].map((m) => m[1])));
  const findings = [];
  for (const c of cs)
    for (const a of c.atribui)
      // this._x = this._x.bind(this): the method itself, bound once
      if (methods[group(c)].has(a.nome) && !withSet.has(a.nome) && !a.resto.startsWith(`this.${a.nome}.bind(this)`)) findings.push(`${c.arquivo}:${a.linha} this.${a.nome} =`);
  return findings;
}

const sources = () => Object.fromEntries(readdirSync(SRC).filter((n) => n.endsWith(".js")).map((n) => [n, readFileSync(new URL(n, SRC), "utf8")]));

describe("1.146.1: no this.<name> = … writes over a method", () => {
  it("catches the 1.145.0 bug: a mixin's method, written over in the app; the bound method is fine", () => {
    const bug = {
      "card.js": "export const CardMixin = (Base) =>\n  class extends Base {\n    _has() {\n      return true;\n    }\n  };\n",
      "app.js": "class App extends CardMixin(LitElement) {\n  constructor() {\n    super();\n    this._x = this._x.bind(this);\n  }\n  render() {\n    this._has = 1;\n    this._temNada = 2;\n  }\n  _x() {\n    return 0;\n  }\n}\n",
      "outra.js": "class Outra {\n  constructor(fn) {\n    this.render = fn;\n  }\n}\n",
    };
    assert.deepEqual(superscripts(bug), ["app.js:7 this._has ="], "only the method of the app's own chain");
  });

  it("frontend/src: none (the app and its mixins, and each other class by itself)", () => {
    const everyOne = classes(sources());
    assert.ok(everyOne.some((c) => c.app) && everyOne.filter((c) => c.mixin).length >= 10, "the app and its mixins were found");
    assert.ok(everyOne.find((c) => c.arquivo.endsWith("/memoria-card.js") && c.mixin).metodos.has("_memoHas"));
    assert.deepEqual(superscripts(sources()), []);
  });
});

describe("1.146.1: the whole app, in the panel of the CorrerIA (?painel=1&conversa=1)", () => {
  it("draws again and again without an error, never back to «Abrindo a agenda…»", async () => {
    const App = defs["cronologia-app"];
    assert.ok(App, "the element was defined");
    const app = new App();
    assert.equal(app._embedChat, true);
    app.api = new MockApi();
    await app._start();
    for (let i = 0; i < 100 && !app._ready; i++) await new Promise((r) => setTimeout(r, 10));
    assert.equal(app._ready, true, app._bootError || "the app opened");
    for (const occasion of [1, 2, 3]) {
      const html = render(app.render()).html;
      assert.doesNotMatch(html, /boot-msg/, `draw ${occasion}`);
      assert.match(html, /<section class="page now-page full-page wall-panel">/, `draw ${occasion}: the panel`);
    }
    assert.equal(typeof app._memoHas, "function", "the method of memoria-card.js is still a method");
    assert.equal(typeof app._recurringsHave().folha, "boolean");
    assert.equal(app._recurringsHave().folha, app._folhaTem, "the sheet of the MemorIA, as the last draw saw it");
  });
});
