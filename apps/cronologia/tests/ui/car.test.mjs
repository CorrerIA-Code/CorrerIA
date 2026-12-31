// CronologIA: o carro pelos quilômetros na tela: a chave, os carros, a janela de cada um, a manutenção que vence pelo que vier primeiro, o Feito que
// pergunta o painel e o Agora. O app inteiro com a API da prévia; tudo inventado.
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
const { click, controls, fire, text: withNbsp } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
const { ymd, addDays } = await import("../../frontend/src/helpers/util.js");
const { kmMissing } = await import("../../frontend/src/screens/family/car-ui.js");
const { parseKind } = await import("../../rootfs/app/services/kinds.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (t) => withNbsp(t).replaceAll("\u00a0", " ");
const until = async (f, o) => {
  for (let i = 0; i < 100; i++) {
    const r = f();
    if (r) return r;
    await waits(20);
  }
  assert.fail(o);
};
const day = (n) => ymd(addDays(new Date(), n));
const ANA = () => ({ id: "ana", nome: "Carro da Ana", sensor: "", por_mes: 1000, leituras: [{ em: day(-100), km: 40000 }, { em: day(-40), km: 44000 }] });

async function newApp({ on = true, carros: cars = [ANA()], sensores: sensorList = [] } = {}) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  app.api.estadosCarro = sensorList;
  app.api.carrosStore.data.carros = cars;
  Object.assign(app.api.prefs.app, { carros_on: on || null, away: null, score: null });
  await app._start();
  await until(() => app._ready && app._home && app._store, "o app não abriu");
  app.avisos = [];
  app._showToast = (sentence, action) => app.avisos.push(action ? [sentence, action] : sentence);
  app._closeSheet = async () => void ((app._sheet = null), (app._form = null));
  app._api = app.api.carros;
  await until(() => !on || (app._ix().carros || []).length === cars.length, "os carros não chegaram");
  return app;
}
const last = (app) => (Array.isArray(app.avisos.at(-1)) ? app.avisos.at(-1)[0] : app.avisos.at(-1)) || "";
const stripNbsp = (s) => s.replaceAll("\u00a0", " ");
/** Uma manutenção do carro na agenda da prévia, com a última vez há 100 dias e 40.000 km. */
async function withOil(app) {
  const cal = app._writable()[0].id;
  await app.api.createEvent(cal, { summary: "Troca de óleo", start: day(265), end: day(266), description: `#manutencao\nA cada: 1 ano\nAvisar: 7 dias antes\nFeito em: ${day(-100).split("-").reverse().join("/")}\nQuilômetros: 10.000 km\nCarro: Carro da Ana\nFeita com: 40.000 km` });
  app.api._pushHome();
  return until(() => (app._ix().maint || []).find((m) => m.summary === "Troca de óleo"), "a manutenção não chegou");
}

