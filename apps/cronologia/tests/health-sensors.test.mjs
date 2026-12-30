// Qual sensor serve em cada campo, a sugestão pelo que o sensor é (services/health-sensors.js) e a escolha de quem já usava (old-health-sensors.js).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { aparelhosDe, cleanOptions, limpaSensores, sensoresParaEscolher, serve, sugere, trocaSensor, amountOf } from "../rootfs/app/services/health-sensors.js";
import { medidasDeAntes, sonoDeAntes } from "../rootfs/app/services/old-health-sensors.js";

const st = (id, state, a = {}) => ({ entity_id: `sensor.${id}`, state: String(state), attributes: a });
const kg = (id, n, more = {}) => st(id, n, { unit_of_measurement: "kg", device_class: "weight", ...more });
const mmhg = (id, n) => st(id, n, { unit_of_measurement: "mmHg", device_class: "pressure" });
const degree = (id, n, more = {}) => st(id, n, { unit_of_measurement: "°C", device_class: "temperature", ...more });
const min = (id, n) => st(id, n, { unit_of_measurement: "min", device_class: "duration" });
const time = (id, v) => st(id, v, { device_class: "timestamp" });
const mineList = (...l) => l.map((x) => ({ st: x, nome: "" }));

describe("sensores de saúde: o que serve em cada campo", () => {
  it("as medidas: pela unidade e pelo tamanho do número, também sem valor agora", () => {
    assert.ok(serve("peso", kg("a", 82.4)) && serve("peso", kg("a", "unknown")) && serve("peso", st("a", 82400, { unit_of_measurement: "g" })));
    assert.ok(serve("maxima", mmhg("a", 120)) && serve("minima", mmhg("a", 80)) && serve("temperatura", degree("a", 36.5)));
    for (const [field, x] of [["peso", mmhg("a", 80)], ["peso", kg("a", 900)], ["peso", kg("a", "abc")], ["maxima", st("a", 1013, { unit_of_measurement: "hPa" })], ["maxima", mmhg("a", 760)], ["temperatura", degree("a", 5)], ["peso", { ...kg("a", 80), entity_id: "number.a" }], ["peso", null]])
      assert.equal(serve(field, x), false, `${field} ${JSON.stringify(x)}`);
  });
  it("o sono: as durações, as horas e os sinais do corpo", () => {
    assert.ok(serve("dormiu", min("a", 440)) && serve("rem", st("a", 1.5, { unit_of_measurement: "h" })) && serve("inicio", time("a", "unknown")));
    assert.ok(serve("batimentos", st("a", 58, { unit_of_measurement: "bpm" })) && serve("respiracao", st("a", 14, { unit_of_measurement: "br/min" })) && serve("variacao", st("a", 42, { unit_of_measurement: "ms", device_class: "duration" })));
    for (const [field, x] of [["dormiu", min("a", 3000)], ["dormiu", st("a", 40, { unit_of_measurement: "ms", device_class: "duration" })], ["dormiu", st("a", 4, { unit_of_measurement: "h", device_class: "speed" })], ["fim", min("a", 4)], ["oxigenio", st("a", 90, { unit_of_measurement: "%", device_class: "battery" })]])
      assert.equal(serve(field, x), false, `${field} ${JSON.stringify(x)}`);
  });
  it("o valor de agora, como a pessoa lê", () => {
    assert.deepEqual([kg("a", 82.456), kg("a", "unavailable"), st("a", "ligado"), time("a", "2026-12-20T23:10:00"), time("a", "x")].map(amountOf), ["82,46 kg", "", "ligado", "20/12 às 23:10", ""]);
  });
});

