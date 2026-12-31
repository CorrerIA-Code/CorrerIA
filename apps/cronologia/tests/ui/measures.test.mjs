// CronologIA: peso, pressão e febre na tela: Opções › Saúde da família, a lista em Mais › Família, o cartão do Agora, a janela com o gráfico e o
// Anotar medida. Tudo inventado (a prévia).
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
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (t) => withNbsp(t).replaceAll("\u00a0", " ");
const DAY = 86400000;
const m = (id, t, v, days, more = {}) => ({ id, t, v, em: new Date(Date.now() - days * DAY).toISOString(), ...more });
const DAVI = () => [m("a", "peso", 64, 80), m("b", "peso", 63.2, 40), m("c", "pressao", 128, 5, { w: 82, de: "cel" }), m("d", "peso", 62.4, 1)];

async function newApp(has = {}, measurements = { on: true, celular: false }, people = { Davi: {}, Mimi: { pet: true } }) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  app.api.prefs.app.medidas = measurements;
  app.api._medidas = () => has;
  app.api.medicalSheet = async () => ({ pessoas: [], fora: [] });
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await waits(10);
  app.avisos = [];
  app._showToast = (sentence, undo) => app.avisos.push([sentence, undo]);
  app._ix = () => ({ ...(app._home || {}), people: Object.entries(people).map(([name, p]) => ({ name, pet: !!p.pet })) });
  app._nowKey = () => "Davi Souza";
  app.tem = has;
  return app;
}
const dialog = async (app, who = "Davi") => {
  await app._openMeasures(who);
  return text(app._renderMeasuresSheet());
};

describe("as opções, a Família e o Agora", () => {
  it("desligado: nada; a chave liga, e a do celular mostra os passos até alguém escolher um sensor", async () => {
    const app = await newApp({}, null);
    assert.equal(text(app._renderMeasuresNow()) + text(app._renderMeasuresPanel()), "");
    assert.doesNotMatch(text(app._renderNowCardsSheet()), /Peso, pressão/);
    const hasSaved = [];
    app._saveAppPrefs = (p) => hasSaved.push(p.medidas);
    fire(app._renderMeasuresOptions(), "Peso, pressão e febre", "change", { target: { checked: true } });
    assert.deepEqual(hasSaved, [{ on: true, celular: false }]);
    app._medOptions = () => ({ on: true, celular: true });
    app._ix = () => ({ people: [{ name: "Davi" }], medidas: {} });
    assert.match(text(app._renderMeasuresOptions()), /Configurações › Aplicativo complementar.*Gerenciar sensores.*Apple Health/);
    const { casa: home } = window.appsDoSite;
    window.appsDoSite.casa = () => ({ ...home(), ha: false }); // no site, sem o Home Assistant, quem conta é o aplicativo dele
    assert.match(text(app._renderMeasuresOptions()), /no aplicativo CorrerIA, abra A sua conta › Este celular › Escolher o que os módulos usam.*Ligue Peso, pressão e febre/);
    assert.doesNotMatch(text(app._renderMeasuresOptions()), /Home Assistant/);
    window.appsDoSite.casa = home;
    app._medOptions = () => ({ on: true, celular: true, sensores: { Davi: { peso: "sensor.a", maxima: "sensor.b" } } });
    assert.match(text(app._renderMeasuresOptions()), /Davi Peso, pressão máxima/);
    assert.doesNotMatch(text(app._renderMeasuresOptions()), /Aplicativo complementar/);
  });
  it("a última de cada um; quem saiu da casa continua; na Tela cheia, não", async () => {
    const app = await newApp({ Davi: DAVI(), Carla: [m("z", "temperatura", 38, 3)] });
    assert.match(text(app._renderMeasuresPanel()), /Davi 62,4 kg · 128\/82.*Mimi Nenhuma medida.*Carla 38 °C/);
    assert.match(text(app._renderMeasuresNow()), /Davi 62,4 kg, .* · 128\/82, .*Carla.*Anotar medida/);
    assert.doesNotMatch(text(app._renderMeasuresNow()), /Mimi/);
    assert.match(text(app._renderNowCardsSheet()), /Peso, pressão e febre/);
    click(app._renderMeasuresPanel(), /Mimi/);
    assert.deepEqual([app._sheet, app._form.quem], ["medidas", "Mimi"]);
    click(app._renderMeasuresNow(), /Davi/);
    assert.equal(app._form.quem, "Davi");
    app._fullOn = () => true;
    assert.equal(text(app._renderMeasuresNow()), "");
  });
});

