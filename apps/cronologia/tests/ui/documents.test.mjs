// CronologIA: os documentos que vencem na tela: Opções › Família, a lista em Mais › Família, a janela de cada um, o documento (a validade, a foto,
// Desfazer), o cartão do Agora e a linha vermelha das Férias. Tudo inventado (a prévia).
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
const { click, fire, text: withNbsp } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
const { brDate, sumDays } = await import("../../rootfs/app/services/vaccine-rules.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (t) => withNbsp(t).replaceAll("\u00a0", " ");

async function newApp(people = {}, documents = { on: true, avisar: false }) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  Object.assign(app.api.prefs.app, { documentos: documents, away: null, people: { ...(app.api.prefs.app.people || {}), ...people } });
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await waits(10);
  app._voos = { voos: [] };
  app.avisos = [];
  app._showToast = (sentence, undo) => app.avisos.push([sentence, undo]);
  app._ix = () => ({ ...(app._home || {}), people: Object.entries(people).map(([name, p]) => ({ name, pet: !!p.pet })) });
  app.hoje = app._vacToday();
  app.docs = (n) => ((app._app("people", null) || {})[n] || {}).docs || [];
  return app;
}
const doc = (id, t, due, name) => ({ id, t, ...(name ? { nome: name } : {}), vence: due });

describe("as opções e a lista", () => {
  it("desligado: nada no Agora, nas Férias nem em Família; as chaves ligam", async () => {
    const app = await newApp({ Ana: { docs: [doc("da001", "passaporte", "2020-01-01")] } }, null);
    assert.equal(app._renderDocumentsPanel(), nothing);
    assert.equal(app._renderDocumentsNow(), nothing);
    assert.equal(app._renderTripDocs(), nothing);
    const v = app._renderDocumentsOptions();
    assert.match(text(v), /^Documentos que vencem A validade/);
    assert.doesNotMatch(text(v), /no celular/);
    fire(v, "Documentos que vencem", "change", { target: { checked: true } });
    await waits(150);
    assert.deepEqual([app._docOptions().on, app._docOptions().avisar], [true, false]);
    fire(app._renderDocumentsOptions(), "Avisar dos documentos no celular", "change", { target: { checked: true } });
    await waits(150);
    assert.equal(app._docOptions().avisar, true);
    assert.match(text(app._renderHealthOptions()), /^Família Vacinas/);
  });
  it("Quanto antes e o Horário do aviso: só com ele ligado; os dias somam, e nunca fica nenhum", async () => {
    const app = await newApp({ Ana: {} }, { on: true, avisar: true });
    const saved = [];
    app._saveAppPrefs = (p) => (saved.push(p), (app.api.prefs.app = { ...app.api.prefs.app, ...p }), (app._prefs = app.api.prefs), Promise.resolve(true));
    const v = () => app._renderDocumentsOptions();
    assert.match(text(v()), /Antes de cada um vencer\. Quanto antes 6 meses 3 meses 1 mês 1 semana No dia Outro Horário 10:00/);
    click(v(), "6 meses");
    assert.deepEqual(saved.at(-1).documentos.antes, [90, 30, 0, 180]);
    app._app = (k, d) => (k === "documentos" ? { on: true, avisar: true, antes: [0], hora: "18:30" } : d);
    const n = saved.length;
    click(v(), "No dia");
    assert.equal(saved.length, n, "o último não sai");
    assert.match(text(v()), /Horário 18:30/);
    click(v(), "Outro");
    fire(v(), "Quanto antes avisar", "input", { target: { value: "45" } });
    await waits(800);
    assert.deepEqual(saved.at(-1).documentos.antes, [0, 45]);
  });
  it("Mais › Família: uma linha por pessoa e pet, com o que vence primeiro", async () => {
    const app = await newApp({ Ana: { docs: [doc("da001", "habilitacao", "2020-01-01")] }, Mimi: { pet: true } });
    const v = app._renderDocumentsPanel();
    assert.match(text(v), /Documentos que vencem A Ana Habilitação venceu em 01\/01\/2020 Mimi Nenhum documento/);
    click(v, /Ana/);
    assert.deepEqual([app._sheet, app._form.quem], ["documentos", "Ana"]);
    assert.equal((await newApp({}))._renderDocumentsPanel(), nothing);
  });
});

