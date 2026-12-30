// tests/ui: editar e apagar um evento no app inteiro (com a MockApi da prévia, como o app-screens.test.mjs), conferindo o que
// vai para o Home Assistant e o que a pessoa lê:
// - mudar o calendário: cria no novo e apaga do antigo («Compromisso movido para …»);
// - um calendário que não muda eventos, só cria e apaga (o Google no Home Assistant): apaga e cria de novo; se criar falha,
//   o de antes volta; um que nem isso: «Esse calendário não deixa mudar compromissos»;
// - um que se repete (o Pilates): a pergunta Só este, Este e os próximos ou Toda a série, ao salvar e ao apagar;
// - um que não se repete: a confirmação, o Apagar e o Desfazer, que cria de novo.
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
const { text } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));

/** O app aberto, com o que ele diz (os avisos) e o que manda ao Home Assistant (criar, mudar, apagar) anotados. */
async function open() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  assert.equal(app._ready, true, app._bootError || "the app opened");
  app._path = "/calendario";
  const notices = [];
  app._showToast = (t, action) => notices.push([t, action]);
  const done = [];
  for (const m of ["createEvent", "updateEvent", "deleteEvent", "trazDeVolta"]) {
    const orig = app.api[m].bind(app.api);
    app.api[m] = async (...a) => {
      done.push([m, ...a]);
      if (app.falha && app.falha[m]) throw new Error(app.falha[m]);
      return orig(...a);
    };
  }
  const today = new Date();
  const src = new Date(today.getFullYear(), today.getMonth() - 1, 1), until = new Date(today.getFullYear(), today.getMonth() + 2, 1);
  app._store.ensure(src, until);
  // na máquina lenta do GitHub os calendários chegam aos poucos: espera os eventos simples, os que se repetem e o dos remédios
  const readyItems = () => {
    const q = app._store.query(src, until);
    return allItems(app, q, false).length > 1 && allItems(app, q, true).length > 0 && q.some((x) => x.kind && x.kind.kind === "remedio" && x.rid && app._cal(x.cal).canUpdate);
  };
  for (let i = 0; i < 250 && !readyItems(); i++) await waits(20);
  const evs = app._store.query(src, until);
  return { app, avisos: notices, feito: done, evs };
}
/** Um evento simples (sem modelo), que se repete ou não, num calendário que cria, muda e apaga (não um de feriados). */
const allItems = (app, evs, repeats) =>
  evs.filter((e) => {
    const c = app._cal(e.cal);
    return c && c.canCreate && c.canUpdate && c.canDelete && !e.kind && !e.gerencia && !e.todo && !e.movedDone && !/#/.test(e.description || "") && !!e.rid === repeats && !e.allDay;
  });
const simple = (app, evs, repeats) => allItems(app, evs, repeats)[0];
/** As ocorrências de uma série (o Pilates de cada semana), cada uma para um caso. */
const series = (app, evs) => {
  const one = simple(app, evs, true);
  return allItems(app, evs, true).filter((e) => e.uid === one.uid);
};
/** O que o calendário deixa fazer (1 criar, 2 apagar, 4 mudar), como o Home Assistant diz. */
function allows(app, cal, features) {
  const st = app._states[cal];
  app._states = { ...app._states, [cal]: { ...st, attributes: { ...st.attributes, supported_features: features } } };
}

