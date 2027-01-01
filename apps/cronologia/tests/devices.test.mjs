// O aparelho que marca a rotina (services/device-rules.js e integrations/devices.js): o que cada aparelho sabe dizer, quando ele terminou de verdade,
// o Marcar sozinha e o Lembrar depois. Com um Home Assistant de mentira e o relógio parado. Tudo inventado.
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { buildDescription, buildIndex, waitDevice, parseKind, oncePast } from "../rootfs/app/services/kinds.js";
import bundled from "../rootfs/app/tables/appliance-states.json" with { type: "json" };
import { homeDevices, checkStates, dizComPalavras, estadosQueTeve, sentenceFrom, cleanChoice, pointOf, queEstado, canTell, useStates } from "../rootfs/app/services/device-rules.js";
import { deviceTools, routineDevice } from "../rootfs/app/ai/device-tools.js";
import { cleanDevices } from "../rootfs/app/integrations/devices.js";
import { offDay, daysSummary } from "../rootfs/app/data/history.js";
import { shiftsOf } from "../rootfs/app/services/take-turns.js";
import { forgottenRoutines } from "../rootfs/app/services/forgotten.js";

const st = (entity_id, state, attributes = {}) => ({ entity_id, state, attributes });
const W = (n, unit = "W") => st("sensor.lavadora_potencia", String(n), { device_class: "power", unit_of_measurement: unit });

