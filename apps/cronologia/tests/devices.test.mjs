// O aparelho que marca a rotina (services/device-rules.js e integrations/devices.js): o que cada aparelho sabe dizer, quando ele terminou de verdade,
// o Marcar sozinha e o Lembrar depois. Com um Home Assistant de mentira e o relógio parado. Tudo inventado.
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { buildDescription, buildIndex, esperaAparelho, parseKind, umaVezPassadas } from "../rootfs/app/services/kinds.js";
import bundled from "../rootfs/app/tables/appliance-states.json" with { type: "json" };
import { aparelhosDaCasa, checkStates, dizComPalavras, estadosQueTeve, fraseDo, limpaEscolha, pontoDe, queEstado, sabeDizer, useStates } from "../rootfs/app/services/device-rules.js";
import { deviceTools, routineDevice } from "../rootfs/app/ai/device-tools.js";
import { limpaAparelhos } from "../rootfs/app/integrations/devices.js";
import { foraDoDia, resumoDosDias } from "../rootfs/app/data/history.js";
import { turnosDe } from "../rootfs/app/services/take-turns.js";
import { rotinasEsquecidas } from "../rootfs/app/services/forgotten.js";

const st = (entity_id, state, attributes = {}) => ({ entity_id, state, attributes });
const W = (n, un = "W") => st("sensor.lavadora_potencia", String(n), { device_class: "power", unit_of_measurement: un });