describe("carro: a chave, os carros e a janela de cada um", () => {
  it("a chave, desligada de início; desligado, nada aparece", async () => {
    const app = await newApp({ on: false });
    assert.equal(app._renderCarsPanel(), nothing);
    assert.deepEqual([app._carros(), app._carsAsk()], [[], []]);
    assert.match(text(app._renderCarsOptions()), /Carro pelos quilômetros A manutenção vence pelo tempo ou pelos quilômetros, o que vier primeiro\./);
    fire(app._renderCarsOptions(), "Carro pelos quilômetros", "change", { target: { checked: true } });
    await until(() => app._carsOn(), "não ligou");
    fire(app._renderCarsOptions(), "Carro pelos quilômetros", "change", { target: { checked: false } });
    await until(() => !app._carsOn(), "não desligou");
    app._form = { kind: "manutencao", ...app._kmForm() };
    assert.equal(app._renderKmField(), nothing);
    assert.deepEqual(app._kmFacts({ km: 5 }), []);
    assert.equal(app._askKm({ km: 5, carro: "Carro da Ana" }), false);
  });

  it("a lista: os quilômetros e o dia da leitura; o carro novo pede o nome, os quilômetros e quanto anda", async () => {
    const app = await newApp({ carros: [ANA(), { id: "b", nome: "Solaris", sensor: "", por_mes: 1000, leituras: [] }] });
    assert.match(text(app._renderCarsPanel()), /Carros Carro da Ana 44\.000 km em .* Solaris Sem os quilômetros do painel Novo carro/);
    click(app._renderCarsPanel(), "Novo carro");
    assert.equal(app._sheet, "carro-ed");
    app._saveCarInfo();
    assert.equal(last(app), "Escreva o nome do carro");
    fire(app._renderCarEditSheet(), "Quilômetros no painel", "input", { target: { value: "12.a500" } });
    assert.equal(app._form.km, "12.500");
    app._setForm({ nome: "Carro do Beto", km: "" });
    app._saveCarInfo();
    assert.match(last(app), /Escreva os quilômetros do painel/);
    app._setForm({ km: "12.500" });
    click(app._renderCarEditSheet(), "Outro");
    assert.match(text(app._renderCarEditSheet()), /quilômetros Vale até o CronologIA aprender com as leituras\./);
    fire(app._renderCarEditSheet(), "Quilômetros por mês", "input", { target: { value: "" } });
    assert.match(text(app._renderCarEditSheet()), /Um número a partir de 1 km\./);
    app._saveCarInfo();
    assert.match(last(app), /quanto o carro anda por mês/);
    fire(app._renderCarEditSheet(), "Quilômetros por mês", "input", { target: { value: "1.200" } });
    await app._saveCarInfo();
    assert.equal(last(app), "Carro do Beto: salvo");
    const c = app._api.todos.at(-1);
    assert.deepEqual([c.nome, c.por_mes, c.leituras], ["Carro do Beto", 1200, [{ em: day(0), km: 12500 }]]);
    // o mesmo nome não entra, e a janela fica
    app._openNewCar();
    app._setForm({ nome: "solaris", km: "1" });
    await app._saveCarInfo();
    assert.match(last(app), /Já existe um carro com o nome Solaris/);
    assert.equal(app._form.saving, false);
    click(app._renderCarEditSheet(), /^1\.000\skm$/);
    assert.deepEqual([app._form.porMes, app._form.mesOutro], [1000, false]);
    app._form.saving = true;
    await app._saveCarInfo();
    assert.equal(app._api.todos.length, 3, "um toque de cada vez");
  });

  it("ligado ao Home Assistant: escolhe o sensor e não pede o número; o que sumiu continua na lista", async () => {
    const app = await newApp({ carros: [], sensores: [{ entity_id: "sensor.solaris_odometer", state: "18250", attributes: { unit_of_measurement: "km", friendly_name: "Solaris Odometer" } }] });
    app._openNewCar();
    await until(() => (app._carroSens || []).length, "os sensores não chegaram");
    click(app._renderCarEditSheet(), "Solaris Odometer");
    assert.doesNotMatch(text(app._renderCarEditSheet()), /Quilômetros no painel/);
    app._setForm({ nome: "Solaris" });
    await app._saveCarInfo();
    await until(() => app._carros().length === 1, "o carro não chegou");
    assert.equal(app._carros()[0].km, 18250);
    app._openCar(app._carros()[0].id);
    assert.match(text(app._renderCarSheet()), /Lê o painel pelo Home Assistant.*Nenhuma pelos quilômetros.*pelo Home Assistant/);
    assert.equal(app._askKm({ km: 5, carro: "Solaris" }), false, "ele lê sozinho: o Feito não pergunta");
    app.api.carSensors = async () => { throw new Error("sem rede"); };
    app._carroSens = null;
    click(app._renderCarSheet(), "Editar");
    await waits(20);
    assert.match(text(app._renderCarEditSheet()), /sensor\.solaris_odometer/);
    click(app._renderCarEditSheet(), "Não");
    assert.equal(app._form.sensor, "");
  });

  it("anotar: recusa o número menor, muda o dia da manutenção, e o Desfazer devolve", async () => {
    const app = await newApp();
    const m = await withOil(app);
    assert.match(kmMissing(m), /^faltam 3\.3/);
    click(app._renderCarsPanel(), /Carro da Ana/);
    assert.match(text(app._renderCarSheet()), /44\.000 km em .* Anda 2\.029 km por mês .* Troca de óleo .* a cada 1 ano ou 10\.000 km .* Leituras 44\.000 km .* 40\.000 km/);
    fire(app._renderCarSheet(), "Quilômetros no painel", "input", { target: { value: "100" } });
    app._noteKm();
    assert.match(stripNbsp(last(app)), /o painel marcava 44\.000 km\. Confira o número/);
    fire(app._renderCarSheet(), "Quilômetros no painel", "input", { target: { value: "49.500" } });
    await app._noteKm();
    assert.match(stripNbsp(last(app)), /^Carro da Ana: 49\.500 km\. Troca de óleo: agora /);
    assert.equal(app._form.km, "", "pronta para a próxima");
    await until(() => app._carros()[0].km === 49500, "a leitura não chegou");
    app.avisos.at(-1)[1].run();
    await until(() => app._carros()[0].km === 44000, "o Desfazer não tirou");
    // tirar uma leitura da lista, e o Desfazer
    const x = controls(app._renderCarSheet()).find((c) => c.aria && c.aria.startsWith("Tirar a leitura"));
    await x.on.click();
    assert.match(stripNbsp(last(app)), /44\.000 km: leitura apagada/);
    app.avisos.at(-1)[1].run();
    await until(() => app._carros()[0].km === 44000, "o Desfazer não devolveu");
    // o que o servidor recusa
    app.api.carroAnota = app.api.carRemoves = async () => { throw new Error("sem rede"); };
    app._setForm({ km: "50.000" });
    await app._noteKm();
    assert.match(last(app), /Não consegui anotar/);
    await app._stripKm(app._carros()[0], { em: day(-40), km: 44000 });
    assert.match(last(app), /Não consegui apagar/);
    await app._carTries(Promise.reject(new Error("x")));
    assert.match(last(app), /Não consegui/);
  });

  it("corrigir a leitura do mesmo dia: o Desfazer devolve a de antes, e não deixa o dia sem nenhuma", async () => {
    const app = await newApp();
    await withOil(app);
    app._openCar(app._carros()[0].id);
    for (const km of ["49.500", "45.900"]) {
      app._setForm({ km });
      await app._noteKm();
      await until(() => app._carros()[0].km === Number(km.replace(".", "")), `a leitura de ${km} não chegou`);
    }
    await app.avisos.at(-1)[1].run();
    await until(() => app._carros()[0].km === 49500, "o Desfazer não devolveu a de antes");
  });

  it("muitas leituras: as últimas, e Mostrar mais; apagar o carro tem Desfazer", async () => {
    const app = await newApp({ carros: [{ ...ANA(), leituras: Array.from({ length: 9 }, (_, i) => ({ em: day(-90 + i * 10), km: 40000 + i * 500 })) }] });
    app._openCar("ana");
    assert.match(text(app._renderCarSheet()), /Mostrar mais \(3\)/);
    click(app._renderCarSheet(), "Mostrar mais (3)");
    assert.match(text(app._renderCarSheet()), /40\.000 km/);
    click(app._renderCarSheet(), "Editar");
    assert.doesNotMatch(text(app._renderCarEditSheet()), /Quanto anda por mês/, "as leituras já dizem");
    await click(app._renderCarEditSheet(), "Apagar");
    await until(() => !app._carros().length, "não apagou");
    app.avisos.at(-1)[1].run();
    await until(() => app._carros().length === 1, "não voltou");
    app._sheet = "carro";
    app._form = { id: "outro" };
    assert.match(text(app._renderCarSheet()), /já não está na lista/);
    app._form = { id: "outro" };
    await app._deletesCar();
    assert.match(last(app), /Não consegui apagar/);
  });
});

