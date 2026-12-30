// «A noite»: o que a noite de hoje diz pelos sensores escolhidos, e a escolha de quem já usava. A casa é inventada, e as horas são as locais.
import test from "node:test";
import assert from "node:assert/strict";
import { Noites, noiteDeHoje } from "../rootfs/app/integrations/sleep.js";

const AGORA = new Date(2026, 11, 25, 9, 30);
const local = (dia, h, m) => new Date(2026, 11, dia, h, m).toISOString();
const CAMPOS = ["dormiu", "inicio", "fim", "profundo", "leve", "rem", "acordado", "cama", "batimentos"];
const SENSORES = Object.fromEntries(CAMPOS.map((c) => [c, `sensor.${c}`]));

/** Os estados: {dormiu: 440, …}; um par [valor, unidade] diz a unidade. */
const estados = (v) => (id) => {
  const c = id.replace("sensor.", "");
  if (!(c in v)) return undefined;
  const [state, unit] = Array.isArray(v[c]) ? v[c] : [v[c]];
  return { entity_id: id, state: String(state), attributes: unit ? { unit_of_measurement: unit } : {} };
};
const noite = (v, agora = AGORA) => noiteDeHoje(SENSORES, estados({ inicio: local(24, 23, 10), fim: local(25, 6, 45), ...v }), agora);

test("as horas, o tempo dormido em qualquer unidade, as fases e o corpo", () => {
  assert.deepEqual(noite({ dormiu: [440, "min"], profundo: [1.2, "h"], leve: [14400, "s"], rem: [7680000, "ms"], acordado: 15, batimentos: [58, "bpm"] }), {
    dormiu: 440, profundo: 72, leve: 240, rem: 128, acordado: 15, inicio: "23:10", fim: "06:45", batimentos: 58,
  });
});

test("sem o total, a soma das fases; sem elas, entre as duas horas", () => {
  assert.equal(noite({ profundo: 60, leve: 200, rem: 90 }).dormiu, 350);
  assert.equal(noite({ acordado: 15 }).dormiu, 440);
  assert.equal(noite({ dormiu: "unknown", acordado: "unavailable" }).dormiu, 455);
  const so = noite({ dormiu: 400, inicio: "unknown" });
  assert.deepEqual([so.dormiu, so.inicio, so.fim], [400, undefined, "06:45"]);
});

test("só com o quanto dormiu: as horas que ele mesmo traz ou o dia em que ele mudou", () => {
  const so = (st) => noiteDeHoje({ dormiu: "sensor.x" }, () => ({ state: "420", ...st }), AGORA);
  assert.deepEqual(so({ attributes: { startTime: local(24, 23, 30), endTime: local(25, 6, 30) } }), { dormiu: 420, inicio: "23:30", fim: "06:30" });
  assert.deepEqual(so({ last_changed: local(25, 7, 0) }), { dormiu: 420 });
  assert.equal(so({ last_changed: local(24, 7, 0) }), null, "a de ontem");
  assert.equal(so({}), null);
});

test("não é noite: a de ontem, a soneca, as horas sem sentido, nada dormido", () => {
  assert.equal(noite({ dormiu: 440, fim: local(24, 6, 45), inicio: local(23, 23, 0) }), null, "hoje não chegou nada");
  assert.equal(noite({ dormiu: 60, inicio: local(25, 14, 0), fim: local(25, 15, 0) }, new Date(2026, 11, 25, 16, 0)), null, "a soneca");
  assert.equal(noite({ dormiu: 440, fim: local(25, 10, 0) }), null, "no futuro");
  assert.equal(noite({ dormiu: 440, inicio: local(25, 7, 0) }), null, "começa depois do fim");
  for (const fim of ["unknown", "unavailable", "", "x"]) assert.equal(noite({ dormiu: 440, fim }), null, fim);
  assert.equal(noite({ dormiu: 0, inicio: "unknown" }), null);
  assert.equal(noiteDeHoje({}, () => undefined, AGORA), null);
});