describe("o que cada aparelho sabe dizer", () => {
  it("termina, abre ou desliga; o resto não entra", () => {
    const diz = (id, a = {}) => sabeDizer(st(id, "", a));
    assert.deepEqual(["vacuum.robo", "lawn_mower.grama", "cover.portao", "lock.porta", "switch.torneira", "light.varanda", "sensor.x", "calendar.casa"].map((id) => diz(id)), ["terminou", "terminou", "abriu", "abriu", "desligou", "desligou", "", ""]);
    assert.deepEqual(["door", "window", "running", "vibration", "motion"].map((device_class) => diz("binary_sensor.x", { device_class })), ["abriu", "abriu", "terminou", "terminou", ""]);
    assert.equal(diz("sensor.lava", { device_class: "enum", options: ["ready", "run", "finished"] }), "terminou");
    assert.equal(diz("sensor.fase", { device_class: "enum", options: ["low", "high"] }), "");
    assert.equal(diz("sensor.potencia", { device_class: "power" }), "terminou");
    assert.equal(sabeDizer(null), "");
  });
  it("em que ponto ele está", () => {
    const p = (id, faz, ...s) => s.map((x) => pontoDe(st(id, x), faz));
    assert.deepEqual(p("vacuum.robo", "terminou", "cleaning", "returning", "docked", "idle", "unavailable"), ["vai", "", "fim", "parou", ""]);
    assert.deepEqual(p("lawn_mower.grama", "terminou", "mowing", "docked"), ["vai", "fim"]);
    assert.deepEqual(p("binary_sensor.x", "terminou", "on", "off"), ["vai", "parou"]);
    assert.deepEqual(p("cover.portao", "abriu", "closed", "opening", "open", "closing"), ["vai", "fim", "fim", ""]);
    assert.deepEqual(p("lock.porta", "abriu", "locked", "unlocked"), ["vai", "fim"]);
    assert.deepEqual(p("media_player.tv", "desligou", "playing", "standby", "off"), ["vai", "fim", "fim"]);
    assert.deepEqual(p("sensor.lava", "terminou", "run", "pause", "finished", "ready"), ["vai", "", "fim", "parou"]);
    assert.deepEqual([W(9.9), W(10), W(1.2, "kW"), W("unknown"), W("x")].map((s) => pontoDe(s, "terminou")), ["parou", "vai", "vai", "", ""]);
    assert.equal(pontoDe(null, "terminou"), "");
  });
  it("as palavras vêm da tabela: a boa entra na hora, e cada tipo de ruim é recusado", () => {
    checkStates(bundled.data);
    // o que valia antes da tabela continua valendo
    for (const [quer, palavras] of [["trabalhando", "run running in_use washing rinsing spinning drying cooking cleaning heating running_maincycle running_qualquer"], ["terminou", "finish finished end ended complete completed cycle_complete program_ended done stop stopped end_of_cycle"], ["parado", "off power_off idle ready standby inactive none"], ["outros", "pause error"], ["", "xyz"]])
      for (const p of palavras.split(" ")) assert.equal(queEstado(p), quer, p);
    const base = { trabalhando: ["run"], terminou: ["fim_do_ciclo"], parado: ["off"], outros: [], fontes: {} };
    for (const ruim of [null, { ...base, terminou: [] }, { ...base, parado: "off" }, { ...base, outros: ["run"] }, { ...base, terminou: ["Fim!"] }, { ...base, trabalhando: [3] }, { ...base, trabalhando: ["*"] }]) assert.throws(() => checkStates(ruim), /estados dos aparelhos/, JSON.stringify(ruim));
    try {
      useStates(base);
      assert.deepEqual(["run", "fim_do_ciclo", "finished"].map((x) => pontoDe(st("sensor.lava", x), "terminou")), ["vai", "fim", ""], "vale sem reiniciar");
    } finally {
      useStates(bundled.data);
    }
  });
  it("a máquina que fala com outras palavras: os estados que ela já teve, e o que a pessoa escolhe vale mais", () => {
    const lava = st("sensor.lava_fase", "Secando", { friendly_name: "Secadora Fase" });
    assert.equal(sabeDizer(lava), "");
    assert.deepEqual([lava, st("sensor.x", "low", { device_class: "enum", options: ["low"] }), st("sensor.x", "12,5"), st("sensor.x", "2026-12-20T10:00:00Z"), st("sensor.x", "3", { unit_of_measurement: "W" }), st("sensor.x", "a", { state_class: "total" }), st("sensor.x", "a", { device_class: "timestamp" }), st("switch.x", "on"), null].map(dizComPalavras), [true, true, false, false, false, false, false, false, false]);
    assert.deepEqual(aparelhosDaCasa({ states: [lava, st("vacuum.robo", "docked")], comPalavras: true }), [{ nome: "Secadora Fase", onde: "", opcoes: [{ id: "sensor.lava_fase", faz: "terminou", nome: "", palavras: true }] }], "só os que a tabela não reconhece");
    assert.deepEqual(estadosQueTeve(lava, [{ s: "Aquecendo" }, { s: "unavailable" }, { state: "Roupa seca" }, { s: "Secando" }, { s: "finished" }]), [{ estado: "Secando", quer_dizer: "" }, { estado: "finished", quer_dizer: "terminou" }, { estado: "Roupa seca", quer_dizer: "" }, { estado: "Aquecendo", quer_dizer: "" }]);
    assert.deepEqual(estadosQueTeve(st("sensor.x", "unknown", { options: ["a", "b"] }), null).map((x) => x.estado), ["a", "b"]);
    assert.deepEqual(estadosQueTeve(null), []);
    const p = (...s) => s.map((x) => pontoDe(st("sensor.lava_fase", x), "terminou", ["Roupa seca"]));
    assert.deepEqual(p("Secando", "Roupa seca", "off", "pause", "unknown"), ["vai", "fim", "", "", ""]);
    assert.equal(pontoDe(st("sensor.lava", "finished"), "terminou", ["pronto"]), "vai", "a escolha da pessoa vale mais que a tabela");
  });
  it("a lista: um por aparelho, com o cômodo; os que terminam primeiro; a tomada de duas saídas diz qual", () => {
    const states = [
      st("light.varanda", "on", { friendly_name: "Luz da varanda" }),
      st("vacuum.robo", "docked", { friendly_name: "Robô" }),
      st("switch.t1", "on", { friendly_name: "Tomada dupla Saída 1" }),
      st("switch.t2", "on", { friendly_name: "Tomada dupla Saída 2" }),
      st("sensor.t_w", "0", { friendly_name: "Tomada dupla Potência", device_class: "power" }),
      st("switch.led", "on", { friendly_name: "LED" }),
      st("switch.oculta", "on"),
      st("cover.portao", "closed"),
      st("sensor.temperatura", "20"),
    ];
    const ents = { entities: [{ ei: "vacuum.robo", di: "d1" }, { ei: "switch.t1", di: "d2" }, { ei: "switch.t2", di: "d2" }, { ei: "sensor.t_w", di: "d2" }, { ei: "switch.led", di: "d2", ec: 0 }, { ei: "switch.oculta", di: "d2", hb: true }, { ei: "cover.portao", ai: "a2" }] };
    const l = aparelhosDaCasa({ states, ents, devs: [{ id: "d1", name: "Robô X1", name_by_user: "Robô aspirador", area_id: "a1" }, { id: "d2", name: "Tomada dupla", area_id: "sumiu" }], areas: [{ area_id: "a1", name: "Sala" }, { area_id: "a2", name: "Garagem" }] });
    assert.deepEqual(l, [
      { nome: "Robô aspirador", onde: "Sala", opcoes: [{ id: "vacuum.robo", faz: "terminou", nome: "" }] },
      { nome: "Tomada dupla", onde: "", opcoes: [{ id: "sensor.t_w", faz: "terminou", nome: "" }, { id: "switch.t1", faz: "desligou", nome: "Saída 1" }, { id: "switch.t2", faz: "desligou", nome: "Saída 2" }] },
      { nome: "cover.portao", onde: "Garagem", opcoes: [{ id: "cover.portao", faz: "abriu", nome: "" }] },
      { nome: "Luz da varanda", onde: "", opcoes: [{ id: "light.varanda", faz: "desligou", nome: "" }] },
    ]);
    assert.deepEqual(aparelhosDaCasa({}), []);
  });
  it("a escolha conferida e a frase dela", () => {
    const v = { id: "vacuum.robo", faz: "terminou", modo: "marca", aparelho: " Robô   aspirador ", mais: 1 };
    assert.deepEqual(limpaEscolha(v), { id: "vacuum.robo", faz: "terminou", modo: "marca", aparelho: "Robô aspirador" });
    for (const x of [null, "x", { ...v, id: "robo" }, { ...v, faz: "voou" }, { ...v, modo: "" }]) assert.equal(limpaEscolha(x), null);
    assert.equal(limpaEscolha({ ...v, aparelho: "" }).aparelho, "vacuum.robo");
    assert.deepEqual(limpaEscolha({ ...v, estados: ["Fim", "Fim", "unknown", 3, "", "x".repeat(90)] }).estados, ["Fim"]);
    assert.ok(!("estados" in limpaEscolha({ ...v, estados: [] })) && !("estados" in limpaEscolha({ ...v, faz: "abriu", estados: ["Fim"] })));
    assert.equal(fraseDo(limpaEscolha(v)), "Quando Robô aspirador termina, marca Feito.");
    assert.equal(fraseDo({ ...v, aparelho: "Lavadora", modo: "lembra" }), "Quando Lavadora termina, a rotina aparece.");
    const chave = "rotina|estender a roupa|ana";
    assert.deepEqual(limpaAparelhos({ [chave]: { ...v, nome: "Estender a roupa", dias: ["2026-11-01", "x"], desde: "2026-11-02T10:00:00Z" }, "remedio|x|": v, y: null }), { [chave]: { id: "vacuum.robo", faz: "terminou", modo: "marca", aparelho: "Robô aspirador", nome: "Estender a roupa", dias: ["2026-11-01"], desde: "2026-11-02T10:00:00Z" } });
    assert.deepEqual([limpaAparelhos(null), limpaAparelhos([1])], [{}, {}]);
  });
});