describe("editing an event", () => {
  it("another calendar: one order, with where it was and where it goes (1.222.0)", async () => {
    const { app, avisos: notices, feito: done, evs } = await open();
    const e = simple(app, evs, false);
    assert.ok(e, "a plain event in the preview");
    app._openForm({ ev: e });
    assert.equal(app._form.mode, "edit");
    const other = app._writable().find((c) => c.id !== e.cal && c.canUpdate && c.canDelete);
    app._setForm({ cal: other.id, title: "Consulta" });
    await app._saveForm();
    assert.deepEqual(done.map((f) => [f[0], f[1], f[2], f[3].summary, f[4].para, f[4].antes.uid]), [["updateEvent", e.cal, e.uid, "Consulta", other.id, e.uid]]);
    assert.match(notices.at(-1)[0], /^Compromisso movido para /);
    assert.equal(app._sheet, null, "the sheet closes");
  });

  it("revisão: the calendar refuses the change: it says so, and the sheet stays with what was written; the Enter again while saving does nothing", async () => {
    const { app, avisos: notices, feito: done, evs } = await open();
    const e = simple(app, evs, false);
    app._openForm({ ev: e });
    const other = app._writable().find((c) => c.id !== e.cal && c.canUpdate && c.canDelete);
    app._setForm({ cal: other.id, title: "Consulta" });
    app.falha = { updateEvent: "fora do ar" };
    await app._saveForm();
    app.falha = null;
    assert.deepEqual([done.map((f) => f[0]), notices.at(-1)[0]], [["updateEvent"], "Não consegui salvar: fora do ar"]);
    assert.deepEqual([app._sheet, app._form.title, app._form.saving], ["form", "Consulta", false]);
    done.length = 0;
    app._openForm({ ev: e });
    app._setForm({ title: "Outra", saving: true });
    await app._saveForm();
    assert.deepEqual(done, []);
  });

  it("a calendar that only creates and deletes (the Google one): one order too, and the server does the rest; refused, the sheet stays", async () => {
    const { app, avisos: notices, feito: done, evs } = await open();
    const l = allItems(app, evs, false);
    const e = l[0];
    const e2 = l.find((x) => x.uid !== e.uid);
    assert.ok(e && e2, "two plain events");
    allows(app, e.cal, 3);
    allows(app, e2.cal, 3);
    assert.equal(app._canEdit(e.cal), true, "it can still be edited");
    app._openForm({ ev: e });
    app._setForm({ title: "Consulta nova" });
    await app._saveForm();
    assert.deepEqual(done.map((f) => [f[0], f[4].para, f[4].antes.uid]), [["updateEvent", undefined, e.uid]]);
    assert.equal(notices.at(-1)[0], "Compromisso salvo");
    done.length = 0;
    app._openForm({ ev: e2 });
    app._setForm({ title: "Outra" });
    app.falha = { updateEvent: "sem conexão" };
    await app._saveForm();
    app.falha = null;
    assert.deepEqual(done.map((f) => f[0]), ["updateEvent"]);
    assert.equal(notices.at(-1)[0], "Não consegui salvar: sem conexão");
    assert.equal(app._sheet, "form", "the sheet stays, with what was written");
    assert.equal(app._form.saving, false);
  });

  it("1.221.0: sem conexão, a frase da família e o que foi escrito na janela; a mudança que o app ainda vai terminar diz isso, e o Salvar de novo não repete", async () => {
    const { app, avisos: notices, evs } = await open();
    const [e, e2] = allItems(app, evs, false);
    const dropAmount = async () => { throw Object.assign(new Error("Sem conexão com o Home Assistant. Tente de novo."), { code: "ha_fora" }); };
    const { updateEvent } = app.api;
    app._openForm({ ev: e });
    app._setForm({ title: "Consulta nova", notes: "Levar o exame" });
    app.api.updateEvent = dropAmount;
    await app._saveForm();
    app.api.updateEvent = updateEvent;
    assert.equal(notices.at(-1)[0], "Sem conexão com o Home Assistant. Tente de novo.");
    assert.deepEqual([app._sheet, app._form.saving, app._form.title, app._form.notes], ["form", false, "Consulta nova", "Levar o exame"]);
    // O Google: o Home Assistant caiu no meio da troca, e o app a terminou quando ele voltou
    allows(app, e2.cal, 3);
    app._openForm({ ev: e2 });
    app._setForm({ title: "Outra" });
    const sentence = "O Home Assistant não respondeu. Quando ele voltar, o CronologIA termina a mudança.";
    app.api.updateEvent = async (...a) => { await updateEvent(...a); throw Object.assign(new Error(sentence), { code: "termina" }); };
    await app._saveForm();
    app.api.updateEvent = updateEvent;
    assert.deepEqual([notices.at(-1)[0], app._sheet, app._form.title, app._form.uid], [sentence, "form", "Outra", e2.uid]);
    app._setForm({ notes: "Levar o exame" });
    await app._saveForm();
    assert.deepEqual([app._sheet, notices.at(-1)[0]], [null, "Compromisso salvo"], "sem perguntar: quem mudou foi esta janela");
    const la = app.api.model.calendars[e2.cal].events.filter((x) => ["Outra", e2.summary].includes(x.summary) && !x.rrule);
    assert.deepEqual(la.map((x) => [x.summary, x.description]), [["Outra", "Levar o exame"]]);
  });

  it("1.222.0: o Adicionar sem resposta: o Salvar de novo é o mesmo pedido, com o mesmo número; outra janela tem outro", async () => {
    const { app, feito: done } = await open();
    const fair = async () => {
      app._openForm({ date: new Date() });
      app._setForm({ title: "Feira" });
      await app._saveForm();
    };
    app.falha = { createEvent: "O Home Assistant não respondeu. Espere um pouco e tente de novo." };
    await fair();
    app.falha = null;
    await app._saveForm();
    await fair();
    const [a, b, c] = done.map((f) => f[3]);
    assert.match(a.pedido, /^\d+-0\.\d+$/);
    assert.deepEqual([a.deNovo, b, c.deNovo, c.pedido === a.pedido], [false, { pedido: a.pedido, deNovo: true }, false, false]);
  });

  it("a calendar that changes nothing: it says so", async () => {
    const { app, avisos: notices, feito: done, evs } = await open();
    const e = simple(app, evs, false);
    app._openForm({ ev: e });
    allows(app, e.cal, 1);
    app.api.model.calendars[e.cal].features = 1;
    assert.equal(app._canEdit(e.cal), false);
    app._setForm({ title: "Nada" });
    await app._saveForm();
    assert.equal(done.length, 1);
    assert.equal(notices.at(-1)[0], "Não consegui salvar: Esse calendário não deixa mudar compromissos");
  });

  it("one that repeats: Só este changes only this one; Este e os próximos, from here on", async () => {
    const { app, avisos: notices, feito: done, evs } = await open();
    const [e, after] = series(app, evs);
    assert.ok(e && e.rid && after, "the Pilates, every week");
    app._openForm({ ev: e });
    app._setForm({ title: "Pilates com a Ana" });
    await app._saveForm();
    assert.equal(app._sheet, "scope", "it asks what to change");
    assert.match(text(app.render()), /Só este/);
    await app._applyScope("one");
    assert.equal(done[0][0], "updateEvent");
    assert.deepEqual(done[0][4], { recurrenceId: e.rid, range: undefined });
    assert.equal(done[0][3].rrule, undefined, "this one no longer repeats");
    assert.equal(notices.at(-1)[0], "Só este compromisso foi alterado");
    app._openForm({ ev: after });
    app._setForm({ title: "Pilates novo" });
    await app._saveForm();
    await app._applyScope("future");
    assert.deepEqual(done[1][4], { recurrenceId: after.rid, range: "THISANDFUTURE" });
    assert.equal(notices.at(-1)[0], "Este e os próximos foram alterados");
  });
});