test("quem dorme de manhã também tem noite, e a unidade ou o número estranho fica fora", () => {
  assert.deepEqual(noite({ dormiu: [300, "min"], inicio: local(25, 1, 0), profundo: [2, "fortnight"], rem: -5, batimentos: "abc" }), { dormiu: 300, inicio: "01:00", fim: "06:45" });
});

function casa({ on = true, escolhas, antes = {}, states = [] } = {}) {
  const c = { on, escolhas, mudou: 0, gravou: 0, avisos: [], states };
  c.noites = new Noites({
    ha: { send: async () => c.states }, log: { warn: (x) => c.avisos.push(x) }, onChange: () => c.mudou++, enabled: () => c.on, escolhas: () => c.escolhas, antes: () => antes, guardar: (v) => ((c.escolhas = v), c.gravou++),
  });
  return c;
}
const PESSOAS = [{ name: "Ana" }, { name: "Mimi", pet: true }];

test("a noite de cada um, o sensor que saiu da casa e o que mudou de id", async () => {
  const states = [{ entity_id: "sensor.dormiu", state: "440", attributes: { unit_of_measurement: "min" }, last_changed: local(25, 7, 0) }, { entity_id: "sensor.outro", state: "1" }];
  const c = casa({ escolhas: { ana: { dormiu: "sensor.dormiu", rem: "sensor.sumiu" }, Mimi: { dormiu: "sensor.dormiu" } }, states });
  assert.deepEqual(c.noites.index(PESSOAS, AGORA), { ligado: true, noites: [] }, "antes da primeira leitura, ninguém sumiu");
  await c.noites.ler();
  assert.deepEqual(c.noites.index(PESSOAS, AGORA), { ligado: true, noites: [{ quem: "Ana", dormiu: 440 }], sumiram: [{ quem: "Ana", campo: "rem" }] });
  assert.equal(c.noites.estado("sensor.outro", states[1]), false);
  assert.equal(c.noites.estado("sensor.dormiu", null), true);
  assert.deepEqual(c.noites.index(PESSOAS, AGORA).noites, []);
  c.noites.trocou("sensor.nada", "sensor.x");
  c.noites.trocou("sensor.dormiu", "sensor.novo");
  assert.deepEqual([c.escolhas.ana.dormiu, c.gravou], ["sensor.novo", 1]);
  c.on = false;
  await c.noites.ler();
  assert.deepEqual([c.noites.index(PESSOAS, AGORA), c.noites.estados.size], [{ ligado: false }, 0]);
});

test("quem já usava: a escolha vem do nome de antes, uma vez só, e só com a chave ligada", () => {
  const reg = [{ entities: [{ ei: "sensor.r_sleep_asleep", pl: "google_health", di: "d1", tk: "sleep_asleep" }, { ei: "sensor.r_sleep_end_time", pl: "google_health", di: "d1", tk: "sleep_end_time" }] }, [{ id: "d1", name: "Relógio da Ana" }]];
  const c = casa({ on: false });
  c.noites.registro(...reg);
  c.noites.index(PESSOAS, AGORA);
  assert.equal(c.gravou, 0);
  c.on = true;
  c.noites.index([], AGORA);
  assert.equal(c.gravou, 0, "sem saber quem mora na casa, espera");
  c.noites.index(PESSOAS, AGORA);
  c.noites.registro(...reg);
  c.noites.index(PESSOAS, AGORA);
  assert.deepEqual([c.escolhas, c.gravou], [{ Ana: { dormiu: "sensor.r_sleep_asleep", fim: "sensor.r_sleep_end_time" } }, 1]);
});

test("o Home Assistant fora do ar: o aviso no registro, e a tela segue", async () => {
  const c = casa({ escolhas: { Ana: { dormiu: "sensor.dormiu" } } });
  c.noites.ha.send = async () => {
    throw new Error("sem resposta");
  };
  await c.noites.ler();
  assert.match(c.avisos[0], /Sono: sem resposta/);
});
