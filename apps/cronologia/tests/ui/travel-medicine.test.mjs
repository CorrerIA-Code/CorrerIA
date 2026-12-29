// CronologIA: os remédios da viagem, na tela: a chave, os botões (a ficha e os Dias fora), quem vai, a reserva com o Outro, o que falta com o Pôr na
// lista, o que já foi para a mala, o Copiar a lista e o que acontece quando não dá. Tudo inventado (a prévia, com o services/travel-medicine.js de verdade, e
// só os remédios de cada teste).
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
const { toEvent } = await import("../../frontend/src/core/events.js");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
const { addDays, ymd } = await import("../../frontend/src/helpers/util.js");
const { medKey } = await import("../../rootfs/app/ai/medicine-info.js");
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (t) => comNbsp(t).replaceAll("\u00a0", " ");
const [CAL, REM] = ["calendar.pessoal", "calendar.remedios"];
const dia = (n) => ymd(addDays(new Date(), n));
const VIAGEM = { summary: "Praia", start: dia(12), end: dia(17) }; // 5 dias

async function novoApp(app0 = {}, { remedios = true } = {}) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  Object.assign(app.api.prefs.app, { mala_on: true, away: null, people: { Ana: {}, Beto: {}, Mel: { pet: true } }, ...app0 });
  app.api.model.calendars[REM].events = [];
  const dose = (nome, quem, d, n = 0, rrule = "FREQ=DAILY", hora = "08") => app.api.model.create(REM, { summary: nome, start: `${dia(n)}T${hora}:00:00`, end: `${dia(n)}T${hora}:15:00`, description: `#remédio\nDose: ${d}\nQuem toma: ${quem}`, ...(rrule ? { rrule } : {}) });
  if (remedios) {
    dose("Lecitina", "Ana", "1 comprimido");
    dose("Antipulgas", "Mel", "1 pipeta", 13, "FREQ=MONTHLY");
    dose("Dipirona", "Beto", "20 gotas", -3, "");
    app.api.estoque[medKey("Lecitina", "Ana")] = { nome: "Lecitina", quem: "Ana", tem: 15 };
  }
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await espera(10);
  app.avisos = [];
  app._showToast = (frase, acao) => app.avisos.push([frase, acao]);
  app.viagem = (mais = {}) => {
    app.api.model.create(CAL, { ...VIAGEM, ...mais });
    const { uid } = app.api.model.calendars[CAL].events.at(-1);
    return toEvent(CAL, { uid, ...VIAGEM, ...mais });
  };
  app.tela = () => text(app._renderMalaSheet());
  app.pronta = async () => {
    for (let i = 0; i < 80 && !app._form.v && !app._form.erro; i++) await espera(10);
  };
  /** Abre pela ficha, como a pessoa. */
  app.abre = async (e = app.viagem()) => {
    app._openSheet("event", { ev: e });
    click(app._renderMalaBotao(e), "Remédios da viagem");
    await app.pronta();
    return e;
  };
  app.guardou = async () => {
    for (let i = 0; i < 80 && app._malaIndo; i++) await espera(10);
    return Object.values(app.api.malas.todas)[0];
  };
  return app;
}