describe("1.222.0: o X da pergunta «Mudar compromisso que se repete»", () => {
  const closes = (app) => {
    const before = history.state;
    history.state = { ...before, rvSheet: true, rvSub: true }; // a entrada da pergunta (o histórico de mentira não guarda)
    app._requestClose();
    history.state = before;
  };
  it("volta para a janela com o que foi escrito, e o Salvar pergunta de novo; o calendário que não muda deixa a pergunta aberta", async () => {
    const { app, feito: done, evs } = await open();
    const [e] = series(app, evs);
    app._openForm({ ev: e });
    app._setForm({ title: "Pilates com a Ana", notes: "Levar a toalha" });
    await app._saveForm();
    assert.equal(app._sheet, "scope");
    closes(app);
    assert.deepEqual([app._sheet, app._form.title, app._form.notes, !!app._form.saving], ["form", "Pilates com a Ana", "Levar a toalha", false]);
    assert.equal(app._hasChanged(), true, "fechar a janela agora pergunta pelo que foi escrito");
    app._setForm({ title: "Pilates com o Beto" });
    await app._saveForm();
    assert.deepEqual([app._sheet, app._form.title], ["scope", "Pilates com o Beto"]);
    app.falha = { updateEvent: "o Home Assistant não respondeu" };
    await app._applyScope("one");
    assert.deepEqual([app._sheet, app._form.saving], ["scope", false]);
    closes(app);
    assert.deepEqual([app._sheet, app._form.title], ["form", "Pilates com o Beto"]);
    app.falha = {};
    await app._saveForm();
    await app._applyScope("one");
    assert.deepEqual([app._sheet, app._parentSheet, done.at(-1)[3].summary], [null, null, "Pilates com o Beto"]);
  });

  it("um remédio que se repete também", async () => {
    const { app, evs } = await open();
    const e = evs.find((x) => x.kind && x.kind.kind === "remedio" && x.rid && app._cal(x.cal).canUpdate);
    assert.ok(e, "um remédio que se repete");
    app._openForm({ ev: e });
    app._setForm({ title: "Remédio novo" });
    await app._saveForm();
    assert.equal(app._sheet, "scope");
    closes(app);
    assert.deepEqual([app._sheet, app._form.title], ["form", "Remédio novo"]);
  });
});

