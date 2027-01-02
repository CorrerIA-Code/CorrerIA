// Os sensores que vão para o Home Assistant e as manutenções de longe, nas beiradas: o que cada sensor diz, quando é mandado de novo, e o dia anotado que fica.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { at, isoLocal, makeLog } from "./helpers.mjs";
import { liveTools } from "./live-tools.mjs";
import { FarEvents } from "../rootfs/app/data/far-events.js";
import { HouseSensors } from "../rootfs/app/integrations/house-sensors.js";
import { NextSensor, nextState } from "../rootfs/app/integrations/next-sensor.js";
import { ymdOf } from "../rootfs/app/services/kinds.js";

const CAL = "calendar.casa";
const today = new Date();
const day = (n) => ymdOf(new Date(today.getFullYear(), today.getMonth(), today.getDate() + n));
const EXTINGUISHER = "#manutenção\nA cada: 3 anos";
const maintenance = (n, over = {}) => ({ uid: "extintor", summary: "Trocar extintor", start: day(n), end: day(n + 1), description: EXTINGUISHER, ...over });
const inHA = ({ start, end, ...e }) => ({ ...e, dtstart: start, dtend: end });
const waits = (ms = 5) => new Promise((r) => setTimeout(r, ms));
afterEach(() => mock.timers.reset());

/** Um calendário de mentira (os eventos podem mudar) e o Longe dele; varrido: a procura já foi feita. */
function home({ eventos: events = [], dias: days = [], varrido: scanned = "2026-12-01", store = null, pausa: pause = 0, aberta: isOpen } = {}) {
  const c = { eventos: events, lidas: [], cai: null, mudou: 0, log: makeLog(), store: store || { data: { longe: { [CAL]: { dias: days, varrido: scanned } } }, saves: 0, save: () => c.store.saves++ } };
  c.ler = async (cal, src, until) => {
    c.lidas.push([ymdOf(src), ymdOf(until)]);
    if (c.cai && c.cai(ymdOf(src))) throw new Error("HTTP 502");
    return c.eventos.filter((e) => e.start < ymdOf(until) && e.end > ymdOf(src)).map((e) => ({ ...e }));
  };
  c.longe = new FarEvents({ store: c.store, log: c.log, pausa: pause, aberta: isOpen, ler: (...a) => c.ler(...a), mudou: () => c.mudou++ });
  /** A janela do dia n chega, com os eventos dela. */
  c.chega = (n = 0, before = []) => {
    const [src, until] = [day(n - 200), day(n + 800)];
    return c.longe.chegou(CAL, { de: src, ate: until, antes: before, eventos: c.eventos.filter((e) => e.start < until && e.end > src) });
  };
  c.lista = () => c.longe.eventos(CAL).map((e) => [e.uid, e.start.slice(0, 10)]);
  c.dias = () => c.store.data.longe[CAL].dias;
  c.searched = async () => {
    while (!c.longe.sabe(CAL)) await waits();
  };
  return c;
}

const NOW = at(2026, 11, 3, 10, 0);
const MIN = 60000;
const DAY = 86400000;
/** O Home Assistant de mentira: guarda cada sensor que chega. */
const catching = (status = 200) => {
  const t = { sent: [], asked: [], original: globalThis.fetch };
  globalThis.fetch = async (url, o = {}) => {
    const id = String(url).split("/states/")[1];
    if (o.method === "POST") t.sent.push([id, JSON.parse(o.body)]);
    else t.asked.push([o.method || "GET", id]);
    return new Response("{}", { status });
  };
  t.of = (id) => t.sent.filter(([x]) => x === id).at(-1)[1];
  t.stop = () => (globalThis.fetch = t.original);
  return t;
};

