// tests/ui: Mais › Calendários › um calendário (a janela Personalizar), no app inteiro com a MockApi da prévia: o nome no
// app, a cor da paleta e o Mostrar na agenda; o Salvar grava nas preferências da casa e a lista mostra o nome novo; o
// Padrão volta ao nome do Home Assistant, sem cor própria e à vista.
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
const { text, controls } = await import("../_lit.mjs");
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
  const notices = [];
  app._showToast = (t) => notices.push(t);
  return { app, avisos: notices };
}
const ev = (extra = {}) => ({ preventDefault() {}, stopPropagation() {}, target: {}, currentTarget: {}, ...extra });
const control = (app, pred, name) => {
  const c = controls(app.render()).find(pred);
  assert.ok(c, name);
  return c;
};

describe("Mais › Calendários › Personalizar", () => {
  it("the name, the colour and Mostrar na agenda, saved for the house; the list shows the new name", async () => {
    const { app, avisos: notices } = await open();
    app._path = "/mais/calendarios";
    const c = app._writable()[0];
    const row = control(app, (x) => x.on.click && x.text.includes(c.name) && !/side-/.test(x.attrs), `the row of ${c.name}`);
    row.on.click(ev());
    assert.equal(app._sheet, "calendar");
    assert.match(text(app.render()), /Personalizar/);
    control(app, (x) => x.on.input && /maxlength="60"/.test(x.attrs), "Nome no CronologIA").on.input(ev({ target: { value: "Agenda da Ana" } }));
    assert.match(text(app.render()), /Agenda da Ana/, "the preview tile shows the new name");
    control(app, (x) => x.text === "Verde" && x.on.click, "the green of the palette").on.click(ev());
    assert.equal(app._form.color, "verde");
    assert.match(control(app, (x) => x.text === "Verde" && x.on.click, "Verde").attrs, /class="tsw on" role="radio" aria-checked="true"/, "the green, marked");
    control(app, (x) => x.aria === "Mostrar na agenda" && x.on.change, "Mostrar na agenda").on.change(ev({ target: { checked: false } }));
    assert.equal(app._form.hidden, true);
    control(app, (x) => x.aria === "Já avisa no celular" && x.on.change, "Já avisa no celular").on.change(ev({ target: { checked: true } }));
    const prefs = [];
    const write = app.api.setCalendarPrefs.bind(app.api);
    app.api.setCalendarPrefs = async (id, mud) => (prefs.push([id, mud]), write(id, mud));
    await control(app, (x) => x.text === "Salvar" && x.on.click, "Salvar").on.click(ev());
    assert.deepEqual(prefs, [[c.id, { name: "Agenda da Ana", color: "verde", hidden: true, avisa: true }]]);
    assert.equal(app._sheet, null);
    assert.equal(notices.at(-1), "Calendário salvo");
    await waits(30);
    assert.equal(app._cal(c.id).name, "Agenda da Ana");
    assert.equal(app._cal(c.id).hidden, true, "out of the agenda");
    assert.ok(!app._visible().some((x) => x.id === c.id));
  });

  it("Padrão: the name of the Home Assistant again, no colour of its own, shown; the same name as there is not kept", async () => {
    const { app } = await open();
    const c = app._writable()[0];
    app._openCalSheet(c);
    app._setForm({ name: "Outro", color: "red", hidden: true });
    control(app, (x) => x.text === "Padrão" && x.on.click, "Padrão").on.click(ev());
    assert.deepEqual([app._form.name, app._form.color, app._form.hidden], ["", null, false]);
    const prefs = [];
    app.api.setCalendarPrefs = async (id, mud) => prefs.push([id, mud]);
    app._setForm({ name: ` ${c.origName} ` });
    await app._saveCalSheet();
    assert.deepEqual(prefs, [[c.id, { name: null, color: null, hidden: null }]], "the name of the Home Assistant is not a name of its own");
  });

  it("a calendar that left the Home Assistant: Salvar does nothing", async () => {
    const { app, avisos: notices } = await open();
    app._openSheet("calendar", { id: "calendar.nao_existe", name: "", color: null, hidden: false });
    assert.match(text(app.render()), /Calendário/);
    await app._saveCalSheet();
    assert.deepEqual(notices, []);
  });
});