describe("deleting an event", () => {
  it("one that repeats: only this one, this and the next ones, or the whole series", async () => {
    const { app, avisos: notices, feito: done, evs } = await open();
    const oc = series(app, evs);
    assert.ok(oc.length >= 4, "a few weeks of Pilates");
    let e;
    const deletes = async (choice, i) => {
      e = oc[i];
      app._askDelete(e);
      assert.equal(app._sheet, "scope");
      await app._applyScope(choice);
      return done.at(-1);
    };
    const one = await deletes("one", 0);
    assert.deepEqual(one.slice(0, 4), ["deleteEvent", e.cal, e.uid, { recurrenceId: e.rid, range: undefined, antes: e.raw }]);
    assert.deepEqual([notices.at(-1)[0], notices.at(-1)[1].label], ["Compromisso apagado", "Desfazer"]);
    assert.deepEqual((await deletes("future", 2))[3], { recurrenceId: oc[2].rid, range: "THISANDFUTURE", antes: oc[2].raw });
    assert.equal(notices.at(-1)[0], "Este e os próximos foram apagados");
    // O Desfazer é o Trazer de volta dos Apagados
    const when = oc[2].start.getTime();
    const la = () => app.api.model.occurrences(oc[2].cal, when, when + 1).filter((x) => x.summary === oc[2].summary).length;
    assert.equal(la(), 0);
    await notices.at(-1)[1].run();
    assert.deepEqual([done.at(-1)[0], la()], ["trazDeVolta", 1]);
    assert.match(notices.at(-1)[0], /^De volta no calendário /);
    assert.deepEqual((await deletes("all", 1))[3], { antes: oc[1].raw });
    assert.equal(notices.at(-1)[0], "A série toda foi apagada");
    app.falha = { deleteEvent: "o Home Assistant não respondeu" };
    await deletes("one", 3);
    assert.equal(notices.at(-1)[0], "Não consegui: o Home Assistant não respondeu");
    assert.equal(app._sheet, "scope", "the question stays");
  });

  it("one that does not repeat: the confirmation, Apagar, and Desfazer creates it again", async () => {
    const { app, avisos: notices, feito: done, evs } = await open();
    const e = simple(app, evs, false);
    app._askDelete(e);
    assert.equal(app._sheet, "confirm");
    assert.match(app._form.title, /^Apagar “/);
    assert.match(app._form.text, /O compromisso sai do calendário/);
    await app._form.run();
    assert.deepEqual(done.map((f) => f[0]), ["deleteEvent"]);
    const [t, undo] = notices.at(-1);
    assert.equal(t, "Compromisso apagado");
    assert.equal(undo.label, "Desfazer");
    await undo.run();
    assert.equal(done[1][0], "trazDeVolta");
    assert.match(notices.at(-1)[0], /^De volta no calendário /);
    app._askDelete(e);
    app.falha = { deleteEvent: "sem conexão" };
    await app._form.run();
    assert.equal(notices.at(-1)[0], "Não consegui apagar: sem conexão");
  });
});