describe("o que cada aparelho sabe dizer", () => {
  it("termina, abre ou desliga; o resto não entra", () => {
    const says = (id, a = {}) => canTell(st(id, "", a));
    assert.deepEqual(["vacuum.robo", "lawn_mower.grama", "cover.portao", "lock.porta", "switch.torneira", "light.varanda", "sensor.x", "calendar.casa"].map((id) => says(id)), ["terminou", "terminou", "abriu", "abriu", "desligou", "desligou", "", ""]);
    assert.deepEqual(["door", "window", "running", "vibration", "motion"].map((device_class) => says("binary_sensor.x", { device_class })), ["abriu", "abriu", "terminou", "terminou", ""]);
    assert.equal(says("sensor.lava", { device_class: "enum", options: ["ready", "run", "finished"] }), "terminou");
    assert.equal(says("sensor.fase", { device_class: "enum", options: ["low", "high"] }), "");
    assert.equal(says("sensor.potencia", { device_class: "power" }), "terminou");
    assert.equal(canTell(null), "");
  });
  it("em que ponto ele está", () => {
    const p = (id, does, ...s) => s.map((x) => pointOf(st(id, x), does));
    assert.deepEqual(p("vacuum.robo", "terminou", "cleaning", "returning", "docked", "idle", "unavailable"), ["vai", "", "fim", "parou", ""]);
    assert.deepEqual(p("lawn_mower.grama", "terminou", "mowing", "docked"), ["vai", "fim"]);
    assert.deepEqual(p("binary_sensor.x", "terminou", "on", "off"), ["vai", "parou"]);
    assert.deepEqual(p("cover.portao", "abriu", "closed", "opening", "open", "closing"), ["vai", "fim", "fim", ""]);
    assert.deepEqual(p("lock.porta", "abriu", "locked", "unlocked"), ["vai", "fim"]);
    assert.deepEqual(p("media_player.tv", "desligou", "playing", "standby", "off"), ["vai", "fim", "fim"]);
    assert.deepEqual(p("sensor.lava", "terminou", "run", "pause", "finished", "ready"), ["vai", "", "fim", "parou"]);
    assert.deepEqual([W(9.9), W(10), W(1.2, "kW"), W("unknown"), W("x")].map((s) => pointOf(s, "terminou")), ["parou", "vai", "vai", "", ""]);
    assert.equal(pointOf(null, "terminou"), "");
  });
  it("as palavras vêm da tabela: a boa entra na hora, e cada tipo de ruim é recusado", () => {
    checkStates(bundled.data);
    // o que valia antes da tabela continua valendo
    for (const [wants, words] of [["trabalhando", "run running in_use washing rinsing spinning drying cooking cleaning heating running_maincycle running_qualquer"], ["terminou", "finish finished end ended complete completed cycle_complete program_ended done stop stopped end_of_cycle"], ["parado", "off power_off idle ready standby inactive none"], ["outros", "pause error"], ["", "xyz"]])
      for (const p of words.split(" ")) assert.equal(queEstado(p), wants, p);
    const base = { trabalhando: ["run"], terminou: ["fim_do_ciclo"], parado: ["off"], outros: [], fontes: {} };
    for (const bad of [null, { ...base, terminou: [] }, { ...base, parado: "off" }, { ...base, outros: ["run"] }, { ...base, terminou: ["Fim!"] }, { ...base, trabalhando: [3] }, { ...base, trabalhando: ["*"] }]) assert.throws(() => checkStates(bad), /estados dos aparelhos/, JSON.stringify(bad));
    try {
      useStates(base);
      assert.deepEqual(["run", "fim_do_ciclo", "finished"].map((x) => pointOf(st("sensor.lava", x), "terminou")), ["vai", "fim", ""], "vale sem reiniciar");
    } finally {
      useStates(bundled.data);
    }
  });
  it("a máquina que fala com outras palavras: os estados que ela já teve, e o que a pessoa escolhe vale mais", () => {
    const lava = st("sensor.lava_fase", "Secando", { friendly_name: "Secadora Fase" });
    assert.equal(canTell(lava), "");
    assert.deepEqual([lava, st("sensor.x", "low", { device_class: "enum", options: ["low"] }), st("sensor.x", "12,5"), st("sensor.x", "2026-12-20T10:00:00Z"), st("sensor.x", "3", { unit_of_measurement: "W" }), st("sensor.x", "a", { state_class: "total" }), st("sensor.x", "a", { device_class: "timestamp" }), st("switch.x", "on"), null].map(dizComPalavras), [true, true, false, false, false, false, false, false, false]);
    assert.deepEqual(homeDevices({ states: [lava, st("vacuum.robo", "docked")], comPalavras: true }), [{ nome: "Secadora Fase", onde: "", opcoes: [{ id: "sensor.lava_fase", faz: "terminou", nome: "", palavras: true }] }], "só os que a tabela não reconhece");
    assert.deepEqual(estadosQueTeve(lava, [{ s: "Aquecendo" }, { s: "unavailable" }, { state: "Roupa seca" }, { s: "Secando" }, { s: "finished" }]), [{ estado: "Secando", quer_dizer: "" }, { estado: "finished", quer_dizer: "terminou" }, { estado: "Roupa seca", quer_dizer: "" }, { estado: "Aquecendo", quer_dizer: "" }]);
    assert.deepEqual(estadosQueTeve(st("sensor.x", "unknown", { options: ["a", "b"] }), null).map((x) => x.estado), ["a", "b"]);
    assert.deepEqual(estadosQueTeve(null), []);
    const p = (...s) => s.map((x) => pointOf(st("sensor.lava_fase", x), "terminou", ["Roupa seca"]));
    assert.deepEqual(p("Secando", "Roupa seca", "off", "pause", "unknown"), ["vai", "fim", "", "", ""]);
    assert.equal(pointOf(st("sensor.lava", "finished"), "terminou", ["pronto"]), "vai", "a escolha da pessoa vale mais que a tabela");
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
    const l = homeDevices({ states, ents, devs: [{ id: "d1", name: "Robô X1", name_by_user: "Robô aspirador", area_id: "a1" }, { id: "d2", name: "Tomada dupla", area_id: "sumiu" }], areas: [{ area_id: "a1", name: "Sala" }, { area_id: "a2", name: "Garagem" }] });
    assert.deepEqual(l, [
      { nome: "Robô aspirador", onde: "Sala", opcoes: [{ id: "vacuum.robo", faz: "terminou", nome: "" }] },
      { nome: "Tomada dupla", onde: "", opcoes: [{ id: "sensor.t_w", faz: "terminou", nome: "", watts: 0 }, { id: "switch.t1", faz: "desligou", nome: "Saída 1" }, { id: "switch.t2", faz: "desligou", nome: "Saída 2" }] },
      { nome: "cover.portao", onde: "Garagem", opcoes: [{ id: "cover.portao", faz: "abriu", nome: "" }] },
      { nome: "Luz da varanda", onde: "", opcoes: [{ id: "light.varanda", faz: "desligou", nome: "" }] },
    ]);
    assert.deepEqual(homeDevices({}), []);
  });
  it("a tomada que mede: a partir de quantos watts ele trabalha, a rotina diz", () => {
    const plug = (w) => st("sensor.t_w", String(w), { device_class: "power", unit_of_measurement: "W" });
    const at = (w, from) => pointOf(plug(w), "terminou", [], from);
    assert.deepEqual([at(12), at(9)], ["vai", "parou"], "de início, 10 W");
    assert.deepEqual([at(12, 20), at(25, 20), at(4, 3)], ["parou", "vai", "vai"], "a lavadora que gasta 12 W parada termina, e a luz fraca começa");
    const v = { id: "sensor.t_w", faz: "terminou", modo: "marca", aparelho: "Lavadora" };
    assert.deepEqual([20, 2.55, 10, 0, -3, 9000, "20"].map((ligado) => cleanChoice({ ...v, ligado }).ligado), [20, 2.6, undefined, undefined, undefined, undefined, undefined]);
    assert.deepEqual(homeDevices({ states: [st("sensor.kw", "1.234", { device_class: "power", unit_of_measurement: "kW" }), st("sensor.x_w", "unavailable", { device_class: "power" })] }).map((a) => a.opcoes[0].watts), [1234, null]);
  });
  it("a escolha conferida e a frase dela", () => {
    const v = { id: "vacuum.robo", faz: "terminou", modo: "marca", aparelho: " Robô   aspirador ", mais: 1 };
    assert.deepEqual(cleanChoice(v), { id: "vacuum.robo", faz: "terminou", modo: "marca", aparelho: "Robô aspirador" });
    assert.equal("ligado" in cleanChoice({ id: "switch.cafeteira", faz: "desligou", modo: "marca", aparelho: "Cafeteira", ligado: 50 }), false, "os watts só valem para o que terminou");
    for (const x of [null, "x", { ...v, id: "robo" }, { ...v, faz: "voou" }, { ...v, modo: "" }]) assert.equal(cleanChoice(x), null);
    assert.equal(cleanChoice({ ...v, aparelho: "" }).aparelho, "vacuum.robo");
    assert.deepEqual(cleanChoice({ ...v, estados: ["Fim", "Fim", "unknown", 3, "", "x".repeat(90)] }).estados, ["Fim"]);
    assert.ok(!("estados" in cleanChoice({ ...v, estados: [] })) && !("estados" in cleanChoice({ ...v, faz: "abriu", estados: ["Fim"] })));
    assert.equal(sentenceFrom(cleanChoice(v)), "Quando Robô aspirador termina, marca Feito.");
    assert.equal(sentenceFrom({ ...v, aparelho: "Lavadora", modo: "lembra" }), "Quando Lavadora termina, a rotina aparece.");
    const key = "rotina|estender a roupa|ana";
    assert.deepEqual(cleanDevices({ [key]: { ...v, nome: "Estender a roupa", dias: ["2026-11-01", "x"], desde: "2026-11-02T10:00:00Z" }, "remedio|x|": v, y: null }), { [key]: { id: "vacuum.robo", faz: "terminou", modo: "marca", aparelho: "Robô aspirador", nome: "Estender a roupa", dias: ["2026-11-01"], desde: "2026-11-02T10:00:00Z" } });
    assert.deepEqual([cleanDevices(null), cleanDevices([1])], [{}, {}]);
  });
});

