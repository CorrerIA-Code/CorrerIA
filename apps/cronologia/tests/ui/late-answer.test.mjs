// tests/ui: o servidor (ou o calendário do Google) demora, e a pessoa fecha a janela e abre outra. A resposta da primeira diz o que aconteceu e não
// fecha, não limpa nem destrava a segunda, com o que já foi escrito nela. No app inteiro, com a MockApi da prévia.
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
const { render, click } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));

async function open() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 200 && !(app._ready && app._home); i++) await waits(10);
  assert.ok(app._ready && app._home, "o CronologIA abriu");
  app._avisos = [];
  app._showToast = (msg) => app._avisos.push(msg);
  return app;
}
/** O pedido `name` fica à espera: chega() responde, cai() falha. */
function hold(app, name, result = {}) {
  const w = {};
  app.api[name] = () => new Promise((ok, no) => Object.assign(w, { chega: () => ok(result), cai: () => no(new Error("Recusado.")) }));
  return w;
}
const event = (app) => {
  app._openForm({ date: new Date(2027, 0, 5) });
  app._setForm({ title: "Dentista", start: "09:00", end: "10:00" });
};
const kind = (app, k, more) => {
  app._openKindForm({ kind: k });
  app._setForm({ title: "Zinco", dest: "cal", value: "10,00", ...more });
};

/** Cada janela que grava: [nome, o pedido, abre e escreve, salva]. */
const WINDOWS = [
  ["o compromisso", "createEvent", event, (app) => app._saveForm()],
  ["o compromisso, no Adicionar e abrir outro", "createEvent", event, (app) => app._saveForm(true)],
  ["o remédio", "createEvent", (app) => kind(app, "remedio"), (app) => app._saveKindForm()],
  ["a rotina, no Adicionar e abrir outro", "createEvent", (app) => kind(app, "rotina"), (app) => app._saveKindForm(true)],
  ["a conta do GerencIA", "newBill", (app) => kind(app, "conta", { dest: "gerencia" }), (app) => app._saveKindForm()],
  ["o Comprei mais", "stockSum", (app) => app._openSheet("comprei", { chave: "x", nome: "Zinco", quem: "Ana", n: "30" }), (app) => app._saveBought(), { tem: 30 }],
  ["o comprovante", "anexar", (app) => app._openSheet("comprovante", { chave: "c|u", dia: "2027-01-05", titulo: "Luz", enviando: false }), (app) => app._attReceipt({ target: { files: [{ name: "recibo.pdf", type: "application/pdf", size: 10 }] } })],
  ["a medida", "noteMeasure", (app) => (app._openMeasure(""), app._setForm({ quem: "Ana", t: "peso", v: "62,4" })), (app) => app._saveMeasure(), { medida: { id: "m1", t: "peso", v: 62.4 } }],
  ["a pessoa nova", "setAppPrefs", (app) => (app._openPerson(), app._setForm({ name: "Tobias" })), (app) => app._savePerson(), { app: {}, calendars: {} }],
  ["o demérito", "setAppPrefs", (app) => (app._openDemeritForm(), app._setForm({ title: "Luz acesa" })), (app) => app._saveDemeritForm(), { app: {}, calendars: {} }],
  ["os pontos avulsos", "scoreExtra", (app) => app._openSheet("extra", { who: "Ana", points: 10, title: "Lavou o carro" }), (app) => app._saveExtra()],
  ["o prêmio", "scorePrizes", (app) => app._openSheet("prize", { key: "k", mode: "todos", shared: "Cinema", per: {} }), (app) => app._savePrize()],
  ["os dias fora", "setAppPrefs", (app) => app._openOutside(), (app) => app._saveOutside({ from: "2027-01-05", to: "2027-01-08" }), { app: {}, calendars: {} }],
  ["o voo", "voosAdicionar", (app) => (app._openPerson({ fromAvisos: true, aba: "voo" }), app._setForm({ codigo: "LA3021" })), (app) => app._saveFlightForm(), { voos: [] }],
];

