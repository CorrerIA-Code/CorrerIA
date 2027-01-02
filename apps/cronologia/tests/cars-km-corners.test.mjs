// Os quilômetros dos carros, nas beiradas: quando o sensor é lido, quando a leitura é velha, e até quando vale o que o calendário ainda não contou.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { at, makeLog } from "./helpers.mjs";
import { Cars } from "../rootfs/app/services/cars.js";
import { cleanCars } from "../rootfs/app/services/car-rules.js";
import { buildDescription, parseKind } from "../rootfs/app/services/kinds.js";

const TODAY = "2026-12-20";
const NOW = new Date(2026, 11, 20, 10).getTime();
const l = (at, km, src) => ({ em: at, km, ...(src ? { de: src } : {}) });
const car = (readings = [], more = {}) => ({ id: "c1", nome: "Carro da Ana", sensor: "", por_mes: 1000, leituras: readings, ...more });
const OIL = { kind: "manutencao", every: { n: 1, unit: "anos" }, km: 10000, carro: "Carro da Ana", kmFeita: 40000, history: ["2026-06-20"] };

/** Uma casa de mentira: um calendário com as manutenções, que deixa mudar. */
function home({ carros: cars = [car([l("2026-11-20", 44000), l("2026-12-20", 46000)])], eventos: events = [{ uid: "oleo", start: "2027-06-20", k: OIL }], on = true, features = 7, estados: states = [] } = {}) {
  const evs = events.map(({ uid, start, k, rrule }) => ({ uid, summary: uid === "oleo" ? "Troca de óleo" : uid, start, end: start, description: buildDescription(k), ...(rrule ? { rrule } : {}) }));
  const c = { salvou: 0, mudou: 0, evs, log: makeLog() };
  c.store = { data: { app: { carros_on: on }, carros: cleanCars(cars), carros_dia: {} }, save: () => c.salvou++ };
  c.home = {
    trocas: {}, quieto: false,
    features: () => features,
    occurrences: () => evs.map((raw) => ({ cal: "calendar.casa", raw, k: parseKind(raw.description) })),
    moveRaw: async (cal, raw, event) => {
      if (c.falha) throw new Error(c.falha);
      Object.assign(raw, event);
    },
    refreshCalendar() {}, changed: () => c.mudou++,
  };
  c.estados = states;
  c.ha = { send: async () => c.estados };
  c.carros = new Cars({ ha: c.ha, store: c.store, log: c.log, home: c.home });
  c.oleo = () => evs.find((e) => e.uid === "oleo");
  c.posto = () => c.store.data.carros_dia["calendar.casa|oleo"];
  return c;
}

const HOUR = 3600000;
const SENSOR = "sensor.carro_odometer";
const odometer = (km) => [{ entity_id: SENSOR, state: String(km), attributes: { unit_of_measurement: "km" } }];
beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW }));
afterEach(() => mock.timers.reset());
const daysAgo = (n) => {
  const d = new Date(NOW - n * 24 * HOUR);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

describe("Quando o sensor é lido", () => {
  const counted = (c) => {
    const { send } = c.ha;
    c.leu = 0;
    c.ha.send = async (m) => (c.leu++, send(m));
    return c;
  };
  it("de hora em hora: um instante antes, não; na hora, sim", async () => {
    const c = counted(home({ carros: [car([l(daysAgo(5), 44000)], { sensor: SENSOR })], estados: odometer(45000) }));
    await c.carros.tick(NOW);
    await c.carros.tick(NOW + HOUR - 1);
    assert.equal(c.leu, 1);
    await c.carros.tick(NOW + HOUR);
    assert.equal(c.leu, 2);
  });
  it("desligado, ou sem carro, não pergunta nada", async () => {
    for (const o of [{ on: false, carros: [car([], { sensor: SENSOR })] }, { carros: [] }]) {
      const c = counted(home({ ...o, estados: odometer(45000) }));
      await c.carros.tick(NOW);
      assert.equal(c.leu, 0);
    }
  });
  it("o mesmo número: a leitura fica a de antes até 29 dias; com 30, é anotada de novo", async () => {
    for (const [days, last] of [[29, daysAgo(29)], [30, TODAY]]) {
      const c = home({ carros: [car([l(daysAgo(days), 45000)], { sensor: SENSOR })], estados: odometer(45000) });
      await c.carros.tick(NOW);
      assert.equal(c.carros.de("c1").leituras.at(-1).em, last, `${days} dias`);
    }
  });
  it("no mesmo dia e com o mesmo número, nada é gravado de novo", async () => {
    const c = home({ carros: [car([l(TODAY, 45000)], { sensor: SENSOR })], estados: odometer(45000), eventos: [] });
    await c.carros.tick(NOW);
    assert.equal(c.salvou, 0);
  });
  it("a tela pede uma leitura com 30 dias, e não com 29", () => {
    const asks = (days) => home({ carros: [car([l(daysAgo(days), 45000)])] }).carros.indice([{ carro: "Carro da Ana" }], NOW)[0].pede;
    assert.deepEqual([asks(29), asks(30)], [false, true]);
  });
});

describe("O que o calendário ainda não contou", () => {
  it("o dia de antes ainda visto em um minuto é atraso dele; depois disso, é mudança da pessoa", () => {
    const c = home();
    const key = "calendar.casa|oleo";
    c.carros.movi.set(key, { era: "2027-06-20", em: NOW });
    mock.timers.setTime(NOW + 59999);
    assert.equal(c.carros.atrasado(key, "2027-06-20"), true);
    mock.timers.setTime(NOW + 60000);
    assert.equal(c.carros.atrasado(key, "2027-06-20"), false);
  });
  it("só a manutenção pelos quilômetros muda de dia: a só pelo tempo e a que se repete no calendário ficam", async () => {
    const c = home({ eventos: [
      { uid: "oleo", start: "2027-06-20", k: OIL },
      { uid: "tempo", start: "2027-06-20", k: { ...OIL, km: undefined, kmFeita: undefined } },
      { uid: "repete", start: "2027-06-20", k: OIL, rrule: "FREQ=YEARLY" },
    ] });
    await c.carros.fixes(NOW);
    assert.notEqual(c.oleo().start, "2027-06-20");
    assert.deepEqual(c.evs.slice(1).map((e) => e.start), ["2027-06-20", "2027-06-20"]);
  });
});

describe("Quantos carros cabem", () => {
  it("cinco mil: o seguinte não entra, nem volta do Desfazer; mudar um que já existe pode", async () => {
    const many = Array.from({ length: 5000 }, (_, i) => car([], { id: `c${i}`, nome: `Carro ${i}` }));
    const c = home({ carros: many, eventos: [] });
    assert.equal(c.carros.todos.length, 5000);
    await assert.rejects(c.carros.salva({ nome: "Mais um" }, NOW), /Cabem até 5000 carros/);
    assert.equal((await c.carros.salva({ id: "c7", nome: "Carro sete" }, NOW)).nome, "Carro sete");
    c.carros.apaga("c9", NOW);
    await c.carros.salva({ nome: "Mais um" }, NOW);
    assert.throws(() => c.carros.volta("c9", NOW), /Cabem até 5000 carros/);
  });
});
