// tests/ui: os ajudantes do app inteiro (com a MockApi da prévia): a entrada que sobrou da câmera sai no Voltar; escrever
// no campo recusado tira o vermelho; o Abrir no Home Assistant e a vibração só com a ponte do app; o relógio da Tela
// cheia com a temperatura (a primeira weather.* que responde, sem ela nada); o primeiro nome de quem usa e se é
// administrador, do app ou do Home Assistant em volta.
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
const { render } = await import("../_lit.mjs");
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


describe("the helpers of the app", () => {
  it("the entry left by the camera goes back only on the window's own entry", async () => {
    const app = await open();
    let laps = 0;
    history.back = () => laps++;
    app._leftoverGoes();
    app._leftover = true;
    history.state = { rvSheet: true, rvStep: true };
    app._leftoverGoes();
    app._leftover = true;
    history.state = { rvSheet: true, rvSub: true };
    app._leftoverGoes();
    app._leftover = true;
    history.state = null;
    app._leftoverGoes();
    assert.equal(laps, 0);
    app._leftover = true;
    history.state = { rvSheet: true };
    app._leftoverGoes();
    assert.equal(laps, 1);
    assert.equal(app._leftover, false);
  });

  it("writing in the refused field takes the red away; another field keeps it", async () => {
    const app = await open();
    app._form = {};
    app._missing = "title";
    app._setForm({ notes: "x" });
    assert.equal(app._missing, "title");
    app._setForm({ title: "Dentista" });
    assert.equal(app._missing, "");
    assert.equal(app._form.title, "Dentista");
  });

  it("Abrir no Home Assistant and the vibration go through the bridge of the app, when there is one", async () => {
    const app = await open();
    const seen = [];
    app.env = null;
    app._openInHA("/config");
    app._haptic("light");
    app.env = {};
    app._openInHA("/config");
    app._haptic("light");
    app.env = { openInHA: (p) => seen.push(["abrir", p]), haptic: (t) => seen.push(["vibrar", t]) };
    app._openInHA("/config/areas");
    app._haptic("success");
    assert.deepEqual(seen, [["abrir", "/config/areas"], ["vibrar", "success"]]);
  });

  it("the clock of the Tela cheia: the temperature of the first weather that answers; none: only the hour", async () => {
    const app = await open();
    const home = (states, user) => (globalThis.parent = { document: { querySelector: () => ({ hass: { states, user } }) } });
    home({
      "weather.b": { entity_id: "weather.b", state: "rainy", attributes: { temperature: 18.6, friendly_name: "Casa" } },
      "weather.a": { entity_id: "weather.a", state: "unavailable", attributes: { temperature: 30 } },
      "sensor.x": { entity_id: "sensor.x", state: "1", attributes: {} },
    });
    let h = render(app._fullClock()).html;
    assert.match(h, /full-temp" title="Casa">[^]*19°/);
    home({ "weather.c": { entity_id: "weather.c", state: "sunny", attributes: { temperature: 25 } } });
    assert.match(render(app._fullClock()).html, /title="Tempo">[^]*25°/, "no name: Tempo");
    home({ "weather.c": { entity_id: "weather.c", state: "sunny" } });
    assert.doesNotMatch(render(app._fullClock()).html, /full-temp/, "no attributes: no temperature");
    home({ "weather.c": { entity_id: "weather.c", state: "sunny", attributes: { temperature: "?" } } });
    assert.doesNotMatch(render(app._fullClock()).html, /full-temp/);
    home(undefined);
    h = render(app._fullClock()).html;
    assert.doesNotMatch(h, /full-temp/);
    assert.match(h, /full-clock/);
  });

  it("the first name and the admin: from the app, else the Home Assistant around, else nobody (and admin)", async () => {
    const app = await open();
    const home = (user) => (globalThis.parent = { document: { querySelector: () => ({ hass: { user } }) } });
    app._user = { name: "Ana Maria" };
    home({ name: "Beto", is_admin: false });
    assert.equal(app._userName(), "Ana");
    assert.equal(app._isAdmin(), false);
    app._user = {};
    assert.equal(app._userName(), "Beto");
    home({ is_admin: 1 });
    assert.equal(app._userName(), "");
    assert.equal(app._isAdmin(), true);
    globalThis.parent = globalThis;
    assert.equal(app._isAdmin(), true, "no Home Assistant around: the screen shows what is of the admin");
  });
});

describe("the form as a Home Assistant event (_eventFromForm)", () => {
  it("no date; all day of several days; weekly with days starts on the first chosen one; the time ends after midnight or too soon; notes and place", async () => {
    const app = await open();
    assert.throws(() => app._eventFromForm({ title: "Festa", date: "" }), /Escolha a data/);
    assert.throws(() => app._eventFromForm({ title: "  ", date: "2026-11-17" }), (e) => e.campo === "title");
    assert.deepEqual(app._eventFromForm({ title: "Viagem", date: "2026-11-17", endDate: "2026-11-19", allDay: true }), { summary: "Viagem", start: "2026-11-17", end: "2026-11-20" });
    assert.deepEqual(app._eventFromForm({ title: "Feriado", date: "2026-11-17", endDate: "2026-11-10", allDay: true }), { summary: "Feriado", start: "2026-11-17", end: "2026-11-18" }, "an end before the start: one day");
    // 17/11/2026 is a Tuesday: weekly on Thursdays starts on the 19th, and its end moves with it
    const without = app._eventFromForm({ title: "Pilates", date: "2026-11-17", endDate: "2026-11-18", allDay: true, repeat: "WEEKLY", rrule: "FREQ=WEEKLY;BYDAY=TH" });
    assert.deepEqual([without.start, without.end, without.rrule], ["2026-11-19", "2026-11-21", "FREQ=WEEKLY;BYDAY=TH"]);
    const one = app._eventFromForm({ title: "Pilates", date: "2026-11-17", allDay: true, repeat: "WEEKLY", rrule: "FREQ=WEEKLY;BYDAY=TH", rid: "20261117" });
    assert.equal(one.start, "2026-11-17", "one day of the series: where it is");
    const nightTime = app._eventFromForm({ title: "Plantão", date: "2026-11-17", start: "22:00", end: "06:00", location: " Hospital ", notes: " levar crachá " });
    assert.match(nightTime.start, /^2026-11-17T22:00/);
    assert.match(nightTime.end, /^2026-11-18T06:00/);
    assert.deepEqual([nightTime.location, nightTime.description, nightTime.rrule], ["Hospital", "levar crachá", undefined]);
    const isEqual = app._eventFromForm({ title: "X", date: "2026-11-17", start: "10:00", end: "10:00", endDate: "2026-11-16" });
    assert.match(isEqual.end, /T10:00/);
    assert.match(isEqual.end, /^2026-11-18/, "ends when it starts: the next day");
    const defaultValue = app._eventFromForm({ title: "X", date: "2026-11-17", repeat: "DAILY", rrule: "FREQ=WEEKLY" }, {});
    assert.equal(defaultValue.rrule, "FREQ=DAILY", "the repetition changed: the new one");
    assert.match(defaultValue.start, /T09:00/);
    assert.equal(app._eventFromForm({ title: "X", date: "2026-11-17", repeat: "DAILY" }, { keepRrule: false }).rrule, undefined);
  });
});