const HOME = "calendar.casa";
const day = (d) => `2026-11-${String(d).padStart(2, "0")}`;
const labelText = (d, name, who, extra = {}, k = {}) => ({ uid: `u-${name}`, summary: name, description: buildDescription({ kind: "rotina", who, points: 5, ...k }), start: day(d), end: day(d + 1), rrule: "FREQ=DAILY", recurrence_id: day(d).replaceAll("-", ""), ...extra });
const BRAND = { id: "vacuum.robo", faz: "terminou", modo: "marca", aparelho: "Robô aspirador" };
const REMEMBERS = { id: "sensor.lavadora_potencia", faz: "terminou", modo: "lembra", aparelho: "Lavadora" };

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
  const minutesCount = async (n) => {
    for (let i = 0; i < n; i++) mock.timers.tick(60000);
    for (let i = 0; i < 20; i++) await Promise.resolve();
  };
  function home(events, states = []) {
    const store = new Store(dir, makeLog());
    const sent = [];
    const ha = { ready: true, estados: states, falha: false, subscribe: () => ({ unsubscribe() {} }), on() {} };
    ha.send = async (msg) => {
      sent.push(msg);
      if (ha.falha) throw new Error("sem rede");
      return msg.type === "get_states" ? ha.estados : msg.type === "config/entity_registry/list_for_display" ? { entities: [] } : null;
    };
    const log = makeLog();
    const home = new Home({ ha, store, log, rest: "http://ha/api", token: "", calState: () => new Map([[HOME, { state: "off", attributes: { friendly_name: "Casa", supported_features: 7 } }]]), calReg: () => ({}), gerencia: { state: {}, bills: () => [] }, odisseia: { state: {} }, todos: { lists: () => [] }, onChange() {} });
    home.tracked.set(HOME, { sub: null, poll: null, events, day: day(2), lido: true });
    for (const n of ["ana", "davi"]) home.persons.set(`person.${n}`, { id: `person.${n}`, name: n === "ana" ? "Ana" : "Davi", user_id: `u-${n}`, trackers: [`device_tracker.cel_${n}`] });
    home.targets = new Set(["mobile_app_cel_ana", "mobile_app_cel_davi"]);
    home.trackerDevices = new Map(["ana", "davi"].map((x) => [`device_tracker.cel_${x}`, { id: `dev-${x}`, name: `Cel ${x}`, mobile: true }]));
    home.rebuild();
    const notices = () => sent.filter((m) => m.domain === "notify").map((m) => [m.service.replace("mobile_app_cel_", ""), m.service_data.title.replace("CronologIA · ", ""), m.service_data.message]);
    const doneList = () => Object.entries(store.data.checks).map(([k, c]) => [k.split("|")[1], c.by]);
    const names = () => (home.rebuild(), home.index.routines.filter((r) => !r.done).map((r) => `${r.summary}${r.yesterday ? " (ontem)" : ""}`));
    return { store, home, ha, log, sent, avisos: notices, feitas: doneList, nomes: names, apa: home.aparelhos };
  }

  it("Marcar sozinha: o robô volta para a base, e a rotina de hoje aparece feita, sem pontos para ninguém", async () => {
    const evs = [labelText(1, "Passar o robô", "Ana"), labelText(2, "Passar o robô", "Ana")];
    const { store, home: house, apa: dev, feitas: doneList } = home(evs);
    dev.guarda(evs[1], BRAND);
    assert.deepEqual(house.index.aparelhos, {}, "o índice é o de antes do rebuild");
    house.rebuild();
    assert.deepEqual(house.index.aparelhos, { "rotina|passar o robo|ana": BRAND });
    dev.estado("vacuum.robo", st("vacuum.robo", "docked"));
    assert.deepEqual(doneList(), [], "parado na base não é terminar");
    dev.estado("vacuum.robo", st("vacuum.robo", "cleaning"));
    assert.ok(store.data.aparelhos["rotina|passar o robo|ana"].desde);
    await minutesCount(2);
    dev.estado("vacuum.robo", st("vacuum.robo", "docked"));
    await minutesCount(1);
    assert.deepEqual(doneList(), [], "2 minutos: só um teste");
    dev.estado("vacuum.robo", st("vacuum.robo", "cleaning"));
    await minutesCount(30);
    dev.estado("vacuum.robo", st("vacuum.robo", "returning"));
    dev.estado("vacuum.robo", st("vacuum.robo", "docked"));
    await minutesCount(1);
    assert.deepEqual(doneList(), [["u-Passar o robô", "Robô aspirador"]]);
    assert.equal(Object.keys(store.data.checks)[0].split("|")[2], "20261102", "a de hoje, e não a de ontem");
    assert.deepEqual(store.data.score.log, []);
    assert.equal(store.data.aparelhos["rotina|passar o robo|ana"].desde, undefined);
    // de novo no mesmo dia: a que ficou de ontem
    house.rebuild();
    dev.estado("vacuum.robo", st("vacuum.robo", "cleaning"));
    await minutesCount(10);
    dev.estado("vacuum.robo", st("vacuum.robo", "idle"));
    await minutesCount(6);
    assert.equal(doneList().length, 2);
    dev.estado("vacuum.robo", st("vacuum.robo", "cleaning"));
    await minutesCount(10);
    dev.estado("vacuum.robo", st("vacuum.robo", "docked"));
    await minutesCount(1);
    assert.equal(doneList().length, 2, "nada por fazer");
  });

  it("Lembrar depois: a rotina só aparece no dia em que a lavadora termina, com o aviso; o Feito do aviso é de quem tocou", async () => {
    const evs = [labelText(1, "Estender a roupa", "Ana"), labelText(2, "Estender a roupa", "Ana"), labelText(2, "Regar as plantas", "")];
    const { store, home: house, apa: dev, avisos: notices, nomes: names, feitas: doneList, sent } = home(evs);
    assert.deepEqual(names(), ["Estender a roupa (ontem)", "Estender a roupa", "Regar as plantas"]);
    dev.guarda(evs[0], REMEMBERS);
    assert.deepEqual(names(), ["Regar as plantas"]);
    dev.estado(REMEMBERS.id, W(4));
    dev.estado(REMEMBERS.id, W(300));
    await minutesCount(20);
    dev.estado(REMEMBERS.id, W(3));
    await minutesCount(3); // o molho
    assert.deepEqual(names(), ["Regar as plantas"]);
    dev.estado(REMEMBERS.id, W(450));
    await minutesCount(20);
    dev.estado(REMEMBERS.id, W(3));
    dev.estado(REMEMBERS.id, W(2));
    await minutesCount(4);
    assert.deepEqual(notices(), []);
    await minutesCount(2);
    assert.deepEqual(notices(), [["ana", "🔔 Estender a roupa", "Lavadora terminou."]]);
    assert.deepEqual(names(), ["Estender a roupa", "Regar as plantas"], "a de ontem não: ontem ninguém lavou");
    assert.deepEqual(house.index.aparelhos["rotina|estender a roupa|ana"].dias, [day(2)]);
    const [{ action }] = sent.find((m) => m.domain === "notify").service_data.data.actions;
    assert.equal(await house.onAction({ action: "CRONOLOGIA_FEITO_0000000000" }), null);
    await house.onAction({ action, device_id: "dev-davi" }, { user_id: "" });
    assert.deepEqual(doneList(), [["u-Estender a roupa", "Davi"]]);
    assert.equal(await house.onAction({ action }), null, "já feita");
    // de ninguém: o aviso vai para todos, e o Feito sem saber quem tocou
    dev.guarda(evs[2], { ...REMEMBERS, faz: "desligou", id: "switch.torneira", aparelho: "Torneira" });
    dev.estado("switch.torneira", st("switch.torneira", "on"));
    dev.estado("switch.torneira", st("switch.torneira", "off"));
    await minutesCount(1);
    assert.deepEqual(notices().slice(1), [["ana", "🔔 Regar as plantas", "Torneira desligou."], ["davi", "🔔 Regar as plantas", "Torneira desligou."]]);
    await house.onAction({ action: sent.filter((m) => m.domain === "notify").at(-1).service_data.data.actions[0].action });
    assert.deepEqual(doneList().at(-1), ["u-Regar as plantas", "Celular (celular)"]);
    assert.ok(store.data.aparelhos["rotina|regar as plantas|"].desde === undefined, "só o que termina guarda o começo");
  });

  it("o app fechado no meio: na volta, a que terminou conta; sem rede, tenta no próximo", async () => {
    const evs = [labelText(2, "Passar o robô", "Ana")];
    const one = home(evs);
    one.apa.guarda(evs[0], BRAND);
    one.apa.estado("vacuum.robo", st("vacuum.robo", "cleaning"));
    await minutesCount(1);
    const two = home(evs, [st("vacuum.robo", "docked"), st("sensor.x", "1")]);
    two.ha.falha = true;
    await minutesCount(9);
    await two.apa.ler();
    assert.deepEqual(two.feitas(), []);
    assert.match(JSON.stringify(two.log), /sem rede/);
    two.ha.falha = false;
    await two.apa.ler();
    await minutesCount(1);
    assert.deepEqual(two.feitas(), [["u-Passar o robô", "Robô aspirador"]]);
  });

  it("tirar, mudar de nome, trocar o id no Home Assistant e o que não é rotina", async () => {
    const evs = [labelText(2, "Passar o robô", "Ana")];
    const { home: house, apa: dev, store } = home(evs);
    dev.guarda({ summary: "Dentista", description: "" }, BRAND);
    assert.deepEqual(store.data.aparelhos, {});
    dev.guarda(evs[0], BRAND);
    dev.estado("vacuum.robo", st("vacuum.robo", "cleaning"));
    const newItem = { ...evs[0], summary: "Passar o robô na sala" };
    dev.mudou(evs[0], newItem, "outro uid");
    assert.deepEqual(Object.keys(store.data.aparelhos), ["rotina|passar o robo|ana"], "outro horário ficou com o de antes");
    dev.mudou(evs[0], newItem, evs[0].uid);
    dev.mudou(evs[0], newItem, evs[0].uid);
    assert.deepEqual(Object.keys(store.data.aparelhos), ["rotina|passar o robo na sala|ana"]);
    dev.trocou("vacuum.robo", "vacuum.novo");
    dev.trocou("vacuum.nenhum", "vacuum.x");
    assert.equal(Object.values(store.data.aparelhos)[0].id, "vacuum.novo");
    assert.equal(dev.estado("vacuum.robo", st("vacuum.robo", "docked")), false);
    await dev.ler();
    assert.equal(dev.andando.size, 0, "o de antes não é mais seguido");
    dev.guarda(newItem, null);
    assert.deepEqual(store.data.aparelhos, {});
    assert.equal(dev.dias(newItem), null);
    assert.deepEqual(await dev.lista(), []);
    house.rebuild();
  });

  it("um erro ao marcar vai para o registro", async () => {
    const evs = [labelText(2, "Passar o robô", "Ana")];
    const { home: house, apa: dev, log } = home(evs);
    dev.guarda(evs[0], BRAND);
    house.check = () => Promise.reject(new Error("a agenda não deixou"));
    dev.estado("vacuum.robo", st("vacuum.robo", "cleaning"));
    await minutesCount(5);
    dev.estado("vacuum.robo", st("vacuum.robo", "docked"));
    await minutesCount(1);
    assert.match(JSON.stringify(log), /Robô aspirador, «Passar o robô»: a agenda não deixou/);
    dev.tocou = () => Promise.reject(new Error("fora"));
    await house.onAction({ action: "CRONOLOGIA_FEITO_0123456789" });
    assert.match(JSON.stringify(log), /Feito pelo celular: fora/);
  });
});

