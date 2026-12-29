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
const { ymd, addDays } = await import("../../frontend/src/helpers/util.js");
const { kmFalta } = await import("../../frontend/src/screens/family/carro-ui.js");
const { parseKind } = await import("../../rootfs/app/services/kinds.js");
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (t) => comNbsp(t).replaceAll("\u00a0", " ");
const ate = async (f, o) => {
  for (let i = 0; i < 100; i++) {
    const r = f();
    if (r) return r;
    await espera(20);
  }
  assert.fail(o);
};
const dia = (n) => ymd(addDays(new Date(), n));
const ANA = () => ({ id: "ana", nome: "Carro da Ana", sensor: "", por_mes: 1000, leituras: [{ em: dia(-100), km: 40000 }, { em: dia(-40), km: 44000 }] });

async function novoApp({ on = true, carros = [ANA()], sensores = [] } = {}) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  app.api.estadosCarro = sensores;
  app.api.carrosStore.data.carros = carros;
  Object.assign(app.api.prefs.app, { carros_on: on || null, away: null, score: null });
  await app._start();
  await ate(() => app._ready && app._home && app._store, "o app não abriu");
  app.avisos = [];
  app._showToast = (frase, acao) => app.avisos.push(acao ? [frase, acao] : frase);
  app._closeSheet = async () => void ((app._sheet = null), (app._form = null));
  app._api = app.api.carros;
  await ate(() => !on || (app._ix().carros || []).length === carros.length, "os carros não chegaram");
  return app;
}
const ultimo = (app) => (Array.isArray(app.avisos.at(-1)) ? app.avisos.at(-1)[0] : app.avisos.at(-1)) || "";
const semNbsp = (s) => s.replaceAll("\u00a0", " ");
/** Uma manutenção do carro na agenda da prévia, com a última vez há 100 dias e 40.000 km. */
async function comOleo(app) {
  const cal = app._writable()[0].id;
  await app.api.createEvent(cal, { summary: "Troca de óleo", start: dia(265), end: dia(266), description: `#manutencao\nA cada: 1 ano\nAvisar: 7 dias antes\nFeito em: ${dia(-100).split("-").reverse().join("/")}\nQuilômetros: 10.000 km\nCarro: Carro da Ana\nFeita com: 40.000 km` });
  app.api._pushHome();
  return ate(() => (app._ix().maint || []).find((m) => m.summary === "Troca de óleo"), "a manutenção não chegou");
}