const CASA = "calendar.casa";
const dia = (d) => `2026-11-${String(d).padStart(2, "0")}`;
const rot = (d, nome, who, extra = {}, k = {}) => ({ uid: `u-${nome}`, summary: nome, description: buildDescription({ kind: "rotina", who, points: 5, ...k }), start: dia(d), end: dia(d + 1), rrule: "FREQ=DAILY", recurrence_id: dia(d).replaceAll("-", ""), ...extra });
const MARCA = { id: "vacuum.robo", faz: "terminou", modo: "marca", aparelho: "Robô aspirador" };
const LEMBRA = { id: "sensor.lavadora_potencia", faz: "terminou", modo: "lembra", aparelho: "Lavadora" };

describe("o aparelho e a rotina", () => {
  let dir;
  beforeEach(() => {
    mock.timers.enable({ apis: ["setTimeout", "setInterval", "Date"], now: at(2026, 11, 2, 8, 0).getTime() }); // segunda
    dir = tmpDir("cronologia-aparelhos-");
  });
  afterEach(() => {
    mock.timers.reset();
    fs.rmSync(dir, { recursive: true, force: true });
  });
  const minutos = async (n) => {
    for (let i = 0; i < n; i++) mock.timers.tick(60000);
    for (let i = 0; i < 20; i++) await Promise.resolve();
  };
  function casa(events, estados = []) {
    const store = new Store(dir, makeLog());
    const sent = [];
    const ha = { ready: true, estados, falha: false, subscribe: () => ({ unsubscribe() {} }), on() {} };
    ha.send = async (msg) => {
      sent.push(msg);
      if (ha.falha) throw new Error("sem rede");
      return msg.type === "get_states" ? ha.estados : msg.type === "config/entity_registry/list_for_display" ? { entities: [] } : null;
    };
    const log = makeLog();
    const home = new Home({ ha, store, log, rest: "http://ha/api", token: "", calState: () => new Map([[CASA, { state: "off", attributes: { friendly_name: "Casa", supported_features: 7 } }]]), calReg: () => ({}), gerencia: { state: {}, bills: () => [] }, odisseia: { state: {} }, todos: { lists: () => [] }, onChange() {} });
    home.tracked.set(CASA, { sub: null, poll: null, events, day: dia(2), lido: true });
    for (const n of ["ana", "davi"]) home.persons.set(`person.${n}`, { id: `person.${n}`, name: n === "ana" ? "Ana" : "Davi", user_id: `u-${n}`, trackers: [`device_tracker.cel_${n}`] });
    home.targets = new Set(["mobile_app_cel_ana", "mobile_app_cel_davi"]);
    home.trackerDevices = new Map(["ana", "davi"].map((x) => [`device_tracker.cel_${x}`, { id: `dev-${x}`, name: `Cel ${x}`, mobile: true }]));
    home.rebuild();
    const avisos = () => sent.filter((m) => m.domain === "notify").map((m) => [m.service.replace("mobile_app_cel_", ""), m.service_data.title.replace("CronologIA · ", ""), m.service_data.message]);
    const feitas = () => Object.entries(store.data.checks).map(([k, c]) => [k.split("|")[1], c.by]);
    const nomes = () => (home.rebuild(), home.index.routines.filter((r) => !r.done).map((r) => `${r.summary}${r.yesterday ? " (ontem)" : ""}`));
    return { store, home, ha, log, sent, avisos, feitas, nomes, apa: home.aparelhos };
  }

  it("Marcar sozinha: o robô volta para a base, e a rotina de hoje aparece feita, sem pontos para ninguém", async () => {
    const evs = [rot(1, "Passar o robô", "Ana"), rot(2, "Passar o robô", "Ana")];
    const { store, home, apa, feitas } = casa(evs);
    apa.guarda(evs[1], MARCA);
    assert.deepEqual(home.index.aparelhos, {}, "o índice é o de antes do rebuild");
    home.rebuild();
    assert.deepEqual(home.index.aparelhos, { "rotina|passar o robo|ana": MARCA });
    apa.estado("vacuum.robo", st("vacuum.robo", "docked"));
    assert.deepEqual(feitas(), [], "parado na base não é terminar");
    apa.estado("vacuum.robo", st("vacuum.robo", "cleaning"));
    assert.ok(store.data.aparelhos["rotina|passar o robo|ana"].desde);
    await minutos(2);
    apa.estado("vacuum.robo", st("vacuum.robo", "docked"));
    await minutos(1);
    assert.deepEqual(feitas(), [], "2 minutos: só um teste");
    apa.estado("vacuum.robo", st("vacuum.robo", "cleaning"));
    await minutos(30);
    apa.estado("vacuum.robo", st("vacuum.robo", "returning"));
    apa.estado("vacuum.robo", st("vacuum.robo", "docked"));
    await minutos(1);
    assert.deepEqual(feitas(), [["u-Passar o robô", "Robô aspirador"]]);
    assert.equal(Object.keys(store.data.checks)[0].split("|")[2], "20261102", "a de hoje, e não a de ontem");
    assert.deepEqual(store.data.score.log, []);
    assert.equal(store.data.aparelhos["rotina|passar o robo|ana"].desde, undefined);
    // de novo no mesmo dia: a que ficou de ontem
    home.rebuild();
    apa.estado("vacuum.robo", st("vacuum.robo", "cleaning"));
    await minutos(10);
    apa.estado("vacuum.robo", st("vacuum.robo", "idle"));
    await minutos(6);
    assert.equal(feitas().length, 2);
    apa.estado("vacuum.robo", st("vacuum.robo", "cleaning"));
    await minutos(10);
    apa.estado("vacuum.robo", st("vacuum.robo", "docked"));
    await minutos(1);
    assert.equal(feitas().length, 2, "nada por fazer");
  });

  it("Lembrar depois: a rotina só aparece no dia em que a lavadora termina, com o aviso; o Feito do aviso é de quem tocou", async () => {
    const evs = [rot(1, "Estender a roupa", "Ana"), rot(2, "Estender a roupa", "Ana"), rot(2, "Regar as plantas", "")];
    const { store, home, apa, avisos, nomes, feitas, sent } = casa(evs);
    assert.deepEqual(nomes(), ["Estender a roupa (ontem)", "Estender a roupa", "Regar as plantas"]);
    apa.guarda(evs[0], LEMBRA);
    assert.deepEqual(nomes(), ["Regar as plantas"]);
    apa.estado(LEMBRA.id, W(4));
    apa.estado(LEMBRA.id, W(300));
    await minutos(20);
    apa.estado(LEMBRA.id, W(3));
    await minutos(3); // o molho
    assert.deepEqual(nomes(), ["Regar as plantas"]);
    apa.estado(LEMBRA.id, W(450));
    await minutos(20);
    apa.estado(LEMBRA.id, W(3));
    apa.estado(LEMBRA.id, W(2));
    await minutos(4);
    assert.deepEqual(avisos(), []);
    await minutos(2);
    assert.deepEqual(avisos(), [["ana", "🔔 Estender a roupa", "Lavadora terminou."]]);
    assert.deepEqual(nomes(), ["Estender a roupa", "Regar as plantas"], "a de ontem não: ontem ninguém lavou");
    assert.deepEqual(home.index.aparelhos["rotina|estender a roupa|ana"].dias, [dia(2)]);
    const [{ action }] = sent.find((m) => m.domain === "notify").service_data.data.actions;
    assert.equal(await home.onAction({ action: "CRONOLOGIA_FEITO_0000000000" }), null);
    await home.onAction({ action, device_id: "dev-davi" }, { user_id: "" });
    assert.deepEqual(feitas(), [["u-Estender a roupa", "Davi"]]);
    assert.equal(await home.onAction({ action }), null, "já feita");
    // de ninguém: o aviso vai para todos, e o Feito sem saber quem tocou
    apa.guarda(evs[2], { ...LEMBRA, faz: "desligou", id: "switch.torneira", aparelho: "Torneira" });
    apa.estado("switch.torneira", st("switch.torneira", "on"));
    apa.estado("switch.torneira", st("switch.torneira", "off"));
    await minutos(1);
    assert.deepEqual(avisos().slice(1), [["ana", "🔔 Regar as plantas", "Torneira desligou."], ["davi", "🔔 Regar as plantas", "Torneira desligou."]]);
    await home.onAction({ action: sent.filter((m) => m.domain === "notify").at(-1).service_data.data.actions[0].action });
    assert.deepEqual(feitas().at(-1), ["u-Regar as plantas", "Celular (celular)"]);
    assert.ok(store.data.aparelhos["rotina|regar as plantas|"].desde === undefined, "só o que termina guarda o começo");
  });

  it("o app fechado no meio: na volta, a que terminou conta; sem rede, tenta no próximo", async () => {
    const evs = [rot(2, "Passar o robô", "Ana")];
    const um = casa(evs);
    um.apa.guarda(evs[0], MARCA);
    um.apa.estado("vacuum.robo", st("vacuum.robo", "cleaning"));
    await minutos(1);
    const dois = casa(evs, [st("vacuum.robo", "docked"), st("sensor.x", "1")]);
    dois.ha.falha = true;
    await minutos(9);
    await dois.apa.ler();
    assert.deepEqual(dois.feitas(), []);
    assert.match(JSON.stringify(dois.log), /sem rede/);
    dois.ha.falha = false;
    await dois.apa.ler();
    await minutos(1);
    assert.deepEqual(dois.feitas(), [["u-Passar o robô", "Robô aspirador"]]);
  });

  it("tirar, mudar de nome, trocar o id no Home Assistant e o que não é rotina", async () => {
    const evs = [rot(2, "Passar o robô", "Ana")];
    const { home, apa, store } = casa(evs);
    apa.guarda({ summary: "Dentista", description: "" }, MARCA);
    assert.deepEqual(store.data.aparelhos, {});
    apa.guarda(evs[0], MARCA);
    apa.estado("vacuum.robo", st("vacuum.robo", "cleaning"));
    const novo = { ...evs[0], summary: "Passar o robô na sala" };
    apa.mudou(evs[0], novo, "outro uid");
    assert.deepEqual(Object.keys(store.data.aparelhos), ["rotina|passar o robo|ana"], "outro horário ficou com o de antes");
    apa.mudou(evs[0], novo, evs[0].uid);
    apa.mudou(evs[0], novo, evs[0].uid);
    assert.deepEqual(Object.keys(store.data.aparelhos), ["rotina|passar o robo na sala|ana"]);
    apa.trocou("vacuum.robo", "vacuum.novo");
    apa.trocou("vacuum.nenhum", "vacuum.x");
    assert.equal(Object.values(store.data.aparelhos)[0].id, "vacuum.novo");
    assert.equal(apa.estado("vacuum.robo", st("vacuum.robo", "docked")), false);
    await apa.ler();
    assert.equal(apa.andando.size, 0, "o de antes não é mais seguido");
    apa.guarda(novo, null);
    assert.deepEqual(store.data.aparelhos, {});
    assert.equal(apa.dias(novo), null);
    assert.deepEqual(await apa.lista(), []);
    home.rebuild();
  });

  it("um erro ao marcar vai para o registro", async () => {
    const evs = [rot(2, "Passar o robô", "Ana")];
    const { home, apa, log } = casa(evs);
    apa.guarda(evs[0], MARCA);
    home.check = () => Promise.reject(new Error("a agenda não deixou"));
    apa.estado("vacuum.robo", st("vacuum.robo", "cleaning"));
    await minutos(5);
    apa.estado("vacuum.robo", st("vacuum.robo", "docked"));
    await minutos(1);
    assert.match(JSON.stringify(log), /Robô aspirador, «Passar o robô»: a agenda não deixou/);
    apa.tocou = () => Promise.reject(new Error("fora"));
    await home.onAction({ action: "CRONOLOGIA_FEITO_0123456789" });
    assert.match(JSON.stringify(log), /Feito pelo celular: fora/);
  });
});

