// CronologIA: a Hora de sair na janela do compromisso (as prontas, o Outro, o lugar que o Google achou), a linha da ficha e o cartão das
// Integrações. Tudo inventado (a prévia).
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
const { click, fire, text } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { toEvent } = await import("../../frontend/src/core/events.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));

async function newApp({ on = true, ...api } = {}) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = Object.assign(new MockApi(), api);
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await waits(10);
  const src = app._app.bind(app);
  app._app = (k, d) => (k === "sair_on" ? on : src(k, d));
  return app;
}
const spoken = (app) => text(app._renderLeaveTime(app._form));

describe("a hora de sair na janela", () => {
  it("só com a chave, o EconomIA, a hora e um lugar; o Local aparece com ela", async () => {
    const app = await newApp();
    app._openForm({ date: new Date(2026, 11, 20) });
    assert.equal(spoken(app), "", "sem o Local");
    assert.match(text(app._renderFormSheet()), /Local/);
    app._setForm({ location: "Clínica Boa Vista" });
    assert.match(spoken(app), /^Avisar a hora de sair, para chegar · Não Não Na hora 10 min antes 2 h antes Outro$/);
    app._setForm({ allDay: true });
    assert.equal(spoken(app), "");
    app._setForm({ allDay: false, location: "https://meet.google.com/abc" });
    assert.equal(spoken(app), "", "pela internet");
    for (const without of [{ on: false }, { semEconomia: true }]) {
      const b = await newApp(without);
      b._openForm({ date: new Date(2026, 11, 20) });
      b._setForm({ location: "Clínica", sair: 10 });
      assert.equal(spoken(b), "");
      assert.deepEqual(b._leaveForm(b._form), {});
    }
  });

  it("escolher acha o lugar; mudar o Local procura de novo; o erro diz o que fazer", async () => {
    const app = await newApp();
    app._openForm({ date: new Date(2026, 11, 20) });
    app._setForm({ location: "Clínica Boa Vista" });
    click(app._renderLeaveTime(app._form), "Na hora");
    assert.match(spoken(app), /para chegar · Na hora .*Procurando o lugar…/);
    await waits(350);
    assert.match(spoken(app), /Clínica Boa Vista · Rua das Flores, 120, Centro Chega/);
    app._setForm({ location: "120" });
    assert.match(spoken(app), /O CronologIA acha o lugar pelo Local\./);
    app._leaveChangedPlace();
    await waits(350);
    assert.match(spoken(app), /O Google não achou este lugar\. Escreva o Local com a rua/);
    click(app._renderLeaveTime(app._form), "Não");
    app._leaveChangedPlace();
    assert.doesNotMatch(spoken(app), /Google/);
    await app._leaveSearch("  ");
  });

  it("o Outro com a unidade e a faixa; o que vai no Salvar", async () => {
    const app = await newApp();
    app._openForm({ date: new Date(2026, 11, 20) });
    app._setForm({ location: "Aeroporto" });
    click(app._renderLeaveTime(app._form), "Outro");
    assert.match(spoken(app), /para chegar · 30 minutos antes/);
    click(app._renderLeaveTime(app._form), "Outro"); // aberto, não volta para o começo
    assert.deepEqual(app._form.sairOutro, { n: 30, unit: "minutos" });
    app._setForm({ sairOutro: { n: 3, unit: "horas" } });
    assert.deepEqual(app._leaveForm(app._form), { sair: 180 });
    app._setForm({ sairOutro: { n: "", unit: "horas" } });
    assert.throws(() => app._leaveForm(app._form), /^Error: Avisar a hora de sair: /);
    assert.match(spoken(app), /· Outro/);
    app._setForm({ location: "" });
    assert.deepEqual(app._leaveForm(app._form), {}, "sem lugar, sem aviso");
    app._setForm({ mode: "edit", sairEra: 10 });
    assert.deepEqual(app._leaveForm(app._form), { sair: null });
  });

  it("cria, abre de novo com o que ficou, e a ficha diz", async () => {
    const app = await newApp();
    const cal = app._defaultCal();
    app._openForm({ date: new Date(2026, 11, 20) });
    app._setForm({ title: "Consulta", location: "Clínica Boa Vista", sair: 45 });
    await app._saveForm();
    const raw = app.api.model.calendars[cal].events.at(-1);
    assert.deepEqual(app.api.sair, { [`${cal}|${raw.uid}`]: 45 });
    app._home = { ...app._home, sair: { tem: true, de: app.api.sair } };
    const e = toEvent(cal, { ...raw, start: "2026-12-20T15:00:00-03:00", end: "2026-12-20T16:00:00-03:00" });
    app._openForm({ event: e, ev: e });
    assert.equal(text(app._renderLeaveFact(e)), "Avisa a hora de sair, para chegar 45 minutos antes");
    app._now = new Date(2026, 11, 20, 13).getTime();
    app._home.sair.agora = { [e.key]: { sai: new Date(2026, 11, 20, 13, 40).getTime(), min: 35 } };
    assert.equal(text(app._renderLeaveFact(e)), "Saia às 13:40 · 35 minutos de carro");
    app._home.sair.agora[e.key].credito = "© TomTom";
    assert.equal(text(app._renderLeaveFact(e)), "Saia às 13:40 · 35 minutos de carro · © TomTom");
    assert.equal(text(app._renderLeaveFact({ ...e, location: "" })), "");
    assert.equal(text(app._renderLeaveFact({ ...e, allDay: true })), "");
    assert.equal(app._leaveFrom({ ...e, kind: { kind: "remedio" } }), null);
    app._home.sair.de[e.key] = -1;
    assert.equal(app._leaveFrom(e), null, "tirado só deste dia");
  });

  it("o cartão das Integrações: a chave ou o caminho no EconomIA", async () => {
    const app = await newApp({ on: false });
    const hasSaved = [];
    app._saveAppPrefs = (p) => hasSaved.push(p);
    assert.match(text(app._renderLeavePanel()), /Hora de sair .*Você escolhe em cada compromisso com Local\./);
    fire(app._renderLeavePanel(), "Avisar a hora de sair", "change", { target: { checked: true } });
    fire(app._renderLeavePanel(), "Avisar a hora de sair", "change", { target: { checked: false } });
    assert.deepEqual(hasSaved, [{ sair_on: true }, { sair_on: null }]);
    const without = await newApp({ semEconomia: true });
    assert.match(text(without._renderLeavePanel()), /O trânsito vem do EconomIA\. Lá, ligue Mais › Configurações › Integrações/);
  });
});