describe("carro: a chave, os carros e a janela de cada um", () => {
  it("a chave, desligada de início; desligado, nada aparece", async () => {
    const app = await novoApp({ on: false });
    assert.equal(app._renderCarrosPainel(), nothing);
    assert.deepEqual([app._carros(), app._carrosPedem()], [[], []]);
    assert.match(text(app._renderCarrosOpcoes()), /Carro pelos quilômetros A manutenção vence pelo tempo ou pelos quilômetros, o que vier primeiro\./);
    fire(app._renderCarrosOpcoes(), "Carro pelos quilômetros", "change", { target: { checked: true } });
    await ate(() => app._carrosOn(), "não ligou");
    fire(app._renderCarrosOpcoes(), "Carro pelos quilômetros", "change", { target: { checked: false } });
    await ate(() => !app._carrosOn(), "não desligou");
    app._form = { kind: "manutencao", ...app._kmForm() };
    assert.equal(app._renderKmField(), nothing);
    assert.deepEqual(app._kmFatos({ km: 5 }), []);
    assert.equal(app._perguntaKm({ km: 5, carro: "Carro da Ana" }), false);
  });

  it("a lista: os quilômetros e o dia da leitura; o carro novo pede o nome, os quilômetros e quanto anda", async () => {
    const app = await novoApp({ carros: [ANA(), { id: "b", nome: "Solaris", sensor: "", por_mes: 1000, leituras: [] }] });
    assert.match(text(app._renderCarrosPainel()), /Carros Carro da Ana 44\.000 km em .* Solaris Sem os quilômetros do painel Novo carro/);
    click(app._renderCarrosPainel(), "Novo carro");
    assert.equal(app._sheet, "carro-ed");
    app._saveCarro();
    assert.equal(ultimo(app), "Escreva o nome do carro");
    fire(app._renderCarroEdSheet(), "Quilômetros no painel", "input", { target: { value: "12.a500" } });
    assert.equal(app._form.km, "12.500");
    app._setForm({ nome: "Carro do Beto", km: "" });
    app._saveCarro();
    assert.match(ultimo(app), /Escreva os quilômetros do painel/);
    app._setForm({ km: "12.500" });
    click(app._renderCarroEdSheet(), "Outro");
    assert.match(text(app._renderCarroEdSheet()), /quilômetros Vale até o CronologIA aprender com as leituras\./);
    fire(app._renderCarroEdSheet(), "Quilômetros por mês", "input", { target: { value: "" } });
    assert.match(text(app._renderCarroEdSheet()), /De 1 km a 30\.000 km\./);
    app._saveCarro();
    assert.match(ultimo(app), /quanto o carro anda por mês/);
    fire(app._renderCarroEdSheet(), "Quilômetros por mês", "input", { target: { value: "1.200" } });
    await app._saveCarro();
    assert.equal(ultimo(app), "Carro do Beto: salvo");
    const c = app._api.todos.at(-1);
    assert.deepEqual([c.nome, c.por_mes, c.leituras], ["Carro do Beto", 1200, [{ em: dia(0), km: 12500 }]]);
    // o mesmo nome não entra, e a janela fica
    app._abreCarroNovo();
    app._setForm({ nome: "solaris", km: "1" });
    await app._saveCarro();
    assert.match(ultimo(app), /Já existe um carro com o nome Solaris/);
    assert.equal(app._form.saving, false);
    click(app._renderCarroEdSheet(), /^1\.000\skm$/);
    assert.deepEqual([app._form.porMes, app._form.mesOutro], [1000, false]);
    app._form.saving = true;
    await app._saveCarro();
    assert.equal(app._api.todos.length, 3, "um toque de cada vez");
  });

  it("ligado ao Home Assistant: escolhe o sensor e não pede o número; o que sumiu continua na lista", async () => {
    const app = await novoApp({ carros: [], sensores: [{ entity_id: "sensor.solaris_odometer", state: "18250", attributes: { unit_of_measurement: "km", friendly_name: "Solaris Odometer" } }] });
    app._abreCarroNovo();
    await ate(() => (app._carroSens || []).length, "os sensores não chegaram");
    click(app._renderCarroEdSheet(), "Solaris Odometer");
    assert.doesNotMatch(text(app._renderCarroEdSheet()), /Quilômetros no painel/);
    app._setForm({ nome: "Solaris" });
    await app._saveCarro();
    await ate(() => app._carros().length === 1, "o carro não chegou");
    assert.equal(app._carros()[0].km, 18250);
    app._abreCarro(app._carros()[0].id);
    assert.match(text(app._renderCarroSheet()), /Lê o painel pelo Home Assistant.*Nenhuma pelos quilômetros.*pelo Home Assistant/);
    assert.equal(app._perguntaKm({ km: 5, carro: "Solaris" }), false, "ele lê sozinho: o Feito não pergunta");
    app.api.carroSensores = async () => { throw new Error("sem rede"); };
    app._carroSens = null;
    click(app._renderCarroSheet(), "Editar");
    await espera(20);
    assert.match(text(app._renderCarroEdSheet()), /sensor\.solaris_odometer/);
    click(app._renderCarroEdSheet(), "Não");
    assert.equal(app._form.sensor, "");
  });

  it("anotar: recusa o número menor, muda o dia da manutenção, e o Desfazer devolve", async () => {
    const app = await novoApp();
    const m = await comOleo(app);
    assert.match(kmFalta(m), /^faltam 3\.3/);
    click(app._renderCarrosPainel(), /Carro da Ana/);
    assert.match(text(app._renderCarroSheet()), /44\.000 km em .* Anda 2\.029 km por mês .* Troca de óleo .* a cada 1 ano ou 10\.000 km .* Leituras 44\.000 km .* 40\.000 km/);
    fire(app._renderCarroSheet(), "Quilômetros no painel", "input", { target: { value: "100" } });
    app._anotaKm();
    assert.match(semNbsp(ultimo(app)), /o painel marcava 44\.000 km\. Confira o número/);
    fire(app._renderCarroSheet(), "Quilômetros no painel", "input", { target: { value: "49.500" } });
    await app._anotaKm();
    assert.match(semNbsp(ultimo(app)), /^Carro da Ana: 49\.500 km\. Troca de óleo: agora /);
    assert.equal(app._form.km, "", "pronta para a próxima");
    await ate(() => app._carros()[0].km === 49500, "a leitura não chegou");
    app.avisos.at(-1)[1].run();
    await ate(() => app._carros()[0].km === 44000, "o Desfazer não tirou");
    // tirar uma leitura da lista, e o Desfazer
    const x = controls(app._renderCarroSheet()).find((c) => c.aria && c.aria.startsWith("Tirar a leitura"));
    await x.on.click();
    assert.match(semNbsp(ultimo(app)), /44\.000 km: leitura apagada/);
    app.avisos.at(-1)[1].run();
    await ate(() => app._carros()[0].km === 44000, "o Desfazer não devolveu");
    // o que o servidor recusa
    app.api.carroAnota = app.api.carroTira = async () => { throw new Error("sem rede"); };
    app._setForm({ km: "50.000" });
    await app._anotaKm();
    assert.match(ultimo(app), /Não consegui anotar/);
    await app._tiraKm(app._carros()[0], { em: dia(-40), km: 44000 });
    assert.match(ultimo(app), /Não consegui apagar/);
    await app._carroTenta(Promise.reject(new Error("x")));
    assert.match(ultimo(app), /Não consegui/);
  });

  it("muitas leituras: as últimas, e Mostrar mais; apagar o carro tem Desfazer", async () => {
    const app = await novoApp({ carros: [{ ...ANA(), leituras: Array.from({ length: 9 }, (_, i) => ({ em: dia(-90 + i * 10), km: 40000 + i * 500 })) }] });
    app._abreCarro("ana");
    assert.match(text(app._renderCarroSheet()), /Mostrar mais \(3\)/);
    click(app._renderCarroSheet(), "Mostrar mais (3)");
    assert.match(text(app._renderCarroSheet()), /40\.000 km/);
    click(app._renderCarroSheet(), "Editar");
    assert.doesNotMatch(text(app._renderCarroEdSheet()), /Quanto anda por mês/, "as leituras já dizem");
    await click(app._renderCarroEdSheet(), "Apagar");
    await ate(() => !app._carros().length, "não apagou");
    app.avisos.at(-1)[1].run();
    await ate(() => app._carros().length === 1, "não voltou");
    app._sheet = "carro";
    app._form = { id: "outro" };
    assert.match(text(app._renderCarroSheet()), /já não está na lista/);
    app._form = { id: "outro" };
    await app._apagaCarro();
    assert.match(ultimo(app), /Não consegui apagar/);
  });
});

