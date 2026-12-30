// «A noite»: o que a noite de hoje diz pelos sensores escolhidos, e a escolha de quem já usava. A casa é inventada, e as horas são as locais.
import test from "node:test";
import assert from "node:assert/strict";
import { SleepNights, tonight } from "../rootfs/app/integrations/sleep.js";

const NOW = new Date(2026, 11, 25, 9, 30);
const local = (day, h, m) => new Date(2026, 11, day, h, m).toISOString();
const FIELDS = ["dormiu", "inicio", "fim", "profundo", "leve", "rem", "acordado", "cama", "batimentos"];
const ALL_SENSORS = Object.fromEntries(FIELDS.map((c) => [c, `sensor.${c}`]));

/** Os estados: {dormiu: 440, …}; um par [valor, unidade] diz a unidade. */
const states = (v) => (id) => {
  const c = id.replace("sensor.", "");
  if (!(c in v)) return undefined;
  const [state, unit] = Array.isArray(v[c]) ? v[c] : [v[c]];
  return { entity_id: id, state: String(state), attributes: unit ? { unit_of_measurement: unit } : {} };
};
const nightTime = (v, now = NOW) => tonight(ALL_SENSORS, states({ inicio: local(24, 23, 10), fim: local(25, 6, 45), ...v }), now);

test("as horas, o tempo dormido em qualquer unidade, as fases e o corpo", () => {
  assert.deepEqual(nightTime({ dormiu: [440, "min"], profundo: [1.2, "h"], leve: [14400, "s"], rem: [7680000, "ms"], acordado: 15, batimentos: [58, "bpm"] }), {
    dormiu: 440, profundo: 72, leve: 240, rem: 128, acordado: 15, inicio: "23:10", fim: "06:45", batimentos: 58,
  });
});

test("sem o total, a soma das fases; sem elas, entre as duas horas", () => {
  assert.equal(nightTime({ profundo: 60, leve: 200, rem: 90 }).dormiu, 350);
  assert.equal(nightTime({ acordado: 15 }).dormiu, 440);
  assert.equal(nightTime({ dormiu: "unknown", acordado: "unavailable" }).dormiu, 455);
  const so = nightTime({ dormiu: 400, inicio: "unknown" });
  assert.deepEqual([so.dormiu, so.inicio, so.fim], [400, undefined, "06:45"]);
});

test("só com o quanto dormiu: as horas que ele mesmo traz ou o dia em que ele mudou", () => {
  const so = (st) => tonight({ dormiu: "sensor.x" }, () => ({ state: "420", ...st }), NOW);
  assert.deepEqual(so({ attributes: { startTime: local(24, 23, 30), endTime: local(25, 6, 30) } }), { dormiu: 420, inicio: "23:30", fim: "06:30" });
  assert.deepEqual(so({ last_changed: local(25, 7, 0) }), { dormiu: 420 });
  assert.equal(so({ last_changed: local(24, 7, 0) }), null, "a de ontem");
  assert.equal(so({}), null);
});

test("não é noite: a de ontem, a soneca, as horas sem sentido, nada dormido", () => {
  assert.equal(nightTime({ dormiu: 440, fim: local(24, 6, 45), inicio: local(23, 23, 0) }), null, "hoje não chegou nada");
  assert.equal(nightTime({ dormiu: 60, inicio: local(25, 14, 0), fim: local(25, 15, 0) }, new Date(2026, 11, 25, 16, 0)), null, "a soneca");
  assert.equal(nightTime({ dormiu: 440, fim: local(25, 10, 0) }), null, "no futuro");
  assert.equal(nightTime({ dormiu: 440, inicio: local(25, 7, 0) }), null, "começa depois do fim");
  for (const end of ["unknown", "unavailable", "", "x"]) assert.equal(nightTime({ dormiu: 440, fim: end }), null, end);
  assert.equal(nightTime({ dormiu: 0, inicio: "unknown" }), null);
  assert.equal(tonight({}, () => undefined, NOW), null);
});

