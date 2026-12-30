// tests/ui: o app inteiro, sem navegador (como o app-screens.test.mjs), agora com o que não é um clique: o que a pessoa
// escreve (input), escolhe (change, a data do date-pick), as teclas (o Enter, o Esc, uma letra), o dedo e o mouse
// (pointerdown, touch, a roda, os dois cliques, o menu do botão direito), o arrastar e o enviar de um formulário, em cada
// tela e em cada janela. Nenhum desses pode quebrar o app (um método que não existe, uma propriedade de undefined: o tipo
// do erro da 1.145.0), e o app continua desenhando depois de cada um. O que a página de teste não tem (a câmera, a área de
// transferência) não conta. E o efeito de cada tipo, num caso de cada: o que se escreve fica no formulário, a escolha
// muda o formulário, o Enter num campo de uma linha salva.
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
const { render, controls } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { MENU, CONFIG_TABS } = await import("../../frontend/src/core/routes.js");

const PATHS = ["", "/calendario", "/recompensas", "/rotinas", "/agendas", "/mais", "/config", ...MENU.map(([, p]) => p), ...CONFIG_TABS.map(([k]) => `/config/${k}`)];
const BROKEN = /is not a function|Cannot read properties of (undefined|null)|is not iterable|is not defined/;

async function open() {
  const App = defs["cronologia-app"];
  const app = new App();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await new Promise((r) => setTimeout(r, 10));
  assert.equal(app._ready, true, app._bootError || "the app opened");
  return app;
}
const draws = (app, where) => {
  const html = render(app.render()).html;
  assert.doesNotMatch(html, /boot-msg/, where);
  return html;
};

// um elemento de mentira, o bastante para o que os handlers leem do alvo
const target = (extra = {}) => ({
  value: "Ana",
  checked: true,
  files: [],
  dataset: {},
  scrollTop: 0,
  scrollLeft: 0,
  clientWidth: 300,
  scrollWidth: 600,
  offsetLeft: 0,
  offsetWidth: 100,
  selectionStart: 3,
  selectionEnd: 3,
  style: { setProperty() {}, removeProperty() {} },
  classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
  closest: () => null,
  querySelector: () => null,
  querySelectorAll: () => [],
  getAttribute: () => null,
  setAttribute() {},
  hasAttribute: () => false,
  getBoundingClientRect: () => ({ left: 0, top: 0, right: 300, bottom: 50, width: 300, height: 50 }),
  setPointerCapture() {},
  releasePointerCapture() {},
  hasPointerCapture: () => false,
  focus() {},
  blur() {},
  select() {},
  setSelectionRange() {},
  reportValidity: () => true,
  q: { value: " Dentista " }, // o campo q de um <form> de busca (form.q)
  ...extra,
});
const event = (kind, extra = {}) => {
  const t = target();
  return {
    type: kind,
    target: t,
    currentTarget: t,
    key: "a",
    code: "KeyA",
    detail: { value: "2026-12-09" },
    clientX: 20,
    clientY: 20,
    pointerId: 1,
    pointerType: "mouse",
    button: 0,
    deltaY: 30,
    touches: [{ clientX: 20, clientY: 20 }],
    changedTouches: [{ clientX: 200, clientY: 20 }],
    dataTransfer: { setData() {}, getData: () => "", effectAllowed: "", dropEffect: "", files: [] },
    clipboardData: { getData: () => "Dentista sexta às 15h", items: [], files: [] },
    composedPath: () => [t],
    preventDefault() {},
    stopPropagation() {},
    stopImmediatePropagation() {},
    ...extra,
  };
};
// o que cada tipo de evento leva para o handler (as teclas: o Enter, o Esc e uma letra)
const VARIANTS = {
  keydown: [{ key: "Enter" }, { key: "Escape" }, { key: "a" }],
  input: [{}, { target: target({ value: "" }) }],
  change: [{}, { target: target({ value: "", checked: false }) }],
  // a alça de uma linha que se arrasta (a linha sozinha na lista: nada a trocar); o arrastar de verdade, mais abaixo
  pointerdown: [{ currentTarget: target({ closest: () => ({ parentElement: { querySelectorAll: () => [] } }) }) }],
  // o Alt com as setas nela (accessibility.js)
  "row-move": [{ type: "row-move", detail: { step: 1 }, currentTarget: target({ closest: () => ({ parentElement: { querySelectorAll: () => [] } }) }) }],
};