describe("a janela", () => {
  it("o gráfico, a diferença do peso, a troca da medida e o período com Outro", async () => {
    const app = await newApp({ Davi: DAVI() });
    app.api.medicalSheet = async () => ({ pessoas: [{ nome: "Davi", receitas: [], remedios: [{ nome: "Lecitina 50 mg", desde: new Date(Date.now() - 50 * DAY).toISOString().slice(0, 10) }] }], fora: [] });
    const t = await dialog(app);
    assert.match(t, /Peso Pressão.*30 dias 3 meses 1 ano Tudo Outro.*62,4 kg .*−1,6 kg no período/);
    assert.match(t, /Lecitina 50 mg: começou em \d\d\/\d\d.*3 medidas.*Levar para o médico.*Anotar medida/);
    const s = () => app._renderMeasuresSheet();
    click(s(), "30 dias");
    assert.match(text(s()), /1 medida /);
    assert.doesNotMatch(text(s()), /no período|começou em/, "com uma só, nem gráfico nem diferença");
    click(s(), "Pressão");
    assert.match(text(s()), /128\/82/);
    click(s(), "Peso");
    click(s(), "Outro");
    assert.deepEqual(app._form.outro, { n: 6, unit: "meses" });
    assert.match(text(s()), /3 medidas/);
    app._setForm({ outro: { n: "", unit: "meses" } });
    assert.match(text(s()), /3 medidas/, "sem o número, tudo");
    app._form = { ...app._form, outro: null, dias: 30, t: "peso" };
    app._med = { ...app._med, lista: [m("a", "peso", 64, 80)] };
    assert.match(text(s()), /Nenhuma medida nesse período\./);
  });
  it("lendo, sem nenhuma, o erro com Tentar de novo, e as 30 primeiras com Ver todas", async () => {
    const app = await newApp({ Davi: Array.from({ length: 34 }, (_, i) => m(`x${i}`, "temperatura", 36 + i / 20, 34 - i)) });
    const s = () => app._renderMeasuresSheet();
    const p = app._openMeasures("Mimi");
    assert.match(text(s()), /Lendo as medidas…/);
    await p;
    assert.match(text(s()), /Nenhuma medida anotada\. Anotar medida/);
    assert.match(await dialog(app), /34 medidas/);
    const rows = () => text(s()).match(/°C \d\d\/|°C ontem|°C hoje/g).length;
    const before = rows();
    click(s(), "Ver todas as 34");
    assert.equal(rows() - before, 4);
    app.api.medidas = async () => {
      throw new Error("Sem conexão");
    };
    assert.match(await dialog(app, "Mimi"), /Sem conexão Tentar de novo/);
    app.api.medidas = async () => ({ medidas: [] });
    click(s(), "Tentar de novo");
    await waits(5);
    assert.match(text(s()), /Nenhuma medida anotada/);
  });
  it("a resposta de uma pessoa que chega com a janela de outra já aberta não aparece nela", async () => {
    const app = await newApp({ Davi: DAVI() });
    const answers = {};
    app.api.medidas = (who) => new Promise((ok) => (answers[who] = ok));
    const first = app._openMeasures("Davi");
    const second = app._openMeasures("Mimi");
    answers.Davi({ medidas: DAVI() });
    await first;
    assert.match(text(app._renderMeasuresSheet()), /^Medidas de Mimi.* Lendo as medidas…$/);
    answers.Mimi({ medidas: [] });
    await second;
    assert.match(text(app._renderMeasuresSheet()), /Nenhuma medida anotada/);
  });
  it("Levar para o médico abre a folha já da pessoa", async () => {
    const app = await newApp({ Davi: DAVI() });
    await dialog(app);
    app.api.medicalSheet = async () => ({ pessoas: [{ nome: "Davi", receitas: [], remedios: [] }], fora: [] });
    click(app._renderMeasuresSheet(), "Levar para o médico");
    await waits(5);
    assert.deepEqual([app._sheet, app._form.quem, app._form.fixo], ["medico", "Davi", true]);
    assert.doesNotMatch(text(app._renderPageSheet()), /Quem/);
    assert.match(text(app._renderPageSheet()), /Baixar PDF/);
  });
});

