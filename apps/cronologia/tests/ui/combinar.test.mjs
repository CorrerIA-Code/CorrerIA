// CronologIA 1.250.0: o Achar um horário livre e o Mandar na tela: as chaves, a janela de dentro do evento, os três horários, o que volta para o
// evento e a mensagem do WhatsApp. Tudo inventado (a prévia).
import { registerHooks } from "node:module";
import { describe, it } from "node:test";
import assert from "node:assert/strict";

registerHooks({ load: (url, ctx, next) => (url.endsWith(".woff2") ? { format: "module", source: `export default ${JSON.stringify(url)};`, shortCircuit: true } : next(url, ctx)) });
globalThis.__APP_VERSION__ = "0.0.0";
const defs = {};
globalThis.customElements = { define: (n, c) => (defs[n] = c), get: (n) => defs[n] };
globalThis.location = new URL("http://localhost:8099/");
const guardado = {};
globalThis.localStorage = { getItem: (k) => (k in guardado ? guardado[k] : null), setItem: (k, v) => (guardado[k] = String(v)), removeItem: (k) => delete guardado[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [nome, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[nome] !== "function") history[nome] = fn;
const { click, controls, fire, render, text: comNbsp } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (t) => comNbsp(t).replaceAll("\u00a0", " ");
const AGORA = new Date(2027, 2, 1, 10, 0); // segunda, 1º de março de 2027

async function novoApp(app0 = {}, eventos = {}) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  Object.assign(app.api.prefs.app, { horario_livre: true, mandar_on: true, away: null, week_start: 1, people: { Ana: { cal: "calendar.a" }, Beto: { cal: "calendar.b" } }, ...app0 });
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await espera(10);
  app._now = AGORA.getTime();
  app._ix = () => ({ people: [{ name: "Ana" }, { name: "Beto" }, { name: "Mimi", pet: true }], away: app0.away || null });
  const cal = (id, name, mais = {}) => ({ id, name, origName: name, canCreate: true, canUpdate: true, canDelete: true, hidden: false, unavailable: false, ...mais });
  app._cals = () => [cal("calendar.a", "Ana"), cal("calendar.b", "Beto"), cal("calendar.casa", "Família"), cal("calendar.time", "Jogos", { canCreate: false }), cal("calendar.velho", "Velho", { hidden: true })];
  app._pColor = () => ({ fill: "#2f6feb", ink: "#1b4fb8", soft: "#e6eefc", on: "#fff", dark: {} });
  app.lidos = [];
  app._store = {
    ensure: (a, b) => app.lidos.push([a, b]),
    loading: () => app.lendo === true,
    errors: () => new Map(app.erro ? [[app.erro, "não respondeu"]] : []),
    query: (a, b, ids = Object.keys(eventos)) => Object.entries(eventos).flatMap(([id, l]) => (ids.includes(id) ? l : [])).filter((e) => e.start < b && e.end > a),
    dispose() {}, reloadAll() {}, setCalendars() {},
  };
  app.avisos = [];
  app._showToast = (frase) => app.avisos.push(frase);
  return app;
}
const ev = (d, h, ate, mais = {}) => ({ uid: `${d}-${h}`, key: `k${d}-${h}`, cal: "calendar.a", summary: "Reunião", start: new Date(2027, 2, d, h), end: new Date(2027, 2, d, ate), allDay: false, ...mais });
const opcoes = (app) => controls(app._renderLivreSheet()).filter((c) => /livre-op/.test(c.attrs)).map((c) => c.text.replaceAll("\u00a0", " "));
const form = (mais = {}) => ({ mode: "add", kind: "", cal: "calendar.a", date: "2027-03-01", start: "10:00", end: "11:00", endDate: "", allDay: false, title: "Jantar", ...mais });

describe("Achar um horário livre", () => {
  it("as chaves nas Opções, desligadas de início; o botão só com a chave e com uma pessoa que tem calendário", async () => {
    const app = await novoApp({ horario_livre: null, mandar_on: null });
    app._form = form();
    assert.deepEqual([app._renderLivreBotao(), app._livresParaIa()], [nothing, []]);
    const mudou = [];
    app._saveAppPrefs = (p) => mudou.push(p);
    const t = app._renderCombinarOpcoes();
    fire(t, "Achar um horário livre", "change", { target: { checked: true } });
    fire(t, "Mandar para quem é de fora", "change", { target: { checked: true } });
    fire(t, "Mandar para quem é de fora", "change", { target: { checked: false } });
    assert.deepEqual(mudou, [{ horario_livre: true }, { mandar_on: true }, { mandar_on: null }]);
    const outro = await novoApp({ people: { Ana: { cal: false }, Beto: { cal: false } } });
    outro._cals = () => [];
    assert.equal(outro._renderLivreBotao(), nothing);
  });

  it("três horários, sem os compromissos de quem vai nem os da casa; o toque volta para o evento preenchido", async () => {
    const eventos = {
      "calendar.a": [ev(1, 18, 22), ev(2, 0, 0, { start: new Date(2027, 2, 2), end: new Date(2027, 2, 3), allDay: true, summary: "Aniversário da Carla" }), ev(3, 19, 20, { kind: { kind: "remedio" } })],
      "calendar.b": [ev(3, 18, 22, { cal: "calendar.b" })],
      "calendar.casa": [ev(4, 18, 23, { cal: "calendar.casa" })],
      "calendar.time": [ev(5, 18, 22, { cal: "calendar.time" })],
      "calendar.velho": [ev(5, 18, 22, { cal: "calendar.velho" })],
    };
    const app = await novoApp({}, eventos);
    await app._openSheet("form", form({ start: "19:00", end: "21:00" }));
    click(app._renderLivreBotao(), "Achar um horário livre");
    assert.deepEqual([app._sheet, app._form.minutos, app._form.outro, app._form.semana, app._form.quem], ["livre", 120, null, "esta", ["Ana", "Beto"]]);
    click(app._renderLivreSheet(), "Noite");
    assert.deepEqual(opcoes(app), ["Amanhã 19:00 – 21:00 · no dia: Aniversário da Carla", "Sexta, 5 de março 19:00 – 21:00", "Sábado, 6 de março 19:00 – 21:00"]);
    // sem o Beto, a quarta também serve
    click(app._renderLivreSheet(), "Beto");
    assert.match(opcoes(app)[1], /^Quarta, 3 de março/);
    click(app._renderLivreSheet(), "Mostrar outros");
    assert.equal(app._form.pula, 3);
    assert.match(opcoes(app)[0], /^Sábado, 6 de março/);
    click(app._renderLivreSheet(), "Mostrar outros");
    assert.equal(app._form.pula, 0, "no fim, volta aos primeiros");
    click(app._renderLivreSheet(), "Beto");
    const op = controls(app._renderLivreSheet()).find((c) => /livre-op/.test(c.attrs) && /Sexta/.test(c.text));
    op.on.click();
    assert.equal(app._sheet, "form");
    assert.deepEqual([app._form.title, app._form.date, app._form.start, app._form.end, app._form.allDay, app._form.endDate], ["Jantar", "2027-03-05", "19:00", "21:00", false, ""]);
  });

  it("a duração com o Outro, a semana que vem, outra semana, e o que dizer quando não dá", async () => {
    const app = await novoApp({}, {});
    await app._openSheet("form", form({ mode: "edit", uid: "x", start: "10:00", end: "10:45" }));
    app._abreLivre();
    assert.deepEqual([app._form.outro, app._form.uid], [{ n: 45, unit: "minutos" }, "x"], "a duração do evento, no Outro");
    click(app._renderLivreSheet(), "3 horas");
    assert.deepEqual([app._form.minutos, app._form.outro], [180, null]);
    click(app._renderLivreSheet(), "Outro");
    assert.deepEqual(app._form.outro, { n: 4, unit: "horas" });
    click(app._renderLivreSheet(), "Outro");
    fire(app._renderLivreSheet(), "Quanto tempo", "input", { target: { value: "5" } });
    click(app._renderLivreSheet(), "Noite");
    assert.match(text(app._renderLivreSheet()), /Nenhum horário de 5 horas\. Escolha outra semana, outra parte do dia ou menos tempo\./);
    fire(app._renderLivreSheet(), "Quanto tempo", "input", { target: { value: "" } });
    assert.match(text(app._renderLivreSheet()), /Diga quanto tempo\./);
    click(app._renderLivreSheet(), "1 hora");
    click(app._renderLivreSheet(), "Semana que vem");
    assert.match(opcoes(app)[0], /^Segunda, 8 de março 19:00/);
    click(app._renderLivreSheet(), "Outra semana");
    assert.equal(app._form.dia, "2027-03-15");
    const dia = controls(app._renderLivreSheet()).find((c) => c.on.pick);
    dia.on.pick({ detail: { value: "" } });
    dia.on.pick({ detail: { value: "2027-04-01" } });
    assert.equal(app._form.dia, "2027-04-01");
    assert.match(opcoes(app)[0], /^Segunda, 29 de março 19:00/);
    click(app._renderLivreSheet(), "Esta semana");
    app.erro = "calendar.b";
    assert.match(text(app._renderLivreSheet()), /Não consegui ler o calendário de Beto\./);
    app.lendo = true;
    assert.match(text(app._renderLivreSheet()), /Lendo a agenda…/);
    assert.deepEqual(app._livresParaIa(), []);
    app.lendo = false;
    click(app._renderLivreSheet(), "Ana");
    click(app._renderLivreSheet(), "Beto");
    assert.match(text(app._renderLivreSheet()), /Marque quem vai\./);
  });

  it("no domingo, abre na semana que vem; com ninguém em casa, nenhum horário; e a Conversa recebe os livres calculados", async () => {
    const app = await novoApp({ away: { from: "2027-03-01", to: "2027-03-03" } }, { "calendar.a": [ev(4, 8, 20)] });
    app._away = () => ({ from: "2027-03-01", to: "2027-03-03" });
    await app._openSheet("form", form({ allDay: true }));
    app._abreLivre();
    assert.equal(app._form.minutos, 60);
    assert.match(opcoes(app)[0], /^Quinta, 4 de março 20:00 – 21:00/);
    const l = app._livresParaIa();
    assert.deepEqual([l.length, l[0], l[3], l[4]], [14, { data: "2027-03-01", livre: "" }, { data: "2027-03-04", livre: "20:00–22:00" }, { data: "2027-03-05", livre: "08:00–22:00" }]);
    assert.equal(app._chatContext().livres.length, 14);
    app._now = new Date(2027, 2, 7, 10).getTime();
    await app._openSheet("form", form());
    app._abreLivre();
    assert.equal(app._form.semana, "vem");
  });
});

describe("Mandar", () => {
  it("o botão só com a chave e num evento que não acabou; a mensagem, as observações, o Copiar e o WhatsApp", async () => {
    const app = await novoApp();
    const e = ev(6, 15, 18, { summary: "Aniversário do Davi", location: "Rua das Flores, 12", description: `Levar roupa de banho. ${"Tem piscina. ".repeat(10)}` });
    assert.equal(app._renderMandarBotao(ev(1, 8, 9)), nothing, "já acabou");
    await app._openSheet("event", { ev: e });
    click(app._renderMandarBotao(e), "Mandar");
    assert.equal(app._sheet, "mandar");
    let t = app._renderMandarSheet();
    assert.match(text(t), /Aniversário do Davi\s+Sábado, 6 de março, das 15:00 às 18:00\s+Rua das Flores, 12/);
    const zap = () => decodeURIComponent(render(app._renderMandarSheet()).html.match(/https:\/\/wa\.me\/\?text=([^"\s]+)/)[1]);
    assert.ok(!zap().includes("roupa de banho"));
    fire(t, "Com as observações", "change", { target: { checked: true } });
    assert.ok(zap().includes("Levar roupa de banho."));
    app._copiaTexto = (texto, foi) => app.avisos.push([texto === zap(), foi]);
    click(app._renderMandarSheet(), "Copiar");
    assert.deepEqual(app.avisos, [[true, "Mensagem copiada"]]);
    app._form = { ev: { ...e, description: "" }, notas: false };
    assert.ok(!text(app._renderMandarSheet()).includes("Com as observações"));
    app._app = () => null;
    assert.equal(app._renderMandarBotao(e), nothing);
  });
});
