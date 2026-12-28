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
const guardado = {};
globalThis.localStorage = { getItem: (k) => (k in guardado ? guardado[k] : null), setItem: (k, v) => (guardado[k] = String(v)), removeItem: (k) => delete guardado[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [nome, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[nome] !== "function") history[nome] = fn;
const { click, controls, fire, text: comNbsp } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
const { dataBR, somaDias } = await import("../../rootfs/app/services/vacinas-regras.js");
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (t) => comNbsp(t).replaceAll("\u00a0", " ");

async function novoApp(people = {}, documentos = { on: true, avisar: false }) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  Object.assign(app.api.prefs.app, { documentos, away: null, people: { ...(app.api.prefs.app.people || {}), ...people } });
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await espera(10);
  app._voos = { voos: [] };
  app.avisos = [];
  app._showToast = (frase, desfazer) => app.avisos.push([frase, desfazer]);
  app._ix = () => ({ ...(app._home || {}), people: Object.entries(people).map(([name, p]) => ({ name, pet: !!p.pet })) });
  app.hoje = app._vacHoje();
  app.docs = (n) => ((app._app("people", null) || {})[n] || {}).docs || [];
  return app;
}
const doc = (id, t, vence, nome) => ({ id, t, ...(nome ? { nome } : {}), vence });

describe("as opções e a lista", () => {
  it("desligado: nada no Agora, nas Férias nem em Família; as chaves ligam", async () => {
    const app = await novoApp({ Ana: { docs: [doc("da001", "passaporte", "2020-01-01")] } }, null);
    assert.equal(app._renderDocumentosPainel(), nothing);
    assert.equal(app._renderDocumentosAgora(), nothing);
    assert.equal(app._renderDocsViagem(), nothing);
    const v = app._renderDocumentosOpcoes();
    assert.match(text(v), /^Documentos que vencem A validade/);
    assert.doesNotMatch(text(v), /no celular/);
    fire(v, "Documentos que vencem", "change", { target: { checked: true } });
    await espera(150);
    assert.deepEqual([app._docOpcoes().on, app._docOpcoes().avisar], [true, false]);
    fire(app._renderDocumentosOpcoes(), "Avisar dos documentos no celular", "change", { target: { checked: true } });
    await espera(150);
    assert.equal(app._docOpcoes().avisar, true);
    assert.match(text(app._renderSaudeOpcoes()), /^Família Vacinas/);
  });
  it("Mais › Família: uma linha por pessoa e pet, com o que vence primeiro", async () => {
    const app = await novoApp({ Ana: { docs: [doc("da001", "habilitacao", "2020-01-01")] }, Mimi: { pet: true } });
    const v = app._renderDocumentosPainel();
    assert.match(text(v), /Documentos que vencem A Ana Habilitação venceu em 01\/01\/2020 Mimi Nenhum documento/);
    click(v, /Ana/);
    assert.deepEqual([app._sheet, app._form.quem], ["documentos", "Ana"]);
    assert.equal((await novoApp({}))._renderDocumentosPainel(), nothing);
  });
});

describe("a janela", () => {
  it("vazia, com o Novo documento; o tipo, o nome, a validade e o Não vence", async () => {
    const app = await novoApp({ Ana: {} });
    app._sheet = "documentos";
    app._form = { quem: "Ana" };
    assert.match(text(app._renderDocumentosSheet()), /Nenhum documento\. Guarde/);
    click(app._renderDocumentosSheet(), "Novo documento");
    assert.equal(app._sheet, "documento");
    assert.doesNotMatch(text(app._renderDocumentoSheet()), /Nome/);
    app._saveDocumento();
    click(app._renderDocumentoSheet(), "Outro");
    app._saveDocumento();
    fire(app._renderDocumentoSheet(), /^$|Nome/, "input", { target: { value: " Carteirinha  do clube " } }, (c) => /doc-nome/.test(c.attrs || ""));
    app._saveDocumento();
    assert.deepEqual(app.avisos.map(([f]) => f), ["Escolha o documento", "Escreva o nome do documento", "Escolha quando ele vence, ou marque Não vence"]);
    fire(app._renderDocumentoSheet(), "Não vence", "change", { target: { checked: true } });
    assert.doesNotMatch(text(app._renderDocumentoSheet()), /Vence em/);
    app.api.anexar = async (q, file) => (app.mandou = [q, file.name], { anexo: {} });
    app._setForm({ anexosNovos: [{ file: { name: "frente.jpg", size: 9, type: "image/jpeg" }, rotulo: "" }] });
    await app._saveDocumento();
    const [d] = app.docs("Ana");
    assert.deepEqual([d.t, d.nome, d.vence], ["outro", "Carteirinha do clube", ""]);
    assert.deepEqual(app.mandou, [{ chave: `documento|${d.id}`, tipo: "documento" }, "frente.jpg"]);
    assert.equal(app._sheet, "documentos", "volta para a lista da pessoa");
    assert.match(text(app._renderDocumentosSheet()), /Carteirinha do clube Não vence/);
  });
  it("editar, apagar e desfazer; sem ler com a IA nem mandar ao Gemini Notebook", async () => {
    const app = await novoApp({ Ana: { docs: [doc("da001", "passaporte", "2027-01-05"), doc("da002", "seguro", "2031-01-05", "Seguro do carro")] } });
    app._sheet = "documentos";
    app._form = { quem: "Ana" };
    click(app._renderDocumentosSheet(), /Passaporte/);
    app.api.notebook = true;
    app._aiOn = () => true;
    await app.api.anexar({ chave: "documento|da001", tipo: "documento" }, { name: "p.jpg", type: "image/jpeg", size: 2048 });
    app._renderDocumentoSheet();
    await espera(150);
    const v = text(app._renderDocumentoSheet());
    assert.match(v, /p\.jpg/);
    assert.match(v, /A foto fica só no CronologIA/);
    assert.doesNotMatch(v, /Ler com a IA|Mandar ao/);
    app._setForm({ vence: "2036-01-05" });
    await app._saveDocumento();
    assert.equal(app.docs("Ana")[0].vence, "2036-01-05");
    app._form = { quem: "Ana" };
    app._abreDocumento("Ana", app.docs("Ana")[1]);
    click(app._renderDocumentoSheet(), "Apagar");
    await espera(200);
    assert.deepEqual(app.docs("Ana").map((d) => d.id), ["da001"]);
    const [frase, desfazer] = app.avisos.at(-1);
    assert.equal(frase, "Seguro do carro de Ana: apagado");
    await desfazer.run();
    assert.equal(app.docs("Ana").length, 2);
  });
  it("não gravou: a janela fica com o que foi escrito; a foto que não foi avisa", async () => {
    const app = await novoApp({ Ana: {} });
    app._sheet = "documentos";
    app._form = { quem: "Ana" };
    app._abreDocumento("Ana");
    app._setForm({ t: "visto", vence: "2030-01-01", anexosNovos: [{ file: { name: "v.pdf", size: 9 } }] });
    const salva = app.api.setAppPrefs;
    app.api.setAppPrefs = async () => { throw new Error("sem rede"); };
    await app._saveDocumento();
    assert.deepEqual([app._sheet, app._form.saving, app._form.t], ["documento", false, "visto"]);
    app.api.setAppPrefs = salva;
    app.api.anexar = async () => { throw new Error("grande demais"); };
    await app._saveDocumento();
    assert.match(app.avisos.at(-1)[0], /O documento está salvo, mas a foto não foi/);
    app._setForm({ saving: true });
    assert.equal(await app._saveDocumento(), undefined);
  });
});

describe("o Agora e as Férias", () => {
  it("o que venceu ou vence em até 30 dias, no cartão e no número vermelho; na Tela cheia, não", async () => {
    const app = await novoApp({});
    const [antes, perto, longe] = [-3, 12, 200].map((n) => somaDias(app.hoje, n));
    app._app = ((era) => (k, d) => (k === "people" ? { Ana: { docs: [doc("da001", "passaporte", perto), doc("da002", "visto", longe)] }, Mimi: { pet: true, docs: [doc("dm001", "seguro", antes, "Plano da Mimi")] } } : era.call(app, k, d)))(app._app);
    const v = app._renderDocumentosAgora();
    assert.equal(text(v), `Documentos que vencem Plano da Mimi de Mimi Venceu em ${dataBR(antes)} A Passaporte de Ana Vence em 12 dias`);
    click(v, /Passaporte/);
    assert.deepEqual([app._sheet, app._form.quem], ["documentos", "Ana"]);
    const sem = app._agoraAtencao();
    app._fullOn = () => true;
    assert.equal(app._renderDocumentosAgora(), nothing);
    assert.equal(sem - app._agoraAtencao(), 2);
  });
  it("com um voo marcado: em vermelho no cartão das Férias; sem ele, no dos documentos", async () => {
    const app = await novoApp({});
    const [vence, voo] = [60, 70].map((n) => somaDias(app.hoje, n));
    app._app = ((era) => (k, d) => (k === "people" ? { Ana: { docs: [doc("da001", "passaporte", vence)] } } : era.call(app, k, d)))(app._app);
    assert.equal(app._renderDocumentosAgora(), nothing, "faltam 60 dias: sem voo, nada");
    app._voos = { voos: [{ id: "v1", codigo: "LA1", data: voo, status: null }] };
    const frase = `vence em ${dataBR(vence)}, antes do voo de ${dataBR(voo).slice(0, 5)}`;
    assert.match(text(app._renderDocumentosAgora()), new RegExp(`Passaporte de Ana V${frase.slice(1)}`));
    app._away = () => ({ from: voo, to: somaDias(voo, 5), ferias: true });
    assert.equal(app._renderDocumentosAgora(), nothing);
    assert.match(text(app._renderAwayBanner()), new RegExp(`Passaporte de Ana ${frase}`));
    click(app._renderDocsViagem(), /Passaporte/);
    assert.equal(app._sheet, "documentos");
  });
});