describe("Anotar medida", () => {
  const s = (app) => app._renderMeasureSheet();
  const saves = (app) => void click(s(app), "Salvar"); // o _refuse espera a tela, que aqui não desenha
  it("do Agora: quem usa já vem marcado; sem número, 12 por 8, a mínima que falta e o Desfazer", async () => {
    const app = await newApp({ Davi: DAVI() });
    click(app._renderMeasuresNow(), "Anotar medida");
    assert.deepEqual([app._sheet, app._form.quem, app._form.t], ["medida", "Davi", "peso"]);
    saves(app);
    assert.match(app.avisos.pop()[0], /Peso/);
    assert.equal(app._missing, "v");
    click(s(app), "Pressão");
    app._setForm({ v: "12" });
    saves(app);
    app.avisos.pop();
    assert.equal(app._missing, "w");
    app._setForm({ w: "8" });
    await app._saveMeasure();
    const [sentence, undo] = app.avisos.pop();
    assert.equal(sentence.replaceAll("\u00a0", " "), "Davi: 120/80 mmHg");
    assert.equal(app.tem.Davi.length, 5);
    assert.equal(app._sheet, null);
    await undo.run();
    assert.equal(app.tem.Davi.length, 4);
  });
  it("trocar a pessoa; sem ninguém; no futuro; e o erro do servidor", async () => {
    const app = await newApp({});
    app._nowKey = () => "";
    app._openMeasure("");
    assert.equal(app._form.quem, "");
    app._setForm({ v: "4,2" });
    await app._saveMeasure();
    assert.match(app.avisos.pop()[0], /Escolha de quem é a medida/);
    click(s(app), /Mimi$/);
    assert.equal(app._form.quem, "Mimi");
    app._setForm({ data: "2099-01-01" });
    await app._saveMeasure();
    assert.match(app.avisos.pop()[0], /depois de agora/);
    app._setForm({ data: "2026-01-05", hora: "08:00" });
    app.api.noteMeasure = async () => {
      throw new Error("Sem conexão");
    };
    await app._saveMeasure();
    assert.match(app.avisos.pop()[0], /Não consegui gravar: Sem conexão/);
    assert.equal(app._form.saving, false);
    app._form = { ...app._form, saving: true };
    await app._saveMeasure();
    assert.equal(app.avisos.length, 0, "o segundo toque não grava de novo");
  });
  it("editar e apagar, da janela da pessoa: volta para ela, com o Desfazer", async () => {
    const app = await newApp({ Davi: DAVI() });
    await dialog(app);
    click(app._renderMeasuresSheet(), /62,4.*editar/);
    assert.deepEqual([app._sheet, app._form.id, app._form.v], ["medida", "d", "62,4"]);
    assert.match(text(s(app)), /Editar medida/);
    app._setForm({ v: "61,9" });
    await app._saveMeasure();
    await waits(200);
    assert.equal(app._sheet, "medidas");
    assert.equal(app.tem.Davi.find((x) => x.id === "d").v, 61.9);
    await app.avisos.pop()[1].run();
    await waits(200);
    assert.equal(app.tem.Davi.find((x) => x.id === "d").v, 62.4);
    click(app._renderMeasuresSheet(), /62,4.*editar/);
    click(s(app), "Apagar");
    await waits(200);
    assert.ok(!app.tem.Davi.some((x) => x.id === "d"));
    const [sentence, undo] = app.avisos.pop();
    assert.match(sentence, /apagada$/);
    await undo.run();
    assert.ok(app.tem.Davi.some((x) => x.v === 62.4));
    app.api.deletesMeasure = async () => {
      throw new Error("Sem conexão");
    };
    app._openMeasure("Davi", "peso", DAVI()[0]);
    await app._deletesMeasure();
    assert.match(app.avisos.pop()[0], /Não consegui apagar: Sem conexão/);
    await app._medUndo("Davi", app.api.deletesMeasure);
    assert.equal(app.avisos.pop()[0], "Sem conexão");
  });
});