describe("carro: a manutenção pelos quilômetros", () => {
  const opens = async (app) => {
    app._openKindForm({ kind: "manutencao" });
    await waits(5);
  };
  it("uma nova: os quilômetros, o carro e o dia que vem primeiro; a última vez vira uma leitura", async () => {
    const app = await newApp();
    await opens(app);
    click(app._renderKmField(), /^10\.000\skm$/);
    assert.equal(app._form.carro, "Carro da Ana", "o único da casa já vem escolhido");
    assert.match(text(app._renderKmField()), /Em branco, o CronologIA usa cerca de 46\.667 km/);
    app._setForm({ title: "Troca de óleo", every: { n: 1, unit: "anos" }, last: day(-10) });
    const q = app._kmFromForm(app._form);
    assert.deepEqual([q.km, q.carro], [10000, "Carro da Ana"]);
    const p = app._kmNext(app._form, app._form.every);
    assert.equal(p.por, "km");
    // o número da última vez que não bate com as leituras é recusado
    app._setForm({ kmFeita: "43.000" });
    assert.equal(await app._kmLast(app._form), false);
    assert.match(stripNbsp(last(app)), /o painel marcava 44\.000 km/);
    app._setForm({ kmFeita: "45.900" });
    assert.equal(await app._kmLast(app._form), true);
    assert.deepEqual(app._api.todos[0].leituras.at(-1), { em: day(-10), km: 45900 });
    assert.equal(await app._kmLast(app._form), true, "o dia que já tem leitura não ganha outra");
  });

  it("o que falta é dito: o número, o carro, os quilômetros da última vez; Não contar tira", async () => {
    const app = await newApp({ carros: [ANA(), { id: "b", nome: "Solaris", sensor: "", por_mes: 1000, leituras: [] }] });
    await opens(app);
    click(app._renderKmField(), /^5\.000\skm$/);
    assert.throws(() => app._kmFromForm(app._form, true), /Escolha o carro/);
    assert.deepEqual(app._kmFromForm(app._form), {});
    click(app._renderKmField(), "Solaris");
    assert.throws(() => app._kmFromForm(app._form, true), /quantos quilômetros o carro tinha na última vez/);
    fire(app._renderKmField(), "Quilômetros na última vez", "input", { target: { value: "8.000" } });
    assert.deepEqual(app._kmFromForm(app._form, true), { km: 5000, carro: "Solaris", kmFeita: 8000 });
    click(app._renderKmField(), "Outro");
    fire(app._renderKmField(), "De quantos em quantos quilômetros", "input", { target: { value: "20" } });
    assert.throws(() => app._kmFromForm(app._form, true), /Quilômetros: um número a partir de 100/);
    assert.match(text(app._renderKmField()), /Um número a partir de 100 km/);
    click(app._renderKmField(), "Não contar");
    assert.deepEqual([app._kmFromForm(app._form, true), app._kmNext(app._form, { n: 1, unit: "anos" })], [{}, null]);
    // o Novo carro de dentro da manutenção volta para ela com o carro escolhido
    click(app._renderKmField(), /^10\.000\skm$/);
    click(app._renderKmField(), "Novo carro");
    assert.equal(app._sheet, "carro-ed");
    app._setForm({ nome: "Carro do Beto", km: "500" });
    await app._saveCarInfo();
    assert.deepEqual([app._sheet, app._form.kind, app._form.carro], ["form", "manutencao", "Carro do Beto"]);
  });

  it("salvar guarda no evento; ao editar, a data mudada pela pessoa fica", async () => {
    const app = await newApp();
    app._storeOpened = () => {};
    await opens(app);
    app._setForm({ title: "Revisão", every: { n: 1, unit: "anos" }, km: 10000, carro: "Carro da Ana", last: day(-40), kmFeita: "44.000" });
    const [e] = app._kindEvents(app._form);
    assert.match(e.description, /Quilômetros: 10\.000 km\nCarro: Carro da Ana\nFeita com: 44\.000 km/);
    assert.ok(e.start > day(90) && e.start < day(130), e.start);
    const k = { ...parseKind(e.description) };
    const f = { ...app._form, ...app._kmForm(k), mode: "edit", history: [day(-40)], date: e.start, dataEra: e.start };
    assert.equal(app._kmNext(f, k.every), null, "sem mexer, fica onde está");
    assert.ok(app._kmNext({ ...f, km: 5000 }, k.every).dia < e.start);
    assert.equal(app._kmNext({ ...f, km: 5000, date: day(50) }, k.every), null, "o dia que a pessoa escolheu");
    assert.equal(app._kmForm({ km: 7000, carro: "x", kmFeita: 0 }).kmOutro, true);
    // o carro que saiu da lista, ou a opção desligada: fica o que estava
    app._api.todos.splice(0);
    app.api._pushHome();
    await until(() => !app._carros().length, "o carro não saiu");
    assert.deepEqual(app._kmFromForm(f, true), { km: 10000, carro: "Carro da Ana", kmFeita: 44000 });
    app.api.prefs.app.carros_on = null;
    app._carsOn = () => false;
    assert.deepEqual(app._kmFromForm(f, true), { km: 10000, carro: "Carro da Ana", kmFeita: 44000 });
  });

  it("a ficha e a linha dizem quantos faltam e de quando é a leitura", async () => {
    const app = await newApp();
    const m = await withOil(app);
    const factList = app._kmFacts(m).map((x) => stripNbsp(x[1]));
    assert.match(factList[0], /^Carro da Ana: até 50\.000 km, faltam 3\.3/);
    assert.match(factList[1], /^Última leitura do painel: 44\.000 km em /);
    assert.match(text(app._renderMaintRow(m)), /a cada 1 ano ou 10\.000 km · faltam 3\.3/);
    assert.deepEqual(app._kmFacts({ ...m, carro: "Velho" }).map((x) => x[1]), ["Velho não está em Mais › Família: só o tempo conta"]);
    assert.match(app._kmFacts({ ...m, limite: null })[0][1], /anote os quilômetros do painel em Mais › Família/);
    assert.deepEqual([kmMissing({ falta: -230 }), kmMissing({ falta: 0 }), kmMissing({})].map(stripNbsp), ["passou 230 km", "chegou nos quilômetros", ""]);
  });

  it("o Feito pergunta os quilômetros; Não sei usa a conta do app", async () => {
    const app = await newApp();
    const m = await withOil(app);
    app._maintDone(m, "Davi");
    assert.equal(app._sheet, "kmfeito");
    assert.match(text(app._renderKmDoneSheet()), /Quantos quilômetros tem o Carro da Ana\?.*Sem o número, o CronologIA usa cerca de 46\.667 km/);
    fire(app._renderKmDoneSheet(), "Quilômetros no painel", "input", { target: { value: "300" } });
    app._doneWithKm();
    assert.match(stripNbsp(last(app)), /o painel marcava 44\.000 km/);
    assert.equal(app._sheet, "kmfeito");
    const done = [];
    const src = app.api.maintDone.bind(app.api);
    app.api.maintDone = async (...a) => (done.push(a.slice(2)), src(...a));
    app._setForm({ km: "47.100" });
    await click(app._renderKmDoneSheet(), "Feito");
    await until(() => done.length === 1, "não marcou");
    assert.deepEqual(done[0], ["Davi", 47100]);
    await until(() => app._carros()[0].km === 47100, "a leitura não entrou");
    const now = app._ix().maint.find((x) => x.summary === "Troca de óleo");
    app._maintDone(now, "Davi");
    await click(app._renderKmDoneSheet(), "Não sei");
    await until(() => done.length === 2, "não marcou sem o número");
    assert.deepEqual(done[1], ["Davi"]);
    // o Enter também marca
    app._maintDone(now, "Davi");
    app._setForm({ km: "48.000" });
    fire(app._renderKmDoneSheet(), "Quilômetros no painel", "keydown", { key: "Enter", target: {} });
    await until(() => done.length === 3, "o Enter não marcou");
  });

  it("no Agora, a leitura com mais de 30 dias pede outra; na Tela cheia, não", async () => {
    const app = await newApp();
    await withOil(app);
    const [c] = app._carsAsk();
    assert.match(text(app._renderCarAsks(c)), /Quantos quilômetros tem o Carro da Ana\? última leitura em .* Anotar/);
    assert.match(text(app._renderCarAsks({ ...c, em: null })), /nenhuma leitura do painel/);
    click(app._renderCarAsks(c), "Anotar");
    assert.deepEqual([app._sheet, app._form.id], ["carro", "ana"]);
    assert.match(text(app._renderHomePanel()), /Quantos quilômetros tem o Carro da Ana\?/);
    app._fullOn = () => true;
    assert.deepEqual(app._carsAsk(), []);
  });
});