/** Cada handler que não é de clique, de cada controle do que está aberto agora, uma vez com cada variante. */
async function eachEvent(app, where, prepares, dialogOnly = false) {
  const broken = [];
  let n = 0;
  const view = () => {
    prepares();
    return controls(dialogOnly ? app._renderSheet() : app.render()).filter((c) => Object.keys(c.on).some((t) => t !== "click"));
  };
  const total = view().length;
  for (let i = 0; i < total; i++) {
    const kinds = Object.keys((view()[i] || { on: {} }).on).filter((t) => t !== "click");
    for (const kind of kinds)
      for (const v of VARIANTS[kind] || [{}]) {
        const c = view()[i];
        if (!c || !c.on[kind]) continue;
        n++;
        const notesDown = (e) => {
          if (BROKEN.test(String(e && e.message))) broken.push(`${where} › ${c.text || c.aria || c.tag} (${kind} ${JSON.stringify(v.key || "")}): ${e.message}`);
        };
        try {
          const r = c.on[kind].call(app, event(kind, v));
          if (r && typeof r.then === "function") r.catch(notesDown);
          await Promise.race([r, new Promise((ok) => setTimeout(ok, 50))]);
        } catch (e) {
          notesDown(e);
        }
        draws(app, `${where} after ${kind} on «${c.text || c.aria || c.tag}»`);
      }
  }
  return { n, quebrados: broken };
}