describe("a resposta que chega depois de a pessoa abrir outra janela", () => {
  for (const [name, request, opens, saves, result] of WINDOWS) {
    it(`${name}: a janela nova fica, com o que foi escrito`, async () => {
      const app = await open();
      const w = hold(app, request, result);
      opens(app);
      const saving = saves(app);
      await waits(0);
      assert.equal(typeof w.chega, "function", `esperando o ${request}`);
      app._closeSheet();
      event(app);
      app._setForm({ title: "Reunião da escola" });
      w.chega();
      await saving;
      await waits(0);
      assert.deepEqual([app._sheet, app._form && app._form.title, !!(app._form && app._form.saving)], ["form", "Reunião da escola", false]);
      assert.ok(app._avisos.length, "o aviso do que foi gravado continua");
    });
  }
  it("a que falhou não destrava a segunda, que está gravando", async () => {
    const app = await open();
    const first = hold(app, "createEvent");
    event(app);
    const a = app._saveForm();
    await waits(0);
    app._closeSheet();
    event(app);
    const second = hold(app, "createEvent");
    const b = app._saveForm();
    await waits(0);
    first.cai();
    await a;
    assert.equal(app._form.saving, true);
    second.chega();
    await b;
    assert.equal(app._sheet, null, "a segunda, gravada, fecha");
  });
  it("sem abrir outra, a janela que gravou fecha, como sempre", async () => {
    for (const [name, request, opens, saves, result] of WINDOWS.filter(([n]) => !/abrir outro/.test(n))) {
      const app = await open();
      const w = hold(app, request, result);
      opens(app);
      const saving = saves(app);
      await waits(0);
      w.chega();
      await saving;
      assert.equal(app._sheet, null, name);
    }
  });
});

/** As janelas de dentro: [nome, o pedido, a de baixo, a de dentro para «who», salva]. */
const PREFS = { app: {}, calendars: {} };
const ofEvent = (title) => ({ cal: "calendar.casa", uid: `u-${title}`, rid: null, summary: title, start: new Date(2027, 0, 5, 9), end: new Date(2027, 0, 5, 10), allDay: false, raw: {} });
const INNER = [
  ["a vacina", "setAppPrefs", (app, who) => (app._openVaccines(who), app._openSubSheet("vacina", { quem: who, nome: "Raiva", data: "2026-12-01", rep: "", outro: null, para: "" })), (app) => app._saveVaccine(), PREFS],
  ["o documento", "setAppPrefs", (app, who) => (app._openDocuments(who), app._openDocument(who, { id: "d1", t: "passaporte", vence: "2030-01-01" })), (app) => app._saveDocument(), PREFS],
  ["o carro", "carSaves", (app, who) => (app._openSheet("carro", { id: "ana", km: "" }), app._openCarEdit({ id: "ana", nome: `Carro de ${who}`, leituras: [], porMes: 1000 })), (app) => app._saveCarInfo(), { nome: "Carro" }],
  ["o Contar os dias", "putCountdown", (app, who) => (app._openSheet("event", { ev: ofEvent(who) }), app._openSubSheet("contar", { ev: ofEvent(who), chave: "", figura: "" })), (app) => app._putCount(app._form.ev, "bolo")],
  ["o Parar de contar", "removeCountdown", (app, who) => (app._openSheet("event", { ev: ofEvent(who) }), app._openSubSheet("contar", { ev: ofEvent(who), chave: "k", figura: "" })), (app) => app._forCount()],
  ["o Preparar", "prepsCreate", (app, who) => (app._openSheet("event", { ev: ofEvent(who) }), app._openSubSheet("preparar", { ev: ofEvent(who), mais: true, modelo: "", nome: "", lista: "todo.casa", tarefas: [{ id: 1, nome: "Bolo", dias: 3 }] })), (app) => app._savePrepare(), { criadas: 1, faltam: 0 }],
  ["o Lembrar alguém", "lembrar", (app, who) => (app._openSheet("event", { ev: ofEvent(who) }), app._openRemember({ key: "k", summary: who })), (app) => app._remember({ id: "p1", name: "Beto" })],
];
describe("a resposta que chega com a mesma janela aberta de novo, para outra pessoa ou outro compromisso", () => {
  for (const [name, request, opens, saves, result] of INNER) {
    it(`${name}: a janela nova fica aberta e pronta`, async () => {
      const app = await open();
      const w = hold(app, request, result);
      opens(app, "Ana");
      const saving = saves(app);
      await waits(0);
      assert.equal(typeof w.chega, "function", `esperando o ${request}`);
      app._closeSheet();
      opens(app, "Beto");
      const [sheet, form] = [app._sheet, JSON.stringify(app._form)];
      w.chega();
      await saving;
      await waits(0);
      assert.deepEqual([app._sheet, JSON.stringify(app._form)], [sheet, form]);
      assert.ok(app._avisos.length, "o aviso do que foi gravado continua");
    });
    it(`${name}: sem abrir outra, volta para a de baixo; a que falhou fica, pronta para tentar`, async () => {
      const app = await open();
      let w = hold(app, request, result);
      opens(app, "Ana");
      const sheet = app._sheet;
      let saving = saves(app);
      await waits(0);
      w.cai();
      await saving;
      assert.deepEqual([app._sheet, !!(app._form.saving || app._form.prepBusy || app._form.indo)], [sheet, false]);
      w = hold(app, request, result);
      saving = saves(app);
      await waits(0);
      w.chega();
      await saving;
      assert.notEqual(app._sheet, sheet);
    });
  }
  it("a lixeira do documento, tocada duas vezes, volta uma janela só", async () => {
    const app = await open();
    await app._saveAppPrefs({ people: { Ana: { docs: [{ id: "da001", t: "passaporte", vence: "2030-01-01" }] } } });
    let requests = 0;
    app.api.setAppPrefs = async () => (requests++, await waits(5), PREFS);
    app._openDocuments("Ana");
    app._openDocument("Ana", app._docsOf("Ana")[0]);
    await Promise.all([app._deletesDocument(), app._deletesDocument()]);
    assert.deepEqual([app._sheet, app._avisos.length, requests], ["documentos", 1, 1]);
  });
});