describe("a que espera um aparelho não conta como atrasada", () => {
  const now = at(2026, 11, 5, 9).getTime();
  const occ = (raw, waits) => ({ cal: HOME, raw, k: { ...parseKind(raw.description), ...(waits ? { espera: waits } : {}) } });
  const names = (occs) => buildIndex({ occurrences: occs, now }).routines.map((r) => [r.summary, r.late || 0]);
  it("a que volta depois de feita e a de uma vez só: do dia em que ele termina em diante", () => {
    const back = { ...labelText(3, "Trocar o filtro", "Ana", {}, { after: { n: 2, unit: "dias" } }), rrule: undefined, recurrence_id: undefined };
    const single = { ...labelText(3, "Guardar a louça", "Ana"), rrule: undefined, recurrence_id: undefined };
    assert.deepEqual(names([occ(back, []), occ(single, [day(2)])]), []);
    assert.deepEqual(names([occ(back, [day(4)]), occ(single, [day(3)])]), [["Trocar o filtro", 2], ["Guardar a louça", 2]]);
    assert.equal(oncePast({ occurrences: [occ(single, [])], now }).size, 0);
    assert.deepEqual([waitDevice({}, day(1)), waitDevice({ espera: [day(1)] }, day(1)), waitDevice({ espera: [day(2)] }, day(1)), waitDevice({ espera: [day(2)] }, day(1), true)], [false, false, true, false]);
  });
  it("nem no histórico, nas esquecidas e no revezar", () => {
    const k = parseKind(labelText(3, "x", "Ana").description);
    assert.deepEqual([offDay(k, day(3)), offDay(k, day(3), { dias: [] }), offDay(k, day(3), { dias: [day(3)] })], [false, true, false]);
    const events = [labelText(3, "Estender a roupa", "Ana"), labelText(4, "Estender a roupa", "Ana")];
    const d = daysSummary({ calendars: [{ entity_id: HOME, events }], desde: day(1), ate: day(4), espera: () => [day(4)] });
    assert.deepEqual(Object.keys(d), [day(4)]);
    const staleItems = Array.from({ length: 28 }, (_, i) => labelText(i + 1, "Estender a roupa", "Ana"));
    const left = (waits) => forgottenRoutines({ occurrences: staleItems.map((e) => occ(e, waits)), now: at(2026, 11, 28, 9).getTime() });
    assert.notDeepEqual(left(null), left([]));
    const occasion = (waits) => shiftsOf({ ocorrencias: [4, 5].map((n) => occ(labelText(n, "Louça", "", {}, { reveza: ["Ana", "Davi"] }), waits)), marcaDe: () => null, now }).values().next().value;
    assert.deepEqual([occasion(null).de, occasion([day(5)]).de], [day(4), day(5)]);
  });
});