describe("sensores de saúde: a sugestão, sem olhar o nome da integração", () => {
  it("o corpo inteiro pesa mais que os ossos, e a máxima é a maior das duas", () => {
    const s = sugere("medidas", mineList(kg("x1", 3.1), kg("x2", 82.4), kg("x3", 61), mmhg("x4", 79), mmhg("x5", 121), degree("x6", 31), degree("x7", 36.6, { date: "2026-12-20T08:00:00Z" }), degree("x8", 36.9, { date: "2026-12-19T08:00:00Z" })));
    assert.deepEqual(s, { peso: "sensor.x2", maxima: "sensor.x5", minima: "sensor.x4", temperatura: "sensor.x7" }, "a temperatura da bateria não diz o dia da medida");
  });
  it("na dúvida, não sugere", () => {
    assert.deepEqual(sugere("medidas", mineList(kg("a", "unknown"), kg("b", "unknown"), mmhg("c", 120), degree("d", 36))), {});
    assert.deepEqual(sugere("medidas", mineList(kg("a", "unknown"), mmhg("c", 120), mmhg("d", 120), mmhg("e", 80))), { peso: "sensor.a" });
    assert.deepEqual(sugere("medidas", mineList(mmhg("c", 120), mmhg("d", 120))), {});
    assert.deepEqual(sugere("sono", mineList(min("lavadora_restante", 40), time("lavadora_fim", "2026-12-20T10:00:00Z"))), {});
  });
  it("o sono: as fases pelo sentido, em português e em inglês, e as horas pela ordem", () => {
    const pt = sugere("sono", mineList(min("p_sono", 440), min("p_sono_profundo", 70), min("p_sono_leve", 260), min("p_sono_rem", 110), min("p_acordado", 15), min("p_tempo_na_cama", 455), time("p_sono_b", "2026-12-20T06:45:00Z"), time("p_sono_a", "2026-12-19T23:10:00Z"), st("p_repouso", 58, { unit_of_measurement: "bpm" }), st("p_oxigenio", 96, { unit_of_measurement: "%" })));
    assert.deepEqual(pt, { dormiu: "sensor.p_sono", profundo: "sensor.p_sono_profundo", leve: "sensor.p_sono_leve", rem: "sensor.p_sono_rem", acordado: "sensor.p_acordado", cama: "sensor.p_tempo_na_cama", inicio: "sensor.p_sono_a", fim: "sensor.p_sono_b", batimentos: "sensor.p_repouso", oxigenio: "sensor.p_oxigenio" });
    const en = sugere("sono", mineList(min("w_sleep_duration", "unknown"), min("w_core_sleep", 200), time("w_sleep_start", "unknown"), time("w_sleep_end", "unknown")));
    assert.deepEqual(en, { dormiu: "sensor.w_sleep_duration", leve: "sensor.w_core_sleep", inicio: "sensor.w_sleep_start", fim: "sensor.w_sleep_end" });
  });
  it("só os aparelhos da pessoa: o que a rastreia e o que tem o nome dela", () => {
    const devs = [{ id: "d1", name: "Fone azul" }, { id: "d2", name: "Google", name_by_user: "Relógio da Ana" }, { id: "d3", name: "Juliana" }];
    assert.deepEqual([...aparelhosDe("Ana Souza", devs, ["d1"])], ["d1", "d2"]);
    assert.deepEqual([...aparelhosDe("", devs)], []);
    const r = sensoresParaEscolher("medidas", {
      states: [kg("fone_peso", 62.4, { friendly_name: "Fone azul Peso" }), kg("balanca", 58)],
      ents: { entities: [{ ei: "sensor.fone_peso", di: "d1", en: "Peso" }, { ei: "sensor.balanca", di: "d9" }] },
      devs,
      pessoas: [{ nome: "Ana Souza", rastreadores: ["d1"] }, { nome: "Beto" }],
    });
    assert.deepEqual(r.opcoes.peso, [{ id: "sensor.fone_peso", nome: "Fone azul Peso", onde: "Fone azul", agora: "62,4 kg" }, { id: "sensor.balanca", nome: "sensor.balanca", onde: "", agora: "58 kg" }]);
    assert.deepEqual(r.sugestoes, { "Ana Souza": { peso: "sensor.fone_peso" } });
    assert.deepEqual(sensoresParaEscolher("sono", {}).sugestoes, {});
  });
});