describe("a janela", () => {
  it("vazia, com o Novo documento; o tipo, o nome, a validade e o Não vence", async () => {
    const app = await newApp({ Ana: {} });
    app._sheet = "documentos";
    app._form = { quem: "Ana" };
    assert.match(text(app._renderDocumentsSheet()), /Nenhum documento\. Guarde/);
    click(app._renderDocumentsSheet(), "Novo documento");
    assert.equal(app._sheet, "documento");
    assert.doesNotMatch(text(app._renderDocumentSheet()), /Nome/);
    app._saveDocument();
    click(app._renderDocumentSheet(), "Outro");
    app._saveDocument();
    fire(app._renderDocumentSheet(), /^$|Nome/, "input", { target: { value: " Carteirinha  do clube " } }, (c) => /doc-name/.test(c.attrs || ""));
    app._saveDocument();
    assert.deepEqual(app.avisos.map(([f]) => f), ["Escolha o documento", "Escreva o nome do documento", "Escolha quando ele vence, ou marque Não vence"]);
    fire(app._renderDocumentSheet(), "Não vence", "change", { target: { checked: true } });
    assert.doesNotMatch(text(app._renderDocumentSheet()), /Vence em/);
    app.api.anexar = async (q, file) => (app.mandou = [q, file.name], { anexo: {} });
    app._setForm({ anexosNovos: [{ file: { name: "frente.jpg", size: 9, type: "image/jpeg" }, rotulo: "" }] });
    await app._saveDocument();
    const [d] = app.docs("Ana");
    assert.deepEqual([d.t, d.nome, d.vence], ["outro", "Carteirinha do clube", ""]);
    assert.deepEqual(app.mandou, [{ chave: `documento|${d.id}`, tipo: "documento" }, "frente.jpg"]);
    assert.equal(app._sheet, "documentos", "volta para a lista da pessoa");
    assert.match(text(app._renderDocumentsSheet()), /Carteirinha do clube Não vence/);
  });
  it("editar, apagar e desfazer; sem ler com a IA nem mandar ao Gemini Notebook", async () => {
    const app = await newApp({ Ana: { docs: [doc("da001", "passaporte", "2027-01-05"), doc("da002", "seguro", "2031-01-05", "Seguro do carro")] } });
    app._sheet = "documentos";
    app._form = { quem: "Ana" };
    click(app._renderDocumentsSheet(), /Passaporte/);
    app.api.notebook = true;
    app._aiOn = () => true;
    await app.api.anexar({ chave: "documento|da001", tipo: "documento" }, { name: "p.jpg", type: "image/jpeg", size: 2048 });
    app._renderDocumentSheet();
    await waits(150);
    const v = text(app._renderDocumentSheet());
    assert.match(v, /p\.jpg/);
    assert.match(v, /A foto fica só no CronologIA/);
    assert.doesNotMatch(v, /Ler com a IA|Mandar ao/);
    app._setForm({ vence: "2036-01-05" });
    await app._saveDocument();
    assert.equal(app.docs("Ana")[0].vence, "2036-01-05");
    app._form = { quem: "Ana" };
    app._openDocument("Ana", app.docs("Ana")[1]);
    click(app._renderDocumentSheet(), "Apagar");
    await waits(200);
    assert.deepEqual(app.docs("Ana").map((d) => d.id), ["da001"]);
    const [sentence, undo] = app.avisos.at(-1);
    assert.equal(sentence, "Seguro do carro de Ana: apagado");
    await undo.run();
    assert.equal(app.docs("Ana").length, 2);
  });
  it("não gravou: a janela fica com o que foi escrito; a foto que não foi avisa", async () => {
    const app = await newApp({ Ana: {} });
    app._sheet = "documentos";
    app._form = { quem: "Ana" };
    app._openDocument("Ana");
    app._setForm({ t: "visto", vence: "2030-01-01", anexosNovos: [{ file: { name: "v.pdf", size: 9 } }] });
    const saves = app.api.setAppPrefs;
    app.api.setAppPrefs = async () => { throw new Error("sem rede"); };
    await app._saveDocument();
    assert.deepEqual([app._sheet, app._form.saving, app._form.t], ["documento", false, "visto"]);
    app.api.setAppPrefs = saves;
    app.api.anexar = async () => { throw new Error("grande demais"); };
    await app._saveDocument();
    assert.match(app.avisos.at(-1)[0], /O documento está salvo, mas a foto não foi/);
    app._setForm({ saving: true });
    assert.equal(await app._saveDocument(), undefined);
  });
});

describe("o Agora e as Férias", () => {
  it("o que venceu ou vence em até 30 dias, no cartão e no número vermelho; na Tela cheia, não", async () => {
    const app = await newApp({});
    const [before, near, far] = [-3, 12, 200].map((n) => sumDays(app.hoje, n));
    app._app = ((was) => (k, d) => (k === "people" ? { Ana: { docs: [doc("da001", "passaporte", near), doc("da002", "visto", far)] }, Mimi: { pet: true, docs: [doc("dm001", "seguro", before, "Plano da Mimi")] } } : was.call(app, k, d)))(app._app);
    const v = app._renderDocumentsNow();
    assert.equal(text(v), `Documentos que vencem Plano da Mimi de Mimi Venceu em ${brDate(before)} A Passaporte de Ana Vence em 12 dias`);
    click(v, /Passaporte/);
    assert.deepEqual([app._sheet, app._form.quem], ["documentos", "Ana"]);
    const without = app._nowAttention();
    app._fullOn = () => true;
    assert.equal(app._renderDocumentsNow(), nothing);
    assert.equal(without - app._nowAttention(), 2);
  });
  it("com um voo marcado: em vermelho no cartão das Férias; sem ele, no dos documentos", async () => {
    const app = await newApp({});
    const [due, flight] = [60, 70].map((n) => sumDays(app.hoje, n));
    app._app = ((was) => (k, d) => (k === "people" ? { Ana: { docs: [doc("da001", "passaporte", due)] } } : was.call(app, k, d)))(app._app);
    assert.equal(app._renderDocumentsNow(), nothing, "faltam 60 dias: sem voo, nada");
    app._voos = { voos: [{ id: "v1", codigo: "LA1", data: flight, status: null }] };
    const sentence = `vence em ${brDate(due)}, antes do voo de ${brDate(flight).slice(0, 5)}`;
    assert.match(text(app._renderDocumentsNow()), new RegExp(`Passaporte de Ana V${sentence.slice(1)}`));
    app._away = () => ({ from: flight, to: sumDays(flight, 5), ferias: true });
    assert.equal(app._renderDocumentsNow(), nothing);
    assert.match(text(app._renderAwayBanner()), new RegExp(`Passaporte de Ana ${sentence}`));
    click(app._renderTripDocs(), /Passaporte/);
    assert.equal(app._sheet, "documentos");
  });
});
