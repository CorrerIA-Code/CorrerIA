// Mais › Configurações: cada opção guardada põe para andar só o que é dela, na hora; o backup sozinho, e o que os outros apps leem do CronologIA.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { liveApp } from "./live-app.mjs";

const NOON = Date.parse("2027-03-10T12:00:00-03:00");
mock.timers.enable({ apis: ["Date"], now: NOON });
const app = await liveApp();
const { home, store, context, wiring, calendars } = app;
const { applyApp } = await import("../rootfs/app/services/options.js");
const { nextSensor } = await import("../rootfs/app/services/alerts.js");
const { autoBackup, makeBackup } = await import("../rootfs/app/services/copies.js");
const shared = (name) => path.join(app.dirs.share, "cronologia", name);
const settle = async () => {
  for (let i = 0; i < 20; i++) await new Promise((r) => setImmediate(r));
};

/** O que uma opção pode pôr para andar: [nome, dono, função]. */
const EFFECTS = {
  contas: [wiring.gerencia, "refresh"],
  memoria: [context.memoria, "forget"],
  odisseia: [wiring.odisseia, "refresh"],
  futebol: [wiring.football, "changed"],
  sono: [wiring.nights, "ler"],
  correria: [wiring.correria, "publish"],
  indice: [home, "rebuild"],
  ferias: [wiring.awayCal, "sync"],
  diarista: [home.diarista, "tick"],
  tabelas: [context.tables, "refresh"],
  vacinas: [home.vacinas, "tick"],
  documentos: [home.documentos, "tick"],
  carros: [home.carros, "tick"],
  medidas: [home.medidas, "tick"],
  tempo: [home.tempo, "mudou"],
  feriados: [context.holidaysApi, "atualizar"],
  espelho: [wiring.mirror, "schedule"],
  mesada: [home.mesada, "mudou"],
  periodo: [home, "resetPeriod"],
  sensores: [home, "publishSensors"],
  semSensores: [home, "removeSensors"],
  iaHoje: [context.usage, "publish"],
  semIaHoje: [context.usage, "remove"],
  proximo: [nextSensor, "publish"],
  semProximo: [nextSensor, "remove"],
  agora: [home, "changed"],
};
let spies;
const spyAll = () => {
  const answers = { refresh: { changed: [], failed: [] }, atualizar: [], schedule: undefined };
  spies = Object.fromEntries(Object.entries(EFFECTS).map(([name, [owner, method]]) => [name, mock.method(owner, method, () => Promise.resolve(answers[method]))]));
};
const happened = () => Object.keys(spies).filter((name) => spies[name].mock.callCount() > 0).sort();
const after = async (prefs) => {
  for (const s of Object.values(spies)) s.mock.resetCalls();
  applyApp(prefs);
  await settle();
  return happened();
};