describe("pelo CorrerIA: aparelho_da_rotina", () => {
  const routine = { uid: "u1", summary: "Dobrar a roupa", description: buildDescription({ kind: "rotina", who: "Ana" }) };
  const one = (name, id, more = {}) => ({ nome: name, onde: "", opcoes: [{ id, faz: "terminou", nome: "", ...more }] });
  const didStore = [];
  const devices = {
    lista: async (otherItems) => (otherItems ? [one("Secadora", "sensor.secadora", { palavras: true })] : [one("Robô", "vacuum.robo"), one("Lava-louças", "sensor.louca", { palavras: true })]),
    estados: async (id) => (id === "sensor.secadora" ? [{ estado: "Roupa seca" }, { estado: "Secando" }] : []),
    guarda: (raw, v) => didStore.push([raw.uid, v]),
  };
  const asks = (a) => routineDevice({ rotina: "c|u1", ...a }, { devices, find: async (id) => ({ raw: id === "c|u1" ? routine : { summary: "Jantar" } }), fail: (m) => new Error(m) });
  it("com muitos aparelhos, diz quantos ficaram de fora da lista, e o quando mostra só os dele", async () => {
    const [lights, door] = [Array.from({ length: 70 }, (_, i) => ({ nome: `Luz ${i}`, onde: "", opcoes: [{ id: `light.l${i}`, faz: "desligou", nome: "" }] })), { nome: "Portão", onde: "", opcoes: [{ id: "cover.portao", faz: "abriu", nome: "" }] }];
    const ask = (a) => routineDevice({ rotina: "c|u1", ...a }, { devices: { ...devices, lista: async (otherItems) => (otherItems ? [] : [...lights, door]) }, find: async () => ({ raw: routine }), fail: (m) => new Error(m) });
    assert.match(await ask({}), /Luz 59 \(light\.l59, desligou\); e mais 11 \(mande quando, ou o nome do aparelho\)\./);
    assert.match(await ask({ quando: "abriu" }), /desligam: Portão \(cover\.portao, abriu\)\./);
  });
  it("lista, liga, pede o estado que falta e tira", async () => {
    assert.equal(deviceTools((p, r) => ({ p, r }))[0].entrada.r[0], "rotina");
    assert.match(await asks({}), /Robô \(vacuum\.robo, terminou\).*não conhece \(mande terminou\): Secadora/);
    assert.equal(await asks({ aparelho: "robô" }), "«Dobrar a roupa»: Quando Robô termina, marca Feito.");
    assert.equal(await asks({ aparelho: "sensor.louca", modo: "lembra" }), "«Dobrar a roupa»: Quando Lava-louças termina, a rotina aparece.");
    await assert.rejects(asks({ aparelho: "Secadora" }), /diga qual destes estados de Secadora quer dizer que acabou: Roupa seca, Secando/);
    assert.match(await asks({ aparelho: "Secadora", terminou: ["roupa seca", "nada"] }), /Terminou é: Roupa seca\./);
    assert.deepEqual(didStore.at(-1), ["u1", { id: "sensor.secadora", faz: "terminou", modo: "marca", aparelho: "Secadora", estados: ["Roupa seca"] }]);
    await assert.rejects(asks({ aparelho: "sensor.louca", terminou: ["x"] }), /nenhum estado encontrado/);
    await assert.rejects(asks({ aparelho: "Robô", quando: "abriu" }), /não diz quando abre/);
    await assert.rejects(asks({ rotina: "outra" }), /o id de uma rotina/);
    assert.equal(await asks({ tirar: true }), "«Dobrar a roupa»: sem aparelho.");
    assert.deepEqual(didStore.at(-1), ["u1", null]);
  });
});