describe("a que espera um aparelho não conta como atrasada", () => {
  const now = at(2026, 11, 5, 9).getTime();
  const occ = (raw, espera) => ({ cal: CASA, raw, k: { ...parseKind(raw.description), ...(espera ? { espera } : {}) } });
  const nomes = (occs) => buildIndex({ occurrences: occs, now }).routines.map((r) => [r.summary, r.late || 0]);
  it("a que volta depois de feita e a de uma vez só: do dia em que ele termina em diante", () => {
    const volta = { ...rot(3, "Trocar o filtro", "Ana", {}, { after: { n: 2, unit: "dias" } }), rrule: undefined, recurrence_id: undefined };
    const uma = { ...rot(3, "Guardar a louça", "Ana"), rrule: undefined, recurrence_id: undefined };
    assert.deepEqual(nomes([occ(volta, []), occ(uma, [dia(2)])]), []);
    assert.deepEqual(nomes([occ(volta, [dia(4)]), occ(uma, [dia(3)])]), [["Trocar o filtro", 2], ["Guardar a louça", 2]]);
    assert.equal(umaVezPassadas({ occurrences: [occ(uma, [])], now }).size, 0);
    assert.deepEqual([esperaAparelho({}, dia(1)), esperaAparelho({ espera: [dia(1)] }, dia(1)), esperaAparelho({ espera: [dia(2)] }, dia(1)), esperaAparelho({ espera: [dia(2)] }, dia(1), true)], [false, false, true, false]);
  });
  it("nem no histórico, nas esquecidas e no revezar", () => {
    const k = parseKind(rot(3, "x", "Ana").description);
    assert.deepEqual([foraDoDia(k, dia(3)), foraDoDia(k, dia(3), { dias: [] }), foraDoDia(k, dia(3), { dias: [dia(3)] })], [false, true, false]);
    const events = [rot(3, "Estender a roupa", "Ana"), rot(4, "Estender a roupa", "Ana")];
    const d = resumoDosDias({ calendars: [{ entity_id: CASA, events }], desde: dia(1), ate: dia(4), espera: () => [dia(4)] });
    assert.deepEqual(Object.keys(d), [dia(4)]);
    const velhas = Array.from({ length: 28 }, (_, i) => rot(i + 1, "Estender a roupa", "Ana"));
    const esq = (espera) => rotinasEsquecidas({ occurrences: velhas.map((e) => occ(e, espera)), now: at(2026, 11, 28, 9).getTime() });
    assert.notDeepEqual(esq(null), esq([]));
    const vez = (espera) => turnosDe({ ocorrencias: [4, 5].map((n) => occ(rot(n, "Louça", "", {}, { reveza: ["Ana", "Davi"] }), espera)), marcaDe: () => null, now }).values().next().value;
    assert.deepEqual([vez(null).de, vez([dia(5)]).de], [dia(4), dia(5)]);
  });
});