describe("O que cada opção põe para andar", () => {
  beforeEach(async () => {
    clearTimeout(home.dirty); // o refazer que ficou de antes
    spyAll();
    // o correria.json já está como as opções: só uma opção que o muda o escreve de novo
    applyApp({ score: { enabled: false }, sensors_on: false, correria_on: false, event_details: false });
    await settle();
  });
  afterEach(() => mock.restoreAll());

  it("sem nada, ou com uma opção só da tela, nada anda", async () => {
    assert.deepEqual(await after({}), []);
    assert.throws(() => applyApp(null), { code: "invalid_format" });
    assert.deepEqual(await after({ hide_past: true }), []);
  });

  for (const [what, prefs, expected] of [
    ["GerencIA", { gerencia_on: true }, ["contas"]],
    ["MemorIA", { memoria_on: true }, ["memoria"]],
    ["OdisseIA", { odisseia_on: true }, ["odisseia"]],
    ["Futebol", { football_on: true }, ["futebol"]],
    ["o time do Futebol", { football_team: null }, ["futebol"]],
    ["Sono", { sono_on: true }, ["agora", "sono"]],
    ["os sensores do Sono", { sono_sensores: {} }, ["agora", "sono"]],
    ["CorrerIA", { correria_on: true }, ["agora", "correria"]],
    ["Dias fora", { away: null }, ["ferias", "indice"]],
    ["Diarista", { diarista: { on: true } }, ["agora", "diarista", "tabelas"]],
    ["Vacinas", { vacinas: { on: true } }, ["tabelas", "vacinas"]],
    ["Preparativos", { preparar_on: true }, ["agora"]],
    ["Dias que faltam", { contagem_on: true }, ["agora"]],
    ["Como se faz", { folhas_on: true }, ["agora"]],
    ["Remédios da viagem", { mala_on: true }, ["agora"]],
    ["Documentos", { documentos: { on: true } }, ["documentos"]],
    ["Carros", { carros_on: true }, ["agora", "carros"]],
    ["Medidas", { medidas: { on: true } }, ["agora", "medidas"]],
    ["Tempo", { tempo_on: true }, ["tempo"]],
    ["a chuva de véspera", { chuva_vespera: true }, ["tempo"]],
    ["INMET", { inmet: true }, ["tempo"]],
    ["Defesa Civil", { defesa: null }, ["tempo"]],
    ["as listas escondidas", { todo_hidden: ["todo.casa"] }, ["agora"]],
    ["as tarefas sem data", { todo_undated: true }, ["agora"]],
    ["Levar para o ResolvIA", { mirror: null }, ["agora", "espelho"]],
    ["a família", { people: { Davi: { color: "azul" } } }, ["agora"]],
    ["os avisos", { alerts: { meds: true, late: 30, caregivers: [] } }, ["agora"]],
    ["o primeiro dia da semana", { week_start: 0 }, ["agora", "periodo"]],
  ]) it(`${what}`, async () => assert.deepEqual(await after(prefs), [...expected].sort()));

  it("o ResolvIA liga o Levar, e o arquivo do CorrerIA diz que ele está ligado", async () => {
    assert.deepEqual(await after({ resolvia_on: true }), ["agora", "correria", "espelho"]);
    assert.deepEqual(await after({ resolvia_on: false }), ["agora", "correria", "espelho"]);
  });

  it("o placar e os feriados mudam o que o CorrerIA sabe fazer", async () => {
    assert.deepEqual(await after({ score: { enabled: true, participants: ["Ana"] } }), ["agora", "correria", "mesada", "periodo"]);
    assert.deepEqual(await after({ feriados: false }), ["agora", "correria", "tabelas"]);
    assert.deepEqual(await after({ feriados: true }), ["agora", "correria", "feriados", "tabelas"]);
    for (const event_details of [true, false]) assert.deepEqual(await after({ event_details }), ["correria"]);
  });

  it("os sensores: ligados são criados na hora; desligados, tirados; o da IA só com o Usar IA", async () => {
    assert.deepEqual(await after({ sensors_on: true }), ["iaHoje", "proximo", "sensores"]);
    assert.deepEqual(await after({ ai_off: true }), ["correria", "semIaHoje"]);
    assert.deepEqual(await after({ sensors_on: true }), ["proximo", "semIaHoje", "sensores"]);
    assert.deepEqual(await after({ ai_off: false }), ["correria", "iaHoje"]);
    assert.deepEqual(await after({ sensors_on: false }), ["semIaHoje", "semProximo", "semSensores"]);
  });

  it("com o Home Assistant fora, o que precisa dele espera a volta", async () => {
    context.ha.ready = false;
    for (const prefs of [{ diarista: { on: true } }, { vacinas: { on: true } }, { documentos: { on: true } }, { carros_on: true }, { medidas: { on: true } }]) {
      assert.deepEqual((await after(prefs)).filter((name) => ["diarista", "vacinas", "documentos", "carros", "medidas"].includes(name)), []);
    }
    context.ha.ready = true;
  });

  it("quem tem a tela aberta recebe as opções novas", async () => {
    const screen = app.screen();
    await screen.call("cronologia/prefs/subscribe");
    await screen.call("cronologia/prefs/set_app", { prefs: { hide_past: true } });
    assert.deepEqual(screen.events().map((p) => p.app.hide_past), [true]);
    screen.close();
  });

  it("o nascimento no futuro não é guardado", () => {
    assert.throws(() => applyApp({ people: { Aurora: { nasc: "2027-03-11" } } }), { code: "invalid_format", message: "O nascimento de Aurora é até hoje." });
    applyApp({ people: { Aurora: { nasc: "2027-03-10" } } });
    assert.equal(store.data.app.people.Aurora.nasc, "2027-03-10");
  });
});