describe("Os sensores da casa", () => {
  let ha;
  beforeEach(() => {
    mock.timers.enable({ apis: ["Date"], now: NOW.getTime() });
    ha = catching();
  });
  afterEach(() => ha.stop());
  const house = (index = {}, app = {}, more = {}) =>
    Object.assign(new (HouseSensors(Object))(), { rest: "http://ha/api", token: "t", log: makeLog(), store: { data: { app: { sensors_on: true, ...app } } }, index: { meds: [], maint: [], routines: [], ...index } }, more);
  const med = (state, more = {}) => ({ summary: "Cálcio", state, taken: state === "tomado" || state === "pulado", time: "08:00", start: isoLocal(NOW), ...more });

  it("os remédios de hoje: quantos faltam, quantos já foram tomados e quantos pulados", async () => {
    await house({ meds: [med("tomado"), med("tomado"), med("pulado"), med("depois", { start: isoLocal(at(2026, 11, 3, 20)), who: "Ana", dose: "1 gota" }), med("atrasado")] }).publishSensors();
    const today = ha.of("sensor.cronologia_remedios_hoje");
    assert.deepEqual([today.state, today.attributes.tomados, today.attributes.pulados], [2, 2, 1]);
    const next = ha.of("sensor.cronologia_proximo_remedio").attributes;
    assert.deepEqual([next.remedio, next.dose, next.quem], ["Cálcio", "1 gota", "Ana"]);
  });
  it("sem próximo remédio, nada no lugar dele", async () => {
    await house().publishSensors();
    const next = ha.of("sensor.cronologia_proximo_remedio");
    assert.deepEqual([next.state, next.attributes.remedio, next.attributes.quem ?? null], ["unknown", null, null]);
  });
  it("a próxima manutenção: a de hoje conta, e de todas a mais perto", async () => {
    const maint = (summary, days) => ({ summary, days, due: `dia ${days}`, state: days < 0 ? "vencida" : "perto" });
    await house({ maint: [maint("Filtro", 30), maint("Caixa", 5), maint("Ar", 5), maint("Velha", -3)] }).publishSensors();
    assert.equal(ha.of("sensor.cronologia_proxima_manutencao").attributes.titulo, "Ar");
    await house({ maint: [maint("Filtro", 1), maint("Hoje", 0)] }).publishSensors();
    assert.equal(ha.of("sensor.cronologia_proxima_manutencao").attributes.titulo, "Hoje");
  });
  it("as férias que acabam hoje ainda dizem as datas; as de ontem, não", async () => {
    await house({}, { away: { from: "2026-10-30", to: "2026-11-03" } }).publishSensors();
    assert.equal(ha.of("binary_sensor.cronologia_ferias").attributes.ate, "2026-11-03");
    await house({}, { away: { from: "2026-10-30", to: "2026-11-02" } }).publishSensors();
    assert.equal(ha.of("binary_sensor.cronologia_ferias").attributes.ate, null);
  });
  it("o placar: com um ponto cada um é empate; sem ponto, ninguém", async () => {
    const score = (points) => ({ enabled: true, leader: "", rows: ["Ana", "Beto"].map((name) => ({ name, points })), current: { reward: "", prizes: {} } });
    await house({ score: score(1) }).publishSensors();
    assert.equal(ha.of("sensor.cronologia_placar").state, "Empate");
    await house({ score: score(0) }).publishSensors();
    assert.equal(ha.of("sensor.cronologia_placar").state, "Ninguém");
  });
  it("nada mudou: manda de novo só dez minutos depois", async () => {
    const h = house();
    await h.publishSensors();
    const { length } = ha.sent;
    mock.timers.setTime(NOW.getTime() + 10 * MIN - 1);
    await h.publishSensors();
    assert.equal(ha.sent.length, length);
    mock.timers.setTime(NOW.getTime() + 10 * MIN);
    await h.publishSensors();
    assert.equal(ha.sent.length, 2 * length);
  });
  it("sem a chave do Home Assistant, ou com os sensores desligados, nem pergunta por eles", async () => {
    for (const [app, more] of [[{}, { token: "" }], [{ sensors_on: false }, {}], [{}, { index: null }]]) assert.equal(await house({}, app, { sensorsJson: "{}", ...more }).checkSensors(), false);
    assert.deepEqual(ha.asked, []);
    assert.equal(await house({}, {}, { sensorsJson: "{}" }).checkSensors(), false, "ele responde que o sensor está lá");
    assert.equal(ha.asked.length, 1);
  });
});