describe("os remédios da viagem", () => {
  it("a chave nas Opções, desligada de início; desligada, ou sem remédio, ou com visita, nada", async () => {
    const app = await novoApp({ mala_on: null, away: { from: dia(1), to: dia(5) } });
    const e = app.viagem();
    const nada = () => assert.deepEqual([app._renderMalaBotao(e), app._renderMalaFora()], [nothing, nothing]);
    nada();
    const mudou = [];
    app._saveAppPrefs = (p) => mudou.push(p);
    fire(app._renderSaudeOpcoes(), "Remédios da viagem", "change", { target: { checked: true } });
    fire(app._renderSaudeOpcoes(), "Remédios da viagem", "change", { target: { checked: false } });
    assert.deepEqual(mudou, [{ mala_on: true }, { mala_on: null }]);
    const ligado = await novoApp({ away: { from: dia(1), to: dia(5) } });
    const v = ligado.viagem();
    assert.ok(ligado._renderMalaBotao(v) !== nothing && ligado._renderMalaFora() !== nothing);
    ligado._comVisita = () => true;
    assert.deepEqual([ligado._renderMalaBotao(v), ligado._renderMalaFora()], [nothing, nothing]);
    const sem = await novoApp({}, { remedios: false });
    assert.equal(sem._renderMalaBotao(sem.viagem()), nothing);
  });

  it("o botão, só no compromisso que passa a noite fora e não acabou", async () => {
    const app = await novoApp();
    const com = (mais) => app._renderMalaBotao(app.viagem(mais)) !== nothing;
    const hora = (n, h) => `${dia(n)}T${h}:00:00-03:00`;
    assert.deepEqual([com(), com({ start: dia(3), end: dia(4) }), com({ start: hora(3, "20"), end: hora(4, "02") }), com({ start: hora(3, "18"), end: hora(5, "10") }), com({ start: dia(-9), end: dia(-3) }), com({ start: dia(-2), end: dia(3) })], [true, false, false, true, false, true]);
    assert.equal(app._renderMalaBotao({ ...app.viagem(), uid: "" }), nothing, "sem uid, não há onde guardar");
    assert.match(text(app._renderEventSheet.call(Object.assign(app, { _form: { ev: app.viagem() } }))), /Remédios da viagem/);
  });

  it("a conta de cada um, com o pet, o que falta em casa e os de vez em quando", async () => {
    const app = await novoApp();
    await app.abre();
    const t = app.tela();
    assert.match(t, /Praia · .+ · 5 dias/);
    assert.match(t, /Quem vai Ana Beto Mel/);
    assert.match(t, /Ana · 1 remédio Lecitina 5 comprimidos, e 2 de reserva Em casa na saída: 3 · Faltam 4/);
    assert.match(t, /Mel · 1 remédio Antipulgas 1 pipeta/);
    assert.match(t, /De vez em quando: leve também Dipirona Beto Copiar a lista/);
  });

  it("quem vai e a reserva gravam na hora, com a viagem; o Outro vai até 30 dias", async () => {
    const app = await novoApp();
    await app.abre();
    click(app._renderMalaSheet(), "Mel");
    assert.doesNotMatch(app.tela(), /Antipulgas/, "sai antes de o app responder");
    assert.deepEqual((await app.guardou()).quem, ["Ana", "Beto"]);
    click(app._renderMalaSheet(), "Ana");
    await app.guardou();
    click(app._renderMalaSheet(), "Beto");
    await app.guardou();
    assert.match(app.tela(), /Marque quem vai\./);
    assert.doesNotMatch(app.tela(), /Copiar a lista/);
    click(app._renderMalaSheet(), "Ana");
    assert.deepEqual((await app.guardou()).quem, ["Ana"]);
    click(app._renderMalaSheet(), "Sem reserva");
    assert.match(app.tela(), /Reserva · Sem reserva .+Lecitina 5 comprimidos Em casa na saída: 3 · Faltam 2/);
    click(app._renderMalaSheet(), "2 dias");
    await app.guardou();
    click(app._renderMalaSheet(), "2 dias");
    assert.equal(app._malaIndo, 0, "a que já estava não grava de novo");
    click(app._renderMalaSheet(), "Outro");
    fire(app._renderMalaSheet(), "Dias de reserva", "input", { target: { value: "31" } });
    assert.match(app.tela(), /De 1 a 30 dias\./);
    fire(app._renderMalaSheet(), "Dias de reserva", "input", { target: { value: "7" } });
    fire(app._renderMalaSheet(), "Dias de reserva", "change", { target: { value: "7" } });
    assert.equal((await app.guardou()).reserva, 7);
    assert.match(app.tela(), /Reserva · 7 dias .+5 comprimidos, e 7 de reserva/);
  });

  it("o que já foi para a mala, guardado; aberta de novo, continua", async () => {
    const app = await novoApp();
    const e = await app.abre();
    click(app._renderMalaSheet(), "Lecitina: 5 comprimidos, e 2 de reserva. Já foi para a mala");
    assert.match(app.tela(), /Lecitina Na mala: 5 comprimidos, e 2 de reserva/);
    assert.doesNotMatch(app.tela(), /Faltam/, "o que já está na mala não falta");
    click(app._renderMalaSheet(), "Dipirona: Beto. Já foi para a mala");
    assert.match(app.tela(), /Dipirona Na mala · Beto/);
    assert.deepEqual((await app.guardou()).na, { [medKey("Lecitina", "Ana")]: 7, [medKey("Dipirona", "Beto")]: 0 });
    app._fechar();
    await app.abre(e);
    assert.match(app.tela(), /Lecitina Na mala/);
    click(app._renderMalaSheet(), "Lecitina: 5 comprimidos, e 2 de reserva. Já foi para a mala");
    assert.deepEqual(Object.keys((await app.guardou()).na), [medKey("Dipirona", "Beto")]);
  });

  it("não gravou: avisa, e a janela volta ao que era", async () => {
    const app = await novoApp();
    await app.abre();
    app.api.malaGuarda = async () => { throw new Error("sem conexão"); };
    click(app._renderMalaSheet(), "Mel");
    assert.doesNotMatch(app.tela(), /Antipulgas/);
    for (let i = 0; i < 80 && !/Antipulgas/.test(app.tela()); i++) await espera(10);
    assert.match(app.tela(), /Antipulgas/);
    assert.match(app.avisos.at(-1)[0], /Não consegui guardar/);
    click(app._renderMalaSheet(), "Mel");
    app._fechar();
    await app.guardou();
    assert.notEqual(app._sheet, "mala", "fechada antes da resposta, nada abre de novo");
  });

  it("falta em casa: o Pôr na lista é o dos remédios acabando", async () => {
    const app = await novoApp();
    await app.abre();
    const pediu = [];
    app._naLista = (x, por) => pediu.push([x.nome, por]);
    click(app._renderMalaSheet(), "Pôr na lista de compras: Lecitina");
    assert.deepEqual(pediu, [["Lecitina", true]]);
    app.api.compras = false;
    app._home = { ...app._home, compras: false };
    assert.doesNotMatch(app.tela(), /Pôr na lista/, "sem o EconomIA, só o quanto falta");
    assert.match(app.tela(), /Faltam 4/);
  });

  it("o Copiar a lista leva só o que está na tela", async () => {
    const app = await novoApp();
    await app.abre();
    click(app._renderMalaSheet(), "Mel");
    const copiou = [];
    app._copiaTexto = (...a) => copiou.push(a);
    click(app._renderMalaSheet(), "Copiar a lista");
    assert.match(copiou[0][0], /^Remédios da viagem: Praia, .+\n\nAna\n- Lecitina: 5 comprimidos, e 2 de reserva\n\nDe vez em quando: leve também\n- Dipirona \(Beto\)$/);
    assert.equal(copiou[0][1], "Lista copiada");
  });

  it("nos Dias fora: até a volta, com todos", async () => {
    const app = await novoApp({ away: { from: dia(1), to: dia(5), ferias: true } });
    assert.match(text(app._renderAwayOptions("tela")), /Remédios da viagem/);
    click(app._renderMalaFora(), "Remédios da viagem");
    assert.match(app.tela(), /Fazendo a conta…/);
    await app.pronta();
    assert.match(app.tela(), /Férias · .+ · 5 dias Quem vai/);
    app.api.prefs.app.away = { from: dia(-9), to: dia(-3) };
    app._prefs = app.api.prefs;
    assert.equal(app._renderMalaFora(), nothing, "as que passaram, não");
  });

  it("relê quando a casa muda, e só com a janela aberta e nada indo", async () => {
    const app = await novoApp();
    await app.abre();
    let vezes = 0;
    const { malaVer } = app.api;
    app.api.malaVer = (r) => (vezes++, malaVer.call(app.api, r));
    app._malaVe(new Map());
    app._malaIndo = 1;
    app._malaVe(new Map([["_home", null]]));
    assert.equal(vezes, 0);
    app._malaIndo = 0;
    app.api.checks = {};
    app.api.estoque[medKey("Lecitina", "Ana")].tem = 30;
    app._malaVe(new Map([["_home", null]]));
    assert.equal(vezes, 1);
    for (let i = 0; i < 80 && /Faltam/.test(app.tela()); i++) await espera(10);
    assert.match(app.tela(), /Em casa na saída: 18/, "a compra somada já entra");
    app._fechar();
    app._malaVe(new Map([["_home", null]]));
    assert.equal(vezes, 1);
  });

  it("sem dose nesses dias, com o calendário que não respondeu, e o erro", async () => {
    const app = await novoApp({}, { remedios: false });
    app.api.model.create(REM, { summary: "Antigo", start: `${dia(-150)}T08:00:00`, end: `${dia(-150)}T08:15:00`, description: "#remédio\nQuem toma: Ana" });
    app.api._pushHome();
    app.api.malas.home.tracked = new Map([[REM, {}]]);
    app.api.malas.home.leu = () => false;
    app._abreMala({ entity_id: CAL, uid: app.viagem().uid, antes: { ...VIAGEM, description: "" } });
    await app.pronta();
    assert.match(app.tela(), /5 dias Nenhuma dose nesses dias\. Não consegui ler o calendário .+: pode faltar remédio aqui\./);
    assert.doesNotMatch(app.tela(), /Reserva|Quem vai|Copiar/);
    app.api.prefs.app.mala_on = null;
    app._abreMala({ fora: true });
    await app.pronta();
    assert.match(app.tela(), /Não consegui fazer a conta/);
  });

  it("as datas: o ano só na viagem do ano que vem", async () => {
    const app = await novoApp();
    const em = (agora, de, ultimo) => {
      app._now = new Date(`${agora}T10:00:00`).getTime();
      return app._malaQuando({ de: new Date(`${de}T00:00:00`).getTime(), ultimo });
    };
    assert.deepEqual([em("2026-12-27", "2027-01-08", "2027-01-17"), em("2027-01-02", "2027-01-08", "2027-01-17"), em("2026-12-20", "2026-12-28", "2027-01-05")], ["8 a 17 de jan de 2027", "8 a 17 de jan", "28 dez a 5 jan"]);
  });

  it("numa série, a vez dela; fechada antes da resposta, nada; e o número do Outro grava também com a janela fechada", async () => {
    const app = await novoApp();
    const e = app.viagem();
    app._openSheet("event", { ev: e });
    click(app._renderMalaBotao({ ...e, rid: "20270122", description: "Levar o protetor" }), "Remédios da viagem");
    assert.deepEqual([app._form.ref.recurrence_id, app._form.ref.antes.description], ["20270122", "Levar o protetor"]);
    app._fechar();
    await espera(120);
    assert.notEqual(app._sheet, "mala");
    await app.abre(e);
    click(app._renderMalaSheet(), "Outro");
    fire(app._renderMalaSheet(), "Dias de reserva", "input", { target: { value: "9" } });
    app._fechar();
    for (let i = 0; i < 150 && !Object.keys(app.api.malas.todas).length; i++) await espera(10);
    assert.equal((await app.guardou()).reserva, 9);
  });

  it("uma pessoa só: sem o Quem vai; e o remédio sem pessoa", async () => {
    const app = await novoApp({}, { remedios: false });
    app.api.model.create(REM, { summary: "Vitamina", start: `${dia(0)}T08:00:00`, end: `${dia(0)}T08:15:00`, description: "#remédio\nDose: 1 cápsula", rrule: "FREQ=DAILY" });
    app.api._pushHome();
    app._abreMala({ entity_id: CAL, uid: app.viagem().uid, antes: { ...VIAGEM, description: "" } });
    await app.pronta();
    assert.match(app.tela(), /Sem pessoa · 1 remédio Vitamina 5 cápsulas, e 2 de reserva/);
    assert.doesNotMatch(app.tela(), /Quem vai/);
    app.api.model.create(REM, { summary: "Soro", start: `${dia(-2)}T08:00:00`, end: `${dia(-2)}T08:15:00`, description: "#remédio" });
    app.api._pushHome();
    app._abreMala({ entity_id: CAL, uid: app.viagem().uid, antes: { ...VIAGEM, description: "" } });
    await app.pronta();
    assert.match(app.tela(), /leve também Soro Copiar a lista/, "de quem é, só quando há mais de uma pessoa");
  });
});