test("quem dorme de manhã também tem noite, e a unidade ou o número estranho fica fora", () => {
  assert.deepEqual(nightTime({ dormiu: [300, "min"], inicio: local(25, 1, 0), profundo: [2, "fortnight"], rem: -5, batimentos: "abc" }), { dormiu: 300, inicio: "01:00", fim: "06:45" });
});

function home({ on = true, escolhas: choices, antes: before = {}, states = [] } = {}) {
  const c = { on, escolhas: choices, mudou: 0, gravou: 0, avisos: [], states };
  c.noites = new SleepNights({
    ha: { send: async () => c.states }, log: { warn: (x) => c.avisos.push(x) }, onChange: () => c.mudou++, enabled: () => c.on, escolhas: () => c.escolhas, antes: () => before, guardar: (v) => ((c.escolhas = v), c.gravou++),
  });
  return c;
}
const PEOPLE_LIST = [{ name: "Ana" }, { name: "Mimi", pet: true }];

test("a noite de cada um, o sensor que saiu da casa e o que mudou de id", async () => {
  const states = [{ entity_id: "sensor.dormiu", state: "440", attributes: { unit_of_measurement: "min" }, last_changed: local(25, 7, 0) }, { entity_id: "sensor.outro", state: "1" }];
  const c = home({ escolhas: { ana: { dormiu: "sensor.dormiu", rem: "sensor.sumiu" }, Mimi: { dormiu: "sensor.dormiu" } }, states });
  assert.deepEqual(c.noites.index(PEOPLE_LIST, NOW), { ligado: true, noites: [] }, "antes da primeira leitura, ninguém sumiu");
  await c.noites.ler();
  assert.deepEqual(c.noites.index(PEOPLE_LIST, NOW), { ligado: true, noites: [{ quem: "Ana", dormiu: 440 }], sumiram: [{ quem: "Ana", campo: "rem" }] });
  assert.equal(c.noites.estado("sensor.outro", states[1]), false);
  assert.equal(c.noites.estado("sensor.dormiu", null), true);
  assert.deepEqual(c.noites.index(PEOPLE_LIST, NOW).noites, []);
  c.noites.trocou("sensor.nada", "sensor.x");
  c.noites.trocou("sensor.dormiu", "sensor.novo");
  assert.deepEqual([c.escolhas.ana.dormiu, c.gravou], ["sensor.novo", 1]);
  c.on = false;
  await c.noites.ler();
  assert.deepEqual([c.noites.index(PEOPLE_LIST, NOW), c.noites.estados.size], [{ ligado: false }, 0]);
});

test("quem já usava: a escolha vem do nome de antes, uma vez só, e só com a chave ligada", () => {
  const reg = [{ entities: [{ ei: "sensor.r_sleep_asleep", pl: "google_health", di: "d1", tk: "sleep_asleep" }, { ei: "sensor.r_sleep_end_time", pl: "google_health", di: "d1", tk: "sleep_end_time" }] }, [{ id: "d1", name: "Relógio da Ana" }]];
  const c = home({ on: false });
  c.noites.registro(...reg);
  c.noites.index(PEOPLE_LIST, NOW);
  assert.equal(c.gravou, 0);
  c.on = true;
  c.noites.index([], NOW);
  assert.equal(c.gravou, 0, "sem saber quem mora na casa, espera");
  c.noites.index(PEOPLE_LIST, NOW);
  c.noites.registro(...reg);
  c.noites.index(PEOPLE_LIST, NOW);
  assert.deepEqual([c.escolhas, c.gravou], [{ Ana: { dormiu: "sensor.r_sleep_asleep", fim: "sensor.r_sleep_end_time" } }, 1]);
});

test("o Home Assistant fora do ar: o aviso no registro, e a tela segue", async () => {
  const c = home({ escolhas: { Ana: { dormiu: "sensor.dormiu" } } });
  c.noites.ha.send = async () => {
    throw new Error("sem resposta");
  };
  await c.noites.ler();
  assert.match(c.avisos[0], /Sono: sem resposta/);
});