describe("O sensor do próximo compromisso", () => {
  const ev = (summary, s, f) => ({ cal: { id: CAL, nome: "Casa" }, e: { uid: summary, summary, start: isoLocal(new Date(s)), end: isoLocal(new Date(f)) }, s, f });
  const now = NOW.getTime();
  it("o que começa agora é o de agora, o que acaba agora já acabou, e dois dias à frente ainda entra", () => {
    const r = nextState([ev("acabou", now - 60 * MIN, now), ev("começa", now, now + 60 * MIN), ev("antes", now - 30 * MIN, now + MIN), ev("dois dias", now + 2 * DAY, now + 2 * DAY + MIN)], {}, now);
    assert.deepEqual([r.attributes.agora, r.attributes.titulo, r.attributes.minutos], ["começa", "dois dias", 2880]);
    assert.equal(nextState([ev("longe", now + 2 * DAY + 1, now + 3 * DAY)], {}, now).state, "unknown");
  });
  it("no fuso de Londres no inverno, a hora vai com +00:00", () => {
    const zone = process.env.TZ;
    try {
      process.env.TZ = "UTC";
      assert.equal(nextState([ev("x", now + MIN, now + 2 * MIN)], {}, now).state, "2026-11-03T13:01:00+00:00");
    } finally {
      process.env.TZ = zone;
    }
  });
  it("pergunta de agora a dois dias à frente; sem a chave, não pergunta nem apaga", async () => {
    const ha = catching();
    try {
      const asked = [];
      const sensor = (o = {}) => new NextSensor({ rest: "http://ha/api", token: "t", log: makeLog(), enabled: () => true, events: async (a, b) => (asked.push([a.getTime(), b.getTime()]), { lista: [] }), checks: () => ({}), ...o });
      await sensor().publish(now);
      assert.deepEqual(asked, [[now, now + 2 * DAY]]);
      for (const o of [{ token: "" }, { rest: "" }, { enabled: () => false }]) await sensor(o).publish(now);
      for (const o of [{ token: "" }, { rest: "" }]) await sensor(o).remove();
      assert.deepEqual([asked.length, ha.sent.length, ha.asked.length], [1, 1, 0]);
      await sensor().remove();
      assert.equal(ha.asked.length, 1);
    } finally {
      ha.stop();
    }
  });
});

describe("As manutenções de longe", () => {
  it("o primeiro dia de fora é o 800; o 200 de trás ainda é da janela", async () => {
    for (const [n, far] of [[800, true], [799, false], [-200, false], [-201, true]]) {
      const c = home({ eventos: [maintenance(n)], dias: [day(n)] });
      await c.chega();
      assert.equal(c.lista().length, far ? 1 : 0, `dia ${n}`);
    }
  });
  it("um dia que não respondeu guarda a que já se conhecia, e só ela", async () => {
    const c = home({ eventos: [maintenance(900), maintenance(950, { uid: "caixa", summary: "Limpar a caixa" })], dias: [day(900), day(950)] });
    await c.chega();
    c.cai = (src) => src === day(900);
    await c.longe.reread(CAL);
    assert.deepEqual(c.lista().map(([uid]) => uid).sort(), ["caixa", "extintor"]);
  });
  it("apagar uma de duas do mesmo dia não esquece o dia; apagar a última, esquece", async () => {
    const c = home({ eventos: [maintenance(900), maintenance(900, { uid: "caixa" })], dias: [day(900)] });
    await c.chega();
    c.longe.mandou({ type: "calendar/event/delete", entity_id: CAL, uid: "extintor" });
    assert.deepEqual(c.dias(), [day(900)]);
    c.longe.mandou({ type: "calendar/event/delete", entity_id: CAL, uid: "caixa" });
    assert.deepEqual(c.dias(), []);
  });
  it("a procura espera um minuto, e é uma só mesmo que o calendário mude antes", async () => {
    mock.timers.enable({ apis: ["setTimeout", "Date"], now: Date.now() });
    const c = home({ eventos: [], varrido: "", pausa: 1000 });
    c.longe.pressa = true;
    let searches = 0;
    c.longe.procura = async () => void searches++;
    c.chega();
    c.chega();
    mock.timers.tick(59999);
    await Promise.resolve();
    assert.equal(searches, 0);
    mock.timers.tick(1);
    for (let i = 0; i < 10; i++) await Promise.resolve();
    assert.equal(searches, 1);
  });
});

describe("A vacina fora da lista", () => {
  it("de quantos em quantos meses: até 240, sem quebrado nem negativo", async () => {
    mock.timers.enable({ apis: ["Date"], now: NOW.getTime() });
    const h = liveTools({ now: () => NOW, app: { vacinas: { on: true }, people: { Ana: { nasc: "1990-05-10" } } } });
    const mark = (cada_meses) => h.ask("marcar_vacina", { pessoa: "Ana", vacina: `Vacina ${cada_meses}`, nova: true, data: "2026-10-01", cada_meses });
    await mark(240);
    for (const bad of [241, -1, 1.5, "12"]) await assert.rejects(mark(bad), /cada_meses: de 1 a 240/);
    assert.deepEqual(h.store.data.app.people.Ana.vacx.map((v) => v.cada), [{ n: 240, unit: "meses" }]);
  });
});
