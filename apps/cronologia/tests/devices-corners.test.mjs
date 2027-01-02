// O aparelho que marca a rotina, nas beiradas: quanto tempo ele trabalhou de verdade, e quanto vale o começo guardado com o app fechado.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { buildDescription } from "../rootfs/app/services/kinds.js";
import { cleanDevices } from "../rootfs/app/integrations/devices.js";

const st = (entity_id, state, attributes = {}) => ({ entity_id, state, attributes });
const HOME = "calendar.casa";
const day = (d) => `2026-11-${String(d).padStart(2, "0")}`;
const labelText = (d, name, who, extra = {}, k = {}) => ({ uid: `u-${name}`, summary: name, description: buildDescription({ kind: "rotina", who, points: 5, ...k }), start: day(d), end: day(d + 1), rrule: "FREQ=DAILY", recurrence_id: day(d).replaceAll("-", ""), ...extra });
const BRAND = { id: "vacuum.robo", faz: "terminou", modo: "marca", aparelho: "Robô aspirador" };


let dir;
beforeEach(() => {
  mock.timers.enable({ apis: ["setTimeout", "setInterval", "Date"], now: at(2026, 11, 2, 8, 0).getTime() }); // segunda
  dir = tmpDir("cronologia-devices-corners-");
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

const MIN = 60000;
const HOUR = 60 * MIN;
const ROBOT = "vacuum.robo";
const KEY = "rotina|passar o robo|ana";
const SENSOR = "binary_sensor.lavadora";

describe("Quanto tempo ele trabalhou", () => {
  const washing = () => {
    const events = [labelText(2, "Estender a roupa", "Ana")];
    const h = home(events);
    h.apa.guarda(events[0], { id: SENSOR, faz: "terminou", modo: "marca", aparelho: "Lavadora" });
    h.home.rebuild();
    return { ...h, goes: (state) => h.apa.estado(SENSOR, st(SENSOR, state, { device_class: "running" })) };
  };
  it("para entre uma etapa e outra, volta e acaba: conta até a última parada", async () => {
    const h = washing();
    h.goes("on");
    await minutesCount(1);
    h.goes("off");
    await minutesCount(1);
    h.goes("on");
    await minutesCount(10);
    h.goes("off");
    await minutesCount(6);
    assert.equal(h.feitas().length, 1);
  });
  it("ligou dois minutos e ficou parado: foi só um teste, mesmo que o sensor repita que está parado", async () => {
    const h = washing();
    h.goes("on");
    await minutesCount(2);
    h.goes("off");
    await minutesCount(3);
    h.goes("off");
    await minutesCount(6);
    assert.deepEqual(h.feitas(), []);
  });
  it("três minutos já é trabalho", async () => {
    for (const [minutes, count] of [[3, 1], [2, 0]]) {
      const events = [labelText(2, "Passar o robô", "Ana")];
      const h = home(events);
      h.apa.guarda(events[0], BRAND);
      h.home.rebuild();
      h.apa.estado(ROBOT, st(ROBOT, "cleaning"));
      await minutesCount(minutes);
      h.apa.estado(ROBOT, st(ROBOT, "docked"));
      await minutesCount(1);
      assert.equal(h.feitas().length, count, `${minutes} minutos`);
      fs.rmSync(dir, { recursive: true, force: true });
      fs.mkdirSync(dir, { recursive: true });
    }
  });
});

describe("O que fica guardado", () => {
  it("o app fechou com ele trabalhando: na volta conta desde lá, até um dia depois; passou de um dia, não", async () => {
    for (const [ago, count] of [[24 * HOUR - MIN, 1], [24 * HOUR, 0]]) {
      const events = [labelText(2, "Passar o robô", "Ana")];
      const h = home(events);
      h.store.data.aparelhos = cleanDevices({ [KEY]: { ...BRAND, desde: new Date(Date.now() - ago).toISOString() } });
      h.home.rebuild();
      h.apa.estado(ROBOT, st(ROBOT, "docked"), true);
      await minutesCount(1);
      assert.equal(h.feitas().length, count);
      fs.rmSync(dir, { recursive: true, force: true });
      fs.mkdirSync(dir, { recursive: true });
    }
  });
  it("a chave de 200 letras vale, e a de 201 não", () => {
    const key = (n) => `rotina|${"x".repeat(n - 8)}|`;
    assert.deepEqual(Object.keys(cleanDevices({ [key(200)]: BRAND, [key(201)]: BRAND })), [key(200)]);
  });
  it("um só item já segue o aparelho; outro aparelho, ninguém segue", () => {
    const events = [labelText(2, "Passar o robô", "Ana")];
    const h = home(events);
    h.apa.guarda(events[0], BRAND);
    assert.equal(h.apa.estado(ROBOT, st(ROBOT, "docked")), true);
    assert.equal(h.apa.estado("vacuum.outro", st("vacuum.outro", "docked")), false);
  });
  it("os estados que um sensor já teve vêm dos últimos 30 dias", async () => {
    const h = home([]);
    await h.apa.estados("sensor.lavadora_fase");
    const asked = h.sent.find((m) => m.type === "history/history_during_period");
    assert.equal(asked.start_time, new Date(at(2026, 10, 3, 8, 0).getTime()).toISOString());
  });
});
