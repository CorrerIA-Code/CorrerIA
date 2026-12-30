// CronologIA: o Avisar antes na janela do compromisso, a linha dele na ficha, o «Bate com» e a chave das Opções. Tudo inventado (a prévia).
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
const { render, click, fire, controls, text, noSite } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { toEvent } = await import("../../frontend/src/core/events.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));

async function newApp() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await waits(10);
  return app;
}
const field = (app) => app._renderNotifyBefore(app._form);
const spoken = (app) => text(field(app));

describe("o Avisar antes na janela", () => {
  it("começa sem aviso; as prontas, o Outro com a faixa de cada unidade e quem recebe", async () => {
    const app = await newApp();
    app._openForm({ date: new Date(2026, 11, 20) });
    await waits(0);
    assert.match(spoken(app), /^Avisar antes · Não Não 10 minutos 1 hora 1 dia Outro$/);
    click(field(app), "1 hora");
    assert.equal(app._form.avisar, 60);
    assert.match(spoken(app), /^Avisar antes · 1 hora .*Outro .+\.$/, "e em que celular chega");
    click(field(app), "Outro");
    assert.deepEqual(app._form.avisarOutro, { n: 1, unit: "horas" }, "parte da que estava");
    fire(field(app), "Quanto antes avisar", "input", { target: { value: "99" } });
    assert.match(spoken(app), /De 1 a 72 horas/);
    assert.throws(() => app._notifyFromForm(app._form), /^Error: Avisar antes: de 1 a 72 horas$/);
    fire(field(app), "Quanto antes avisar", "input", { target: { value: "3" } });
    assert.match(spoken(app), /^Avisar antes · 3 horas/);
    assert.deepEqual(app._notifyFromForm(app._form), { avisar: 180 });
    click(field(app), "Não");
    assert.deepEqual([app._form.avisar, app._form.avisarOutro, app._notifyFromForm(app._form)], [null, null, {}], "sem aviso num novo: nada a mandar");
  });

  it("o Dia todo troca as escolhas: No dia, 1 dia e o Outro em dias, às 9h", async () => {
    const app = await newApp();
    app._openForm({ date: new Date(2026, 11, 20) });
    await waits(0);
    click(field(app), "10 minutos");
    app._setForm({ allDay: true, ...app._notifyAllDay(app._form, true) });
    assert.match(spoken(app), /^Avisar antes · No dia Não No dia 1 dia Outro .*às 9h/);
    click(field(app), "Outro");
    assert.match(spoken(app), /^Avisar antes · 2 dias/);
    assert.doesNotMatch(spoken(app), /horas|minutos/);
    app._setForm({ allDay: false, ...app._notifyAllDay({ ...app._form, avisar: 0, avisarOutro: null }, false) });
    assert.match(spoken(app), /^Avisar antes · 1 hora/);
  });

  it("um calendário novo: a pergunta vem embaixo do primeiro aviso, uma vez só; Já avisa tira o campo", async () => {
    const app = await newApp();
    app._openForm({ date: new Date(2026, 11, 20) });
    await waits(0);
    const id = app._form.cal;
    await app._saveCalPrefs(id, { avisa: null });
    assert.doesNotMatch(spoken(app), /já avisa no celular/, "sem aviso escolhido, sem a pergunta");
    click(field(app), "1 hora");
    assert.match(spoken(app), /já avisa no celular por outro aplicativo.* Já avisa Não avisa$/);
    click(field(app), "Não avisa");
    await waits(30);
    assert.equal(app._cal(id).avisa, false);
    assert.doesNotMatch(spoken(app), /por outro aplicativo/);
    await app._saveCalPrefs(id, { avisa: null });
    click(field(app), "Já avisa");
    await waits(30);
    assert.equal(render(field(app)).html, "");
    assert.deepEqual(app._notifyFromForm(app._form), {});
  });

  it("num calendário que já avisa por outro aplicativo, o campo não aparece", async () => {
    const app = await newApp();
    app._openForm({ date: new Date(2026, 11, 20) });
    await waits(0);
    await app._saveCalPrefs(app._form.cal, { avisa: true });
    assert.equal(render(field(app)).html, "");
    assert.deepEqual(app._notifyFromForm({ ...app._form, avisar: 60 }), {});
    assert.equal(app._notifyOf({ uid: "x", cal: app._form.cal, key: "k" }), null);
  });

  it("salva junto do compromisso; a ficha diz, a edição abre marcada e o Não tira", async () => {
    const app = await newApp();
    app._openForm({ date: new Date(2026, 11, 20) });
    await waits(0);
    const { cal } = app._form;
    app._setForm({ title: "Consulta da Ana", start: "15:00", end: "16:00", avisar: 1440 });
    await app._saveForm();
    const raw = app.api.model.calendars[cal].events.find((e) => e.summary === "Consulta da Ana");
    assert.equal(app.api.avisar[`${cal}|${raw.uid}`], 1440);
    app._home = { ...app._home, avisar: app.api.avisar };
    app._ixMemo = null;
    const ix = app._ix();
    app._ix = () => ({ ...ix, avisar: app.api.avisar });
    const e = toEvent(cal, raw);
    assert.equal(app._notifyOf(e), 1440);
    assert.equal(text(app._renderNotifyFact(e)), "Avisa 1 dia antes");
    app._openForm({ ev: e });
    await waits(0);
    assert.deepEqual([app._form.avisar, app._notifyFromForm(app._form)], [1440, {}], "sem mudar, nada vai");
    click(field(app), "Não");
    assert.deepEqual(app._notifyFromForm(app._form), { avisar: null });
    // só este dia, sem aviso
    app._ix = () => ({ ...ix, avisar: { ...app.api.avisar, [e.key]: -1 } });
    assert.equal(app._notifyOf(e), null);
    assert.equal(render(app._renderNotifyFact(e)).html, "");
    app._ix = () => ({ ...ix, avisar: { [e.key]: 0 } });
    assert.equal(text(app._renderNotifyFact(e)), "Avisa no dia, às 9h");
  });
});