describe("o Paguei de uma conta do calendário", () => {
  const bill = { key: "calendar.casa|u1|2027-01-05", summary: "Luz" };
  it("pergunta do comprovante, também a partir da ficha", async () => {
    for (const sheet of [null, "event"]) {
      const app = await open();
      app.api.setCheck = async () => ({});
      if (sheet) app._openSheet(sheet, { ev: null });
      await app._check(bill, "conta");
      assert.equal(app._sheet, "comprovante");
    }
  });
  it("com outra janela aberta no meio, a pergunta não toma o lugar dela", async () => {
    const app = await open();
    const w = hold(app, "setCheck");
    const paying = app._check(bill, "conta");
    event(app);
    w.chega();
    await paying;
    assert.deepEqual([app._sheet, app._form.title], ["form", "Dentista"]);
  });
});

describe("o Apagar do compromisso com o calendário lento", () => {
  const asks = async () => {
    const app = await open();
    const e = { cal: "calendar.casa", uid: "u1", rid: null, summary: "Dentista", allDay: false, start: new Date(2027, 0, 5, 9), end: new Date(2027, 0, 5, 10), raw: {} };
    app._askDelete(e);
    return app;
  };
  it("o botão diz «Apagando…» e não aceita o segundo toque", async () => {
    const app = await asks();
    const w = hold(app, "deleteEvent", { apagado: "a1" });
    click(app._renderConfirm(), "Apagar");
    await waits(0);
    assert.match(render(app._renderConfirm()).html, /<button[^>]*danger[^>]*disabled[^>]*>(?:<svg.*?<\/svg>)?Apagando…/s);
    w.chega();
    await waits(0);
    assert.deepEqual([app._sheet, app._avisos], [null, ["Compromisso apagado"]]);
  });
  it("não deu: a pergunta volta como era", async () => {
    const app = await asks();
    const w = hold(app, "deleteEvent");
    click(app._renderConfirm(), "Apagar");
    await waits(0);
    w.cai();
    await waits(0);
    assert.deepEqual([app._sheet, app._form.andando, app._avisos], ["confirm", "", ["Não consegui apagar: Recusado."]]);
  });
  it("a lixeira da medida, tocada duas vezes, pede uma vez só", async () => {
    const app = await open();
    app._openMeasure("Ana", "peso", { id: "m1", t: "peso", v: 62.4, em: "2026-12-01T10:00:00.000Z" });
    let asked = 0;
    app.api.deletesMeasure = async () => void asked++;
    await Promise.all([app._deletesMeasure(), app._deletesMeasure()]);
    assert.equal(asked, 1);
  });
});
