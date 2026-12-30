// tests/ui: every screen and the main sheets of the whole app, drawn without a browser (the app-render.test.mjs does the
// panel of the CorrerIA; here, the app as it opens in the Home Assistant).
//
// The owner, after the 1.145.0 left the app on «Abrindo a agenda…» (a TypeError in one draw keeps Lit on the first one):
// "não tem testes para evitar isso?". The tests of each mixin use a Host of their own; here the real app, with the
// preview's MockApi, goes through every path of routes.js (Agora, Calendário, Recompensas, Rotinas, each screen of Mais
// and each tab of Configurações), on the phone and on the computer, and opens the sheets that create things (an event,
// each model, the Ler com IA), drawing each three times: an error, or the boot message, fails here before it reaches
// anyone. It also counts toward the coverage of cronologia-app.js, which the GitHub measures.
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
// the history of the test page as the browser's: the app goes from screen to screen by it
for (const [name, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[name] !== "function") history[name] = fn;
const { render, controls } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { MENU, CONFIG_TABS, viewOf } = await import("../../frontend/src/core/routes.js");

const PATHS = ["", "/calendario", "/recompensas", "/rotinas", "/agendas", "/mais", "/config",
  ...MENU.map(([, p]) => p), ...CONFIG_TABS.map(([k]) => `/config/${k}`)];

async function open() {
  const App = defs["cronologia-app"];
  const app = new App();
  // drawn without a page around it, the app has no root of its own to look into (in the browser, its shadow root):
  // an empty one, where nothing is found (each place that looks already handles «not found»)
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await new Promise((r) => setTimeout(r, 10));
  assert.equal(app._ready, true, app._bootError || "the app opened");
  return app;
}

// three draws in a row, as Lit would do after each change: none may throw nor go back to the boot message
function draws(app, where) {
  let html = "";
  for (const occasion of [1, 2, 3]) {
    html = render(app.render()).html;
    assert.doesNotMatch(html, /boot-msg/, `${where}: draw ${occasion}`);
  }
  return html;
}

describe("every screen of the app, drawn again and again", () => {
  for (const width of [390, 1280]) {
    it(`each path of routes.js, ${width} px`, async () => {
      globalThis.innerWidth = width;
      const app = await open();
      for (const p of PATHS) {
        app._path = p;
        const v = viewOf(p);
        const html = draws(app, p || "/");
        assert.ok(html.length > 500, `${p || "/"}: something drawn (${v.name}${v.tab ? ` › ${v.tab}` : ""})`);
      }
    });
  }
});

// every button of every screen pressed, one by one, from the screen as it opens: the app keeps drawing, and no press
// throws a broken-code error (a method that is not a function, a property of undefined: the kind of the 1.145.0). What the
// test page lacks (a camera, the clipboard, a file chooser) is a gap of the test page, not of the app: it is counted apart
// and does not fail.
const BROKEN = /is not a function|Cannot read properties of (undefined|null)|is not iterable|is not defined/;
describe("every button of every screen can be pressed", () => {
  for (const width of [390, 1280]) {
    it(`each screen, ${width} px: the app keeps drawing, and no press breaks`, async () => {
      globalThis.innerWidth = width;
      const app = await open();
      const broken = [];
      let cramped = 0;
      for (const p of PATHS) {
        const view = () => {
          app._path = p;
          app._sheet = null;
          app._leaving = false;
          return controls(app.render()).filter((c) => c.on.click);
        };
        const n = view().length;
        for (let i = 0; i < n; i++) {
          const c = view()[i];
          if (!c) break;
          cramped++;
          const notesDown = (e) => {
            if (BROKEN.test(String(e && e.message))) broken.push(`${p || "/"} › ${c.text || c.aria}: ${e.message}`);
          };
          try {
            const r = c.on.click({ preventDefault() {}, stopPropagation() {}, target: {}, currentTarget: {} });
            // what goes on after the 300 ms (a call to the api that answers later) is still checked
            if (r && typeof r.then === "function") r.catch(notesDown);
            await Promise.race([r, new Promise((ok) => setTimeout(ok, 300))]);
          } catch (e) {
            notesDown(e);
          }
          draws(app, `${p || "/"} after «${c.text || c.aria}»`);
        }
      }
      await new Promise((ok) => setTimeout(ok, 500));
      assert.ok(cramped > 100, `many buttons pressed (${cramped})`);
      assert.deepEqual(broken, [], "no press throws a broken-code error");
    });
  }

  // the same inside each sheet: each button pressed from the sheet as it opens (prepara opens it again each time)
  async function squeezeAll(app, where, prepares) {
    const broken = [];
    const view = () => {
      app._sheet = null;
      app._leaving = false;
      prepares();
      return app._sheet ? controls(app.render()).filter((c) => c.on.click) : [];
    };
    const n = view().length;
    for (let i = 0; i < n; i++) {
      const c = view()[i];
      if (!c) break;
      const notesDown = (e) => {
        if (BROKEN.test(String(e && e.message))) broken.push(`${where} › ${c.text || c.aria}: ${e.message}`);
      };
      try {
        const r = c.on.click({ preventDefault() {}, stopPropagation() {}, target: {}, currentTarget: {} });
        if (r && typeof r.then === "function") r.catch(notesDown);
        await Promise.race([r, new Promise((ok) => setTimeout(ok, 300))]);
      } catch (e) {
        notesDown(e);
      }
      draws(app, `${where} after «${c.text || c.aria}»`);
    }
    return { n, quebrados: broken };
  }

  it("each sheet: every button pressed, from the sheet as it opens", async () => {
    globalThis.innerWidth = 390;
    const app = await open();
    const cases = [
      ["new event", () => ((app._path = ""), app._openForm({}))],
      ...["remedio", "conta", "rotina", "manutencao"].map((kind) => [`new ${kind}`, () => ((app._path = ""), app._openKindForm({ kind }))]),
      ["Ler com IA", () => ((app._path = ""), app._openImport("pick"))],
      ["export", () => app._openSheet("export", { cals: app._visible().map((c) => c.id), range: "12m" })],
      ["order of the cards", () => app._openSheet("nowcards")],
      ["backups", () => ((app._path = "/config/dados"), app._openSheet("backups", {}))],
      ["versions", () => ((app._path = "/config/dados"), app._openSheet("versions", { list: null, error: null }))],
      ["maintenance", () => app._openSheet("maint", {})],
      ["extra points", () => ((app._path = "/recompensas"), app._openSheet("extra", { who: "", points: 10, title: "" }))],
      ["demerit", () => ((app._path = "/mais/recompensas"), app._openSheet("demerit", { id: null, title: "", points: 5, mode: "add" }))],
      ["bring tasks", () => ((app._path = "/mais/rotinas"), app._openSheet("bring", { step: "pick", listId: null, preview: null, chosen: [], cal: app._kindCal("rotina"), error: null, busy: false }))],
    ];
    // and the sheet of events of each kind that the MockApi has, with their edit forms
    const now = new Date();
    const src = new Date(now.getFullYear(), now.getMonth() - 1, 1), until = new Date(now.getFullYear(), now.getMonth() + 2, 1);
    app._store.ensure(src, until);
    for (let i = 0; i < 50 && !app._store.query(src, until).length; i++) await new Promise((r) => setTimeout(r, 20));
    const seenItems = new Set();
    for (const e of app._store.query(src, until)) {
      const kind = String((e.description || "").match(/#[a-zçã]+/i) || "simples");
      if (seenItems.has(kind) || e.gerencia || e.movedDone) continue;
      seenItems.add(kind);
      cases.push([`the sheet of ${kind}`, () => ((app._path = "/calendario"), app._openEvent(e))]);
    }
    let total = 0;
    const broken = [];
    for (const [where, prepares] of cases) {
      const r = await squeezeAll(app, where, prepares);
      total += r.n;
      broken.push(...r.quebrados);
    }
    await new Promise((ok) => setTimeout(ok, 500));
    assert.ok(total > 100, `many buttons pressed inside the sheets (${total})`);
    assert.deepEqual(broken, [], "no press inside a sheet throws a broken-code error");
  });
});

describe("the sheets that create things, drawn again and again", () => {
  it("a new event, each model, the Ler com IA", async () => {
    const app = await open();
    app._path = "";
    app._openForm({});
    assert.ok(app._sheet, "the new event opened");
    draws(app, "new event");
    for (const kind of ["remedio", "conta", "rotina", "manutencao"]) {
      app._closeSheet && app._closeSheet();
      app._sheet = null;
      app._openKindForm({ kind });
      assert.ok(app._sheet, `${kind}: the sheet opened`);
      draws(app, `new ${kind}`);
    }
    app._sheet = null;
    app._openImport("pick");
    assert.ok(app._sheet, "the Ler com IA opened");
    draws(app, "Ler com IA");
  });

  // the other sheets, opened with what the screen gives them (the same calls as the buttons)
  it("export, the order of the cards, backups, versions, all the maintenance, an extra, a demerit, bring tasks", async () => {
    const app = await open();
    const opens = (name, data, where = "") => {
      app._sheet = null;
      app._path = where;
      app._openSheet(name, data);
      assert.ok(app._sheet, `${name}: the sheet opened`);
      draws(app, name);
    };
    opens("export", { cals: app._visible().map((c) => c.id), range: "12m" });
    opens("nowcards");
    opens("backups", {}, "/config/dados");
    opens("versions", { list: null, error: null }, "/config/dados");
    opens("maint", {});
    opens("extra", { who: "", points: 10, title: "" }, "/recompensas");
    opens("demerit", { id: null, title: "", points: 5, mode: "add" }, "/mais/recompensas");
    opens("bring", { step: "pick", listId: null, preview: null, chosen: [], cal: app._kindCal("rotina"), error: null, busy: false }, "/mais/rotinas");
  });
});

describe("the calendar in each mode and the Conversa, drawn again and again", () => {
  for (const width of [390, 1280]) {
    it(`Mês, Semana, 3 dias, Dia and Lista, ${width} px`, async () => {
      globalThis.innerWidth = width;
      const app = await open();
      app._path = "/calendario";
      for (const mode of ["mes", "semana", "3dias", "dia", "lista"]) {
        app._setMode(mode);
        // the events come from the MockApi a moment after the first draw (the range of the mode)
        draws(app, `calendar ${mode}`);
        await new Promise((r) => setTimeout(r, 30));
        const html = draws(app, `calendar ${mode}, with its events`);
        assert.ok(html.length > 1000, `${mode}: drawn`);
      }
      // the sheet of an event that is there: a plain one and one of each model the MockApi has (a medicine, a routine…)
      const now = new Date();
      const src = new Date(now.getFullYear(), now.getMonth() - 1, 1), until = new Date(now.getFullYear(), now.getMonth() + 2, 1);
      app._store.ensure(src, until);
      for (let i = 0; i < 50 && !app._store.query(src, until).length; i++) await new Promise((r) => setTimeout(r, 20));
      const evs = app._store.query(src, until);
      assert.ok(evs.length > 0, "the MockApi has events in these months");
      const seenItems = new Set();
      for (const e of evs) {
        const category = String((e.description || "").match(/#[a-zçã]+/i) || "simples");
        if (seenItems.has(category) || e.gerencia || e.movedDone) continue;
        seenItems.add(category);
        app._sheet = null;
        app._openEvent(e);
        if (app._sheet) draws(app, `the sheet of ${e.summary} (${category})`);
        // and its edit form: a model in the form of its model, the rest in the event form
        app._sheet = null;
        const kind = { "#remédio": "remedio", "#conta": "conta", "#rotina": "rotina", "#manutenção": "manutencao" }[category.toLowerCase()];
        if (kind) app._openKindForm({ kind, ev: e });
        else app._openForm({ ev: e });
        if (app._sheet) draws(app, `editing ${e.summary} (${category})`);
      }
      assert.ok(seenItems.size >= 2, `events of more than one kind opened (${[...seenItems]})`);
    });
  }

  it("the Tela cheia of the Agora, outside the CorrerIA, on the computer", async () => {
    globalThis.innerWidth = 1280;
    const app = await open();
    app._path = "";
    app._wide = true;
    app._full = true;
    const html = draws(app, "Tela cheia");
    assert.match(html, /wall-panel/, "the panel of the Tela cheia");
  });

  it("Configurações with something written in Procurar: the cards of every tab", async () => {
    const app = await open();
    for (const p of ["/config", "/mais/rotinas", "/mais/calendarios"]) {
      app._path = p;
      app._search = { config: "co", cat: "a", cats: "a" };
      draws(app, `${p} searching`);
    }
  });

  // the unsaved-changes.js (the same in the three apps in Lit), in the real app: «Salvar as mudanças?» only after a change
  it("Salvar as mudanças?: nothing changed closes; a change asks; Descartar closes; touching outside keeps editing", async () => {
    const app = await open();
    app._path = "";
    app._openForm({});
    assert.equal(app._hasChanged(), false, "just opened: nothing changed");
    app._requestClose();
    assert.equal(app._sheet, null, "without a change, the X closes at once");
    app._openForm({});
    app._form = { ...app._form, title: "Dentista" };
    assert.equal(app._hasChanged(), true, "the title written is a change");
    app._requestClose();
    assert.ok(app._sheet, "with a change, the X does not close…");
    let html = draws(app, "the question");
    assert.match(html, /Salvar as mudanças\?/, "…it asks");
    assert.match(html, /Descartar/);
    app._leaving = false;
    html = draws(app, "back to editing");
    assert.doesNotMatch(html, /Salvar as mudanças\?/, "touching outside the question goes back to the form");
    assert.equal(app._form.title, "Dentista", "with what was written");
    app._requestClose();
    app._leaveDiscard();
    assert.equal(app._sheet, null, "Descartar closes without saving");
    assert.equal(app._stores, null);
    // a sheet without Salvar (the Exportar) is not guarded
    app._openSheet("export", { cals: [], range: "12m" });
    assert.equal(app._stores, null, "no question in a sheet without Salvar");
  });

  it("the Conversa open, on the Agora", async () => {
    const app = await open();
    app._path = "";
    app._openChat();
    draws(app, "Conversa");
  });
});