describe("carro: a manutenção pelos quilômetros", () => {
  const abre = async (app) => {
    app._openKindForm({ kind: "manutencao" });
    await espera(5);
  };
  it("uma nova: os quilômetros, o carro e o dia que vem primeiro; a última vez vira uma leitura", async () => {
    const app = await novoApp();
    await abre(app);
    click(app._renderKmField(), /^10\.000\skm$/);
    assert.equal(app._form.carro, "Carro da Ana", "o único da casa já vem escolhido");
    assert.match(text(app._renderKmField()), /Em branco, o CronologIA usa cerca de 46\.667 km/);
    app._setForm({ title: "Troca de óleo", every: { n: 1, unit: "anos" }, last: dia(-10) });
    const q = app._kmDoForm(app._form);
    assert.deepEqual([q.km, q.carro], [10000, "Carro da Ana"]);
    const p = app._kmProxima(app._form, app._form.every);
    assert.equal(p.por, "km");
    // o número da última vez que não bate com as leituras é recusado
    app._setForm({ kmFeita: "43.000" });
    assert.equal(await app._kmUltima(app._form), false);
    assert.match(semNbsp(ultimo(app)), /o painel marcava 44\.000 km/);
    app._setForm({ kmFeita: "45.900" });
    assert.equal(await app._kmUltima(app._form), true);
    assert.deepEqual(app._api.todos[0].leituras.at(-1), { em: dia(-10), km: 45900 });
    assert.equal(await app._kmUltima(app._form), true, "o dia que já tem leitura não ganha outra");
  });

  it("o que falta é dito: o número, o carro, os quilômetros da última vez; Não contar tira", async () => {
    const app = await novoApp({ carros: [ANA(), { id: "b", nome: "Solaris", sensor: "", por_mes: 1000, leituras: [] }] });
    await abre(app);
    click(app._renderKmField(), /^5\.000\skm$/);
    assert.throws(() => app._kmDoForm(app._form, true), /Escolha o carro/);
    assert.deepEqual(app._kmDoForm(app._form), {});
    click(app._renderKmField(), "Solaris");
    assert.throws(() => app._kmDoForm(app._form, true), /quantos quilômetros o carro tinha na última vez/);
    fire(app._renderKmField(), "Quilômetros na última vez", "input", { target: { value: "8.000" } });
    assert.deepEqual(app._kmDoForm(app._form, true), { km: 5000, carro: "Solaris", kmFeita: 8000 });
    click(app._renderKmField(), "Outro");
    fire(app._renderKmField(), "De quantos em quantos quilômetros", "input", { target: { value: "20" } });
    assert.throws(() => app._kmDoForm(app._form, true), /Quilômetros: de 100/);
    assert.match(text(app._renderKmField()), /De 100 km a 200\.000 km/);
    click(app._renderKmField(), "Não contar");
    assert.deepEqual([app._kmDoForm(app._form, true), app._kmProxima(app._form, { n: 1, unit: "anos" })], [{}, null]);
    // o Novo carro de dentro da manutenção volta para ela com o carro escolhido
    click(app._renderKmField(), /^10\.000\skm$/);
    click(app._renderKmField(), "Novo carro");
    assert.equal(app._sheet, "carro-ed");
    app._setForm({ nome: "Carro do Beto", km: "500" });
    await app._saveCarro();
    assert.deepEqual([app._sheet, app._form.kind, app._form.carro], ["form", "manutencao", "Carro do Beto"]);
  });

  it("salvar guarda no evento; ao editar, a data mudada pela pessoa fica", async () => {
    const app = await novoApp();
    app._guardaAbriu = () => {};
    await abre(app);
    app._setForm({ title: "Revisão", every: { n: 1, unit: "anos" }, km: 10000, carro: "Carro da Ana", last: dia(-40), kmFeita: "44.000" });
    const [e] = app._kindEvents(app._form);
    assert.match(e.description, /Quilômetros: 10\.000 km\nCarro: Carro da Ana\nFeita com: 44\.000 km/);
    assert.ok(e.start > dia(90) && e.start < dia(130), e.start);
    const k = { ...parseKind(e.description) };
    const f = { ...app._form, ...app._kmForm(k), mode: "edit", history: [dia(-40)], date: e.start, dataEra: e.start };
    assert.equal(app._kmProxima(f, k.every), null, "sem mexer, fica onde está");
    assert.ok(app._kmProxima({ ...f, km: 5000 }, k.every).dia < e.start);
    assert.equal(app._kmProxima({ ...f, km: 5000, date: dia(50) }, k.every), null, "o dia que a pessoa escolheu");
    assert.equal(app._kmForm({ km: 7000, carro: "x", kmFeita: 0 }).kmOutro, true);
    // o carro que saiu da lista, ou a opção desligada: fica o que estava
    app._api.todos.splice(0);
    app.api._pushHome();
    await ate(() => !app._carros().length, "o carro não saiu");
    assert.deepEqual(app._kmDoForm(f, true), { km: 10000, carro: "Carro da Ana", kmFeita: 44000 });
    app.api.prefs.app.carros_on = null;
    app._carrosOn = () => false;
    assert.deepEqual(app._kmDoForm(f, true), { km: 10000, carro: "Carro da Ana", kmFeita: 44000 });
  });

  it("a ficha e a linha dizem quantos faltam e de quando é a leitura", async () => {
    const app = await novoApp();
    const m = await comOleo(app);
    const fatos = app._kmFatos(m).map((x) => semNbsp(x[1]));
    assert.match(fatos[0], /^Carro da Ana: até 50\.000 km, faltam 3\.3/);
    assert.match(fatos[1], /^Última leitura do painel: 44\.000 km em /);
    assert.match(text(app._renderMaintRow(m)), /a cada 1 ano ou 10\.000 km · faltam 3\.3/);
    assert.deepEqual(app._kmFatos({ ...m, carro: "Velho" }).map((x) => x[1]), ["Velho não está em Mais › Família: só o tempo conta"]);
    assert.match(app._kmFatos({ ...m, limite: null })[0][1], /anote os quilômetros do painel em Mais › Família/);
    assert.deepEqual([kmFalta({ falta: -230 }), kmFalta({ falta: 0 }), kmFalta({})].map(semNbsp), ["passou 230 km", "chegou nos quilômetros", ""]);
  });

  it("o Feito pergunta os quilômetros; Não sei usa a conta do app", async () => {
    const app = await novoApp();
    const m = await comOleo(app);
    app._maintDone(m, "Davi");
    assert.equal(app._sheet, "kmfeito");
    assert.match(text(app._renderKmFeitoSheet()), /Quantos quilômetros tem o Carro da Ana\?.*Sem o número, o CronologIA usa cerca de 46\.667 km/);
    fire(app._renderKmFeitoSheet(), "Quilômetros no painel", "input", { target: { value: "300" } });
    app._feitoComKm();
    assert.match(semNbsp(ultimo(app)), /o painel marcava 44\.000 km/);
    assert.equal(app._sheet, "kmfeito");
    const feitos = [];
    const de = app.api.maintDone.bind(app.api);
    app.api.maintDone = async (...a) => (feitos.push(a.slice(2)), de(...a));
    app._setForm({ km: "47.100" });
    await click(app._renderKmFeitoSheet(), "Feito");
    await ate(() => feitos.length === 1, "não marcou");
    assert.deepEqual(feitos[0], ["Davi", 47100]);
    await ate(() => app._carros()[0].km === 47100, "a leitura não entrou");
    const agora = app._ix().maint.find((x) => x.summary === "Troca de óleo");
    app._maintDone(agora, "Davi");
    await click(app._renderKmFeitoSheet(), "Não sei");
    await ate(() => feitos.length === 2, "não marcou sem o número");
    assert.deepEqual(feitos[1], ["Davi"]);
    // o Enter também marca
    app._maintDone(agora, "Davi");
    app._setForm({ km: "48.000" });
    fire(app._renderKmFeitoSheet(), "Quilômetros no painel", "keydown", { key: "Enter", target: {} });
    await ate(() => feitos.length === 3, "o Enter não marcou");
  });

  it("no Agora, a leitura com mais de 30 dias pede outra; na Tela cheia, não", async () => {
    const app = await novoApp();
    await comOleo(app);
    const [c] = app._carrosPedem();
    assert.match(text(app._renderCarroPede(c)), /Quantos quilômetros tem o Carro da Ana\? última leitura em .* Anotar/);
    assert.match(text(app._renderCarroPede({ ...c, em: null })), /nenhuma leitura do painel/);
    click(app._renderCarroPede(c), "Anotar");
    assert.deepEqual([app._sheet, app._form.id], ["carro", "ana"]);
    assert.match(text(app._renderHomePanel()), /Quantos quilômetros tem o Carro da Ana\?/);
    app._fullOn = () => true;
    assert.deepEqual(app._carrosPedem(), []);
  });
});