describe("Bate com", () => {
  it("diz o outro compromisso do mesmo calendário na mesma hora; ele mesmo, o de dia todo e outra hora, não", async () => {
    const app = await newApp();
    app._openForm({ date: new Date(2026, 11, 20) });
    await waits(0);
    const { cal } = app._form;
    const nat = { uid: "nat", summary: "Natação", start: "2026-12-20T15:00:00-03:00", end: "2026-12-20T16:00:00-03:00" };
    const otherItems = [nat, { ...nat, uid: "vio", summary: "Violão", start: "2026-12-20T15:30:00-03:00" }, { ...nat, uid: "fer", summary: "Feira", start: "2026-12-20", end: "2026-12-21" }].map((r) => toEvent(cal, r));
    const asked = [];
    app._store = { ensure: (...a) => asked.push(a), query: (s, e, cals) => otherItems.filter((x) => cals.includes(x.cal) && x.start < e && x.end > s) };
    app._setForm({ date: "2026-12-20", start: "14:30", end: "15:30" });
    assert.equal(text(app._renderMatchesWith(app._form)), "Bate com Natação, 15:00");
    app._setForm({ end: "16:30" });
    assert.equal(text(app._renderMatchesWith(app._form)), "Bate com Natação, 15:00 e mais 1");
    assert.equal(text(app._renderMatchesWith({ ...app._form, mode: "edit", uid: "nat" })), "Bate com Violão, 15:30");
    for (const change of [{ start: "10:00", end: "11:00" }, { allDay: true }, { date: "" }]) assert.equal(render(app._renderMatchesWith({ ...app._form, ...change })).html, "", JSON.stringify(change));
    assert.ok(asked.length > 0, "o dia escolhido é pedido ao calendário");
    // passa da meia-noite
    assert.equal(app._matchesWith({ ...app._form, date: "2026-12-19", start: "23:00", end: "15:10" }).length, 1);
  });
});

describe("embaixo do Avisar antes, quem não recebe", () => {
  it("no Home Assistant, o celular ligado à pessoa; no site, o Receber avisos de A sua conta", async (t) => {
    const app = await newApp();
    app._phoneOwner = () => "";
    app._ix = () => ({ people: [{ name: "Ana", phone: false }] });
    app._peopleCals = () => [{ cal: "calendar.ana", name: "Ana" }];
    const who = () => [{ cal: "calendar.ana" }, { cal: "calendar.casa" }].map((f) => app._notifyWho(f));
    assert.deepEqual(who(), ["Nenhum celular ligado a Ana no Home Assistant.", "Ninguém da casa tem o celular ligado no Home Assistant."]);
    t.after(noSite({ base: "site" }));
    assert.deepEqual(who(), ["Nenhum aparelho de Ana recebe avisos. Para ligar, abra A sua conta nesse aparelho.", "Ninguém da casa ligou os avisos. Cada um liga no próprio aparelho, em A sua conta."]);
    app._form = { nome: "Lixo" };
    const remember = (folks) => ((app._comCelular = folks), text(app._renderRemember()));
    const [ana, beto] = [{ id: "ana", name: "Ana", phone: true }, { id: "beto", name: "Beto", phone: false }];
    assert.match(remember([ana, beto]), /Sem celular para Beto: cada um liga os avisos no próprio aparelho, em A sua conta\./);
    assert.match(remember([beto]), /Ninguém da casa ligou os avisos\./);
    assert.match(remember([]), /Nenhuma pessoa cadastrada no site\./);
  });
});

describe("a chave das Opções", () => {
  it("começa desligada; liga e desliga", async () => {
    const app = await newApp();
    const wasDone = [];
    app._saveAppPrefs = (p) => wasDone.push(p);
    const v = app._renderCalendarNotices();
    assert.match(text(v), /^Avisos da agenda no celular O Avisar antes fica em cada compromisso\. Avisar quando outra pessoa mudar Se alguém adiciona, muda ou apaga um compromisso seu, chega no seu celular\.$/);
    for (const checked of [true, false]) controls(v).find((c) => c.aria === "Avisar quando outra pessoa mudar").on.change({ target: { checked } });
    assert.deepEqual(wasDone, [{ agenda_mudou: true }, { agenda_mudou: null }]);
  });
});