describe("Os sensores escolhidos não se perdem quando só a chave muda", () => {
  const CHOICE = { Ana: { peso: "sensor.balanca" } };
  beforeEach(spyAll);
  afterEach(() => mock.restoreAll());
  const set = (medidas) => store.setApp({ medidas });
  const sensors = () => (store.data.app.medidas || {}).sensores;

  it("das medidas: quem já escolheu fica com a escolha; quem liga agora começa sem nenhum", () => {
    set({ on: true, celular: true, sensores: CHOICE });
    const chosen = sensors();
    assert.ok(chosen && Object.keys(chosen).length, "a escolha foi guardada");
    applyApp({ medidas: { on: true, celular: false } });
    assert.deepEqual(sensors(), chosen);
    set({ on: true, celular: false });
    applyApp({ medidas: { on: true, celular: true } });
    assert.deepEqual(sensors(), {});
    // a casa que usava os achados pelo nome continua com eles (sem escolha guardada)
    set({ on: true, celular: true });
    assert.equal(sensors(), undefined);
    applyApp({ medidas: { on: true, celular: true } });
    assert.equal(sensors(), undefined);
    applyApp({ medidas: { on: true, celular: false } });
    assert.equal(sensors(), undefined);
  });

  it("do sono: ligar pela primeira vez começa sem nenhum; quem já usava continua como estava", () => {
    for (const k of ["sono_on", "sono_sensores", "sono_de"]) delete store.data.app[k];
    applyApp({ sono_on: true });
    assert.deepEqual(store.data.app.sono_sensores, {});
    delete store.data.app.sono_sensores;
    applyApp({ sono_on: true });
    assert.equal(store.data.app.sono_sensores, undefined);
    store.data.app.sono_on = false;
    store.data.app.sono_de = "Ana";
    applyApp({ sono_on: true });
    assert.equal(store.data.app.sono_sensores, undefined);
    delete store.data.app.sono_de;
    applyApp({ sono_on: false });
    assert.equal(store.data.app.sono_sensores, undefined);
  });
});

describe("Dados › Criar backup sozinho", () => {
  const CASA = "calendar.casa";
  const files = () => (fs.existsSync(shared("")) ? fs.readdirSync(shared("")).filter((name) => name.endsWith(".zip")) : []);
  const clean = () => files().forEach((name) => fs.rmSync(shared(name)));
  const state = (id, v) => calendars.setCalState(id, { entity_id: id, state: v, attributes: {} });

  it("sem backup dos últimos dias, cria um; com um, espera", async () => {
    clean();
    app.put(CASA, { summary: "Varrer", start: "2027-03-15", end: "2027-03-16", rrule: "FREQ=WEEKLY", description: "#rotina" });
    await autoBackup();
    assert.equal(files().length, 1);
    fs.utimesSync(shared(files()[0]), NOON / 1000, NOON / 1000); // o disco não conhece o relógio do teste
    mock.timers.setTime(NOON + 3600e3);
    await autoBackup();
    assert.equal(files().length, 1);
    mock.timers.setTime(NOON);
  });

  it("desligado, com um backup por restaurar, sem o Home Assistant ou sem calendário nenhum, não cria", async () => {
    clean();
    store.setApp({ backup_auto: false });
    await autoBackup();
    store.setApp({ backup_auto: true });
    const before = store.data.app.de_antes;
    store.data.app.de_antes = "tinha";
    await autoBackup();
    store.data.app.de_antes = before;
    context.ha.ready = false;
    await autoBackup();
    context.ha.ready = true;
    const states = [...context.calStates];
    context.calStates.clear();
    await autoBackup();
    for (const [id, st] of states) context.calStates.set(id, st);
    assert.deepEqual(files(), []);
    applyApp({ backup_auto: true });
    for (let i = 0; i < 100 && !files().length; i++) await new Promise((r) => setTimeout(r, 5));
    assert.equal(files().length, 1, "ligar já cria o que faltava");
  });

  it("a casa vazia não tira o lugar de um backup bom; com uma rotina no calendário, já não é vazia", async () => {
    clean();
    const keep = { ...store.data, app: { ...store.data.app } };
    Object.assign(store.data, { calendars: {}, checks: {} });
    store.data.app.people = {};
    assert.ok(store.vazia());
    const { index } = home;
    for (const none of [null, { ...index, catalog: [] }]) {
      home.index = none;
      await autoBackup();
      assert.deepEqual(files(), []);
    }
    home.index = { ...index, catalog: [{}] };
    await autoBackup();
    assert.equal(files().length, 1);
    home.index = index;
    Object.assign(store.data, keep);
  });

  it("com pouco espaço na pasta share, espera, e escreve no registro", async () => {
    clean();
    const full = mock.method(context.backups, "noSpace", () => true);
    await autoBackup();
    assert.deepEqual(files(), []);
    assert.ok(app.log.some((l) => l.includes("falta espaço livre na pasta share")));
    full.mock.restore();
  });

  it("com um calendário sem resposta, espera até 24 horas; depois cria com o que há, e diz o que ficou de fora", async () => {
    clean();
    store.data.kind_cals = ["calendar.remedios"];
    state("calendar.remedios", "unavailable");
    assert.deepEqual(await makeBackup({ inteiro: true }), { fora: ["calendar.remedios"] });
    for (let hour = 0; hour < 24; hour++) await autoBackup();
    assert.deepEqual(files(), []);
    await autoBackup();
    assert.equal(files().length, 1);
    // criado, a espera recomeça do zero
    clean();
    await autoBackup();
    assert.deepEqual(files(), []);
    const byHand = await makeBackup();
    assert.deepEqual([byHand.fora, files()], [["calendar.remedios"], [byHand.name]]);
    state("calendar.remedios", "off");
  });

  it("dois ao mesmo tempo, não: o que a pessoa pediu basta", async () => {
    clean();
    const byHand = makeBackup();
    await autoBackup();
    await byHand;
    assert.equal(files().length, 1);
  });
});

