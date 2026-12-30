// tests/ui: «A noite»: o cartão do Agora, a ficha e o Sono das Integrações (sleep-ui.js e sensors-ui.js), no app inteiro com a MockApi da prévia. A casa é a
// inventada: a pulseira de Davi e o relógio de Aurora.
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
const { render, text, controls } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { noiteHoras, noiteMedidas } = await import("../../frontend/src/screens/now/sleep-ui.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const t = (v) => text(v).replace(/\s+/g, " ").trim();

async function abrir() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await espera(10);
  assert.equal(app._ready, true, app._bootError || "the app opened");
  return app;
}
const NOITES = [
  { quem: "Aurora", dormiu: 480, fim: "07:10" },
  { quem: "Davi", dormiu: 440, inicio: "23:10", fim: "06:45", profundo: 70, leve: 260, rem: 110, acordado: 15, cama: 455, batimentos: 58, variacao: 42.5, oxigenio: 96, respiracao: 14.2 },
];
/** O app com um índice do sono escolhido aqui. */
async function com(sono, prefs = { sono_on: true }) {
  const app = await abrir();
  app._ix = () => ({ sono, people: [{ name: "Aurora" }, { name: "Davi" }, { name: "Mimi", pet: true }] });
  app._app = (k, padrao) => (k in prefs ? prefs[k] : padrao);
  app._salvos = [];
  app._saveAppPrefs = (p) => app._salvos.push(p);
  return app;
}
const picks = (v) => controls(v).filter((c) => /class="pick /.test(c.attrs));
const chaves = (v) => controls(v).filter((c) => /type="checkbox"/.test(c.attrs));

describe("A noite: as horas e as medidas", () => {
  it("das 23:10 às 06:45; sem a hora de dormir, até as 07:10; sem nenhuma, hoje", () => {
    assert.deepEqual([...NOITES, { dormiu: 420 }].map(noiteHoras), ["até as 07:10", "das 23:10 às 06:45", "hoje"]);
  });
  it("só o que o aparelho mediu, na ordem, com a unidade", () => {
    assert.deepEqual(noiteMedidas(NOITES[0]), [["moon", "Dormiu", "8 h"]]);
    assert.deepEqual(noiteMedidas(NOITES[1]).map(([, nome, valor]) => `${nome}: ${valor}`), [
      "Dormiu: 7 h 20 min", "Sono profundo: 1 h 10 min", "Sono leve: 4 h 20 min", "Sono REM: 1 h 50 min", "Sem dormir: 15 min", "Na cama: 7 h 35 min",
      "Batimentos em repouso: 58 por minuto", "Variação dos batimentos: 42,5 ms", "Oxigênio no sangue: 96%", "Respiração: 14,2 por minuto",
    ]);
  });
});

describe("A noite no Agora", () => {
  it("uma linha por pessoa, com as horas embaixo; o toque abre a ficha dela", async () => {
    const app = await com({ ligado: true, noites: NOITES });
    const linhas = controls(app._renderNoite());
    assert.deepEqual(linhas.map((c) => c.text), ["A Aurora dormiu 8 h Até as 07:10", "D Davi dormiu 7 h 20 min Das 23:10 às 06:45"]);
    const abertas = [];
    app._openSheet = (...a) => abertas.push(a);
    linhas[1].on.click();
    assert.deepEqual(abertas, [["noite", { quem: "Davi" }]]);
  });
  it("desligada, sem índice ou sem noite nenhuma: nenhum cartão", async () => {
    for (const s of [undefined, { ligado: false }, { ligado: true }, { ligado: true, noites: [] }]) assert.equal(t((await com(s))._renderNoite()), "", JSON.stringify(s));
  });
  it("a ficha: o que há da noite; a noite que saiu com a janela aberta", async () => {
    const app = await com({ ligado: true, noites: NOITES });
    app._form = { quem: "Davi" };
    const r = t(app._renderNoiteSheet());
    assert.match(r, /A noite de Davi Sono · das 23:10 às 06:45 .*Sono REM: 1 h 50 min/);
    app._form = { quem: "Beto" };
    assert.match(t(app._renderNoiteSheet()), /A noite de Beto Sono Nada da noite de hoje\./);
  });
});

describe("Integrações › Sono", () => {
  it("sem os aparelhos do Home Assistant, sem cartão; com eles e desligado, só a chave", async () => {
    const app = await com({ ligado: false }, {});
    const { casa } = window.appsDoSite;
    window.appsDoSite.casa = () => ({ ...casa(), aparelhos: false });
    assert.equal(t(app._renderSonoPanel()), "");
    window.appsDoSite.casa = casa;
    const v = app._renderSonoPanel();
    assert.equal(t(v), "Sono A noite no Agora Quanto cada pessoa da casa dormiu, pelo relógio, pela pulseira ou pelo celular.");
    const [chave] = chaves(v);
    for (const checked of [true, false]) chave.on.change({ target: { checked } });
    assert.deepEqual(app._salvos, [{ sono_on: true }, { sono_on: null }]);
  });
  it("ligado: uma linha por pessoa, sem os pets; os passos só até alguém escolher", async () => {
    const vazio = t((await com({ ligado: true, noites: [] }))._renderSonoPanel());
    assert.match(vazio, /Aurora Escolha os sensores .*Davi Escolha os sensores Ligue ao Home Assistant o que mede o seu sono/);
    assert.doesNotMatch(vazio, /Mimi/);
    const app = await com({ ligado: true, noites: NOITES, sumiram: [{ quem: "Aurora", campo: "fim" }] }, { sono_on: true, sono_sensores: { Aurora: { fim: "sensor.x" }, Davi: { dormiu: "sensor.a", rem: "sensor.b" } } });
    const v = app._renderSonoPanel();
    assert.match(t(v), /Aurora Escolha de novo: hora em que acordou .*Davi Quanto dormiu, sono REM/);
    assert.doesNotMatch(t(v), /Ligue ao Home Assistant/);
  });
  it("a janela da pessoa: a sugestão, a escolha de cada campo e o Nenhum", async () => {
    const prefs = { sono_on: true, sono_sensores: { Aurora: { dormiu: "sensor.au" } } };
    const app = await com({ ligado: true, noites: [] }, prefs);
    app._salvos = [];
    app._form = { grupo: "sono", quem: "Davi" };
    app._sensoresCasa = null;
    assert.match(t(app._renderSensoresSheet()), /Sono de Davi Procurando os sensores/);
    app._sensoresCasa = { erro: "Não consegui falar com o CronologIA." };
    assert.match(t(app._renderSensoresSheet()), /Não consegui falar/);
    app._sensoresCasa = { opcoes: { dormiu: [] }, sugestoes: {} };
    assert.match(t(app._renderSensoresSheet()), /Nenhum sensor da casa diz quanto alguém dormiu\. Ligue ao Home Assistant/);
    app._sensoresCasa = await app.api.sensoresDaCasa("sono");
    const v = app._renderSensoresSheet();
    assert.match(t(v), /Achei no aparelho de Davi: quanto dormiu, .*Usar as sugestões Quanto dormiu Nenhum sensor Escolher/);
    await controls(v).find((c) => /Usar as sugestões/.test(c.text)).on.click();
    const { sono_sensores } = app._salvos[0];
    assert.deepEqual([sono_sensores.Aurora, sono_sensores.Davi.dormiu, sono_sensores.Davi.rem], [{ dormiu: "sensor.au" }, "sensor.pulseira_davi_sono", "sensor.pulseira_davi_sono_rem"], "a escolha dos outros fica");
    prefs.sono_sensores = { Davi: { dormiu: "sensor.pulseira_davi_sono", rem: "sensor.sumiu" } };
    app._ix = () => ({ sono: { sumiram: [{ quem: "Davi", campo: "rem" }] } });
    assert.match(t(app._renderSensoresSheet()), /Quanto dormiu Pulseira Davi Sono · 440 min Mudar .*Sono REM O sensor não existe mais\. Escolha outro\. Mudar/);
    app._form = { grupo: "sono", quem: "Davi", campo: "dormiu" };
    app._casa = () => true;
    const lista = app._renderSensorSheet();
    assert.deepEqual(picks(lista).slice(0, 2).map((c) => [c.text, /aria-pressed="(\w+)"/.exec(c.attrs)[1]]), [["Nenhum", "false"], ["Pulseira Davi Sono Sugestão · 440 min", "true"]]);
    await picks(lista)[0].on.click();
    assert.deepEqual(app._salvos[1], { sono_sensores: { Davi: { rem: "sensor.sumiu" } } });
  });
  it("as medidas: a pressão pede as duas, e a escolha vai nas opções delas", async () => {
    const app = await com({ ligado: false }, { medidas: { on: true, celular: true, sensores: { Davi: { maxima: "sensor.celular_davi_pressao_maxima" } } } });
    app._sensoresCasa = await app.api.sensoresDaCasa("medidas");
    app._form = { grupo: "medidas", quem: "Davi" };
    assert.match(t(app._renderSensoresSheet()), /A pressão só entra com a máxima e a mínima\./);
    await app._guardaSensores("medidas", "Davi", { minima: "sensor.celular_davi_pressao_minima" });
    assert.deepEqual(app._salvos[0], { medidas: { on: true, celular: true, sensores: { Davi: { maxima: "sensor.celular_davi_pressao_maxima", minima: "sensor.celular_davi_pressao_minima" } } } });
  });
});

describe("com a prévia inteira", () => {
  it("a Ordem dos cartões só tem A noite com ela ligada; com os sensores escolhidos, a noite de hoje de cada um", async () => {
    const app = await abrir();
    const linha = () => render(app._renderNowCardsSheet()).html.split("<li ").map((x) => t(`<li ${x}`)).find((x) => x.includes("A noite"));
    assert.equal(linha(), undefined);
    const { sugestoes } = await app.api.sensoresDaCasa("sono");
    await app._saveAppPrefs({ sono_on: true, sono_sensores: sugestoes });
    for (let i = 0; i < 100 && !(app._sono().noites || []).length; i++) await espera(20);
    assert.match(t(app._renderNoite()), /Aurora dormiu 8 h .*Davi dormiu 7 h 20 min/);
    assert.doesNotMatch(linha(), /desligada|Sem nada/);
    await app._saveAppPrefs({ sono_sensores: { Davi: {}, Aurora: {} } });
    for (let i = 0; i < 100 && (app._sono().noites || []).length; i++) await espera(20);
    assert.match(linha(), /Sem nada agora/);
  });
});
