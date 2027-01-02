// Os cantos do carro e dos documentos: o dia em que o carro chega aos quilômetros, as leituras iguais, os 14 dias e o ano do ritmo, o documento que vence
// em 30 ou em 90 dias e o passaporte diante do voo. Contado à mão; carros, pessoas e datas inventados.
import "./helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readKm, pace, kmOnDay, kmDay, nextTime, whereToPut, withReading, kmFromState, KM_MAX } from "../rootfs/app/services/car-rules.js";
import { situation, pendingItems, ofTrip, findDoc } from "../rootfs/app/services/document-rules.js";

const car = (...readings) => ({ id: "c1", nome: "Fusca", por_mes: 1000, leituras: readings.map(([em, km]) => ({ em, km })) });

describe("o carro", () => {
  it("o painel vai até o maior número que cabe, e o carro novo de 1 km conta", () => {
    assert.deepEqual([readKm(KM_MAX), readKm(KM_MAX + 1), readKm(500, 500), readKm(501, 500)], [99999999, null, 500, null]);
    const state = (v) => kmFromState({ state: String(v), attributes: { unit_of_measurement: "km" } });
    assert.deepEqual([state(1), state(KM_MAX), state(KM_MAX + 1), state(0)], [1, 99999999, null, null]);
  });
  it("o ritmo é medido com 14 dias ou mais entre a primeira e a última leitura, e só no último ano", () => {
    // 140 km em 14 dias: 10 por dia, 304 por mês
    assert.deepEqual(pace(car(["2026-11-01", 1000], ["2026-11-15", 1140])), { porMes: 304, medido: true });
    assert.deepEqual(pace(car(["2026-11-02", 1000], ["2026-11-15", 1130])), { porMes: 1000, medido: false });
    // 365 dias antes ainda entra; 366, não (e aí só há a última)
    assert.deepEqual(pace(car(["2025-11-15", 1000], ["2026-11-15", 4650])), { porMes: 304, medido: true });
    assert.deepEqual(pace(car(["2025-11-14", 1000], ["2026-11-15", 4650])), { porMes: 1000, medido: false });
  });
  // de 01/11 a 11/11, 200 km por dia; de 11/11 a 21/11, parado quase sempre: 10 por dia
  const uneven = car(["2026-11-01", 1000], ["2026-11-11", 3000], ["2026-11-21", 3100]);
  it("entre duas leituras, a conta é a delas; antes da primeira, o ritmo a partir dela", () => {
    assert.deepEqual(["2026-11-06", "2026-11-11", "2026-11-16"].map((d) => kmOnDay(uneven, d)), [2000, 3000, 3050]);
    // o ritmo: 2100 km em 20 dias, 105 por dia
    assert.deepEqual([kmOnDay(uneven, "2026-10-30"), kmOnDay(uneven, "2026-11-23")], [790, 3310]);
    // sem ritmo medido, os 1000 por mês que a pessoa disse: 32,85 por dia, 10 dias antes
    assert.equal(kmOnDay(car(["2026-11-01", 1000], ["2026-11-05", 2000]), "2026-10-22"), 671);
  });
  it("o dia em que chegou aos quilômetros: entre as duas primeiras leituras, e o primeiro dia das que se repetem", () => {
    assert.equal(kmDay(uneven, 2000), "2026-11-06");
    assert.equal(kmDay(car(["2026-11-01", 1000], ["2026-11-05", 2000], ["2026-11-20", 2000], ["2026-11-25", 2500]), 2000), "2026-11-05");
  });
  it("os quilômetros e o tempo no mesmo dia: quem diz é o tempo", () => {
    const k = { km: 1000, kmFeita: 1000, carro: "Fusca" };
    const next = (tempo) => nextTime(k, [uneven], { tempo, hoje: "2026-11-03" });
    assert.deepEqual([next("2026-11-06").por, next("2026-11-07").por, next("2026-11-05").por], ["tempo", "km", "tempo"]);
    assert.deepEqual([next("2026-11-07").dia, next("2026-11-07").falta], ["2026-11-06", 600]);
  });
  it("a manutenção só muda de dia com três dias ou mais de diferença; a de hoje fica", () => {
    const k = { every: { n: 1, unit: "meses" }, history: ["2026-10-20"] }; // pelo tempo: 20/11
    const put = (now, today = "2026-11-02") => whereToPut(k, [], now, "", today).dia;
    assert.deepEqual([put("2026-11-23"), put("2026-11-22"), put("2026-11-17"), put("2026-11-18")], ["2026-11-20", null, "2026-11-20", null]);
    assert.equal(put("2026-11-25", "2026-11-25"), null, "já venceu, e está em hoje");
    assert.equal(put("2026-11-26", "2026-11-25"), "2026-11-25", "venceu, e está em amanhã: vem para hoje");
  });
  it("a leitura igual à de antes ou à de depois vale (o carro ficou parado); a menor ou a maior, não", () => {
    const add = (em, km) => withReading(uneven, { em, km }, "2026-12-01").length;
    assert.deepEqual([add("2026-11-15", 3000), add("2026-11-15", 3100)], [4, 4]);
    assert.throws(() => add("2026-11-15", 2999), /Em 11\/11\/2026/);
    assert.throws(() => add("2026-11-15", 3101), /Em 21\/11\/2026/);
  });
});

describe("os documentos", () => {
  const today = "2026-11-02";
  const doc = (vence, t = "passaporte", more = {}) => ({ id: `d${t}${vence}`, t, vence, ...more });
  it("até 90 dias, em dias; depois, a data", () => {
    assert.deepEqual([situation(doc("2027-01-31"), today).texto, situation(doc("2027-02-01"), today).texto], ["vence em 90\u00a0dias", "vence em 01/02/2027"]);
  });
  it("o que vence em 30 dias já pede a renovação; em 31, não", () => {
    const of = (vence) => pendingItems({ Ana: { docs: [doc(vence)] } }, today).length;
    assert.deepEqual([of("2026-12-02"), of("2026-12-03")], [1, 0]);
  });
  it("o passaporte e a viagem: o voo de hoje conta, e o que já passou, não", () => {
    const of = (flights, vence, back = "") => ofTrip({ Ana: { docs: [doc(vence)] } }, flights.map((data) => ({ data })), back, today).map((x) => x.texto);
    assert.deepEqual(of([today], "2026-11-05", "2026-11-10"), ["vence em 05/11/2026, antes da volta"]);
    assert.deepEqual(of(["2026-11-01"], "2026-11-05", "2026-11-10"), []);
    // vence no dia do primeiro voo: nesse ele ainda vale, e no outro, não
    assert.deepEqual(of(["2026-11-10", "2026-11-20"], "2026-11-10"), ["vence em 10/11/2026, antes do voo de 20/11"]);
    assert.deepEqual(of(["2026-11-20"], today), ["vence em 02/11/2026, antes do voo de 20/11"], "o que vence hoje ainda não venceu");
  });
  it("o documento dito pelo tipo ou pelo nome: o inteiro ganha do que só contém; com dois, não dá para saber", () => {
    const docs = [doc("", "outro", { id: "d1", nome: "Capa do passaporte" }), doc("", "passaporte", { id: "d2" }), doc("", "seguro", { id: "d3", nome: "Carro" }), doc("", "seguro", { id: "d4", nome: "Carro da empresa" }), doc("", "visto", { id: "d5", nome: "Japão" })];
    assert.deepEqual(["passaporte", "carro", "visto", "japao", "capa", "seguro", "rg"].map((x) => (findDoc(docs, x) || {}).id), ["d2", "d3", "d5", "d5", "d1", undefined, undefined]);
  });
});
