// tests/ui: Dois editando o mesmo compromisso (edit-conflict.js), no app inteiro (com a MockApi da prévia): o Salvar de um que já existe pergunta quando
// outra pessoa mudou, moveu ou apagou com a janela aberta; nada do que foi escrito se perde sem a pessoa escolher. Antes valia o último Salvar, sem
// aviso.
import { registerHooks } from "node:module";
import { describe, it } from "node:test";
import assert from "node:assert/strict";

registerHooks({ load: (url, ctx, next) => (url.endsWith(".woff2") ? { format: "module", source: `export default ${JSON.stringify(url)};`, shortCircuit: true } : next(url, ctx)) });
globalThis.__APP_VERSION__ = "0.0.0";
const defs = {};
globalThis.customElements = { define: (n, c) => (defs[n] = c), get: (n) => defs[n] };
globalThis.location = new URL("http://localhost:8099/");
globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [name, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[name] !== "function") history[name] = fn;
const { render, text, click } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { toEvent } = await import("../../frontend/src/core/events.js");
const { whatChanged, WAIT_MS } = await import("../../frontend/src/screens/calendar/edit-conflict.js");
const { ymd, addDays, startOfDay, dateShort } = await import("../../frontend/src/helpers/util.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const day = (n) => ymd(addDays(startOfDay(new Date()), n));
const HOME = "calendar.casa";

/**
 * O app aberto, com um evento novo (de Aurora), que a tela e o índice já conhecem, na janela dele; o que o app diz e manda fica
 * anotado. google: o Casa cria e apaga, não edita; vez: a janela aberta em qual das vezes de um que se repete.
 */
async function open(ev, { google = false, vez: occasion = 0, outros: otherItems = [] } = {}) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  const { model } = app.api;
  if (google) model.calendars[HOME].features = 3;
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  const notices = [];
  app._showToast = (t) => notices.push(t);
  const done = [];
  for (const m of ["createEvent", "updateEvent", "deleteEvent"]) {
    const orig = app.api[m].bind(app.api);
    app.api[m] = async (...a) => (done.push([m, ...a]), orig(...a));
  }
  for (const e of [ev, ...otherItems]) model.create(HOME, e);
  const now = async () => (await app.api.listEvents(HOME, new Date(`${day(0)}T00:00:00`).toISOString(), new Date(`${day(30)}T00:00:00`).toISOString())).events;
  const raw = (await now()).filter((e) => e.summary === ev.summary)[occasion];
  assert.ok(raw && raw.uid);
  const week = [startOfDay(new Date()), addDays(new Date(), 8)];
  app._store.ensure(...week);
  app.api._changed(HOME);
  const known = () => app._store.query(...week).some((e) => e.uid === raw.uid) && (!/^#/.test(ev.description) || (app._ix().catalog || []).some((c) => c.uid === raw.uid));
  for (let i = 0; i < 100 && !known(); i++) await waits(10);
  assert.ok(known());
  app._openForm({ ev: toEvent(HOME, raw) });
  const another = (event, opts = {}) => model.update(HOME, { uid: raw.uid, event: { summary: raw.summary, start: raw.start, end: raw.end, description: raw.description, ...event }, ...opts });
  /** O app do outro no calendário do Google: apaga e cria, com outro uid. */
  const redoes = (newItem) => {
    model.remove(HOME, { uid: raw.uid });
    if (newItem) model.create(HOME, { ...ev, ...newItem });
  };
  /** Toca numa das opções da pergunta e espera a janela fechar (ou a outra abrir). */
  const chooses = async (which) => {
    click(app._renderChanged(), which);
    for (let i = 0; i < 100 && app._sheet && app._sheet !== "scope"; i++) await waits(10);
  };
  const names = async (name) => (await now()).filter((e) => name.test(e.summary)).map((e) => [e.summary, e.start.slice(0, 16)]);
  return { app, avisos: notices, feito: done, raw, model, agora: now, outra: another, refaz: redoes, escolhe: chooses, nomes: names, tela: () => text(app.render()) };
}
const QUERY = { summary: "Consulta da Ana", start: day(3), end: day(4), description: "Levar o exame" };

describe("whatChanged", () => {
  it("diz o que mudou, com as palavras da janela; o mesmo escrito de outro jeito não é mudança", () => {
    const a = { summary: "Consulta", start: "2026-12-28T15:00:00-03:00", end: "2026-12-28T16:00:00-03:00", description: "Levar\nexame", rrule: "FREQ=WEEKLY", location: "" };
    const change = (o) => whatChanged(a, { ...a, ...o });
    assert.deepEqual(change({ start: "2026-12-28T18:00:00Z", end: "2026-12-28T19:00:00Z", rrule: "RRULE:FREQ=WEEKLY", description: "Levar\r\nexame ", location: null }), []);
    assert.deepEqual(change({ summary: "Consulta (Ana leva)" }), ["o nome"]);
    assert.deepEqual(change({ start: "2026-12-29T15:00:00-03:00", end: "2026-12-29T16:00:00-03:00" }), ["a data"]);
    assert.deepEqual(change({ end: "2026-12-28T17:00:00-03:00" }), ["o horário"]);
    assert.deepEqual(change({ rrule: undefined, location: "Clínica Sorriso", description: "" }), ["a repetição", "o local", "as observações"]);
    assert.deepEqual(change({ start: "2026-12-28", end: "2026-12-29" }), ["o horário"]);
    // O outro mudou Só este: o calendário dá a vez dele sem a regra, e a série continua
    const occasion = { ...a, uid: "u-1", recurrence_id: "20261228T150000" };
    assert.deepEqual(whatChanged(occasion, { ...occasion, rrule: undefined, summary: "Consulta (Ana leva)" }), ["o nome"]);
    assert.deepEqual(whatChanged(occasion, { ...occasion, rrule: "FREQ=DAILY" }), ["a repetição"]);
    const two = { summary: "Viagem", start: "2026-12-28", end: "2026-12-30" };
    assert.deepEqual(whatChanged(two, { ...two, end: "2026-12-31" }), ["a data"]);
    assert.deepEqual(whatChanged({ ...two, description: "#rotina\nPontos: 5" }, { ...two, description: "#rotina\nPontos: 10" }), ["os detalhes"]);
  });
});

describe("1.221.0: outra pessoa mudou com a janela aberta", () => {
  it("nada mudou: salva, sem perguntar", async () => {
    const { app, avisos: notices, feito: done } = await open(QUERY);
    app._setForm({ title: "Consulta às 15h" });
    await app._saveForm();
    assert.deepEqual([done.map((f) => f[0]), notices.at(-1), app._sheet], [["updateEvent"], "Compromisso salvo", null]);
  });

  it("mudou: diz o que, e nada é salvo; a seta volta com o que foi escrito; Salvar o meu salva por cima", async () => {
    const { app, avisos: notices, feito: done, outra: another, tela: screen, agora: now } = await open(QUERY);
    app._setForm({ title: "Consulta às 15h" });
    another({ summary: "Consulta da Ana (Beto leva)", description: "Levar o exame e o cartão" });
    await app._saveForm();
    assert.deepEqual([app._sheet, done], ["mudou", []]);
    assert.match(screen(), /Este compromisso mudou .*Outra pessoa mudou o nome e as observações com a sua janela aberta\. .*Ver o novo Abre como está agora\. O que você escreveu se perde\. .*Salvar o meu Vale o que está na sua janela\./);
    history.state = { ...history.state, rvSub: true };
    app._requestClose();
    assert.deepEqual([app._sheet, app._form.title, app._form.saving, app._hasChanged()], ["form", "Consulta às 15h", false, true]);
    await app._saveForm();
    assert.equal(app._sheet, "mudou", "e pergunta de novo");
    click(app._renderChanged(), /Salvar o meu/);
    for (let i = 0; i < 100 && app._sheet; i++) await waits(10);
    assert.deepEqual([done.map((f) => [f[0], f[3].summary]), notices.at(-1)], [[["updateEvent", "Consulta às 15h"]], "Compromisso salvo"]);
    assert.ok((await now()).some((e) => e.summary === "Consulta às 15h"));
  });

  it("Ver o novo: a janela com o de agora, sem nada para salvar", async () => {
    const { app, feito: done, outra: another } = await open(QUERY);
    app._setForm({ title: "Consulta às 15h" });
    another({ summary: "Consulta da Ana (Beto leva)" });
    await app._saveForm();
    click(app._renderChanged(), /Ver o novo/);
    assert.deepEqual([app._sheet, app._form.title, app._hasChanged(), app._parentSheet, done], ["form", "Consulta da Ana (Beto leva)", false, null, []]);
    app._setForm({ title: "Consulta da Ana (Beto leva) às 15h" });
    await app._saveForm();
    assert.deepEqual(done.map((f) => [f[0], f[3].summary]), [["updateEvent", "Consulta da Ana (Beto leva) às 15h"]]);
  });

  it("uma rotina feita por outra pessoa, que foi para outro dia: acha no dia novo e pergunta", async () => {
    const { app, feito: done, outra: another, tela: screen } = await open({ summary: "Regar a horta", start: day(1), end: day(2), description: "#rotina\nQuem faz: Ana\nVolta: 9 dias depois de feita" });
    assert.equal(app._form.kind, "rotina");
    app._setForm({ title: "Regar a horta de cima" });
    another({ start: day(9), end: day(10), description: `#rotina\nQuem faz: Ana\nVolta: 9 dias depois de feita\nFeito em: 01/01/2026` });
    await app._saveForm();
    assert.deepEqual([app._sheet, done], ["mudou", []]);
    assert.match(screen(), /Esta rotina mudou .*Outra pessoa mudou a data e os detalhes com a sua janela aberta\./);
  });

  it("uma manutenção feita por outra pessoa, que foi para daqui a 3 anos: acha pelo que o app já sabe, não diz que saiu", async () => {
    const { app, feito: done, raw, outra: another, tela: screen } = await open({ summary: "Trocar extintor", start: day(1), end: day(2), description: "#manutenção\nA cada: 3 anos" });
    another({ start: day(1095), end: day(1096) });
    app._home = { ...app._ix(), catalog: [{ cal: HOME, uid: raw.uid, start: day(1095), end: day(1096) }] };
    await app._saveForm();
    assert.deepEqual([app._sheet, app._form.saiu, done], ["mudou", false, []]);
    assert.match(screen(), /Esta manutenção mudou .*Outra pessoa mudou a data com a sua janela aberta\./);
  });

  it("apagado: Adicionar de novo cria com o que está na janela; Ver o dia fecha", async () => {
    const { app, avisos: notices, feito: done, raw, model, tela: screen } = await open(QUERY);
    app._setForm({ title: "Consulta às 16h" });
    model.remove(HOME, { uid: raw.uid });
    await app._saveForm();
    assert.match(screen(), /Este compromisso saiu do calendário .*Outra pessoa apagou ou mudou de calendário com a sua janela aberta\. .*Ver o dia .*Adicionar de novo Cria com o que está na sua janela\./);
    click(app._renderChanged(), /Adicionar de novo/);
    for (let i = 0; i < 100 && app._sheet; i++) await waits(10);
    assert.deepEqual([done.map((f) => [f[0], f[2].summary, f[2].start]), notices.at(-1)], [[["createEvent", "Consulta às 16h", day(3)]], "Compromisso criado em Casa"]);
    const other = await open(QUERY);
    other.model.remove(HOME, { uid: other.raw.uid });
    await other.app._saveForm();
    click(other.app._renderChanged(), /Ver o dia/);
    for (let i = 0; i < 50 && other.app._sheet; i++) await waits(10);
    assert.deepEqual([other.app._sheet, other.app._path, ymd(other.app._cursor), other.feito], [null, "/calendario", day(3), []]);
  });

  it("um que se repete: a pergunta vem antes de Só este ou Este e os próximos; o segundo toque não muda de novo", async () => {
    const { app, feito: done, outra: another } = await open({ ...QUERY, summary: "Pilates", rrule: "FREQ=WEEKLY" });
    app._setForm({ title: "Pilates com o Beto" });
    another({ summary: "Pilates (sala 2)", rrule: "FREQ=WEEKLY" });
    await app._saveForm();
    assert.equal(app._sheet, "mudou");
    // (a pergunta toma o lugar desta no histórico: um Voltar no meio chegava depois dela e a fechava)
    const { go } = history;
    let laps = 0;
    history.go = () => laps++;
    click(app._renderChanged(), /Salvar o meu/);
    await waits(20);
    history.go = go;
    assert.deepEqual([app._sheet, app._form.title, laps], ["scope", "Pilates com o Beto", 0]);
    const [one, two] = [app._applyScope("one"), app._applyScope("one")];
    assert.equal((render(app._renderScope()).html.match(/<button class="imp-opt[^>]*disabled/g) || []).length, 2);
    await Promise.all([one, two]);
    assert.deepEqual(done.map((f) => [f[0], f[3].summary]), [["updateEvent", "Pilates com o Beto"]]);
  });

  it("sem resposta do calendário, o Salvar segue; a janela fechada no meio não salva", async (t) => {
    const { app, avisos: notices, feito: done } = await open(QUERY);
    const { listEvents } = app.api;
    app.api.listEvents = async () => { throw new Error("O Home Assistant não respondeu."); };
    app._setForm({ title: "Consulta às 15h" });
    await app._saveForm();
    assert.deepEqual([done.length, notices.at(-1)], [1, "Compromisso salvo"]);
    // um que nunca responde: não segura quem está salvando
    const slow = await open(QUERY);
    slow.app.api.listEvents = () => new Promise(() => {});
    slow.app._setForm({ title: "Consulta às 15h" });
    t.mock.timers.enable({ apis: ["setTimeout"] });
    const save = slow.app._saveForm();
    assert.equal(slow.app._form.saving, true);
    t.mock.timers.tick(WAIT_MS);
    t.mock.timers.reset();
    await save;
    assert.equal(slow.feito.length, 1);
    // fechada no meio
    const closes = await open(QUERY);
    let release;
    closes.app.api.listEvents = () => new Promise((r) => (release = r));
    const middle = closes.app._saveForm();
    for (let i = 0; i < 100 && !release; i++) await waits(0);
    closes.app._leaveDiscard();
    release({ events: [] });
    await middle;
    assert.deepEqual([closes.feito, closes.app._sheet], [[], null]);
    app.api.listEvents = listEvents;
  });
});

describe("1.221.0: o mesmo compromisso com outro uid (o Google não edita: cada mudança cria um e apaga o de antes)", () => {
  const VEG_GARDEN = { summary: "Regar a horta", start: day(0), end: day(1), description: "#rotina\nQuem faz: Ana\nVolta: 9 dias depois de feita" };
  const PILATES = { summary: "Pilates", start: `${day(2)}T09:00:00`, end: `${day(2)}T10:00:00`, rrule: "FREQ=WEEKLY" };
  const isShort = (n) => dateShort(addDays(startOfDay(new Date()), n));

  it("o outro mudou o nome: é mudou, com o de agora, e não saiu; Salvar o meu deixa um só", async () => {
    const { app, refaz: redoes, escolhe: chooses, tela: screen, nomes: names, avisos: notices } = await open(QUERY, { google: true });
    app._setForm({ title: "Consulta da Ana às 15h" });
    redoes({ summary: "Consulta da Ana (Beto leva)" });
    await app._saveForm();
    assert.match(screen(), /Este compromisso mudou /);
    assert.ok(screen().includes(`Outra pessoa mudou o nome com a sua janela aberta. Agora é “Consulta da Ana (Beto leva)”, ${isShort(3)}.`));
    await chooses(/Salvar o meu/);
    assert.deepEqual([await names(/Consulta/), notices.at(-1)], [[["Consulta da Ana às 15h", day(3)]], "Compromisso salvo"]);
  });

  it("uma rotina feita pelo outro, que foi para daqui a 9 dias: mudou; Ver o novo abre a de agora; Salvar o meu deixa uma só", async () => {
    const done = { start: day(9), end: day(10), description: `${VEG_GARDEN.description}\nFeito em: 24/12/2026` };
    const one = await open(VEG_GARDEN, { google: true });
    one.app._setForm({ notes: "com a mangueira" });
    one.refaz(done);
    await one.app._saveForm();
    assert.match(one.tela(), /Esta rotina mudou /);
    assert.ok(one.tela().includes(`Outra pessoa mudou a data e os detalhes com a sua janela aberta. Agora é “Regar a horta”, ${isShort(9)}.`));
    await one.escolhe(/Salvar o meu/);
    assert.deepEqual(await one.nomes(/horta/), [["Regar a horta", day(0)]]);
    const two = await open(VEG_GARDEN, { google: true });
    two.refaz(done);
    await two.app._saveForm();
    click(two.app._renderChanged(), /Ver o novo/);
    assert.deepEqual([two.app._sheet, two.app._form.date, two.app._form.uid === two.raw.uid, two.feito], ["form", day(9), false, []]);
  });

  it("uma manutenção feita pelo outro, que foi para daqui a 3 anos: acha pelo índice", async () => {
    const { app, refaz: redoes, tela: screen } = await open({ summary: "Trocar extintor", start: day(1), end: day(2), description: "#manutenção\nA cada: 3 anos" }, { google: true });
    redoes({ start: day(1095), end: day(1096), description: "#manutenção\nA cada: 3 anos\nFeito em: 24/12/2026" });
    app._home = { ...app._ix(), catalog: [{ cal: HOME, uid: "outro", rid: null, summary: "Trocar extintor", description: "#manutenção\nA cada: 3 anos\nFeito em: 24/12/2026", start: day(1095), end: day(1096) }] };
    await app._saveForm();
    assert.ok(screen().includes(`Outra pessoa mudou a data e os detalhes com a sua janela aberta. Agora é “Trocar extintor”, ${isShort(1095)}.`));
  });

  for (const [que, ev, change, name] of [["um evento", QUERY, { title: "Consulta da Ana às 15h" }, /Consulta/], ["uma rotina", { ...VEG_GARDEN, start: day(3), end: day(4) }, { title: "Regar a horta de cima" }, /horta/]])
    it(`${que} que o calendário recusou: o de antes nem saiu; o Salvar de novo salva, sem perguntar, e fica um só`, async () => {
      const { app, avisos: notices, nomes: names } = await open(ev, { google: true });
      app._setForm(change);
      const { updateEvent } = app.api;
      let n = 0;
      app.api.updateEvent = async (...a) => { if (++n === 1) throw new Error("O Google recusou"); return updateEvent(...a); };
      await app._saveForm();
      assert.deepEqual([app._sheet, app._form.title, await names(name)], ["form", change.title, [[ev.summary, day(3)]]]);
      assert.match(notices.at(-1), /Não consegui salvar/);
      await app._saveForm();
      assert.deepEqual([app._sheet, await names(name)], [null, [[change.title, day(3)]]]);
      assert.match(notices.at(-1), /^(Compromisso salvo|Rotina salva)$/);
    });

  it("1.222.0: a mudança desta janela que ficou sem resposta: o Salvar de novo é por cima dela, sem perguntar", async () => {
    for (const cal of [HOME, "calendar.pessoal"]) {
      const { app, avisos: notices, model } = await open(QUERY, { google: true });
      const { updateEvent } = app.api;
      app._setForm({ title: "Consulta às 15h", cal });
      app.api.updateEvent = async (...a) => { await updateEvent(...a); throw Object.assign(new Error("O Home Assistant não respondeu. Quando ele voltar, o CronologIA termina a mudança."), { code: "termina" }); };
      await app._saveForm();
      assert.deepEqual([app._sheet, notices.at(-1)], ["form", "O Home Assistant não respondeu. Quando ele voltar, o CronologIA termina a mudança."]);
      app.api.updateEvent = updateEvent;
      app._setForm({ title: "Consulta às 15h30" });
      await app._saveForm();
      assert.deepEqual([app._sheet, notices.at(-1)], [null, "Compromisso salvo"]);
      const la = [HOME, "calendar.pessoal"].flatMap((c) => model.calendars[c].events.filter((e) => /^Consulta (às|da Ana)/.test(e.summary)).map((e) => [c, e.summary]));
      assert.deepEqual(la, [[cal, "Consulta às 15h30"]]);
    }
  });
  it("1.222.0: outro aparelho mudou o evento pelo app: a janela sabe qual é, também em outro calendário, e Salvar o meu não cria outro", async () => {
    const { app, raw, model, tela: screen, escolhe: chooses } = await open(QUERY, { google: true });
    app._setForm({ title: "Consulta da Ana às 15h" });
    // o nome é outro, o dia é outro e o calendário é outro: pelo que o evento é, ninguém o acharia
    await MockApi.prototype.updateEvent.call(app.api, HOME, raw.uid, { summary: "Dermatologista", start: day(6), end: day(7) }, { para: "calendar.pessoal" });
    await app._saveForm();
    assert.ok(screen().includes(`Outra pessoa mudou o calendário, o nome, a data e as observações com a sua janela aberta. Agora é “Dermatologista”, ${isShort(6)}.`), screen());
    await chooses(/Salvar o meu/);
    const la = [HOME, "calendar.pessoal"].flatMap((c) => model.calendars[c].events.filter((e) => /Consulta da Ana|Dermatologista/.test(e.summary)).map((e) => [c, e.summary, ymd(new Date(e.start))]));
    assert.deepEqual(la, [["calendar.pessoal", "Consulta da Ana às 15h", day(3)]]);
  });

  it("num calendário que edita, o outro mudou Este e os próximos: Salvar o meu pergunta na série nova, e não nasce uma segunda", async () => {
    const { app, raw, model, tela: screen, escolhe: chooses, nomes: names } = await open(PILATES, { vez: 1 });
    app._setForm({ title: "Pilates da Ana" });
    model.update(HOME, { uid: raw.uid, recurrence_id: raw.recurrence_id, recurrence_range: "THISANDFUTURE", event: { summary: "Pilates", start: `${day(9)}T10:00:00`, end: `${day(9)}T11:00:00`, rrule: "FREQ=WEEKLY" } });
    await app._saveForm();
    assert.ok(screen().includes(`Outra pessoa mudou o horário com a sua janela aberta. Agora é “Pilates”, ${isShort(9)} às 10:00.`));
    await chooses(/Salvar o meu/);
    assert.equal(app._sheet, "scope");
    await app._applyScope("future");
    assert.deepEqual(await names(/Pilates/), [["Pilates", `${day(2)}T09:00`], ...[9, 16, 23].map((d) => ["Pilates da Ana", `${day(d)}T09:00`])]);
  });

  it("o outro mudou Só este: a pergunta diz o que mudou, e Salvar o meu, Só este, muda só ele, sem outra série", async () => {
    const { app, raw, model, tela: screen, escolhe: chooses, nomes: names, agora: now } = await open(PILATES, { vez: 1 });
    app._setForm({ title: "Pilates da Ana" });
    model.update(HOME, { uid: raw.uid, recurrence_id: raw.recurrence_id, event: { summary: "Pilates (sala 2)", start: raw.start, end: raw.end } });
    await app._saveForm();
    assert.match(screen(), /Este compromisso mudou Outra pessoa mudou o nome com a sua janela aberta\. Ver o novo/);
    await chooses(/Salvar o meu/);
    assert.equal(app._sheet, "scope");
    await app._applyScope("one");
    assert.deepEqual([app._sheet, await names(/Pilates/)], [null, [["Pilates", `${day(2)}T09:00`], ["Pilates da Ana", `${day(9)}T09:00`], ...[16, 23].map((d) => ["Pilates", `${day(d)}T09:00`])]]);
    assert.ok(!(await now()).find((e) => e.summary === "Pilates da Ana").rrule);
  });

  it("o mesmo uid no mesmo dia, com outro id da vez: mudou, e não saiu", async () => {
    const { app, raw, model, tela: screen, escolhe: chooses, feito: done } = await open(PILATES, { vez: 1 });
    app._setForm({ title: "Pilates da Ana" });
    // o calendário do Home Assistant: Este e os próximos deixa duas séries com o mesmo uid
    const series = model.calendars[HOME].events.find((e) => e.uid === raw.uid);
    model.update(HOME, { uid: raw.uid, recurrence_id: raw.recurrence_id, recurrence_range: "THISANDFUTURE", event: { summary: "Pilates", start: `${day(9)}T10:00:00`, end: `${day(9)}T11:00:00`, rrule: "FREQ=WEEKLY" } });
    model.calendars[HOME].events.at(-1).uid = series.uid;
    await app._saveForm();
    assert.match(screen(), /Este compromisso mudou Outra pessoa mudou o horário com a sua janela aberta\. Ver o novo/);
    await chooses(/Salvar o meu/);
    assert.deepEqual([app._sheet, app._form.uid, app._form.rid === raw.recurrence_id, done], ["scope", raw.uid, false, []]);
  });

  for (const [que, ev, title, created] of [
    ["um evento", PILATES, "Pilates da Ana", "Compromisso criado em Casa"],
    ["uma rotina", { ...PILATES, summary: "Varrer a varanda", description: "#rotina\nQuem faz: Ana" }, "Varrer a varanda e a área", "Rotina criada em Casa"],
    ["uma conta", { summary: "Mensalidade da natação", start: day(2), end: day(3), rrule: "FREQ=WEEKLY", description: "#conta\nValor: R$ 90,00" }, "Natação", "Conta criada em Casa"],
  ])
    it(`${que} que se repete, com Só este apagado pelo outro: Adicionar de novo cria só este dia, e a série continua a de antes`, async () => {
      const { app, raw, model, tela: screen, escolhe: chooses, agora: now, avisos: notices } = await open(ev, { vez: 1 });
      app._setForm({ title: title });
      model.remove(HOME, { uid: raw.uid, recurrence_id: raw.recurrence_id });
      await app._saveForm();
      assert.match(screen(), /saiu do calendário Outra pessoa apagou ou mudou de calendário com a sua janela aberta\. Ver o dia .*Adicionar de novo Cria só este dia, com o que está na sua janela\./);
      await chooses(/Adicionar de novo/);
      const la = (await now()).filter((e) => [ev.summary, title].includes(e.summary)).map((e) => [e.summary, e.start.slice(0, 10), !!e.rrule]);
      assert.deepEqual([la, notices.at(-1)], [[[ev.summary, day(2), true], [title, day(9), false], [ev.summary, day(16), true], [ev.summary, day(23), true]], created]);
    });

  it("o que já estava no calendário quando a janela abriu é outro: a dose das 20 h não é a das 8 h que o outro apagou", async () => {
    const dose = (h) => ({ summary: "Amoxicilina", start: `${day(1)}T${h}:00:00`, end: `${day(1)}T${h}:15:00`, description: "#remédio\nPara: Ana" });
    const { app, refaz: redoes, escolhe: chooses, tela: screen, nomes: names } = await open(dose("08"), { google: true, outros: [dose("20")] });
    redoes();
    await app._saveForm();
    assert.match(screen(), /Este remédio saiu do calendário Outra pessoa apagou ou mudou de calendário com a sua janela aberta\. Ver o dia/);
    await chooses(/Adicionar de novo/);
    assert.deepEqual(await names(/Amoxicilina/), [["Amoxicilina", `${day(1)}T08:00`], ["Amoxicilina", `${day(1)}T20:00`]]);
  });

  it("sem saber se ele já estava lá, a pergunta diz que pode ser ele, e o Ver o dia abre o dia dele; o mesmo com outro nome na mesma hora", async () => {
    const { app, refaz: redoes, tela: screen } = await open(QUERY, { google: true });
    app._havia = null;
    redoes({ start: day(12), end: day(13) });
    await app._saveForm();
    assert.ok(screen().includes(`saiu do calendário Outra pessoa apagou ou mudou de calendário com a sua janela aberta. Talvez agora seja “Consulta da Ana”, ${isShort(12)}.`));
    click(app._renderChanged(), /Ver o dia/);
    for (let i = 0; i < 50 && app._sheet; i++) await waits(10);
    assert.equal(ymd(app._cursor), day(12));
    const other = await open({ ...QUERY, start: `${day(3)}T15:00:00`, end: `${day(3)}T16:00:00` }, { google: true });
    other.refaz({ summary: "Dentista do Beto", description: "" });
    await other.app._saveForm();
    assert.ok(other.tela().includes(`Talvez agora seja “Dentista do Beto”, ${isShort(3)} às 15:00.`));
    // o nome e o dia mudados de uma vez, e outra pessoa em outro dia: pode ser, e não vale como o mesmo
    const both = await open(QUERY, { google: true });
    both.refaz({ summary: "Consulta da Ana (Beto leva)", start: day(4), end: day(5) });
    await both.app._saveForm();
    assert.ok(both.tela().includes(`Talvez agora seja “Consulta da Ana (Beto leva)”, ${isShort(4)}.`));
    const passed = await open(VEG_GARDEN, { google: true });
    passed.refaz({ start: day(5), end: day(6), description: "#rotina\nQuem faz: Beto\nVolta: 9 dias depois de feita" });
    await passed.app._saveForm();
    assert.match(passed.tela(), /Esta rotina saiu do calendário /);
    assert.ok(passed.tela().includes(`Talvez agora seja “Regar a horta”, ${isShort(5)}.`));
  });

  it("aberta com o que a tela ainda não sabia que mudou: o novo já lido não passa por outro", async () => {
    const { app, raw, refaz: redoes, tela: screen } = await open(QUERY, { google: true });
    redoes({ summary: "Consulta da Ana (Beto leva)" });
    app.api._changed(HOME);
    await waits(200);
    app._openForm({ ev: toEvent(HOME, raw) });
    await app._saveForm();
    assert.ok(screen().includes(`Talvez agora seja “Consulta da Ana (Beto leva)”, ${isShort(3)}.`));
  });

  it("Adicionar de novo de uma manutenção guarda o dia e os dias feitos da janela", async () => {
    const { app, raw, model, escolhe: chooses, agora: now } = await open({ summary: "Trocar extintor", start: day(1), end: day(2), description: "#manutenção\nA cada: 3 anos\nFeito em: 01/12/2023" });
    app._setForm({ notes: "o da cozinha" });
    model.remove(HOME, { uid: raw.uid });
    await app._saveForm();
    await chooses(/Adicionar de novo/);
    const newItem = (await now()).find((e) => e.summary === "Trocar extintor");
    assert.deepEqual([newItem.start, /o da cozinha/.test(newItem.description), /Feito em: 01\/12\/2023/.test(newItem.description)], [day(1), true, true]);
  });
});