describe("sensores de saúde: a escolha guardada", () => {
  it("só os campos do grupo e só ids de entidade", () => {
    assert.deepEqual(limpaSensores({ Ana: { peso: "sensor.a", maxima: "../x", rem: "sensor.b" }, "": { peso: "sensor.c" }, Beto: 3, Mimi: {} }, "medidas"), { Ana: { peso: "sensor.a" }, Mimi: {} });
    assert.deepEqual(limpaSensores(null, "sono"), {});
  });
  it("as opções: a escolha fica com a chave desligada, e sem ela ninguém escolheu ainda", () => {
    assert.deepEqual([cleanOptions({ on: true }), cleanOptions({ on: 1 }), cleanOptions(null)], [{ on: true, celular: false }, null, null]);
    assert.deepEqual(cleanOptions({ sensores: { Ana: { peso: "sensor.a" } } }), { on: false, celular: false, sensores: { Ana: { peso: "sensor.a" } } });
    assert.deepEqual(cleanOptions({ on: true, celular: true, sensores: {} }), { on: true, celular: true, sensores: {} });
  });
  it("o sensor que mudou de id leva a escolha", () => {
    assert.deepEqual(trocaSensor({ Ana: { peso: "sensor.a", maxima: "sensor.m" } }, "sensor.a", "sensor.b"), { Ana: { peso: "sensor.b", maxima: "sensor.m" } });
    assert.equal(trocaSensor({ Ana: { peso: "sensor.a" } }, "sensor.x", "sensor.b"), null);
    assert.equal(trocaSensor(undefined, "sensor.x", "sensor.b"), null);
  });
});

describe("sensores de saúde: quem já usava", () => {
  const ent = (id, unique, more = {}) => ({ entity_id: `sensor.${id}`, platform: "mobile_app", device_id: "ap1", unique_id: `9f_${unique}`, ...more });
  it("as medidas de cada celular, do Android e do iPhone", () => {
    const m = medidasDeAntes([ent("peso", "health_connect_weight"), ent("sis", "health_blood_pressure_systolic"), ent("passos", "health_connect_steps_record"), ent("t", "health_body_temperature", { device_id: "ap2" }), ent("x", "health_connect_weight", { disabled_by: "user" }), ent("y", "health_connect_weight", { platform: "outra" }), null]);
    assert.deepEqual([...m], [["ap1", { peso: "sensor.peso", maxima: "sensor.sis" }], ["ap2", { temperatura: "sensor.t" }]]);
    assert.equal(medidasDeAntes(null).size, 0);
  });
  it("o sono: o aparelho que a pessoa escolheu ou o que tinha o nome dela", () => {
    const e = (di, tk, more = {}) => ({ ei: `sensor.${di}_${tk}`, pl: "google_health", di, tk, ...more });
    const ents = { entities: [e("d1", "sleep_asleep"), e("d1", "sleep_end_time"), e("d1", "steps"), e("d2", "sleep_end_time"), e("d3", "sleep_end_time", { pl: "fitbit" })] };
    const devs = [{ id: "d1", name: "Relógio da Ana" }, { id: "d2", name: "beto@exemplo.com" }];
    const ana = { dormiu: "sensor.d1_sleep_asleep", fim: "sensor.d1_sleep_end_time" };
    assert.deepEqual(sonoDeAntes(ents, devs, ["Ana Souza", "Beto", "Davi"], {}), { "Ana Souza": ana, Beto: { fim: "sensor.d2_sleep_end_time" } });
    assert.deepEqual(sonoDeAntes(ents, devs, ["Ana", "Beto"], { ana: false, Beto: "d1" }), { Beto: ana }, "Não mostrar continua valendo, e o escolhido não vai para outra pessoa");
    assert.deepEqual(sonoDeAntes(null, null, ["Ana"], null), {});
  });
});