describe("pelo CorrerIA: aparelho_da_rotina", () => {
  const rotina = { uid: "u1", summary: "Dobrar a roupa", description: buildDescription({ kind: "rotina", who: "Ana" }) };
  const um = (nome, id, mais = {}) => ({ nome, onde: "", opcoes: [{ id, faz: "terminou", nome: "", ...mais }] });
  const guardou = [];
  const devices = {
    lista: async (outros) => (outros ? [um("Secadora", "sensor.secadora", { palavras: true })] : [um("Robô", "vacuum.robo"), um("Lava-louças", "sensor.louca", { palavras: true })]),
    estados: async (id) => (id === "sensor.secadora" ? [{ estado: "Roupa seca" }, { estado: "Secando" }] : []),
    guarda: (raw, v) => guardou.push([raw.uid, v]),
  };
  const pede = (a) => routineDevice({ rotina: "c|u1", ...a }, { devices, find: async (id) => ({ raw: id === "c|u1" ? rotina : { summary: "Jantar" } }), fail: (m) => new Error(m) });
  it("lista, liga, pede o estado que falta e tira", async () => {
    assert.equal(deviceTools((p, r) => ({ p, r }))[0].entrada.r[0], "rotina");
    assert.match(await pede({}), /Robô \(vacuum\.robo, terminou\).*não conhece \(mande terminou\): Secadora/);
    assert.equal(await pede({ aparelho: "robô" }), "«Dobrar a roupa»: Quando Robô termina, marca Feito.");
    assert.equal(await pede({ aparelho: "sensor.louca", modo: "lembra" }), "«Dobrar a roupa»: Quando Lava-louças termina, a rotina aparece.");
    await assert.rejects(pede({ aparelho: "Secadora" }), /diga qual destes estados de Secadora quer dizer que acabou: Roupa seca, Secando/);
    assert.match(await pede({ aparelho: "Secadora", terminou: ["roupa seca", "nada"] }), /Terminou é: Roupa seca\./);
    assert.deepEqual(guardou.at(-1), ["u1", { id: "sensor.secadora", faz: "terminou", modo: "marca", aparelho: "Secadora", estados: ["Roupa seca"] }]);
    await assert.rejects(pede({ aparelho: "sensor.louca", terminou: ["x"] }), /nenhum estado encontrado/);
    await assert.rejects(pede({ aparelho: "Robô", quando: "abriu" }), /não diz quando abre/);
    await assert.rejects(pede({ rotina: "outra" }), /o id de uma rotina/);
    assert.equal(await pede({ tirar: true }), "«Dobrar a roupa»: sem aparelho.");
    assert.deepEqual(guardou.at(-1), ["u1", null]);
  });
});