describe("O que os outros apps leem do CronologIA", () => {
  const read = (name) => JSON.parse(fs.readFileSync(shared(name), "utf8"));
  const visit = (where) => app.http("GET", "/api/nada", { headers: { "x-ingress-path": where } });
  const SCREEN = "/api/hassio_ingress/abcdefghijklmnop";

  it("o endereço da tela, assim que alguém a abre", async () => {
    store.setApp({ correria_on: true });
    await visit(SCREEN);
    assert.equal(read("integracao.json").tela, SCREEN);
    assert.equal(read("correria.json").tela, SCREEN);
  });

  it("o integracao.json só é escrito de novo quando muda, ou a cada 15 minutos", async () => {
    const { publishPresence } = await import("../rootfs/app/integrations/presence.js");
    publishPresence();
    const at = () => Date.parse(read("integracao.json").gravado_em);
    const first = at();
    mock.timers.setTime(NOON + 14 * 60e3);
    publishPresence();
    assert.equal(at(), first);
    mock.timers.setTime(first + 15 * 60e3);
    publishPresence();
    assert.equal(at(), first + 15 * 60e3);
    mock.timers.setTime(first + 16 * 60e3);
    store.setApp({ resolvia_on: !store.data.app.resolvia_on });
    publishPresence();
    assert.equal(at(), first + 16 * 60e3);
    mock.timers.setTime(NOON);
  });

  it("de quem era cada lista, e as manutenções de cada carro; antes da primeira leitura da agenda, sem nenhuma", async () => {
    const { publishPresence } = await import("../rootfs/app/integrations/presence.js");
    const cars = mock.method(home.carros, "publicItem", (maint) => maint.map((m) => m.titulo));
    const { index } = home;
    home.index = { ...index, maint: [{ titulo: "Trocar o óleo" }] };
    store.data.app.todo_owner = { "todo.casa": "Ana" };
    publishPresence();
    assert.deepEqual([read("integracao.json").donos_listas, read("integracao.json").carros], [{ "todo.casa": "Ana" }, ["Trocar o óleo"]]);
    home.index = null;
    delete store.data.app.todo_owner;
    publishPresence();
    assert.deepEqual([read("integracao.json").donos_listas, read("integracao.json").carros], [{}, []]);
    home.index = index;
    cars.mock.restore();
  });

  it("os recursos do correria.json dizem o que está ligado agora", async () => {
    applyApp({ score: { enabled: true, participants: ["Ana", "Beto"] }, resolvia_on: true, event_details: true, feriados: true, ai_off: false });
    await settle();
    const on = read("correria.json").recursos;
    applyApp({ score: { enabled: false }, resolvia_on: false, event_details: false, feriados: false, ai_off: true });
    await settle();
    const off = read("correria.json").recursos;
    const always = { remedios: true, manutencao: true, contas: true };
    for (const [list, v] of [[on, true], [off, false]]) {
      assert.deepEqual(Object.fromEntries(["recompensas", "resolvia", "local", "observacoes", "feriados", ...Object.keys(always)].map((k) => [k, list[k]])), { recompensas: v, resolvia: v, local: v, observacoes: v, feriados: v, ...always });
    }
  });
});
