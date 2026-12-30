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
const guardado = {};
globalThis.localStorage = { getItem: (k) => (k in guardado ? guardado[k] : null), setItem: (k, v) => (guardado[k] = String(v)), removeItem: (k) => delete guardado[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [nome, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[nome] !== "function") history[nome] = fn;
const { click, fire, text: comNbsp } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (t) => comNbsp(t).replaceAll("\u00a0", " ");
const DIA = 86400000;
const m = (id, t, v, dias, mais = {}) => ({ id, t, v, em: new Date(Date.now() - dias * DIA).toISOString(), ...mais });
const DAVI = () => [m("a", "peso", 64, 80), m("b", "peso", 63.2, 40), m("c", "pressao", 128, 5, { w: 82, de: "cel" }), m("d", "peso", 62.4, 1)];

async function novoApp(tem = {}, medidas = { on: true, celular: false }, people = { Davi: {}, Mimi: { pet: true } }) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  app.api.prefs.app.medidas = medidas;
  app.api._medidas = () => tem;
  app.api.folhaMedica = async () => ({ pessoas: [], fora: [] });
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await espera(10);
  app.avisos = [];
  app._showToast = (frase, desfazer) => app.avisos.push([frase, desfazer]);
  app._ix = () => ({ ...(app._home || {}), people: Object.entries(people).map(([name, p]) => ({ name, pet: !!p.pet })) });
  app._nowKey = () => "Davi Souza";
  app.tem = tem;
  return app;
}
const janela = async (app, quem = "Davi") => {
  await app._abreMedidas(quem);
  return text(app._renderMedidasSheet());
};

describe("as opções, a Família e o Agora", () => {
  it("desligado: nada; a chave liga, e a do celular mostra os passos até alguém escolher um sensor", async () => {
    const app = await novoApp({}, null);
    assert.equal(text(app._renderMedidasAgora()) + text(app._renderMedidasPainel()), "");
    assert.doesNotMatch(text(app._renderNowCardsSheet()), /Peso, pressão/);
    const salvou = [];
    app._saveAppPrefs = (p) => salvou.push(p.medidas);
    fire(app._renderMedidasOpcoes(), "Peso, pressão e febre", "change", { target: { checked: true } });
    assert.deepEqual(salvou, [{ on: true, celular: false }]);
    app._medOpcoes = () => ({ on: true, celular: true });
    app._ix = () => ({ people: [{ name: "Davi" }], medidas: {} });
    assert.match(text(app._renderMedidasOpcoes()), /Configurações › Aplicativo complementar.*Gerenciar sensores.*Apple Health/);
    const { casa } = window.appsDoSite;
    window.appsDoSite.casa = () => ({ ...casa(), ha: false }); // no site, sem o Home Assistant, quem conta é o aplicativo dele
    assert.match(text(app._renderMedidasOpcoes()), /no aplicativo CorrerIA, abra A sua conta › Este celular › Escolher o que os módulos usam.*Ligue Peso, pressão e febre/);
    assert.doesNotMatch(text(app._renderMedidasOpcoes()), /Home Assistant/);
    window.appsDoSite.casa = casa;
    app._medOpcoes = () => ({ on: true, celular: true, sensores: { Davi: { peso: "sensor.a", maxima: "sensor.b" } } });
    assert.match(text(app._renderMedidasOpcoes()), /Davi Peso, pressão máxima/);
    assert.doesNotMatch(text(app._renderMedidasOpcoes()), /Aplicativo complementar/);
  });
  it("a última de cada um; quem saiu da casa continua; na Tela cheia, não", async () => {
    const app = await novoApp({ Davi: DAVI(), Carla: [m("z", "temperatura", 38, 3)] });
    assert.match(text(app._renderMedidasPainel()), /Davi 62,4 kg · 128\/82.*Mimi Nenhuma medida.*Carla 38 °C/);
    assert.match(text(app._renderMedidasAgora()), /Davi 62,4 kg, .* · 128\/82, .*Carla.*Anotar medida/);
    assert.doesNotMatch(text(app._renderMedidasAgora()), /Mimi/);
    assert.match(text(app._renderNowCardsSheet()), /Peso, pressão e febre/);
    click(app._renderMedidasPainel(), /Mimi/);
    assert.deepEqual([app._sheet, app._form.quem], ["medidas", "Mimi"]);
    click(app._renderMedidasAgora(), /Davi/);
    assert.equal(app._form.quem, "Davi");
    app._fullOn = () => true;
    assert.equal(text(app._renderMedidasAgora()), "");
  });
});

describe("a janela", () => {
  it("o gráfico, a diferença do peso, a troca da medida e o período com Outro", async () => {
    const app = await novoApp({ Davi: DAVI() });
    app.api.folhaMedica = async () => ({ pessoas: [{ nome: "Davi", receitas: [], remedios: [{ nome: "Lecitina 50 mg", desde: new Date(Date.now() - 50 * DIA).toISOString().slice(0, 10) }] }], fora: [] });
    const t = await janela(app);
    assert.match(t, /Peso Pressão.*30 dias 3 meses 1 ano Tudo Outro.*62,4 kg .*−1,6 kg no período/);
    assert.match(t, /Lecitina 50 mg: começou em \d\d\/\d\d.*3 medidas.*Levar para o médico.*Anotar medida/);
    const s = () => app._renderMedidasSheet();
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
    const app = await novoApp({ Davi: Array.from({ length: 34 }, (_, i) => m(`x${i}`, "temperatura", 36 + i / 20, 34 - i)) });
    const s = () => app._renderMedidasSheet();
    const p = app._abreMedidas("Mimi");
    assert.match(text(s()), /Lendo as medidas…/);
    await p;
    assert.match(text(s()), /Nenhuma medida anotada\. Anotar medida/);
    assert.match(await janela(app), /34 medidas/);
    const linhas = () => text(s()).match(/°C \d\d\/|°C ontem|°C hoje/g).length;
    const antes = linhas();
    click(s(), "Ver todas as 34");
    assert.equal(linhas() - antes, 4);
    app.api.medidas = async () => {
      throw new Error("Sem conexão");
    };
    assert.match(await janela(app, "Mimi"), /Sem conexão Tentar de novo/);
    app.api.medidas = async () => ({ medidas: [] });
    click(s(), "Tentar de novo");
    await espera(5);
    assert.match(text(s()), /Nenhuma medida anotada/);
  });
  it("Levar para o médico abre a folha já da pessoa", async () => {
    const app = await novoApp({ Davi: DAVI() });
    await janela(app);
    app.api.folhaMedica = async () => ({ pessoas: [{ nome: "Davi", receitas: [], remedios: [] }], fora: [] });
    click(app._renderMedidasSheet(), "Levar para o médico");
    await espera(5);
    assert.deepEqual([app._sheet, app._form.quem, app._form.fixo], ["medico", "Davi", true]);
    assert.doesNotMatch(text(app._renderFolhaSheet()), /Quem/);
    assert.match(text(app._renderFolhaSheet()), /Baixar PDF/);
  });
});

describe("Anotar medida", () => {
  const s = (app) => app._renderMedidaSheet();
  const salva = (app) => void click(s(app), "Salvar"); // o _recusar espera a tela, que aqui não desenha
  it("do Agora: quem usa já vem marcado; sem número, 12 por 8, a mínima que falta e o Desfazer", async () => {
    const app = await novoApp({ Davi: DAVI() });
    click(app._renderMedidasAgora(), "Anotar medida");
    assert.deepEqual([app._sheet, app._form.quem, app._form.t], ["medida", "Davi", "peso"]);
    salva(app);
    assert.match(app.avisos.pop()[0], /Peso/);
    assert.equal(app._falta, "v");
    click(s(app), "Pressão");
    app._setForm({ v: "12" });
    salva(app);
    app.avisos.pop();
    assert.equal(app._falta, "w");
    app._setForm({ w: "8" });
    await app._saveMedida();
    const [frase, desfazer] = app.avisos.pop();
    assert.equal(frase.replaceAll("\u00a0", " "), "Davi: 120/80 mmHg");
    assert.equal(app.tem.Davi.length, 5);
    assert.equal(app._sheet, null);
    await desfazer.run();
    assert.equal(app.tem.Davi.length, 4);
  });
  it("trocar a pessoa; sem ninguém; no futuro; e o erro do servidor", async () => {
    const app = await novoApp({});
    app._nowKey = () => "";
    app._abreMedida("");
    assert.equal(app._form.quem, "");
    app._setForm({ v: "4,2" });
    await app._saveMedida();
    assert.match(app.avisos.pop()[0], /Escolha de quem é a medida/);
    click(s(app), /Mimi$/);
    assert.equal(app._form.quem, "Mimi");
    app._setForm({ data: "2099-01-01" });
    await app._saveMedida();
    assert.match(app.avisos.pop()[0], /depois de agora/);
    app._setForm({ data: "2026-01-05", hora: "08:00" });
    app.api.anotaMedida = async () => {
      throw new Error("Sem conexão");
    };
    await app._saveMedida();
    assert.match(app.avisos.pop()[0], /Não consegui gravar: Sem conexão/);
    assert.equal(app._form.saving, false);
    app._form = { ...app._form, saving: true };
    await app._saveMedida();
    assert.equal(app.avisos.length, 0, "o segundo toque não grava de novo");
  });
  it("editar e apagar, da janela da pessoa: volta para ela, com o Desfazer", async () => {
    const app = await novoApp({ Davi: DAVI() });
    await janela(app);
    click(app._renderMedidasSheet(), /62,4.*editar/);
    assert.deepEqual([app._sheet, app._form.id, app._form.v], ["medida", "d", "62,4"]);
    assert.match(text(s(app)), /Editar medida/);
    app._setForm({ v: "61,9" });
    await app._saveMedida();
    await espera(200);
    assert.equal(app._sheet, "medidas");
    assert.equal(app.tem.Davi.find((x) => x.id === "d").v, 61.9);
    await app.avisos.pop()[1].run();
    await espera(200);
    assert.equal(app.tem.Davi.find((x) => x.id === "d").v, 62.4);
    click(app._renderMedidasSheet(), /62,4.*editar/);
    click(s(app), "Apagar");
    await espera(200);
    assert.ok(!app.tem.Davi.some((x) => x.id === "d"));
    const [frase, desfazer] = app.avisos.pop();
    assert.match(frase, /apagada$/);
    await desfazer.run();
    assert.ok(app.tem.Davi.some((x) => x.v === 62.4));
    app.api.apagaMedida = async () => {
      throw new Error("Sem conexão");
    };
    app._abreMedida("Davi", "peso", DAVI()[0]);
    await app._apagaMedida();
    assert.match(app.avisos.pop()[0], /Não consegui apagar: Sem conexão/);
    await app._medDesfaz("Davi", app.api.apagaMedida);
    assert.equal(app.avisos.pop()[0], "Sem conexão");
  });
});