describe("every field of every screen and sheet: typing, choosing, the keys, the finger and the mouse", () => {
  for (const width of [390, 1280]) {
    it(`each screen, ${width} px`, async () => {
      globalThis.innerWidth = width;
      const app = await open();
      let total = 0;
      const broken = [];
      for (const p of PATHS) {
        const r = await eachEvent(app, p || "/", () => {
          app._path = p;
          app._sheet = null;
          app._leaving = false;
          app._search = {};
        });
        total += r.n;
        broken.push(...r.quebrados);
      }
      await new Promise((ok) => setTimeout(ok, 300));
      assert.ok(total > 20, `many events (${total})`);
      assert.deepEqual(broken, [], "no event breaks the app");
    });
  }

  it("each sheet", async () => {
    globalThis.innerWidth = 390;
    const app = await open();
    const now = new Date();
    const src = new Date(now.getFullYear(), now.getMonth() - 1, 1), until = new Date(now.getFullYear(), now.getMonth() + 2, 1);
    app._store.ensure(src, until);
    for (let i = 0; i < 50 && !app._store.query(src, until).length; i++) await new Promise((r) => setTimeout(r, 20));
    const cases = [
      ["new event", () => app._openForm({})],
      ...["remedio", "conta", "rotina", "manutencao"].map((kind) => [`new ${kind}`, () => app._openKindForm({ kind })]),
      ["Ler com IA", () => app._openImport("pick")],
      ["Colar mensagem", () => app._openImport("text")],
      ["export", () => app._openSheet("export", { cals: app._visible().map((c) => c.id), range: "12m" })],
      ["order of the cards", () => app._openSheet("nowcards")],
      ["extra points", () => ((app._path = "/recompensas"), app._openSheet("extra", { who: "", points: 10, title: "" }))],
      ["demerit", () => ((app._path = "/mais/recompensas"), app._openSheet("demerit", { id: null, title: "", points: 5, mode: "add" }))],
      ["a new task", () => app._openSheet("todo", {})],
    ];
    const seenItems = new Set();
    for (const e of app._store.query(src, until)) {
      const category = String((e.description || "").match(/#[a-zçã]+/i) || "simples");
      if (seenItems.has(category) || e.gerencia || e.movedDone) continue;
      seenItems.add(category);
      cases.push([`the sheet of ${category}`, () => ((app._path = "/calendario"), app._openEvent(e))]);
      const kind = { "#remédio": "remedio", "#conta": "conta", "#rotina": "rotina", "#manutenção": "manutencao" }[category.toLowerCase()];
      cases.push([`editing ${category}`, () => (kind ? app._openKindForm({ kind, ev: e }) : app._openForm({ ev: e }))]);
    }
    let total = 0;
    const broken = [];
    for (const [where, opens] of cases) {
      const r = await eachEvent(app, where, () => {
        app._sheet = null;
        app._leaving = false;
        app._path = app._path || "";
        opens();
      }, true); // só a janela (a tela de trás, o teste das telas)
      total += r.n;
      broken.push(...r.quebrados);
    }
    await new Promise((ok) => setTimeout(ok, 300));
    assert.ok(total > 25, `many events inside the sheets (${total})`);
    assert.deepEqual(broken, [], "no event inside a sheet breaks the app");
  });
});

describe("what each kind of event does, in one place each", () => {
  const field = (app, re) => controls(app.render()).find((c) => re.test(c.attrs) && (c.on.input || c.on.change || c.on.keydown));

  it("typing the title of a new event keeps it in the form; Enter in it saves; Shift + Enter does not", async () => {
    const app = await open();
    app._path = "";
    app._openForm({});
    const t = field(app, /ev-title-input/);
    assert.ok(t, "the title field");
    t.on.input.call(app, event("input", { target: target({ value: "Dentista" }) }));
    assert.equal(app._form.title, "Dentista");
    const save = app._saveForm;
    let hasSaved = 0;
    app._saveForm = async () => hasSaved++;
    const k = field(app, /ev-title-input/);
    let noDefault = 0;
    k.on.keydown.call(app, event("keydown", { key: "Enter", shiftKey: true, preventDefault: () => noDefault++ }));
    assert.deepEqual([hasSaved, noDefault], [0, 0], "Shift + Enter: a new line");
    k.on.keydown.call(app, event("keydown", { key: "Enter", preventDefault: () => noDefault++ }));
    app._saveForm = save;
    assert.deepEqual([hasSaved, noDefault], [1, 1], "Enter saves, without the new line");
  });

  it("the order of the cards: dragging the handle of the first card past the third puts it there, saved", async () => {
    const app = await open();
    const before = app._nowOrder();
    assert.ok(before.length >= 4);
    const listeners = {};
    const classes = before.map(() => new Set());
    // a janela cabe inteira na tela: não rola (o que rola: ideias-1230.test.mjs)
    const dialog = { scrollTop: 0, clientHeight: 300, scrollHeight: 300, getBoundingClientRect: () => ({ top: 0, bottom: 300 }), querySelector: (q) => ({ getBoundingClientRect: () => (/head/.test(q) ? { bottom: -60 } : { top: 300 }) }) };
    const boards = [];
    globalThis.requestAnimationFrame = (f) => boards.push(f);
    globalThis.cancelAnimationFrame = (n) => boards.splice(n - 1);
    const rows = before.slice(0, 4).map((id, i) => ({
      dataset: { card: id },
      closest: () => dialog,
      classList: { add: (...c) => c.forEach((x) => classes[i].add(x)), remove: (...c) => c.forEach((x) => classes[i].delete(x)) },
      style: {},
      getBoundingClientRect: () => ({ top: i * 60, height: 60 }),
    }));
    const parent = { querySelectorAll: () => rows };
    rows.forEach((l) => (l.parentElement = parent));
    const handle = { closest: () => rows[0], setPointerCapture() {}, addEventListener: (t, f) => (listeners[t] = f), removeEventListener: (t) => delete listeners[t] };
    app._cardDragStart({ button: 0, preventDefault() {}, currentTarget: handle, clientY: 25, pointerId: 1 });
    assert.ok(classes[0].has("dragging") && classes[1].has("shifting"), "the card goes with the finger, the others make room");
    listeners.pointermove({ clientY: 25 + 130 });
    boards.pop()();
    assert.equal(dialog.scrollTop, 0);
    assert.equal(rows[0].style.transform, "translateY(130px)");
    assert.equal(rows[1].style.transform, "translateY(-60px)", "the second goes up to the place of the first");
    listeners.pointerup({});
    assert.deepEqual(app._nowOrder().slice(0, 3), [before[1], before[2], before[0]]);
    assert.deepEqual([Object.keys(listeners), boards.length], [[], 0], "the handle lets go");
    assert.ok(!classes[0].has("dragging"));
    app._cardDragStart({ button: 2, preventDefault: () => assert.fail("the right button does not drag"), currentTarget: handle });
    // pelo teclado: uma posição, e na ponta da lista nada muda
    const now = app._nowOrder();
    now.slice(0, 4).forEach((id, i) => (rows[i].dataset.card = id));
    app._cardDragStart({ type: "row-move", detail: { step: -1 }, currentTarget: handle });
    assert.deepEqual(app._nowOrder(), now);
    app._cardDragStart({ type: "row-move", detail: { step: 1 }, currentTarget: handle });
    assert.deepEqual(app._nowOrder().slice(0, 2), [now[1], now[0]]);
  });

  it("the search of the Configurações filters as one types, and the X clears it", () => {
    return open().then((app) => {
      app._path = "/config";
      const search = controls(app.render()).find((c) => /type="search"/.test(c.attrs) && c.on.input);
      assert.ok(search, "the Procurar of the Configurações");
      search.on.input.call(app, event("input", { target: target({ value: "tema" }) }));
      assert.equal(app._search.config, "tema");
      const x = controls(app.render()).find((c) => c.aria === "Limpar a busca");
      x.on.click();
      assert.equal(app._search.config, undefined);
    });
  });
});
