// tests/ui: Calendário › Semana ou Dia › Qualquer hora, no app inteiro (com a MockApi da prévia): as rotinas, as tarefas,
// as manutenções e as contas do dia sem horário, para marcar; marcar uma rotina de hoje põe ela entre as feitas (o
// «n de m feitas» sobe) e desmarcar tira; um dia sem nada diz «Nada sem horário neste dia».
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
const { text, controls, render } = await import("../_lit.mjs");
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
  app._path = "/calendario";
  const today = new Date();
  const src = new Date(today.getFullYear(), today.getMonth(), today.getDate() - 7), until = new Date(today.getFullYear(), today.getMonth(), today.getDate() + 8);
  app._store.ensure(src, until);
  for (let i = 0; i < 50 && !app._store.query(src, until).length; i++) await waits(20);
  return app;
}
// o «n de m feitas» da janela (logo depois do título dela)
const doneList = (app) => {
  const t = text(app.render());
  return Number((/· (\d+) de \d+ feitas?/.exec(t.slice(t.lastIndexOf("Qualquer hora"))) || [])[1]);
};

describe("Qualquer hora", () => {
  it("today's routines without a time, to mark: marking one counts it as done; unmarking takes it back", async () => {
    const app = await open();
    app._openAnyDay(new Date());
    assert.equal(app._sheet, "anyday");
    const t = text(app.render());
    assert.match(t, /Qualquer hora/);
    assert.match(t, /Hoje/i, "the day, as people say it");
    // o que já foi feito hoje chega com o índice da casa, um instante depois: espera ficar parado
    let before = doneList(app);
    for (let i = 0; i < 10; i++) {
      await waits(150);
      const now = doneList(app);
      if (now === before && i >= 2) break;
      before = now;
    }
    assert.ok(Number.isFinite(before), t.slice(0, 200));
    const checks = (on) => controls(app.render()).filter((c) => (on ? /^Desmarcar /.test(c.aria) : /^Marcar /.test(c.aria)) && c.on.click);
    const mark = checks(false);
    assert.ok(mark.length > 0, "the house of the preview has something to mark today");
    await mark[0].on.click({ preventDefault() {}, stopPropagation() {} });
    await waits(50);
    if (app._sheet === "who") {
      // a rotina com pontos pergunta quem fez (com duas pessoas ou mais)
      assert.match(text(app.render()), /Quem fez/);
      const who = controls(app.render()).filter((c) => /who-btn/.test(c.attrs) && !/todos/.test(c.attrs));
      assert.ok(who.length >= 2, "a button for each person");
      await who[0].on.click({ preventDefault() {}, stopPropagation() {} });
      await waits(50);
      app._openAnyDay(new Date());
    }
    for (let i = 0; i < 100 && doneList(app) === before; i++) await waits(20);
    assert.equal(doneList(app), before + 1, "one more done");
    const unmark = checks(true);
    assert.ok(unmark.length > 0, "the one done can be unmarked");
    await unmark[0].on.click({ preventDefault() {}, stopPropagation() {} });
    await waits(50);
    if (app._sheet !== "anyday") app._openAnyDay(new Date());
    for (let i = 0; i < 100 && doneList(app) !== before; i++) await waits(20);
    assert.equal(doneList(app), before, "back as it was");
  });

  it("Procurar on top filters the lines; nothing found says so; opening again starts clean", async () => {
    const app = await open();
    app._openAnyDay(new Date());
    for (let i = 0; i < 50 && !/Marcar /.test(controls(app.render()).map((c) => c.aria).join(" ")); i++) await waits(20);
    const rows = () => controls(app.render()).filter((c) => /^(Des)?[Mm]arcar /.test(c.aria || "")).map((c) => c.aria.replace(/^(Des)?[Mm]arcar /, ""));
    const everyOne = rows();
    assert.ok(everyOne.length >= 2, `the preview has lines today (${everyOne})`);
    assert.match(render(app.render()).html, /aria-label="Procurar no Qualquer hora"/);
    const target = everyOne[0].split(" ")[0];
    app._search = { qhora: target };
    const found = rows();
    assert.ok(found.length >= 1 && found.length < everyOne.length + 1 && found.every((l) => text(app.render()).includes(l)), `${target}: ${found}`);
    app._search = { qhora: "zzzz nada" };
    assert.equal(rows().length, 0);
    assert.match(text(app.render()), /Nada com esse nome\. Tente outra palavra\./);
    assert.doesNotMatch(text(app.render()), /Nada sem horário/);
    app._openAnyDay(new Date());
    assert.equal(rows().length, everyOne.length, "a new opening, no search");
  });

  it("Mês: Procurar on top of the list of the chosen day; nothing found says so; a day with nothing has no Procurar", async () => {
    const app = await open();
    app._cursor = new Date();
    const rows = () => (render(app._renderMonth()).html.match(/class="ev-row/g) || []).length;
    for (let i = 0; i < 50 && !rows(); i++) await waits(20);
    const everyOne = rows();
    assert.ok(everyOne >= 2, `the preview has events today (${everyOne})`);
    assert.match(render(app._renderMonth()).html, /<div class="day-search">[\s\S]*aria-label="Procurar neste dia"/);
    const h0 = new Date(new Date().setHours(0, 0, 0, 0));
    const seen = text(app._renderMonth());
    const title = ((app._events(h0, new Date(h0.getTime() + 864e5)).find((e) => e.summary && seen.includes(e.summary)) || {}).summary || "").split(" ")[0];
    assert.ok(title, "a title to look for");
    app._search = { mesdia: title };
    const found = rows();
    assert.ok(found >= 1 && found <= everyOne, `${title}: ${found} of ${everyOne}`);
    app._search = { mesdia: "zzzz nada" };
    assert.equal(rows(), 0);
    const t = text(app._renderMonth());
    assert.match(t, /Nada com esse nome\. Tente outra palavra\./);
    assert.doesNotMatch(t, /Nada marcado/);
    app._search = {};
    const far = new Date();
    far.setFullYear(far.getFullYear() + 3);
    app._cursor = far;
    assert.doesNotMatch(render(app._renderMonth()).html, /Procurar neste dia/);
  });

  it("1.161.0: Calendário has the title of every screen, the month below it; the Procurar of Mês sits above the day card", async () => {
    const app = await open();
    app._cursor = new Date();
    app._mode = "mes";
    const h = render(app._renderCalendar()).html;
    assert.match(h, /<h1 class="page-title"><span class="more-ic page-ic"[^>]*><svg[\s\S]*?<\/svg><\/span>Calendário<\/h1>/, "the title with its icon");
    assert.match(h, /<header class="brand-head">/, "the top of every screen");
    assert.match(h, /<h2 class="cal-month-name">[A-ZÇ][a-zç]+/, "the month below, smaller");
    assert.doesNotMatch(h, /class="cal-title"/, "not the class of the date picker (calendar.js), that centers it");
    for (let i = 0; i < 50 && !/day-search/.test(render(app._renderMonth()).html); i++) await waits(20);
    const m = render(app._renderMonth()).html;
    const search = m.indexOf('class="day-search"'), card = m.indexOf('class="panel agenda day-panel"');
    assert.ok(search > 0 && card > search, `the Procurar before the day card (${search}, ${card})`);
    assert.doesNotMatch(m.slice(card), /Procurar neste dia/, "and not inside it");
  });

  it("a day far away has nothing without a time", async () => {
    const app = await open();
    const far = new Date();
    far.setFullYear(far.getFullYear() + 3);
    app._openAnyDay(far);
    assert.match(text(app.render()), /Nada sem horário neste dia\./);
    assert.match(text(app.render()), /· 0 de 0 feitas/);
  });
});
